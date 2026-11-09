"""Firebase bridge: mirrors the farm to Firestore, sends pushes, and carries the farmer's commands
back to the farm.

Edge -> cloud (always through the durable outbox):
    zones/{z}/state/current    about once a minute, at once when the mode or the alarms change
    zones/{z}/history/{bucket} 5-minute aggregates
    events/{id}                every change; a push for each notification from the event manager
Cloud -> edge (farms/{farm}/commands, written by the app, checked again here):
    manual fan commands and event feedback, after a role check. Commands older than
    command_ttl_s are EXPIRED, never applied: a command typed during an outage must not move the
    fan when the link comes back. A manual command is "sent" when published and becomes
    "applied" or "clamped" only once the controller's telemetry shows it.
Reachability: `bridge/status` tells the edge whether the app can be reached, which starts the
ESP32's SMS escalation early.

Raw telemetry is never mirrored: the writes stay well under the Spark quota (20k/day).
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime

from spg.climate import StressIndex
from spg.config import Config
from spg.runtime.bus import Bus
from spg.runtime.topics import Topics
from spg.schemas import errors as schema_errors
from spg.timeutil import iso, parse_iso

from .cloud import Cloud, Messenger
from .outbox import CloudUnavailable, Outbox

log = logging.getLogger("spg.bridge")

LIMIT_OVERRIDES = {"CLAMP_MIN_VENT", "CLAMP_MAX_FAN", "COLD_LOCKOUT", "HEAT_EMERGENCY"}


@dataclass
class _Pending:
    cmd_id: str
    mode: str
    fan_pct: float | None
    sent_at: float


class _Bucket:
    def __init__(self, start: int):
        self.start, self.n = start, 0
        self.band: list[float] | None = None
        self.vals: dict[str, list[float]] = {"t": [], "rh": [], "fan": [], "felt_err": []}

    def add(self, key: str, v: float | None) -> None:
        if v is not None:
            self.vals[key].append(v)

    def doc(self, seconds: int) -> dict:
        out: dict = {"start": iso(self.start), "bucket_s": seconds, "n": self.n}
        names = {"t": "t", "rh": "rh", "fan": "fan", "felt_err": "felt_error"}
        for k, name in names.items():
            xs = self.vals[k]
            out[f"{name}_min"] = round(min(xs), 2) if xs else None
            out[f"{name}_mean"] = round(sum(xs) / len(xs), 2) if xs else None
            out[f"{name}_max"] = round(max(xs), 2) if xs else None
        out["band_c"] = self.band
        return out


def _epoch(v) -> float | None:
    if isinstance(v, datetime):
        return v.timestamp()
    if isinstance(v, str):
        try:
            return parse_iso(v)
        except ValueError:
            return None
    return None


class FirebaseBridge:
    def __init__(self, bus: Bus, cloud: Cloud, messenger: Messenger, outbox: Outbox, cfg: Config,
                 zone: int = 1, clock=time.time):
        c = cfg.farm["cloud"]
        self.bus, self.cloud, self.messenger, self.outbox, self.zone, self.clock = bus, cloud, messenger, outbox, zone, clock
        self.t = Topics(cfg.farm["farm_id"])
        self.farm = cfg.farm["farm_id"]
        self.state_period = float(c["state_period_s"])
        self.bucket_s = int(c["history_bucket_s"])
        self.command_ttl = float(c["command_ttl_s"])
        self.confirm_s = float(c["command_confirm_s"])
        self.retry_s = float(c["retry_s"])
        self.status_period = float(c["status_period_s"])
        self.tokens_ttl = float(c["tokens_cache_s"])
        self.stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
        self._lock = threading.RLock()
        self.tel: dict | None = None
        self.decision: dict | None = None
        self._last_state = -1e18
        self._state_key = None
        self._bucket: _Bucket | None = None
        self._seen: set[str] = set()
        self._pending: dict[str, _Pending] = {}
        self.cloud_ok: bool | None = None
        self._last_status = -1e18
        self._next_try = -1e18
        self._tokens: list[str] | None = None
        self._tokens_at = -1e18
        z = zone
        bus.subscribe(self.t.telemetry(z), self._on_telemetry)
        bus.subscribe(self.t.decision(z), self._on_decision)
        bus.subscribe(self.t.events, self._on_event)
        bus.subscribe(self.t.notify, self._on_notify)

    # ------------------------------------------------------------------ paths
    def _zone_path(self, leaf: str) -> str:
        return f"farms/{self.farm}/zones/{self.zone}/{leaf}"

    def _cmd_path(self, cmd_id: str) -> str:
        return f"farms/{self.farm}/commands/{cmd_id}"

    # ------------------------------------------------------------------ edge -> cloud
    def _on_decision(self, _topic: str, m: dict) -> None:
        with self._lock:
            self.decision = {k: m.get(k) for k in ("ts", "stage", "fan_pct", "error_c", "explanation", "ac_mode")}

    def _on_telemetry(self, _topic: str, m: dict) -> None:
        with self._lock:
            now = self.clock()
            self.tel = m
            # sensor_status is left out on purpose: it flickers on single-sample noise, which the
            # controller filters for 60 s. Sustained trouble appears in active_alarms.
            key = (m.get("mode"), tuple(m.get("active_alarms", [])))
            if key != self._state_key or now - self._last_state >= self.state_period:
                self._state_key, self._last_state = key, now
                self.outbox.put("set", self._zone_path("state/current"),
                                {**m, "decision": self.decision, "edge_seen_at": iso(now)}, now, key="state")
            self._aggregate(m, now)
            self._confirm(m, now)

    def _aggregate(self, m: dict, now: float) -> None:
        start = int(parse_iso(m["ts"]) // self.bucket_s) * self.bucket_s
        if self._bucket is not None and start != self._bucket.start:
            b = self._bucket
            self.outbox.put("set", self._zone_path(f"history/{b.start}"), b.doc(self.bucket_s), now, key=f"hist:{b.start}")
            self._bucket = None
        if self._bucket is None:
            self._bucket = _Bucket(start)
        b = self._bucket
        b.n += 1
        b.band = m.get("band_c", b.band)
        t, rh = m.get("t_air_c"), m.get("rh_pct")
        b.add("t", t)
        b.add("rh", rh)
        b.add("fan", m.get("fan_pct"))
        if t is not None and rh is not None:
            b.add("felt_err", self.stress.error(t, rh, m["target_c"])[1])

    def _on_event(self, _topic: str, e: dict) -> None:
        with self._lock:
            self.outbox.put("set", f"farms/{self.farm}/events/{e['id']}", e, self.clock(), key=f"event:{e['id']}")

    def _on_notify(self, _topic: str, n: dict) -> None:
        with self._lock:
            self.outbox.put("fcm", "", n, parse_iso(n["ts"]))

    # ------------------------------------------------------------------ cloud -> edge
    def _set_status(self, cmd_id: str, status: str, now: float, **extra) -> None:
        self.outbox.put("update", self._cmd_path(cmd_id), {"status": status, "status_at": iso(now), **extra}, now,
                        key=f"cmd:{cmd_id}")

    def handle_command(self, cmd_id: str, d: dict) -> None:
        """One new pending document from farms/{farm}/commands."""
        with self._lock:
            if cmd_id in self._seen or d.get("status") != "pending":
                return
            self._seen.add(cmd_id)
            now = self.clock()
            created = _epoch(d.get("created_at"))
            if created is None:
                return self._set_status(cmd_id, "rejected", now, reason="no valid created_at")
            if now - created > self.command_ttl:
                return self._set_status(cmd_id, "expired", now, reason=f"older than {self.command_ttl:.0f} s")
            uid = d.get("uid")
            try:
                role = self.cloud.member_role(self.farm, uid) if uid else None
            except CloudUnavailable:
                self._seen.discard(cmd_id)    # cannot check the role: the listener's next delivery retries
                return None
            if role not in ("farmer", "team"):
                return self._set_status(cmd_id, "rejected", now, reason="not a member")
            kind = d.get("type")
            if kind == "manual":
                return self._manual(cmd_id, d, role, uid, now)
            if kind == "feedback":
                return self._feedback(cmd_id, d, role, uid, now)
            return self._set_status(cmd_id, "rejected", now, reason=f"unknown type {kind!r}")

    def _manual(self, cmd_id: str, d: dict, role: str, uid: str, now: float) -> None:
        if role != "farmer":
            return self._set_status(cmd_id, "rejected", now, reason="only the farmer can command the fan")
        if d.get("zone") != self.zone:
            return self._set_status(cmd_id, "rejected", now, reason="wrong zone")
        cmd = {"ts": iso(now), "zone": self.zone, "mode": d.get("mode"), "user": uid}
        if d.get("mode") == "MANUAL":
            cmd["fan_pct"] = d.get("fan_pct")
        if d.get("reason"):
            cmd["reason"] = d["reason"]
        problems = schema_errors("manual_command", cmd)
        if problems:
            return self._set_status(cmd_id, "rejected", now, reason=problems[0][:200])
        self.bus.publish(self.t.cmd_manual(self.zone), cmd, qos=1)
        self._pending[cmd_id] = _Pending(cmd_id, cmd["mode"], cmd.get("fan_pct"), now)
        self._set_status(cmd_id, "sent", now)

    def _feedback(self, cmd_id: str, d: dict, role: str, uid: str, now: float) -> None:
        action = d.get("action")
        if action == "ack" and role != "farmer":
            return self._set_status(cmd_id, "rejected", now, reason="only the farmer can acknowledge")
        msg = {"ts": iso(now), "event_id": d.get("event_id"), "action": action, "user": uid}
        if d.get("comment"):
            msg["comment"] = d["comment"]
        problems = schema_errors("event_feedback", msg)
        if problems:
            return self._set_status(cmd_id, "rejected", now, reason=problems[0][:200])
        self.bus.publish(self.t.feedback(d["event_id"]), msg, qos=1)
        self._set_status(cmd_id, "applied", now)

    def _confirm(self, tel: dict, now: float) -> None:
        for cmd_id, p in list(self._pending.items()):
            if p.mode == "MANUAL":
                ok = tel.get("mode") == "MANUAL" and abs(tel.get("fan_request_pct", -1e9) - p.fan_pct) < 0.06
            else:
                ok = tel.get("mode") in ("AUTO", "FALLBACK")
            if not ok:
                continue
            # only a farmer-chosen value can be clamped; in automatic the limits are routine
            limits = sorted(set(tel.get("overrides", [])) & LIMIT_OVERRIDES) if p.mode == "MANUAL" else []
            self._set_status(cmd_id, "clamped" if limits else "applied", now, fan_pct=tel.get("fan_pct"),
                             mode=tel.get("mode"), overrides=limits)
            del self._pending[cmd_id]

    # ------------------------------------------------------------------ periodic
    def _deliver(self, kind: str, path: str, doc: dict, created: float) -> None:
        if kind == "set":
            self.cloud.set_doc(path, doc)
        elif kind == "update":
            self.cloud.update_doc(path, doc)
        elif kind == "fcm":
            self._push(doc, created)

    def _member_tokens(self, now: float) -> list[str]:
        if self._tokens is None or now - self._tokens_at >= self.tokens_ttl:
            self._tokens, self._tokens_at = self.cloud.member_tokens(self.farm), now
        return self._tokens

    def _push(self, n: dict, alerted: float) -> None:
        now = self.clock()
        tokens = self._member_tokens(now)
        data = {"kind": str(n.get("kind", "")), "priority": str(n.get("priority", "")),
                "event_ids": ",".join(n.get("event_ids", [])), "zone": str(n.get("zone", self.zone))}
        success = self.messenger.send(tokens, n.get("title", "SPG alert"), n.get("body", ""), data)
        sent = self.clock()
        self.outbox.log_push(alerted, sent, len(tokens), success, n.get("event_ids", []))
        log.info("alert->FCM %.1f s, %d/%d devices, events %s", sent - alerted, success, len(tokens), n.get("event_ids"))

    def step(self, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        with self._lock:
            for cmd_id, p in list(self._pending.items()):
                if now - p.sent_at > self.confirm_s:
                    self._set_status(cmd_id, "unconfirmed", now, reason="no telemetry confirmation from the controller")
                    del self._pending[cmd_id]
        if self.cloud_ok is False and now < self._next_try:
            return
        try:
            flushed = self.outbox.flush(self._deliver)
        except CloudUnavailable as exc:
            log.warning("cloud unreachable: %s (%d items queued)", exc, len(self.outbox))
            self._next_try = now + self.retry_s
            self._set_cloud(False, now)
            return
        if flushed or self.cloud_ok is True:
            self._set_cloud(True, now)
        else:                                 # nothing was sent and the state is not known: ask the cloud
            self._probe(now)

    def _probe(self, now: float) -> None:
        try:
            self.cloud.member_role(self.farm, "_probe")
        except CloudUnavailable:
            self._next_try = now + self.retry_s
            return
        self._set_cloud(True, now)

    def _set_cloud(self, ok: bool, now: float) -> None:
        if ok != self.cloud_ok or now - self._last_status >= self.status_period:
            self.cloud_ok, self._last_status = ok, now
            self.bus.publish(self.t.bridge_status, {"ts": iso(now), "cloud_ok": ok}, qos=1, retain=True)
