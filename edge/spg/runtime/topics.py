"""Topic names (docs/architecture.md §3). Root: farm/{farm_id}."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topics:
    farm_id: str

    @property
    def root(self) -> str:
        return f"farm/{self.farm_id}"

    def zone(self, z: int, leaf: str) -> str:
        return f"{self.root}/zone/{z}/{leaf}"

    def telemetry(self, z: int) -> str:
        return self.zone(z, "telemetry")

    def alarm(self, z: int) -> str:
        return self.zone(z, "alarm")

    def status(self, z: int) -> str:
        return self.zone(z, "status")

    def cmd_agent(self, z: int) -> str:
        return self.zone(z, "cmd/agent")

    def cmd_manual(self, z: int) -> str:
        return self.zone(z, "cmd/manual")

    def alarm_ack(self, z: int) -> str:
        return self.zone(z, "alarm_ack")

    def display(self, z: int) -> str:
        """Edge -> ESP32 status LCD: {"l1", "l2", "ttl_s"}, shown over the usual pages for ttl_s."""
        return self.zone(z, "display")

    def decision(self, z: int) -> str:
        return self.zone(z, "agent/decision")

    def vision(self, z: int) -> str:
        return self.zone(z, "vision")

    def vision_cam(self, z: int, camera: str = "+") -> str:
        """Multi-camera: one camera's own contract v1 message (camera -> fusion, docs/multi-camera.md)."""
        return self.zone(z, f"vision/cam/{camera}")

    def vision_map(self, z: int) -> str:
        """Multi-camera: the fused floor map, birds with global ids, groups, coverage (fusion -> app, log)."""
        return self.zone(z, "vision/map")

    @property
    def heartbeat(self) -> str:
        return f"{self.root}/edge/heartbeat"

    @property
    def events(self) -> str:
        return f"{self.root}/events"

    def feedback(self, event_id: str = "+") -> str:
        return f"{self.root}/events/{event_id}/feedback"

    @property
    def notify(self) -> str:
        """Push notifications for the phone (edge -> bridge, which sends them by FCM in Step 7)."""
        return f"{self.root}/notify"

    @property
    def weather(self) -> str:
        """Tomorrow's forecast and its heat/cold advisory (edge -> bridge, retained). Advisory only."""
        return f"{self.root}/weather"

    @property
    def bridge_status(self) -> str:
        """Whether the bridge can reach the cloud, hence the app (bridge -> edge, retained, LWT)."""
        return f"{self.root}/bridge/status"

    # simulation only: lockstep clock between the simulated world and the edge
    @property
    def sim_clock(self) -> str:
        return f"{self.root}/sim/clock"

    @property
    def sim_clock_ack(self) -> str:
        return f"{self.root}/sim/clock_ack"
