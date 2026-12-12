"""Hardware abstraction layer for the farm controller.

The safety controller only talks to these interfaces. The simulator implements them in
spg/sim/hal_sim.py; the ESP32 firmware implements the same five interfaces in C++
(SHT31/DHT22, 4-wire PWM fan behind a relay, tachometer, mains-sense opto, GSM modem).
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


class Actuator(Protocol):
    def set_pct(self, pct: float) -> None:
        """0-100 %. A relay driver maps this to on/off (or stages); a MOSFET driver to PWM duty."""


FanDriver = Actuator

# Actuator kinds the safety controller has rules for. Today: fans only. Our system has no heater
# and no cooling pads; the farm's own heating stays outside it. Adding a kind (e.g. "heater") means
# writing its safety rules in controller/safety.py first, which is why unknown kinds are rejected.
ACTUATOR_KINDS: tuple[str, ...] = ("fan",)


class TempProbe(Protocol):
    """Temperature-only probe. Proposed (D8): DS18B20 on the ESP32's 1-Wire bus."""
    id: str

    def read_c(self) -> float | None: ...


class Tachometer(Protocol):
    """Speed of the fan from its tachometer output (2 pulses per turn)."""

    def read_rpm(self) -> float | None:
        """Turns per minute (0.0 for a stopped fan), or None if it cannot be read."""


class PowerMonitor(Protocol):
    """Mains sense (PC817 opto module). Optional: a battery-only build has none."""

    def mains_ok(self) -> bool: ...


class BatteryMonitor(Protocol):
    """Voltage of the 12 V battery that feeds the fan and the controller (divider on an ADC pin).
    Optional. On the battery-only pilot (docs/hardware/, 2026-11-20) it replaces mains sensing."""

    def read_v(self) -> float | None:
        """Volts, or None if it cannot be read."""


class SmsModem(Protocol):
    def send(self, to: str, text: str) -> bool: ...

    def ready(self) -> bool:
        """False while no SMS can leave: GSM modem not registered, or phone gateway unreachable."""
        ...


@dataclass
class ControllerHal:
    sensors: list[THSensor]
    fan: FanDriver
    tach: Tachometer | None     # None: a 2-wire fan, no tachometer (no fan_stopped / fan_stuck_on)
    power: PowerMonitor | None   # None: no mains sense fitted (no power_loss from the mains)
    sms: SmsModem
    # further actuators as (kind, driver), e.g. a second fan: [("fan", fan2)]
    actuators: list[tuple[str, Actuator]] = field(default_factory=list)
    # Optional probes reported in telemetry for the KPIs and for context. Never used to regulate.
    ref_probe: TempProbe | None = None       # reference T at chick level, separate from the control probes
    outdoor_probe: TempProbe | None = None   # outdoor T, in the shade
    battery: BatteryMonitor | None = None    # 12 V battery voltage: battery_low / battery_critical alarms

    def __post_init__(self) -> None:
        self._by_kind: dict[str, list[Actuator]] = {k: [] for k in ACTUATOR_KINDS}
        self._by_kind["fan"].append(self.fan)
        for kind, driver in self.actuators:
            if kind not in ACTUATOR_KINDS:
                raise ValueError(f"actuator kind {kind!r} has no safety rules (supported: {ACTUATOR_KINDS})")
            self._by_kind[kind].append(driver)

    def actuators_of(self, kind: str) -> list[Actuator]:
        return list(self._by_kind.get(kind, []))
