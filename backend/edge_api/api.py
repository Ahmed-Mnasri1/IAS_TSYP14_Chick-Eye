"""Local HTTP API of the edge box (FastAPI). Read side: state, history, events, KPIs from SQLite.
Write side: manual commands and farmer feedback, published on the bus as the `bridge` user
(the only one the broker ACL lets send them). The Firebase bridge (Step 7) and local tools use it.

Every route except /health needs `Authorization: Bearer <token>`. Users and roles come with
Firebase Auth in Step 7; here the token stands for "an authorised farm operator".
"""
from __future__ import annotations

import secrets
import time
from typing import Callable, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator

from spg.agent.scheduler import ModeScheduler
from spg.climate import StressIndex
from spg.config import Config
from spg.kpi import compute_kpis, compute_kpis_by_mode
from spg.runtime.bus import Bus
from spg.runtime.topics import Topics
from spg.schemas import errors as schema_errors
from spg.timeutil import iso, parse_iso

from .db import Store


class ManualIn(BaseModel):
    mode: Literal["MANUAL", "AUTO"]
    fan_pct: float | None = Field(default=None, ge=0, le=100)
    user: str = Field(min_length=1, max_length=64)
    reason: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _fan_for_manual(self):
        if self.mode == "MANUAL" and self.fan_pct is None:
            raise ValueError("fan_pct is required in MANUAL mode")
        return self


class FeedbackIn(BaseModel):
    action: Literal["ack", "confirm", "reject"]
    user: str = Field(min_length=1, max_length=64)
    comment: str | None = Field(default=None, max_length=500)


def _ts(s: str | None, default: float) -> float:
    if s is None:
        return default
    v = parse_iso(s)
    if v is None:
        raise HTTPException(422, f"bad timestamp {s!r} (ISO 8601 expected)")
    return v


def create_app(store: Store, bus: Bus, cfg: Config, token: str,
               clock: Callable[[], float] = time.time, ingest_errors: list | None = None,
               schedule: ModeScheduler | None = None) -> FastAPI:
    if not token or len(token) < 16:
        raise ValueError("API token must be at least 16 characters")
    t = Topics(cfg.farm["farm_id"])
    zones = {z["id"] for z in cfg.farm["zones"]}
    stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
    tel_period = cfg.timing["telemetry_period_s"]
    schedule = schedule or ModeScheduler.from_config(cfg.agent.get("comparison"))
    bearer = HTTPBearer(auto_error=False)

    def auth(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
        if cred is None or not secrets.compare_digest(cred.credentials, token):
            raise HTTPException(401, "missing or invalid token", headers={"WWW-Authenticate": "Bearer"})

    def zone_ok(zone: int) -> int:
        if zone not in zones:
            raise HTTPException(404, f"unknown zone {zone}")
        return zone

    app = FastAPI(title="SPG edge API", version="0.1.0")
    secured = [Depends(auth)]

    @app.get("/health")
    def health():
        return {"ok": True, "ts": iso(clock()), "rows": store.counts(),
                "ingest_errors": len(ingest_errors) if ingest_errors is not None else None}

    @app.get("/zones/{zone}/state", dependencies=secured)
    def state(zone: int):
        zone_ok(zone)
        tel = store.latest_telemetry(zone)
        age = None if tel is None else round(clock() - parse_iso(tel["ts"]), 1)
        return {"zone": zone, "telemetry": tel, "decision": store.latest_decision(zone),
                "active_events": store.events(zone=zone, active_only=True),
                "telemetry_age_s": age, "online": age is not None and age <= 3 * tel_period}

    @app.get("/zones/{zone}/history", dependencies=secured)
    def history(zone: int, from_: str | None = Query(None, alias="from"), to: str | None = None,
                bucket_s: int = Query(300, ge=0, le=86400)):
        zone_ok(zone)
        now = clock()
        t_to, t_from = _ts(to, now), _ts(from_, now - 86400)
        if t_from > t_to:
            raise HTTPException(422, "'from' is after 'to'")
        if bucket_s == 0:
            return {"bucket_s": 0, "points": store.telemetry(zone, t_from, t_to)}
        points = [{**r, "ts": iso(r.pop("b"))} for r in store.history(zone, t_from, t_to, bucket_s)]
        return {"bucket_s": bucket_s, "points": points}

    @app.get("/events", dependencies=secured)
    def events(zone: int | None = None, active: bool = False, from_: str | None = Query(None, alias="from"),
               to: str | None = None, limit: int = Query(200, ge=1, le=1000)):
        return store.events(zone=zone, active_only=active, t_from=_ts(from_, float("-inf")),
                            t_to=_ts(to, float("inf")), limit=limit)

    @app.get("/events/{event_id}", dependencies=secured)
    def event(event_id: str):
        ev = store.event(event_id)
        if ev is None:
            raise HTTPException(404, "unknown event")
        return ev

    @app.post("/events/{event_id}/feedback", status_code=202, dependencies=secured)
    def feedback(event_id: str, body: FeedbackIn):
        if store.event(event_id) is None:
            raise HTTPException(404, "unknown event")
        msg = {"ts": iso(clock()), "event_id": event_id, "action": body.action, "user": body.user,
               "comment": body.comment}
        bus.publish(t.feedback(event_id), msg, qos=1)
        return {"sent": msg}

    @app.post("/zones/{zone}/manual", status_code=202, dependencies=secured)
    def manual(zone: int, body: ManualIn):
        zone_ok(zone)
        cmd = {"ts": iso(clock()), "zone": zone, "mode": body.mode, "user": body.user}
        if body.mode == "MANUAL":
            cmd["fan_pct"] = body.fan_pct
        if body.reason:
            cmd["reason"] = body.reason
        problems = schema_errors("manual_command", cmd)
        if problems:
            raise HTTPException(422, problems)
        bus.publish(t.cmd_manual(zone), cmd, qos=1)
        # Applied when the controller's telemetry shows it (mode, fan_request_pct): see /state.
        return {"sent": cmd}

    @app.get("/zones/{zone}/kpis", dependencies=secured)
    def kpis(zone: int, from_: str | None = Query(None, alias="from"), to: str | None = None,
             by_mode: bool = False):
        """Pilot KPIs. Temperatures come from the reference probe (t_ref_c) when present.
        by_mode=true: A vs C trial KPIs (transitions excluded, one line per half-day)."""
        zone_ok(zone)
        t_from, t_to = _ts(from_, float("-inf")), _ts(to, float("inf"))
        tel = store.telemetry(zone, t_from, t_to)
        evs = store.events(zone=zone, t_from=t_from, t_to=t_to, limit=100000)
        decs = store.decisions(zone, t_from, t_to)
        if by_mode:
            k = compute_kpis_by_mode(tel, evs, [], stress, tel_period, cfg.age_curve, schedule, decs)
            for m in k.get("by_mode", {}).values():
                m["alerting"]["sms_sent"] = None
            return k
        k = compute_kpis(tel, evs, [], stress, tel_period, cfg.age_curve, decisions=decs)
        k["alerting"]["sms_sent"] = None     # SMS leave from the ESP32's modem, not over the bus
        return k

    return app
