"""MQTT client that follows the live edge: the Pi's broker first, a backup server's broker when the Pi's
edge stops. Used by the two programs that stay up on the Pi when its edge dies: the camera watch
(cv-feasibility/scripts/pi_live_watch.py) and the ESP32 serial link (serial_link.py).

    bus = FailoverBus("spg-serial-z1", "127.0.0.1", "192.168.137.1", watch_topic=t.heartbeat,
                      username="esp32-z1", password=pw)

Rule (the edge publishes {"alive": true} every edge_heartbeat_s on watch_topic, retained, with an
{"alive": false} last will):
  * primary -> backup when the primary broker is unreachable for `down_after_s`, or its edge heartbeat
    says alive=false (the last will, sent at once when the edge process dies), or no alive heartbeat
    came for `silent_after_s`;
  * backup -> primary when the primary broker is up and an alive heartbeat has been seen there for
    `back_after_s` (so a Pi that restarts its edge takes the work back, once, not in a flap).

Both brokers stay connected and subscribed; messages are handed to the handlers only from the active
one, and every publish goes to the active one. Retained publishes are remembered and sent again after a
switch, so the new broker learns the last state (e.g. the ESP32's "online" status).

Standalone on purpose: it needs paho-mqtt only, so the camera's venv on the Pi can load this file
without the rest of spg.
"""
from __future__ import annotations

import json
import queue
import threading
import time
from collections.abc import Callable

Handler = Callable[[str, dict], None]


def topic_matches(pattern: str, topic: str) -> bool:
    p, t = pattern.split("/"), topic.split("/")
    for i, part in enumerate(p):
        if part == "#":
            return True
        if i >= len(t) or (part != "+" and part != t[i]):
            return False
    return len(p) == len(t)


class FailoverPolicy:
    """The switching rule alone, with an injectable clock: unit-tested without brokers."""

    def __init__(self, down_after_s: float = 3.0, silent_after_s: float = 8.0, back_after_s: float = 5.0,
                 start_grace_s: float = 10.0, now: float | None = None):
        self.down_after_s, self.silent_after_s, self.back_after_s = down_after_s, silent_after_s, back_after_s
        t0 = time.time() if now is None else now
        self.active = "primary"
        self.primary_up = False
        self.primary_down_since: float | None = t0          # not connected yet
        self.last_alive: float | None = None
        self.alive_since: float | None = None                # start of the current run of alive heartbeats
        self.dead = False                                    # last heartbeat said alive=false
        self.grace_until = t0 + start_grace_s                # boot: give the Pi's edge time to say hello
        self.reason = "start"

    def on_primary_connection(self, up: bool, now: float) -> None:
        self.primary_up = up
        self.primary_down_since = None if up else (self.primary_down_since or now)
        if not up:
            self.alive_since = None

    def on_heartbeat(self, alive: bool, now: float) -> None:
        if alive:
            self.dead = False
            self.last_alive = now
            self.alive_since = self.alive_since or now
        else:
            self.dead, self.alive_since = True, None

    def decide(self, now: float) -> str:
        """The endpoint to use now: 'primary' or 'backup'. Sets .reason when it changes."""
        if self.active == "primary":
            why = None
            if self.dead:
                why = "Pi edge stopped (last will)"
            elif self.primary_down_since is not None and now - self.primary_down_since >= self.down_after_s \
                    and now >= self.grace_until:
                why = "Pi broker unreachable"
            elif now >= self.grace_until and (self.last_alive is None or now - self.last_alive >= self.silent_after_s):
                why = "Pi edge silent"
            if why:
                self.active, self.reason = "backup", why
        else:
            healthy = (self.primary_up and not self.dead and self.alive_since is not None
                       and self.last_alive is not None and now - self.last_alive < self.silent_after_s)
            if healthy and now - self.alive_since >= self.back_after_s:
                self.active, self.reason = "primary", "Pi edge back"
        return self.active


class _Endpoint:
    def __init__(self, name: str, client_id: str, host: str, port: int, username: str | None,
                 password: str | None, will: tuple[str, dict] | None, on_message, on_conn):
        import paho.mqtt.client as mqtt

        self.name, self.host, self.port = name, host, port
        self.connected = False
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{client_id}-{name}", clean_session=True)
        if username:
            self.c.username_pw_set(username, password)
        if will:
            self.c.will_set(will[0], json.dumps(will[1]), qos=1, retain=True)
        self.c.reconnect_delay_set(1, 5)
        self.patterns: list[tuple[str, int]] = []

        def _connect(client, userdata, flags, reason_code, properties=None):
            self.connected = not reason_code.is_failure
            if self.connected:
                for p, q in self.patterns:
                    client.subscribe(p, qos=q)
            on_conn(self, self.connected)

        def _disconnect(client, userdata, flags, reason_code, properties=None):
            self.connected = False
            on_conn(self, False)

        self.c.on_connect = _connect
        self.c.on_disconnect = _disconnect
        self.c.on_message = lambda client, userdata, msg: on_message(self, msg)
        self.c.connect_async(host, port, keepalive=10)   # never raises: retries in the background
        self.c.loop_start()

    def subscribe(self, pattern: str, qos: int) -> None:
        self.patterns.append((pattern, qos))
        if self.connected:
            self.c.subscribe(pattern, qos=qos)

    def close(self) -> None:
        self.c.disconnect()
        self.c.loop_stop()


