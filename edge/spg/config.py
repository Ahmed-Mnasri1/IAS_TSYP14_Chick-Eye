"""Load and validate the YAML configuration in /config. Values live there, never in code."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_DIR = REPO_ROOT / "config"
SCHEMA_DIR = REPO_ROOT / "shared" / "schemas"


class ConfigError(ValueError):
    pass


def load_yaml(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a mapping at top level")
    return data


def require(cfg: dict, dotted: str) -> Any:
    """Fetch a nested key ('a.b.c') or fail with a readable message."""
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ConfigError(f"missing config key: {dotted}")
        node = node[part]
    return node


def _merge(base: dict, over: dict, where: str) -> None:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v, f"{where}.{k}")
        elif k in base:
            base[k] = v
        else:
            raise ConfigError(f"{where}.{k}: not a key of the base configuration")


@dataclass(frozen=True)
class AgeTarget:
    day: float
    target_c: float
    band_low_c: float
    band_high_c: float
    rh_min: float
    rh_max: float
    min_vent_pct: float
    max_fan_pct: float

    @property
    def t_low(self) -> float:
        return self.target_c - self.band_low_c

    @property
    def t_high(self) -> float:
        return self.target_c + self.band_high_c


class AgeCurve:
    FIELDS = ("target_c", "band_low_c", "band_high_c", "rh_min", "rh_max", "min_vent_pct", "max_fan_pct")

    def __init__(self, points: list[dict], reference_rh_pct: float):
        if not points:
            raise ConfigError("age_curve: no points")
        days = [p.get("day") for p in points]
        if any(d is None for d in days) or days != sorted(days) or len(set(days)) != len(days):
            raise ConfigError("age_curve: 'day' must be present, unique and increasing")
        for p in points:
            for f in self.FIELDS:
                if f not in p:
                    raise ConfigError(f"age_curve day {p['day']}: missing {f}")
            if p["band_low_c"] <= 0 or p["band_high_c"] <= 0:
                raise ConfigError(f"age_curve day {p['day']}: bands must be > 0")
            if not 0 <= p["min_vent_pct"] <= p["max_fan_pct"] <= 100:
                raise ConfigError(f"age_curve day {p['day']}: need 0 <= min_vent_pct <= max_fan_pct <= 100")
            if not 0 <= p["rh_min"] < p["rh_max"] <= 100:
                raise ConfigError(f"age_curve day {p['day']}: need 0 <= rh_min < rh_max <= 100")
        self.points = points
        self.reference_rh_pct = float(reference_rh_pct)

    @classmethod
    def from_dict(cls, d: dict) -> "AgeCurve":
        return cls(require(d, "points"), require(d, "reference_rh_pct"))

    def at(self, day: float) -> AgeTarget:
        pts = self.points
        if day <= pts[0]["day"]:
            return self._target(pts[0], day)
        if day >= pts[-1]["day"]:
            return self._target(pts[-1], day)
        for a, b in zip(pts, pts[1:]):
            if a["day"] <= day <= b["day"]:
                w = (day - a["day"]) / (b["day"] - a["day"])
                vals = {f: a[f] + w * (b[f] - a[f]) for f in self.FIELDS}
                return AgeTarget(day=day, **vals)
        raise AssertionError("unreachable")

    def _target(self, p: dict, day: float) -> AgeTarget:
        return AgeTarget(day=day, **{f: float(p[f]) for f in self.FIELDS})


@dataclass
class Config:
    farm: dict
    age_curve: AgeCurve
    agent: dict
    safety: dict
    alarms: dict
    config_dir: Path

    @classmethod
    def load(cls, config_dir: str | Path | None = None) -> "Config":
        d = Path(config_dir or os.environ.get("SPG_CONFIG_DIR") or DEFAULT_CONFIG_DIR)
        return cls(
            farm=load_yaml(d / "farm.yaml"),
            age_curve=AgeCurve.from_dict(load_yaml(d / "age_curve.yaml")),
            agent=load_yaml(d / "agent.yaml"),
            safety=load_yaml(d / "safety.yaml"),
            alarms=load_yaml(d / "alarms.yaml"),
            config_dir=d,
        )

    def with_overlay(self, path: str | Path) -> "Config":
        """Merges an overlay file (e.g. config/demo.yaml) over farm/agent/safety/alarms, key by key.
        Only keys that already exist may be changed or added under; a typo fails loudly."""
        overlay = load_yaml(Path(path))
        unknown = set(overlay) - {"farm", "agent", "safety", "alarms", "description"}
        if unknown:
            raise ConfigError(f"{path}: unknown top-level keys {sorted(unknown)}")
        for name in ("farm", "agent", "safety", "alarms"):
            if name in overlay:
                _merge(getattr(self, name), overlay[name], f"{Path(path).name}:{name}")
        return self

    @property
    def timing(self) -> dict:
        return require(self.farm, "timing")

    def zone(self, zone_id: int) -> dict:
        for z in require(self.farm, "zones"):
            if z["id"] == zone_id:
                return z
        raise ConfigError(f"zone {zone_id} not in farm.yaml")


# --- Real SMS numbers --------------------------------------------------------------------------
# config/safety.yaml holds placeholders only (used by the simulator and the tests). The real
# numbers live in config/secrets.local.yaml, which git ignores; only the firmware build reads them
# (edge/tools/export_firmware_config.py writes them into a git-ignored header).

SECRETS_FILE = "secrets.local.yaml"
MAX_SMS_RECIPIENTS = 5
_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
_PLACEHOLDER = re.compile(r"^\+2160{7}\d$")      # +21600000000 .. +21600000009: not allocated


def is_e164(number: object) -> bool:
    return isinstance(number, str) and bool(_E164.match(number))


def is_placeholder_number(number: object) -> bool:
    return isinstance(number, str) and bool(_PLACEHOLDER.match(number))


def check_placeholder_recipients(safety: dict) -> None:
    """safety.yaml is committed: refuse anything there that could be a real phone number."""
    for n in require(safety, "sms.recipients"):
        if not is_placeholder_number(n):
            raise ConfigError(f"config/safety.yaml sms.recipients: {n!r} is not a placeholder "
                              f"(+2160000000x). Real numbers go in config/{SECRETS_FILE}")


def load_sms_recipients(config_dir: str | Path | None = None) -> list[str] | None:
    """Real SMS numbers from config/secrets.local.yaml, in list order (farmer, farm helper, team
    member: all texted at once). None when the file does not exist."""
    d = Path(config_dir or os.environ.get("SPG_CONFIG_DIR") or DEFAULT_CONFIG_DIR)
    path = d / SECRETS_FILE
    if not path.exists():
        return None
    numbers = require(load_yaml(path), "sms.recipients")
    where = f"{path.name} sms.recipients"
    if not isinstance(numbers, list) or not 1 <= len(numbers) <= MAX_SMS_RECIPIENTS:
        raise ConfigError(f"{where}: expected a list of 1 to {MAX_SMS_RECIPIENTS} numbers")
    for n in numbers:
        if not is_e164(n):
            raise ConfigError(f"{where}: {n!r} is not an international number such as +216XXXXXXXX "
                              "(write it in quotes, with no spaces)")
        if is_placeholder_number(n):
            raise ConfigError(f"{where}: {n} is the placeholder, not a real number")
    if len(set(numbers)) != len(numbers):
        raise ConfigError(f"{where}: a number is listed twice")
    return list(numbers)


SMS_BACKENDS = ("phone_gateway", "sim800l")
_HOST = re.compile(r"^(auto|[A-Za-z0-9.-]{1,253})$")


def load_sms_transport(config_dir: str | Path | None = None) -> dict | None:
    """How the ESP32 sends SMS, from config/secrets.local.yaml `sms.backend`:
    - phone_gateway: an Android phone running "SMS Gateway for Android" in local-server mode; the ESP32
      joins the phone's Wi-Fi hotspot and posts to it. Settings in `sms.phone_gateway`.
    - sim800l (later option, not wired on the pilot): a GSM module on Serial2. No settings.
    `sms.backend` defaults to config/safety.yaml `sms.backend` (phone_gateway, D10). None when the
    secrets file is missing, or when the backend is explicitly `none`: the firmware then sends no SMS."""
    d = Path(config_dir or os.environ.get("SPG_CONFIG_DIR") or DEFAULT_CONFIG_DIR)
    path = d / SECRETS_FILE
    if not path.exists():
        return None
    sms = load_yaml(path).get("sms") or {}
    default = ((load_yaml(d / "safety.yaml").get("sms") or {}).get("backend")
               if (d / "safety.yaml").exists() else None)
    backend = sms.get("backend", default)
    if backend in (None, "none"):
        return None
    if backend not in SMS_BACKENDS:
        raise ConfigError(f"{SECRETS_FILE} sms.backend: {backend!r}, expected one of {', '.join(SMS_BACKENDS)}")
    if backend == "sim800l":
        return {"backend": backend}
    g = sms.get("phone_gateway")
    where = f"{SECRETS_FILE} sms.phone_gateway"
    if not isinstance(g, dict):
        raise ConfigError(f"{where}: missing (wifi_ssid, wifi_password, host, port, username, password)")
    for key in ("wifi_ssid", "wifi_password", "username", "password"):
        if not isinstance(g.get(key), str) or not g[key]:
            raise ConfigError(f"{where}.{key}: missing or empty (write it in quotes)")
        if not g[key].isprintable() or len(g[key]) > 64:
            raise ConfigError(f"{where}.{key}: at most 64 printable characters")
    if not 8 <= len(g["wifi_password"]) <= 63:
        raise ConfigError(f"{where}.wifi_password: a WPA2 hotspot password has 8 to 63 characters")
    host = str(g.get("host", "auto"))
    if not _HOST.match(host):
        raise ConfigError(f"{where}.host: 'auto' (the phone's own hotspot address) or an IP address")
    port = g.get("port", 8080)
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ConfigError(f"{where}.port: a number from 1 to 65535")
    return {"backend": backend, "wifi_ssid": g["wifi_ssid"], "wifi_password": g["wifi_password"],
            "host": host, "port": port, "username": g["username"], "password": g["password"]}
