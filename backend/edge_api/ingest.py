"""Bus -> SQLite. Subscribes to every farm topic the edge is allowed to read and stores it."""
from __future__ import annotations

from spg.runtime.bus import Bus
from spg.runtime.topics import Topics

from .db import Store


class Ingestor:
    def __init__(self, bus: Bus, store: Store, topics: Topics):
        self.store, self.t = store, topics
        self.errors: list[tuple[str, str]] = []
        r = topics.root
        routes = {
            f"{r}/zone/+/telemetry": store.add_telemetry,
            f"{r}/zone/+/alarm": store.add_alarm,
            f"{r}/zone/+/agent/decision": store.add_decision,
            f"{r}/zone/+/cmd/agent": lambda m: store.add_command("agent", m),
            f"{r}/zone/+/cmd/manual": lambda m: store.add_command("manual", m),
            f"{r}/zone/+/vision": store.add_vision,
            topics.events: store.upsert_event,
            topics.feedback(): store.add_feedback,
            topics.notify: store.add_notification,
        }
        for pattern, fn in routes.items():
            bus.subscribe(pattern, self._wrap(fn))

    def _wrap(self, fn):
        def handler(topic: str, msg: dict) -> None:
            try:
                fn(msg)
            except (KeyError, TypeError, ValueError) as exc:   # a malformed message must not stop ingest
                self.errors.append((topic, repr(exc)))
        return handler
