"""Replay a scenario through the runtime, over the in-memory bus or over Mosquitto, and compute
its KPIs. Used by the tests to compare the MQTT runtime with the in-process simulator."""
from __future__ import annotations

from ..agent.scheduler import ModeScheduler
from ..config import Config
from .bus import LocalBroker, MqttBus
from .edge_main import EdgeRuntime
from .esp32_sim_main import ReplayResult, SimWorld, finish
from .topics import Topics


def _schedule(scenario: dict, cfg: Config) -> ModeScheduler:
    return ModeScheduler.from_config(scenario.get("comparison", cfg.agent.get("comparison")))


def replay_local(scenario: dict, cfg: Config | None = None) -> ReplayResult:
    cfg = cfg or Config.load()
    broker = LocalBroker()
    edge = EdgeRuntime(broker.client("edge"), cfg, int(scenario.get("zone", 1)), sim_clock=True,
                       schedule=_schedule(scenario, cfg), l3_mode=scenario.get("l3_mode"))
    world = SimWorld(scenario, cfg, broker.client("esp32-z1"), broker.client("sim"))
    return finish(world.run(), world.sim, edge.em.events)


def replay_mqtt(scenario: dict, cfg: Config | None, host: str, port: int,
                creds: dict[str, tuple[str, str]]) -> ReplayResult:
    """creds: {"edge": (user, password), "esp32": (...), "sim": (...)}."""
    cfg = cfg or Config.load()
    t = Topics(cfg.farm["farm_id"])
    z = int(scenario.get("zone", 1))
    name = scenario.get("name", "run")
    buses = []
    try:
        edge_bus = MqttBus(f"edge-{name}", host, port, *creds["edge"], sync=True)
        buses.append(edge_bus)
        edge = EdgeRuntime(edge_bus, cfg, z, sim_clock=True, schedule=_schedule(scenario, cfg),
                           l3_mode=scenario.get("l3_mode"))
        esp = MqttBus(f"esp32-{name}", host, port, *creds["esp32"], sync=True, will=(t.status(z), {"online": False}))
        buses.append(esp)
        world_bus = MqttBus(f"sim-{name}", host, port, *creds["sim"], sync=True)
        buses.append(world_bus)
        world = SimWorld(scenario, cfg, esp, world_bus)
        result = world.run()
        errors = [e for b in buses for e in b.errors]
        if errors:
            raise RuntimeError(f"handler errors during replay: {errors[:3]}")
        return finish(result, world.sim, edge.em.events)
    finally:
        for b in buses:
            b.close()
