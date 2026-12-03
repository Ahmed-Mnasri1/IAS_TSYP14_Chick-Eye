"""Durable store-and-forward queue (SQLite). Everything bound for the cloud goes through it, so
an internet cut or a bridge restart loses nothing.

Items with the same key replace each other: only the latest state of a document matters, so an
outage does not turn into a burst of Firestore writes. Items are delivered oldest first; a
transient failure stops the flush (order is kept, retried later); a permanent failure drops the
item so one bad document cannot block the queue forever.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Callable


class CloudUnavailable(Exception):
    """Transient: no internet, timeout, quota. Keep the item and retry later."""


class CloudRejected(Exception):
    """Permanent: the cloud refuses this item. Retrying cannot help."""


Deliver = Callable[[str, str, dict, float], None]     # (kind, path, doc, created_ts)


class Outbox:
    def __init__(self, path: str | Path = ":memory:", max_items: int = 20000):
        self.max_items = max_items
        self.dropped_full = self.dropped_rejected = 0
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._lock = threading.RLock()
        with self._lock:
            if str(path) != ":memory:":
                self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, "
                             "kind TEXT NOT NULL, path TEXT NOT NULL, doc TEXT NOT NULL, created REAL NOT NULL)")
            self._db.execute("CREATE TABLE IF NOT EXISTS fcm_log (alerted_ts REAL, sent_ts REAL, latency_s REAL, "
                             "tokens INTEGER, success INTEGER, event_ids TEXT)")

    def __len__(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]

    def put(self, kind: str, path: str, doc: dict, created: float, key: str | None = None) -> None:
        with self._lock:
            if key is not None:
                self._db.execute("DELETE FROM outbox WHERE key=?", (key,))
            self._db.execute("INSERT INTO outbox (key, kind, path, doc, created) VALUES (?,?,?,?,?)",
                             (key, kind, path, json.dumps(doc), created))
            excess = len(self) - self.max_items
            if excess > 0:      # a very long outage: the oldest history goes first, never pushes
                cur = self._db.execute("DELETE FROM outbox WHERE id IN (SELECT id FROM outbox WHERE kind != 'fcm' "
                                       "ORDER BY id LIMIT ?)", (excess,))
                self.dropped_full += cur.rowcount

    def flush(self, deliver: Deliver) -> int:
        """Deliver pushes first, then the rest oldest first: a push never waits behind a photo and clip
        upload or a backlog after an outage. Raises CloudUnavailable after a transient failure."""
        sent = 0
        while True:
            with self._lock:
                row = self._db.execute("SELECT id, kind, path, doc, created FROM outbox ORDER BY kind = 'fcm' DESC, id LIMIT 1").fetchone()
            if row is None:
                return sent
            rid, kind, path, doc, created = row
            try:
                deliver(kind, path, json.loads(doc), created)
            except CloudRejected:
                self.dropped_rejected += 1
            with self._lock:
                self._db.execute("DELETE FROM outbox WHERE id=?", (rid,))
            sent += 1

    def log_push(self, alerted_ts: float, sent_ts: float, tokens: int, success: int, event_ids: list[str]) -> None:
        with self._lock:
            self._db.execute("INSERT INTO fcm_log VALUES (?,?,?,?,?,?)",
                             (alerted_ts, sent_ts, sent_ts - alerted_ts, tokens, success, ",".join(event_ids)))

    def push_log(self) -> list[dict]:
        with self._lock:
            cur = self._db.execute("SELECT alerted_ts, sent_ts, latency_s, tokens, success, event_ids FROM fcm_log "
                                   "ORDER BY sent_ts")
            names = [c[0] for c in cur.description]
            return [dict(zip(names, r)) for r in cur]

    def close(self) -> None:
        with self._lock:
            self._db.close()
