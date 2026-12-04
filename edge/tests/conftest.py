from __future__ import annotations

import pytest

from spg.climate import StressIndex
from spg.config import Config
from spg.controller.hal import ControllerHal, THReading
from spg.controller.safety import SafetyController

T0 = 1_790_000_000.0   # arbitrary epoch start for unit tests


@pytest.fixture(scope="session")
def cfg() -> Config:
    return Config.load()


@pytest.fixture
def stress(cfg) -> StressIndex:
    return StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)


class FakeSensor:
    def __init__(self, sid, t=25.0, rh=60.0):
        self.id, self.t, self.rh, self.dead = sid, t, rh, False
        self._n = 0

    def read(self):
        if self.dead:
            return None
        self._n += 1
        # tiny alternating noise so "stuck" detection does not fire on purpose-built constant values
        return THReading(round(self.t + (0.01 if self._n % 2 else 0.0), 2), self.rh)


class FakeFan:
    def __init__(self):
        self.pct = None

    def set_pct(self, pct):
        self.pct = pct


class FakeTach:
    """Follows the fan like a healthy motor unless broken."""

    def __init__(self, fan, k=30.0):
        self.fan, self.k, self.broken, self.value = fan, k, False, None

    def read_rpm(self):
        if self.value is not None:
            return self.value
        return 0.0 if self.broken or self.fan.pct is None else self.k * self.fan.pct


class FakePower:
    def __init__(self):
        self.ok = True

    def mains_ok(self):
        return self.ok


class FakeSms:
    def __init__(self):
        self.sent = []
        self.up = True

    def send(self, to, text):
        if self.up:
            self.sent.append((to, text))
        return self.up

    def ready(self):
        return self.up


class Rig:
    """A SafetyController on fake hardware with a fixed bird age."""

    def __init__(self, cfg, age=21.0, t=None, rh=60.0, zone=1):
        tgt = cfg.age_curve.at(age)
        t = tgt.target_c if t is None else t
        self.sensors = [FakeSensor("s1", t, rh), FakeSensor("s2", t, rh)]
        self.fan = FakeFan()
        self.tach = FakeTach(self.fan)
        self.power = FakePower()
        self.sms = FakeSms()
        self.hal = ControllerHal(self.sensors, self.fan, self.tach, self.power, self.sms)
        self.age = age
        self.tgt = tgt
        self.ctl = SafetyController(zone, cfg.safety, cfg.timing, cfg.age_curve, self.hal, lambda now: self.age)
        self.now = T0
        self.seq = 0
        self.alarms: list[dict] = []
        self.sms_out: list[dict] = []
        self.last = None

    def set_t(self, t, rh=None):
        for s in self.sensors:
            s.t = t
            if rh is not None:
                s.rh = rh

    def agent_cmd(self, pct, stage=1):
        self.seq += 1
        self.ctl.on_agent_command({"zone": 1, "seq": self.seq, "fan_pct": pct, "stage": stage,
                                   "ttl_s": 120, "decision_id": f"d{self.seq}", "ts": "x"}, self.now)

    def run(self, seconds, dt=5.0, agent_pct=None, heartbeat=True, cloud_ok=True, bird_down=False):
        end = self.now + seconds
        while self.now < end:
            self.now += dt
            if heartbeat:
                self.ctl.on_edge_heartbeat(self.now, cloud_ok=cloud_ok, bird_down=bird_down)
            if agent_pct is not None and int(self.now) % 30 == 0:
                self.agent_cmd(agent_pct)
            out = self.ctl.tick(self.now)
            self.alarms.extend(out.alarms)
            self.sms_out.extend(out.sms)
            self.last = out.telemetry
        return self.last

    def active(self, name):
        a = self.ctl.alarms.get(name)
        return bool(a and a.active)


@pytest.fixture
def rig(cfg):
    return lambda **kw: Rig(cfg, **kw)
