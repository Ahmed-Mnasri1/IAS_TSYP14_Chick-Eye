"""Builds the app's copy of the Assistant recommendations (app/assets/assistant.json).

Source: config/assistant.yaml (the steps) and config/alarms.yaml (each alarm's priority, so the
app lists the most urgent first). The app bundles the JSON: it works without the farm box.

    python tools/assistant_config.py          # write the asset
    python tools/assistant_config.py --check  # exit 1 when the asset is out of date
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config" / "assistant.yaml"
ALARMS = ROOT / "config" / "alarms.yaml"
ASSET = ROOT / "app" / "assets" / "assistant.json"
LANGUAGES = ("en", "ar")
EXTRA = ("too_hot", "too_cold", "no_data", "all_clear")


def build() -> dict:
    recs = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))["recommendations"]
    priorities = yaml.safe_load(ALARMS.read_text(encoding="utf-8"))["priorities"]
    problems = validate(recs, priorities)
    if problems:
        raise ValueError("config/assistant.yaml: " + "; ".join(problems))
    return {
        "_comment": "Generated from config/assistant.yaml and config/alarms.yaml by "
        "tools/assistant_config.py. Do not edit.",
        "priorities": dict(priorities),
        "recommendations": {k: {lang: list(v[lang]) for lang in LANGUAGES} for k, v in recs.items()},
    }


def validate(recs: dict, priorities: dict) -> list[str]:
    problems = []
    for key in [*priorities, *EXTRA]:
        if key not in recs:
            problems.append(f"no steps for {key}")
    for key, v in recs.items():
        if key not in priorities and key not in EXTRA:
            problems.append(f"{key} is not an alarm type")
        steps = {lang: (v or {}).get(lang) or [] for lang in LANGUAGES}
        if not all(steps.values()):
            problems.append(f"{key} needs steps in {' and '.join(LANGUAGES)}")
        elif len(set(map(len, steps.values()))) != 1:
            problems.append(f"{key} has a different number of steps per language")
        elif any(not isinstance(s, str) or not s.strip() for lang in LANGUAGES for s in steps[lang]):
            problems.append(f"{key} has an empty step")
    return problems


def render() -> str:
    return json.dumps(build(), ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        current = ASSET.read_text(encoding="utf-8") if ASSET.exists() else ""
        if current != text:
            print(f"{ASSET.relative_to(ROOT)} is out of date: run python tools/assistant_config.py")
            return 1
        print("assistant.json is up to date")
        return 0
    ASSET.parent.mkdir(parents=True, exist_ok=True)
    ASSET.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {ASSET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
