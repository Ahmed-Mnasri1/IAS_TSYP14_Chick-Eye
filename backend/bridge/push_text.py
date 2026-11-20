"""The words of a push notification in the language of each phone.

English is the farm box's own text (title and diagnosis, with the figures). Arabic is built from the
alert types with the app's own words (shared/i18n/alerts_ar.json, generated with the app's
translation and checked against it by tests), so that a farmer who reads only Arabic understands the
alert on the lock screen.
"""
from __future__ import annotations

import functools
import json
import logging
from pathlib import Path

log = logging.getLogger("spg.bridge")

AR_TEXT = Path(__file__).resolve().parents[2] / "shared" / "i18n" / "alerts_ar.json"
LANGUAGES = ("en", "ar")


@functools.cache
def _arabic() -> dict | None:
    try:
        return json.loads(AR_TEXT.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.warning("Arabic push text unavailable (%s): pushes stay in English", exc)
        return None


def localize(n: dict, lang: str) -> tuple[str, str]:
    """(title, body) of the notification `n` from the event manager, for a phone set to `lang`."""
    title, body = n.get("title", "SPG alert"), n.get("body", "")
    ar = _arabic() if lang == "ar" else None
    types = [t for t in n.get("types") or [] if isinstance(t, str)]
    if ar is None or not types:          # English, or an older edge that does not say the types
        return title, body

    def headline(t: str) -> str:
        return ar["headline"].get(t, ar["other"])

    prio = ar["priority"].get(n.get("priority", ""), "")
    if n.get("kind") == "summary":
        return (f"{prio} · {ar['more_alerts'].format(n=len(n.get('event_ids') or types))}",
                "، ".join(dict.fromkeys(headline(t) for t in types)))
    prefix = ar["escalation"] if n.get("kind") == "escalation" else ""
    return f"{prefix}{prio} · {headline(types[0])}", ar["advice"].get(types[0], ar["other_advice"])
