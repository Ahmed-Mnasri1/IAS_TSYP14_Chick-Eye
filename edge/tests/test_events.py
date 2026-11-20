import pytest

from spg.events import EventManager
from spg.schemas import errors

from .conftest import T0


@pytest.fixture
def em(cfg):
    return EventManager(cfg.alarms, cfg.agent["recovery"]["window_s"])


def act(em, t, type_="heat_stress", zone=1, key=""):
    return em.activate(zone, type_, t, source="agent", observed={"t_air_c": 30}, cause="hot_air",
                       text="hot", onset=t - 60, key=key)


def test_lifecycle_and_schema(em):
    ev = act(em, T0)
    assert ev["state"] == "ACTIVE_UNACK" and ev["alerted_at"]
    em.add_action(1, "heat_stress", T0 + 30, "fan stage 2 (45 %)", "FELT_T_ABOVE_THRESHOLD")
    em.feedback(ev["id"], "delivered", "farmer", T0 + 33)
    em.feedback(ev["id"], "ack", "farmer", T0 + 100)
    assert ev["state"] == "ACTIVE_ACK"
    em.clear(1, "heat_stress", T0 + 600)
    assert ev["state"] == "CLOSED" and ev["outcome"]["status"] == "recovered"
    assert ev["outcome"]["time_to_recover_s"] == 600
    em.feedback(ev["id"], "confirm", "farmer", T0 + 700, comment="birds were panting")
    assert ev["verdict"]["value"] == "confirmed"
    assert errors("event", ev) == []


def test_unacked_return_to_normal(em):
    ev = act(em, T0)
    em.clear(1, "heat_stress", T0 + 100)
    assert ev["state"] == "RTN_UNACK"
    em.feedback(ev["id"], "ack", "farmer", T0 + 200)
    assert ev["state"] == "CLOSED"


def test_no_duplicate_while_active(em):
    a = act(em, T0)
    b = act(em, T0 + 10)
    assert a is b
    _, notes = em.drain()
    assert len(notes) == 1


def test_chattering_condition_reuses_event(em, cfg):
    a = act(em, T0)
    em.clear(1, "heat_stress", T0 + 100)
    em.drain()
    b = act(em, T0 + 100 + cfg.alarms["flood"]["reopen_within_s"] - 1)
    assert b is a and a["occurrences"] == 2
    _, notes = em.drain()
    assert notes == []                         # no new push


def test_flood_limited_but_critical_always_pushed(em, cfg):
    n = cfg.alarms["flood"]["max_push_per_zone"]
    for i in range(n + 3):
        act(em, T0 + i, key=f"k{i}")
    em.activate(1, "fan_stopped", T0 + 10, source="controller", observed={}, cause="fan_stopped", text="fan")
    _, notes = em.drain()
    assert len([x for x in notes if x["priority"] != "critical"]) == n
    assert any(x["priority"] == "critical" for x in notes)
    em.tick(T0 + cfg.alarms["flood"]["window_s"] + 20)
    _, notes = em.drain()
    assert len(notes) == 1 and notes[0]["kind"] == "summary" and len(notes[0]["event_ids"]) == 3
    assert notes[0]["types"] == ["heat_stress"]


def test_pushes_name_their_alert_types(em):
    """The bridge writes each push in the phone's language from these types (backend/bridge/push_text.py)."""
    em.activate(1, "fan_stopped", T0, source="controller", observed={}, cause="fan_stopped", text="fan")
    _, notes = em.drain()
    assert notes[0]["types"] == ["fan_stopped"] and notes[0]["body"] == "fan"


def test_low_priority_not_pushed(em):
    em.activate(1, "low_humidity", T0, source="agent", observed={}, cause="dry_air", text="dry")
    _, notes = em.drain()
    assert notes == []


def test_unrecovered_event_escalates_once(em, cfg):
    ev = act(em, T0)
    em.drain()
    w = cfg.agent["recovery"]["window_s"]
    em.tick(T0 + w + 1)
    em.tick(T0 + w + 500)
    _, notes = em.drain()
    assert ev["outcome"]["status"] == "not_recovered"
    assert [x["kind"] for x in notes] == ["escalation"]
