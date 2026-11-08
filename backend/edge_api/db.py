"""SQLite store on the edge box. Every message is kept as JSON plus a few indexed columns.

One connection, shared by the bus thread (ingest) and the API threads, behind a lock. WAL mode
lets readers work while the ingest writes.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from spg.timeutil import parse_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry (
    ts REAL NOT NULL, zone INTEGER NOT NULL, mode TEXT, t_air_c REAL, rh_pct REAL, fan_pct REAL,
    json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS telemetry_zone_ts ON telemetry(zone, ts);

CREATE TABLE IF NOT EXISTS decisions (
    ts REAL NOT NULL, zone INTEGER NOT NULL, stage INTEGER, fan_pct REAL, changed INTEGER, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS decisions_zone_ts ON decisions(zone, ts);

CREATE TABLE IF NOT EXISTS alarms (
    ts REAL NOT NULL, zone INTEGER NOT NULL, type TEXT NOT NULL, active INTEGER NOT NULL, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS alarms_zone_ts ON alarms(zone, ts);

CREATE TABLE IF NOT EXISTS commands (
    ts REAL NOT NULL, zone INTEGER NOT NULL, kind TEXT NOT NULL, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS commands_zone_ts ON commands(zone, ts);

-- latest state of each event (the bus carries every update; we keep the last one)
CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY, zone INTEGER NOT NULL, type TEXT NOT NULL, state TEXT NOT NULL,
    detected_at REAL NOT NULL, updated_at REAL NOT NULL, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_detected ON events(detected_at);

CREATE TABLE IF NOT EXISTS feedback (
    ts REAL NOT NULL, event_id TEXT NOT NULL, action TEXT NOT NULL, user TEXT NOT NULL, json TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS notifications (ts REAL NOT NULL, zone INTEGER NOT NULL, json TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS vision (ts REAL NOT NULL, zone INTEGER NOT NULL, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS vision_zone_ts ON vision(zone, ts);
"""


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self._db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            if self.path != ":memory:":
                self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _exec(self, sql: str, args: tuple = ()) -> None:
        with self._lock:
            self._db.execute(sql, args)

    def _rows(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [json.loads(r["json"]) for r in self._db.execute(sql, args)]

    # ------------------------------------------------------------------ writes
    def add_telemetry(self, m: dict) -> None:
        self._exec("INSERT INTO telemetry VALUES (?,?,?,?,?,?,?)",
                   (parse_iso(m["ts"]), m["zone"], m.get("mode"), m.get("t_air_c"), m.get("rh_pct"),
                    m.get("fan_pct"), json.dumps(m)))

    def add_decision(self, m: dict) -> None:
        self._exec("INSERT INTO decisions VALUES (?,?,?,?,?,?)",
                   (parse_iso(m["ts"]), m["zone"], m.get("stage"), m.get("fan_pct"), int(bool(m.get("changed"))),
                    json.dumps(m)))

    def add_alarm(self, m: dict) -> None:
        self._exec("INSERT INTO alarms VALUES (?,?,?,?,?)",
                   (parse_iso(m["ts"]), m["zone"], m["type"], int(bool(m["active"])), json.dumps(m)))

    def add_command(self, kind: str, m: dict) -> None:
        self._exec("INSERT INTO commands VALUES (?,?,?,?)", (parse_iso(m["ts"]), m["zone"], kind, json.dumps(m)))

    def upsert_event(self, e: dict) -> None:
        self._exec("INSERT INTO events VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                   "state=excluded.state, updated_at=excluded.updated_at, json=excluded.json",
                   (e["id"], e["zone"], e["type"], e["state"], parse_iso(e["detected_at"]),
                    parse_iso(e["updated_at"]), json.dumps(e)))

    def add_feedback(self, m: dict) -> None:
        self._exec("INSERT INTO feedback VALUES (?,?,?,?,?)",
                   (parse_iso(m["ts"]), m["event_id"], m["action"], m["user"], json.dumps(m)))

    def add_notification(self, m: dict) -> None:
        self._exec("INSERT INTO notifications VALUES (?,?,?)", (parse_iso(m["ts"]), m["zone"], json.dumps(m)))

    def add_vision(self, m: dict) -> None:
        self._exec("INSERT INTO vision VALUES (?,?,?)", (parse_iso(m["ts"]), m["zone"], json.dumps(m)))

    # ------------------------------------------------------------------ reads
    def latest_telemetry(self, zone: int) -> dict | None:
        rows = self._rows("SELECT json FROM telemetry WHERE zone=? ORDER BY ts DESC LIMIT 1", (zone,))
        return rows[0] if rows else None

    def latest_decision(self, zone: int) -> dict | None:
        rows = self._rows("SELECT json FROM decisions WHERE zone=? ORDER BY ts DESC LIMIT 1", (zone,))
        return rows[0] if rows else None

    def telemetry(self, zone: int, t_from: float = float("-inf"), t_to: float = float("inf")) -> list[dict]:
        return self._rows("SELECT json FROM telemetry WHERE zone=? AND ts>=? AND ts<=? ORDER BY ts",
                          (zone, t_from, t_to))

    def history(self, zone: int, t_from: float, t_to: float, bucket_s: int) -> list[dict]:
        """Aggregates per time bucket (bucket start aligned on the epoch)."""
        with self._lock:
            cur = self._db.execute(
                "SELECT CAST(ts / ? AS INTEGER) * ? AS b, COUNT(*) AS n, "
                "MIN(t_air_c) AS t_min, AVG(t_air_c) AS t_mean, MAX(t_air_c) AS t_max, "
                "MIN(rh_pct) AS rh_min, AVG(rh_pct) AS rh_mean, MAX(rh_pct) AS rh_max, "
                "MIN(fan_pct) AS fan_min, AVG(fan_pct) AS fan_mean, MAX(fan_pct) AS fan_max "
                "FROM telemetry WHERE zone=? AND ts>=? AND ts<=? GROUP BY b ORDER BY b",
                (bucket_s, bucket_s, zone, t_from, t_to))
            return [dict(r) for r in cur]

    def decisions(self, zone: int, t_from: float = float("-inf"), t_to: float = float("inf")) -> list[dict]:
        return self._rows("SELECT json FROM decisions WHERE zone=? AND ts>=? AND ts<=? ORDER BY ts",
                          (zone, t_from, t_to))

    def events(self, *, zone: int | None = None, active_only: bool = False, t_from: float = float("-inf"),
               t_to: float = float("inf"), limit: int = 500) -> list[dict]:
        sql = "SELECT json FROM events WHERE detected_at>=? AND detected_at<=?"
        args: list = [t_from, t_to]
        if zone is not None:
            sql += " AND zone=?"
            args.append(zone)
        if active_only:
            sql += " AND state IN ('ACTIVE_UNACK','ACTIVE_ACK')"
        sql += " ORDER BY detected_at DESC LIMIT ?"
        args.append(limit)
        return self._rows(sql, tuple(args))

    def event(self, event_id: str) -> dict | None:
        rows = self._rows("SELECT json FROM events WHERE id=?", (event_id,))
        return rows[0] if rows else None

    def commands(self, zone: int, kind: str | None = None) -> list[dict]:
        if kind:
            return self._rows("SELECT json FROM commands WHERE zone=? AND kind=? ORDER BY ts", (zone, kind))
        return self._rows("SELECT json FROM commands WHERE zone=? ORDER BY ts", (zone,))

    def counts(self) -> dict[str, int]:
        with self._lock:
            return {t: self._db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("telemetry", "decisions", "alarms", "commands", "events", "feedback",
                              "notifications", "vision")}
