"""Message bus used by the runtime.

Two implementations with the same interface:
  * LocalBroker / LocalBus: in memory, synchronous, ordered. Fast tests with no broker.
  * MqttBus: paho-mqtt client to Mosquitto (username/password, ACLs on the broker side).

Payloads are dicts, sent as JSON. Handlers are called as handler(topic, payload).
"""
from __future__ import annotations

import json
import queue
import threading
from collections import deque
from typing import Callable, Protocol

Handler = Callable[[str, dict], None]


def topic_matches(pattern: str, topic: str) -> bool:
    """MQTT wildcard match: '+' is one level, '#' is the rest."""
    p, t = pattern.split("/"), topic.split("/")
    for i, part in enumerate(p):
        if part == "#":
            return True
        if i >= len(t) or (part != "+" and part != t[i]):
            return False
    return len(p) == len(t)


class Bus(Protocol):
    client_id: str

    def publish(self, topic: str, payload: dict, qos: int = 0, retain: bool = False) -> None: ...

    def subscribe(self, pattern: str, handler: Handler, qos: int = 1) -> None: ...

    def close(self) -> None: ...


# --------------------------------------------------------------------------- in memory
class LocalBroker:
    """Delivers each message to every matching subscription, in publish order. A publish made
    from inside a handler is queued and delivered after the current one (no re-entrancy)."""

    def __init__(self):
        self._subs: list[tuple[str, Handler]] = []
        self._retained: dict[str, dict] = {}
        self._queue: deque[tuple[str, dict]] = deque()
        self._delivering = False
        self.log: list[tuple[str, str, dict]] = []      # (client_id, topic, payload)

    def client(self, client_id: str) -> "LocalBus":
        return LocalBus(self, client_id)

    def _subscribe(self, pattern: str, handler: Handler) -> None:
        self._subs.append((pattern, handler))
        for topic, payload in self._retained.items():
            if topic_matches(pattern, topic):
                handler(topic, json.loads(json.dumps(payload)))

    def _publish(self, client_id: str, topic: str, payload: dict, retain: bool) -> None:
        payload = json.loads(json.dumps(payload))        # same copy semantics as the wire
        self.log.append((client_id, topic, payload))
        if retain:
            self._retained[topic] = payload
        self._queue.append((topic, payload))
        if self._delivering:
            return
        self._delivering = True
        try:
            while self._queue:
                t, p = self._queue.popleft()
                for pattern, h in list(self._subs):
                    if topic_matches(pattern, t):
                        h(t, p)
        finally:
            self._delivering = False


class LocalBus:
    def __init__(self, broker: LocalBroker, client_id: str):
        self.broker, self.client_id = broker, client_id

    def publish(self, topic: str, payload: dict, qos: int = 0, retain: bool = False) -> None:
        self.broker._publish(self.client_id, topic, payload, retain)

    def subscribe(self, pattern: str, handler: Handler, qos: int = 1) -> None:
        self.broker._subscribe(pattern, handler)

    def close(self) -> None:
        pass


# --------------------------------------------------------------------------- Mosquitto
class MqttBus:
    """paho-mqtt client. Handlers run one at a time, in arrival order, on a worker thread of
    their own (not paho's network thread), so a handler may publish and wait for the PUBACK.

    sync=True (simulated-clock replays): every publish uses QoS >= 1 and waits for the PUBACK.
    Mosquitto has queued a message to all subscribers before it acknowledges it, so messages
    published one after the other by different clients reach each subscriber in that order."""

    def __init__(self, client_id: str, host: str = "127.0.0.1", port: int = 1883,
                 username: str | None = None, password: str | None = None,
                 will: tuple[str, dict] | None = None, timeout_s: float = 5.0, sync: bool = False):
        import paho.mqtt.client as mqtt

        self.client_id = client_id
        self.sync = sync
        self.errors: list[tuple[str, str]] = []
        self._subs: list[tuple[str, Handler]] = []
        self._connected = threading.Event()
        self._lock = threading.Lock()
        self._suback: dict[int, threading.Event] = {}
        self._suback_ok: dict[int, bool] = {}
        self._rc = -1
        self._c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=True)
        if username:
            self._c.username_pw_set(username, password)
        if will:
            self._c.will_set(will[0], json.dumps(will[1]), qos=1, retain=True)
        self._c.on_connect = self._on_connect
        self._inbox: queue.Queue = queue.Queue()
        self._worker = threading.Thread(target=self._dispatch, name=f"{client_id}-handlers", daemon=True)
        self._worker.start()
        self._c.on_message = self._on_message
        self._c.on_subscribe = self._on_subscribe
        self._c.connect(host, port, keepalive=30)
        self._c.loop_start()
        if not self._connected.wait(timeout_s):
            self._c.loop_stop()
            raise ConnectionError(f"{client_id}: no CONNACK from {host}:{port}")
        if self._rc != 0:
            self._c.loop_stop()
            raise ConnectionError(f"{client_id}: broker refused the connection ({self._rc})")

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        self._rc = 0 if not reason_code.is_failure else reason_code.value
        if self._rc == 0:
            for pattern, _ in self._subs:      # re-subscribe after a reconnect
                client.subscribe(pattern, qos=1)
        self._connected.set()

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return                              # not ours: ignore malformed payloads
        self._inbox.put((msg.topic, payload))

    def _dispatch(self) -> None:
        while True:
            item = self._inbox.get()
            if item is None:
                return
            topic, payload = item
            for pattern, h in list(self._subs):
                if topic_matches(pattern, topic):
                    try:
                        h(topic, payload)
                    except Exception as exc:          # one bad message must not stop the client
                        self.errors.append((topic, repr(exc)))

    def publish(self, topic: str, payload: dict, qos: int = 0, retain: bool = False) -> None:
        info = self._c.publish(topic, json.dumps(payload), qos=max(qos, 1) if self.sync else qos, retain=retain)
        if self.sync:
            info.wait_for_publish(5.0)
            if not info.is_published():
                raise TimeoutError(f"{self.client_id}: no PUBACK for {topic}")

    def _on_subscribe(self, client, userdata, mid, reason_codes, properties=None):
        with self._lock:
            ev = self._suback.pop(mid, None)
            self._suback_ok[mid] = not any(rc.is_failure for rc in reason_codes)
        if ev:
            ev.set()

    def subscribe(self, pattern: str, handler: Handler, qos: int = 1) -> None:
        self._subs.append((pattern, handler))
        done = threading.Event()
        with self._lock:          # SUBACK cannot be handled before the mid is registered
            _, mid = self._c.subscribe(pattern, qos=qos)
            self._suback[mid] = done
        # wait for SUBACK so no message published right after is missed
        if not done.wait(5.0):
            raise TimeoutError(f"{self.client_id}: no SUBACK for {pattern}")
        with self._lock:
            ok = self._suback_ok.pop(mid, False)
        if not ok:
            self._subs.remove((pattern, handler))
            raise PermissionError(f"{self.client_id}: broker refused subscription to {pattern} (ACL)")

    def close(self) -> None:
        self._c.disconnect()
        self._c.loop_stop()
        self._inbox.put(None)