class FailoverBus:
    """Same interface as spg.runtime.bus.MqttBus (publish / subscribe / close), two brokers behind it."""

    def __init__(self, client_id: str, primary_host: str, backup_host: str | None, *, watch_topic: str,
                 port: int = 1883, backup_port: int | None = None, username: str | None = None,
                 password: str | None = None, will: tuple[str, dict] | None = None,
                 policy: FailoverPolicy | None = None, on_switch: Callable[[str, str], None] | None = None,
                 log: Callable[[str], None] = print):
        self.client_id, self.watch_topic = client_id, watch_topic
        self.policy = policy or FailoverPolicy()
        self.on_switch, self.log = on_switch, log
        self.errors: list[tuple[str, str]] = []
        self._subs: list[tuple[str, Handler]] = []
        self._retained: dict[str, tuple[dict, int]] = {}
        self._lock = threading.RLock()
        self._inbox: queue.Queue = queue.Queue()
        threading.Thread(target=self._dispatch, name=f"{client_id}-handlers", daemon=True).start()
        self._eps = {"primary": _Endpoint("primary", client_id, primary_host, port, username, password, will,
                                          self._on_message, self._on_conn)}
        if backup_host:
            self._eps["backup"] = _Endpoint("backup", client_id, backup_host, backup_port or port, username,
                                            password, will, self._on_message, self._on_conn)
        self._eps["primary"].subscribe(watch_topic, 1)
        self.active = "primary"
        self._stop = threading.Event()
        threading.Thread(target=self._watch, name=f"{client_id}-failover", daemon=True).start()

    # ---------------------------------------------------------------- state
    def _on_conn(self, ep: _Endpoint, up: bool) -> None:
        if ep.name == "primary":
            with self._lock:
                self.policy.on_primary_connection(up, time.time())
        self.log(f"{self.client_id}: {ep.name} broker {ep.host}:{ep.port} {'connected' if up else 'lost'}")
        if up and ep.name == self.active:
            self._replay_retained(ep)

    def _on_message(self, ep: _Endpoint, msg) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if ep.name == "primary" and msg.topic == self.watch_topic and isinstance(payload, dict):
            with self._lock:
                self.policy.on_heartbeat(bool(payload.get("alive")), time.time())
            self._tick()
        if ep.name == self.active:
            self._inbox.put((msg.topic, payload))

    def _watch(self) -> None:
        while not self._stop.wait(0.5):
            self._tick()

    def _tick(self) -> None:
        with self._lock:
            want = self.policy.decide(time.time())
            if want == "backup" and "backup" not in self._eps:
                want = "primary"            # no backup configured: stay and let paho reconnect
            if want == self.active:
                return
            old, self.active = self.active, want
            reason = self.policy.reason
        self.log(f"{self.client_id}: switched {old} -> {want} ({reason})")
        ep = self._eps[want]
        if ep.connected:
            self._replay_retained(ep)
        if self.on_switch:
            try:
                self.on_switch(want, reason)
            except Exception as exc:                       # a logging hook must not stop the failover
                self.errors.append(("on_switch", repr(exc)))

    def _replay_retained(self, ep: _Endpoint) -> None:
        with self._lock:
            items = list(self._retained.items())
        for topic, (payload, qos) in items:
            ep.c.publish(topic, json.dumps(payload), qos=qos, retain=True)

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
                    except Exception as exc:
                        self.errors.append((topic, repr(exc)))

    # ---------------------------------------------------------------- Bus interface
    @property
    def connected(self) -> bool:
        return self._eps[self.active].connected

    def publish(self, topic: str, payload: dict, qos: int = 0, retain: bool = False) -> None:
        if retain:
            with self._lock:
                self._retained[topic] = (payload, qos)
        ep = self._eps[self.active]
        ep.c.publish(topic, json.dumps(payload), qos=qos, retain=retain)   # paho queues it while offline

    def subscribe(self, pattern: str, handler: Handler, qos: int = 1) -> None:
        self._subs.append((pattern, handler))
        for ep in self._eps.values():
            ep.subscribe(pattern, qos)

    def close(self) -> None:
        self._stop.set()
        for ep in self._eps.values():
            ep.close()
        self._inbox.put(None)
