"""Hardware abstraction layer for the farm controller.

The safety controller only talks to these interfaces. The simulator implements them in
spg/sim/hal_sim.py; the ESP32 firmware implements the same five interfaces in C++
(SHT31/DHT22, relay or MOSFET PWM, ACS712/SCT-013, mains-sense opto, SIM800L).
Swapping simulated for real hardware changes nothing in the agent, backend or app:
they only see the MQTT contract in shared/schemas.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class THReading:
    t_c: float
    rh_pct: float


class THSensor(Protocol):
    id: str

    def read(self) -> THReading | None:
        """Latest reading, or None if the bus/read failed."""


class FanDriver(Protocol):
    def set_pct(self, pct: float) -> None:
        """0-100 %. A relay driver maps this to on/off (or stages); a MOSFET driver to PWM duty."""


class CurrentSensor(Protocol):
    def read_amps(self) -> float | None: ...


class PowerMonitor(Protocol):
    def mains_ok(self) -> bool: ...


class SmsModem(Protocol):
    def send(self, to: str, text: str) -> bool: ...


@dataclass
class ControllerHal:
    sensors: list[THSensor]
    fan: FanDriver
    current: CurrentSensor
    power: PowerMonitor
    sms: SmsModem
    extra: dict = field(default_factory=dict)   # future actuators (heater, pads) plug in here
