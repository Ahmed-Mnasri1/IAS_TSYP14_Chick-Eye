"""Event manager: the single owner of Event records (shared/schemas/event.schema.json).

ISA-18.2 / IEC 62682 principles applied:
  * one active event per (zone, type, key): a condition that stays true is never re-alarmed
  * a condition that comes back within reopen_within_s re-opens the same event (no new alarm)
  * states ACTIVE_UNACK -> ACTIVE_ACK -> CLOSED, or ACTIVE_UNACK -> RTN_UNACK -> CLOSED
  * low-priority events are logged, not pushed; pushes per zone are rate-limited and the
    excess is sent as one summary; critical events are never held back
"""
from __future__ import annotations

import copy
from collections import defaultdict, deque

from .timeutil import iso, parse_iso

PRIO_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}


class EventManager:
    def __init__(self, alarms_cfg: dict, recovery_window_s: float, id_prefix: str = "ev"):
        self.prio = alarms_cfg["priorities"]
        self.notify_cfg = alarms_cfg["notify"]
        self.flood = alarms_cfg["flood"]
        self.recovery_window = recovery_window_s
        self.prefix = id_prefix
        self.events: dict[str, dict] = {}
        self._active: dict[tuple, str] = {}
        self._last_cleared: dict[tuple, tuple[str, float]] = {}
        self._push_times: dict[int, deque] = defaultdict(deque)
        self._held: dict[int, list[str]] = defaultdict(list)
        self._escalated: set[str] = set()
        self._n = 0
        self._updates: list[dict] = []
        self._notifications: list[dict] = []

    # ------------------------------------------------------------------ lifecycle
    def activate(self, zone: int, type_: str, now: float, *, source: str, observed: dict,
                 cause: str, text: str, onset: float | None = None, key: str = "",
                 media: dict | None = None) -> dict:
        k = (zone, type_, key)
        if k in self._active:
            return self.events[self._active[k]]
        prev = self._last_cleared.get(k)
        if prev and now - prev[1] <= self.flood["reopen_within_s"]:
            ev = self.events[prev[0]]
            ev["occurrences"] += 1
            ev["state"] = "ACTIVE_ACK" if ev["acked_at"] else "ACTIVE_UNACK"
            ev["cleared_at"] = None
            ev["outcome"] = {"status": "pending", "recovered_at": None, "time_to_recover_s": None}
            self._active[k] = ev["id"]
            self._touch(ev, now)
            return ev
        self._n += 1
        ev = {
            "id": f"{self.prefix}-{zone}-{int(now)}-{self._n}",
            "zone": zone, "type": type_, "key": key,
            "priority": self.prio.get(type_, "medium"),
            "state": "ACTIVE_UNACK", "source": source,
            "onset_at": iso(onset if onset is not None else now), "detected_at": iso(now),
            "alerted_at": None, "delivered_at": None, "acked_at": None, "acked_by": None, "cleared_at": None,
            "observed": observed, "diagnosis": {"cause": cause, "text": text},
            "actions": [], "outcome": {"status": "pending", "recovered_at": None, "time_to_recover_s": None},
            "verdict": {"value": "none", "by": None, "at": None, "comment": None},
            "media": media or {"clip_url": None}, "occurrences": 1, "updated_at": iso(now),
        }
        self.events[ev["id"]] = ev
        self._active[k] = ev["id"]
        self._touch(ev, now)
        self._maybe_push(ev, now, kind="alert")
        return ev

    def add_action(self, zone: int, type_: str, now: float, action: str, reason: str, key: str = "") -> None:
        eid = self._active.get((zone, type_, key))
        if eid:
            ev = self.events[eid]
            ev["actions"].append({"ts": iso(now), "action": action, "reason": reason})
            self._touch(ev, now)

    def add_action_all(self, zone: int, now: float, action: str, reason: str, types: tuple[str, ...]) -> None:
        for (z, t, key) in list(self._active):
            if z == zone and t in types:
                self.add_action(z, t, now, action, reason, key)

    def clear(self, zone: int, type_: str, now: float, key: str = "") -> dict | None:
        k = (zone, type_, key)
        eid = self._active.pop(k, None)
        if not eid:
            return None
        ev = self.events[eid]
        ev["state"] = "CLOSED" if ev["acked_at"] else "RTN_UNACK"
        ev["cleared_at"] = iso(now)
        ev["outcome"] = {"status": "recovered", "recovered_at": iso(now),
                         "time_to_recover_s": round(now - parse_iso(ev["detected_at"]), 1)}
        self._last_cleared[k] = (eid, now)
        self._touch(ev, now)
        return ev

    def is_active(self, zone: int, type_: str, key: str = "") -> bool:
        return (zone, type_, key) in self._active

    # ------------------------------------------------------------------ farmer feedback
    def feedback(self, event_id: str, action: str, user: str, now: float, comment: str | None = None) -> dict | None:
        ev = self.events.get(event_id)
        if ev is None:
            return None
        if action == "delivered":
            ev["delivered_at"] = ev["delivered_at"] or iso(now)
        elif action == "ack":
            if ev["acked_at"] is None:
                ev["acked_at"], ev["acked_by"] = iso(now), user
                ev["state"] = {"ACTIVE_UNACK": "ACTIVE_ACK", "RTN_UNACK": "CLOSED"}.get(ev["state"], ev["state"])
        elif action in ("confirm", "reject"):
            ev["verdict"] = {"value": "confirmed" if action == "confirm" else "rejected",
                             "by": user, "at": iso(now), "comment": comment}
        else:
            raise ValueError(f"unknown feedback action {action}")
        self._touch(ev, now)
        return ev

    # ------------------------------------------------------------------ periodic
    def tick(self, now: float) -> None:
        for eid in list(self._active.values()):
            ev = self.events[eid]
            if (ev["outcome"]["status"] == "pending"
                    and now - parse_iso(ev["detected_at"]) > self.recovery_window):
                ev["outcome"]["status"] = "not_recovered"
                self._touch(ev, now)
                if self.notify_cfg["escalate_unrecovered"] and eid not in self._escalated:
                    self._escalated.add(eid)
                    self._maybe_push(ev, now, kind="escalation")
        for zone, held in list(self._held.items()):
            if held and self._push_budget(zone, now) > 0:
                ids, self._held[zone] = held, []
                for eid in ids:
                    self.events[eid]["alerted_at"] = self.events[eid]["alerted_at"] or iso(now)
                    self._touch(self.events[eid], now)
                types = sorted({self.events[i]["type"] for i in ids})
                self._emit_push(zone, now, kind="summary", event_ids=ids,
                                priority=max((self.events[i]["priority"] for i in ids), key=PRIO_RANK.get),
                                title=f"Zone {zone}: {len(ids)} more alerts", body=", ".join(types), types=types)

    def drain(self) -> tuple[list[dict], list[dict]]:
        """Event snapshots updated since the last drain, and notifications to push."""
        u, n = self._updates, self._notifications
        self._updates, self._notifications = [], []
        return u, n

    # ------------------------------------------------------------------ internals
    def _touch(self, ev: dict, now: float) -> None:
        ev["updated_at"] = iso(now)
        self._updates.append(copy.deepcopy(ev))

    def _push_budget(self, zone: int, now: float) -> int:
        q = self._push_times[zone]
        while q and now - q[0] > self.flood["window_s"]:
            q.popleft()
        return self.flood["max_push_per_zone"] - len(q)

    def _maybe_push(self, ev: dict, now: float, kind: str) -> None:
        if PRIO_RANK[ev["priority"]] < PRIO_RANK[self.notify_cfg["push_min_priority"]]:
            return
        if ev["priority"] != "critical" and self._push_budget(ev["zone"], now) <= 0:
            if ev["id"] not in self._held[ev["zone"]]:
                self._held[ev["zone"]].append(ev["id"])
            return
        if ev["alerted_at"] is None:
            ev["alerted_at"] = iso(now)
            self._touch(ev, now)
        what = ev["type"].replace("_", " ")
        if ev["type"] == "health_alert":     # say what the camera saw: "chick flipped", "flock huddling"
            seen = (ev.get("observed") or {}).get("alert_type")
            what = {"huddling": "flock huddling"}.get(seen, f"chick {seen}" if seen else what)
        elif ev["type"] == "camera_blocked":
            what = "camera blocked, no vision for now"
        title = {"alert": "", "escalation": "NOT RECOVERED: "}.get(kind, "") + \
            f"Zone {ev['zone']} {ev['priority'].upper()}: {what}"
        self._emit_push(ev["zone"], now, kind=kind, event_ids=[ev["id"]], priority=ev["priority"],
                        title=title, body=ev["diagnosis"]["text"], types=[ev["type"]])

    def _emit_push(self, zone, now, *, kind, event_ids, priority, title, body, types) -> None:
        # `types` lets the bridge write the push in each phone's language (backend/bridge/push_text.py)
        self._push_times[zone].append(now)
        self._notifications.append({"ts": iso(now), "zone": zone, "kind": kind, "event_ids": event_ids,
                                    "priority": priority, "title": title, "body": body, "types": types})
