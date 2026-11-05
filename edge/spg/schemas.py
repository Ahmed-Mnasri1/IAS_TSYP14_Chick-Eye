"""Validate messages against shared/schemas (used at MQTT boundaries and in tests)."""
from __future__ import annotations

import json
from functools import lru_cache

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from .config import SCHEMA_DIR

BASE = "https://spg.local/schemas/"


@lru_cache(maxsize=1)
def _registry() -> Registry:
    resources = []
    for p in SCHEMA_DIR.glob("*.schema.json"):
        doc = json.loads(p.read_text(encoding="utf-8"))
        resources.append((doc["$id"], Resource.from_contents(doc)))
    return Registry().with_resources(resources)


@lru_cache(maxsize=None)
def validator(name: str) -> Draft202012Validator:
    reg = _registry()
    schema = reg.contents(BASE + f"{name}.schema.json")
    return Draft202012Validator(schema, registry=reg, format_checker=FormatChecker())


def errors(name: str, msg: dict) -> list[str]:
    return [f"{'/'.join(map(str, e.path))}: {e.message}" for e in validator(name).iter_errors(msg)]


def validate(name: str, msg: dict) -> None:
    errs = errors(name, msg)
    if errs:
        raise ValueError(f"{name} message invalid: {errs[:5]}")
