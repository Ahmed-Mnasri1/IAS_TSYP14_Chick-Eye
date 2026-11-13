"""Export firmware test vectors: every controller tick of every scenario, as the Python safety
controller (the reference) saw and decided it.

One JSONL file per scenario in firmware/test/vectors/ (git-ignored, regenerated in seconds):
  line 1:  {"header": {...config..., "sensors": [...], "has_ref": bool, "has_out": bool}}
  then:    one line per tick: {"now", "age", "msgs", "th", "amps", "mains", "ref", "out", "exp"}

Floats are written as hex strings (float.hex()) so C++ reads back the exact same doubles with
strtod: a last-bit difference must never decide a threshold. Integers and booleans stay JSON.

    python tools/export_vectors.py              # all scenarios
    python tools/export_vectors.py fan_failure  # some
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spg.config import Config  # noqa: E402
from spg.sim.runner import Simulation, load_scenario  # noqa: E402

OUT = ROOT.parent / "firmware" / "test" / "vectors"


def h(x):
    """Encode numbers exactly: floats as hex strings, ints and None as JSON."""
    if x is None or isinstance(x, bool):
        return x
    if isinstance(x, int):
        return x
    return float(x).hex()


def deep_h(v):
    if isinstance(v, dict):
        return {k: deep_h(x) for k, x in v.items()}
    if isinstance(v, list):
        return [deep_h(x) for x in v]
    if isinstance(v, float):
        return h(v)
    return v


def header(sim: Simulation, cfg: Config) -> dict:
    return {
        "scenario": sim.sc["name"], "zone": sim.zone,
        "sensors": [s.id for s in sim.sensors],
        "has_ref": sim.ref_probe is not None, "has_out": sim.outdoor_probe is not None,
        "safety": deep_h(cfg.safety),
        "agent_command_ttl_s": h(float(cfg.timing["agent_command_ttl_s"])),
        "age_curve": deep_h([{k: float(v) for k, v in p.items()} for p in cfg.age_curve.points]),
    }


class Recorder:
    """Wraps the HAL and the controller's inputs of one Simulation."""

    def __init__(self, sim: Simulation):
        self.sim, self.ctl = sim, sim.controller
        self.msgs: list = []
        self.reads: dict = {}
        self.lines: list[str] = []
        self._wrap_hal()
        self._wrap_inputs()
        self._wrap_tick()

    def _wrap_hal(self):
        rec = self

        for i, s in enumerate(self.sim.sensors):
            orig = s.read

            def read(orig=orig, i=i):
                r = orig()
                rec.reads.setdefault("th", {})[i] = None if r is None else [h(r.t_c), h(r.rh_pct)]
                return r
            s.read = read
        tach = self.sim.tach
        orig_rpm = tach.read_rpm
        tach.read_rpm = lambda: rec._put("rpm", orig_rpm())
        pw = self.sim.power
        orig_mains = pw.mains_ok
        pw.mains_ok = lambda: rec._put("mains", orig_mains(), raw=True)
        sms = self.sim.sms
        orig_ready = sms.ready
        sms.ready = lambda: rec._put("sms_ready", orig_ready(), raw=True)
        for key, probe in (("ref", self.sim.ref_probe), ("out", self.sim.outdoor_probe)):
            if probe is not None:
                orig_p = probe.read_c
                probe.read_c = lambda o=orig_p, k=key: rec._put(k, o())

    def _put(self, key, value, raw=False):
        self.reads[key] = value if raw else h(value)
        return value

    def _wrap_inputs(self):
        c, rec = self.ctl, self
        oa, om, ohb, oack = c.on_agent_command, c.on_manual_command, c.on_edge_heartbeat, c.on_alarm_ack

        def agent(cmd, now):
            rec.msgs.append(["agent", {"zone": cmd["zone"], "seq": cmd["seq"], "fan_pct": h(float(cmd["fan_pct"])),
                                       "stage": cmd["stage"], "ttl_s": h(float(cmd["ttl_s"]))}, h(now)])
            return oa(cmd, now)

        def manual(cmd, now):
            m = {"zone": cmd["zone"], "mode": cmd["mode"], "user": cmd["user"]}
            if "fan_pct" in cmd:
                m["fan_pct"] = h(float(cmd["fan_pct"]))
            rec.msgs.append(["manual", m, h(now)])
            return om(cmd, now)

        def hb(now, cloud_ok=True):
            rec.msgs.append(["hb", cloud_ok, h(now)])
            return ohb(now, cloud_ok)

        def ack(alarm_type, now):
            rec.msgs.append(["ack", alarm_type, h(now)])
            return oack(alarm_type, now)
        c.on_agent_command, c.on_manual_command, c.on_edge_heartbeat, c.on_alarm_ack = agent, manual, hb, ack

    def _wrap_tick(self):
        c, rec = self.ctl, self
        orig = c.tick

        def tick(now):
            rec.reads = {}
            out = orig(now)
            tel = out.telemetry
            t_air, rh = c.last_fused
            th = rec.reads.get("th", {})
            line = {
                "now": h(now), "age": h(c.age_of(now)), "msgs": rec.msgs,
                "th": [th.get(i) for i in range(len(rec.sim.sensors))],
                "rpm": rec.reads.get("rpm"), "mains": rec.reads.get("mains"), "sms_ready": rec.reads.get("sms_ready"),
                "ref": rec.reads.get("ref"), "out": rec.reads.get("out"),
                "exp": {
                    "mode": tel["mode"], "pct": h(c.applied_pct), "t": h(t_air), "rh": h(rh),
                    "status": tel["sensor_status"], "ovr": tel["overrides"], "alarms": tel["active_alarms"],
                    "run": tel["fan_running"], "link": tel["edge_link"],
                    "tref": h(tel["t_ref_c"]), "tout": h(tel["t_out_c"]),
                    "trans": [[a["type"], a["active"]] for a in out.alarms],
                    "sms": [[s["to"], s["alarm"], s["reason"], s["ok"]] for s in out.sms],
                },
            }
            rec.lines.append(json.dumps(line, separators=(",", ":")))
            rec.msgs = []
            return out
        c.tick = tick


def export(name: str, cfg: Config) -> Path:
    sc = load_scenario(ROOT / "scenarios" / f"{name}.yaml")
    sim = Simulation(sc, cfg)
    rec = Recorder(sim)
    sim.run()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.jsonl"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"header": header(sim, cfg)}, separators=(",", ":")) + "\n")
        f.write("\n".join(rec.lines) + "\n")
    return path


def main(names: list[str]) -> None:
    cfg = Config.load()
    names = names or sorted(p.stem for p in (ROOT / "scenarios").glob("*.yaml"))
    for n in names:
        p = export(n, cfg)
        print(f"{p.name}: {sum(1 for _ in open(p, encoding='utf-8')) - 1} ticks, {p.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main(sys.argv[1:])
