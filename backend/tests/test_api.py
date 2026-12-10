"""Edge API on a replayed scenario: the simulated world, the edge runtime and the ingest share an
in-memory bus; FastAPI is queried with its TestClient."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from edge_api.api import create_app
from edge_api.db import Store
from edge_api.ingest import Ingestor
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.esp32_sim_main import SimWorld, finish
from spg.runtime.topics import Topics
from spg.sim.runner import load_scenario
from spg.timeutil import iso, parse_iso

from .conftest import SCEN

TOKEN = "test-token-0123456789"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class Rig:
    """World + edge + ingest + API on one in-memory broker."""

    def __init__(self, scenario: str, db_path=":memory:", schedule=None):
        self.cfg = Config.load()
        broker = LocalBroker()
        sc = load_scenario(SCEN / f"{scenario}.yaml")
        self.edge = EdgeRuntime(broker.client("edge"), self.cfg, 1, sim_clock=True)
        self.store = Store(db_path)
        self.ingest = Ingestor(broker.client("edge-ingest"), self.store, Topics(self.cfg.farm["farm_id"]))
        self.world = SimWorld(sc, self.cfg, broker.client("esp32-z1"), broker.client("sim"))
        self._steps = self.world.steps()
        self.world.now = self.world.sim.start
        app = create_app(self.store, broker.client("bridge"), self.cfg, TOKEN, clock=lambda: self.world.now,
                         ingest_errors=self.ingest.errors, schedule=schedule or self.world.sim.schedule)
        self.http = TestClient(app)

    def advance(self, hours: float | None = None) -> None:
        """Run the simulation for `hours` (None: to the end)."""
        end = None if hours is None else self.world.now + hours * 3600
        for _ in self._steps:
            if end is not None and self.world.now >= end:
                return

    def get(self, path, **params):
        r = self.http.get(path, headers=AUTH, params=params)
        assert r.status_code == 200, r.text
        return r.json()


@pytest.fixture(scope="module")
def done():
    """fan_failure replayed to the end, everything ingested."""
    rig = Rig("fan_failure")
    rig.advance()
    rig.result = finish(rig.world.r, rig.world.sim, rig.edge.em.events)
    return rig


# ----------------------------------------------------------------------------- auth + validation
def test_jury_page_is_open_but_holds_no_data(done):
    r = done.http.get("/jury")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "Bearer" in r.text and "telemetry" in r.text          # it asks the secured routes itself
    assert "t_air_c\":" not in r.text                             # and carries no reading
    assert done.http.get("/zones/1/state").status_code == 401     # the data stays behind the token


def test_health_is_open_and_counts_rows(done):
    r = done.http.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["rows"]["telemetry"] == len(done.result.telemetry) and body["ingest_errors"] == 0


@pytest.mark.parametrize("path", ["/zones/1/state", "/zones/1/history", "/events", "/zones/1/kpis"])
def test_every_route_needs_the_token(done, path):
    assert done.http.get(path).status_code == 401
    assert done.http.get(path, headers={"Authorization": "Bearer wrong-token-0000000"}).status_code == 401


def test_short_token_is_refused_at_startup():
    with pytest.raises(ValueError):
        create_app(Store(), LocalBroker().client("x"), Config.load(), "short")


@pytest.mark.parametrize("body", [{"mode": "MANUAL", "user": "f"},                     # no fan_pct
                                  {"mode": "MANUAL", "fan_pct": 150, "user": "f"},      # out of range
                                  {"mode": "OFF", "user": "f"},                         # unknown mode
                                  {"mode": "AUTO", "user": ""}])                        # no user
def test_bad_manual_commands_are_rejected(done, body):
    assert done.http.post("/zones/1/manual", json=body, headers=AUTH).status_code == 422


def test_unknown_zone_and_event_are_404(done):
    assert done.http.get("/zones/9/state", headers=AUTH).status_code == 404
    assert done.http.get("/events/nope", headers=AUTH).status_code == 404
    r = done.http.post("/events/nope/feedback", json={"action": "ack", "user": "f"}, headers=AUTH)
    assert r.status_code == 404


# ----------------------------------------------------------------------------- read side
def test_raw_history_matches_the_published_telemetry(done):
    pts = done.get("/zones/1/history", **{"from": "2000-01-01T00:00:00Z", "to": "2100-01-01T00:00:00Z",
                                          "bucket_s": 0})["points"]
    assert pts == done.result.telemetry


def test_bucketed_history_aggregates_correctly(done):
    tel = done.result.telemetry
    pts = done.get("/zones/1/history", **{"from": tel[0]["ts"], "to": tel[-1]["ts"], "bucket_s": 3600})["points"]
    assert sum(p["n"] for p in pts) == len(tel)
    first_hour = [t for t in tel if parse_iso(t["ts"]) < parse_iso(pts[0]["ts"]) + 3600]
    assert pts[0]["n"] == len(first_hour)
    assert pts[0]["fan_max"] == max(t["fan_pct"] for t in first_hour)
    assert abs(pts[0]["t_mean"] - sum(t["t_air_c"] for t in first_hour) / len(first_hour)) < 1e-9


def test_events_match_the_edge_event_manager(done):
    api = {e["id"]: e for e in done.get("/events", limit=1000)}
    assert api == done.result.events
    stopped = next(e for e in api.values() if e["type"] == "fan_stopped")
    assert done.get(f"/events/{stopped['id']}") == stopped


def test_kpis_from_sqlite_match_the_replay(done):
    k = done.get("/zones/1/kpis")
    ref = done.result.kpis
    assert k["regulation"] == ref["regulation"]
    assert k["operation"] == ref["operation"]
    ref_alert = {**ref["alerting"], "sms_sent": None}
    assert k["alerting"] == ref_alert


def test_state_reports_latest_telemetry_and_freshness(done):
    s = done.get("/zones/1/state")
    assert s["telemetry"] == done.result.telemetry[-1]
    assert s["online"] and s["telemetry_age_s"] <= 10


# ----------------------------------------------------------------------------- write side, live
def test_manual_command_reaches_the_controller_and_returns_to_auto():
    rig = Rig("warm_day_regulation")
    rig.advance(1.0)
    assert rig.get("/zones/1/state")["telemetry"]["mode"] in ("AUTO", "FALLBACK")

    r = rig.http.post("/zones/1/manual", json={"mode": "MANUAL", "fan_pct": 70, "user": "ala", "reason": "test"},
                      headers=AUTH)
    assert r.status_code == 202
    rig.advance(30 / 3600)                       # 30 s
    tel = rig.get("/zones/1/state")["telemetry"]
    assert tel["mode"] == "MANUAL" and tel["fan_request_pct"] == 70
    assert any(e["type"] == "manual_override" for e in rig.get("/events", active=True))
    assert rig.store.commands(1, "manual")[-1]["fan_pct"] == 70      # stored too

    assert rig.http.post("/zones/1/manual", json={"mode": "AUTO", "user": "ala"}, headers=AUTH).status_code == 202
    rig.advance(30 / 3600)
    assert rig.get("/zones/1/state")["telemetry"]["mode"] in ("AUTO", "FALLBACK")


@pytest.mark.parametrize("ack", [True, False])
def test_farmer_ack_through_the_api_stops_the_sms_escalation(ack):
    rig = Rig("fan_failure")
    rig.world.sim.farmer["ack_after_s"] = None   # nobody acks from the simulated phone
    fault_h = next(f["at_h"] for f in rig.world.sc["faults"] if f["kind"] == "fan_failure")
    rig.advance(fault_h + 60 / 3600)             # fan_stopped raised, not yet escalated by SMS
    ev = next(e for e in rig.get("/events", active=True) if e["type"] == "fan_stopped")
    if ack:
        r = rig.http.post(f"/events/{ev['id']}/feedback", json={"action": "ack", "user": "ala"}, headers=AUTH)
        assert r.status_code == 202
    rig.advance(10 / 60)                          # 10 min, well past the 120 s escalation
    sms = any(s["alarm"] == "fan_stopped" for s in rig.world.r.sms)
    if ack:
        assert rig.get(f"/events/{ev['id']}")["acked_by"] == "ala" and not sms
    else:
        assert sms                                # control: without the ack the SMS does go out


def test_store_survives_a_restart(tmp_path):
    db = tmp_path / "spg.sqlite"
    rig = Rig("cold_no_heater", db_path=db)
    rig.advance(1.0)
    n = rig.store.counts()["telemetry"]
    rig.store.close()
    again = Store(db)
    assert again.counts()["telemetry"] == n > 0
    assert again.latest_telemetry(1)["ts"] == iso(parse_iso(rig.world.r.telemetry[-1]["ts"]))


def test_kpis_by_mode_from_sqlite_match_the_replay():
    rig = Rig("ac_comparison")
    rig.advance()
    ref = finish(rig.world.r, rig.world.sim, rig.edge.em.events).kpis["by_mode"]
    k = rig.get("/zones/1/kpis", by_mode="true")
    assert k["enabled"] and [p["mode"] for p in k["periods"]] == ["A", "C", "C", "A"]
    assert k["periods"] == ref["periods"] and k["excluded"] == ref["excluded"]
    for m in ("A", "C"):
        assert k["by_mode"][m]["regulation"] == ref["by_mode"][m]["regulation"]
        assert k["by_mode"][m]["regulation"]["temperature_source"]["control"] == 0   # reference probe used
    assert rig.get("/zones/1/state")["telemetry"]["t_out_c"] is not None


def test_kpis_by_mode_without_a_trial_say_so(done):
    assert done.get("/zones/1/kpis", by_mode="true") == {"enabled": False}
