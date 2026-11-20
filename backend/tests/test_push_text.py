"""Pushes in the language each farmer chose in the app (English or Arabic)."""
from __future__ import annotations

import json
from pathlib import Path

from bridge import push_text

from .test_bridge import FakeCloud, Rig

ROOT = Path(__file__).resolve().parents[2]
AR_ARB = ROOT / "app" / "lib" / "l10n" / "app_ar.arb"

ALERT = {"kind": "alert", "zone": 1, "priority": "critical", "event_ids": ["e1"], "types": ["fan_stopped"],
         "title": "Zone 1 CRITICAL: fan stopped", "body": "The fan is asked for 60 % but reads 0 rpm."}


def camel(t: str) -> str:
    return "".join(w.capitalize() for w in t.split("_"))


def test_the_push_text_is_the_app_translation():
    arb = json.loads(AR_ARB.read_text(encoding="utf-8"))
    ar = json.loads(push_text.AR_TEXT.read_text(encoding="utf-8"))
    for t, words in ar["headline"].items():
        assert words == arb["ev" + camel(t)], t
    for t, words in ar["advice"].items():
        assert words == arb["adv" + camel(t)], t
    for p, words in ar["priority"].items():
        assert words == arb["priority" + p.capitalize()], p


def test_every_alarm_type_has_arabic_words():
    alarms = (ROOT / "config" / "alarms.yaml").read_text(encoding="utf-8")
    ar = json.loads(push_text.AR_TEXT.read_text(encoding="utf-8"))
    for t in ar["headline"]:
        assert ar["advice"][t]
    for t in ("fan_stopped", "power_loss", "battery_critical", "heat_emergency", "health_alert"):
        assert t in alarms and t in ar["headline"]


def test_english_keeps_the_farm_box_words():
    assert push_text.localize(ALERT, "en") == (ALERT["title"], ALERT["body"])


def test_arabic_says_what_happened_and_what_to_do():
    title, body = push_text.localize(ALERT, "ar")
    ar = json.loads(push_text.AR_TEXT.read_text(encoding="utf-8"))
    assert title == f"{ar['priority']['critical']} · {ar['headline']['fan_stopped']}"
    assert body == ar["advice"]["fan_stopped"]
    assert not any("a" <= c.lower() <= "z" for c in title + body)


def test_arabic_escalation_and_summary():
    ar = json.loads(push_text.AR_TEXT.read_text(encoding="utf-8"))
    title, _ = push_text.localize({**ALERT, "kind": "escalation"}, "ar")
    assert title.startswith(ar["escalation"])
    title, body = push_text.localize({"kind": "summary", "priority": "high", "event_ids": ["a", "b", "c"],
                                      "types": ["heat_stress", "high_humidity"], "title": "x", "body": "y"}, "ar")
    assert "3" in title and ar["headline"]["heat_stress"] in body and ar["headline"]["high_humidity"] in body


def test_an_older_edge_without_types_stays_in_english():
    n = {k: v for k, v in ALERT.items() if k != "types"}
    assert push_text.localize(n, "ar") == (ALERT["title"], ALERT["body"])


class BilingualCloud(FakeCloud):
    def member_tokens_by_lang(self, farm):
        self._check()
        return {"ar": ["tok-ar"], "en": ["tok-en"]}


def test_each_phone_gets_the_push_in_its_language():
    rig = Rig("fan_failure")
    rig.cloud.__class__ = BilingualCloud
    rig.advance()
    first = {tuple(tokens): (title, body) for tokens, title, body, _ in rig.fcm.sent[:2]}
    assert set(first) == {("tok-ar",), ("tok-en",)}
    ar_title, ar_body = first[("tok-ar",)]
    en_title, _ = first[("tok-en",)]
    assert "Zone 1" in en_title and "Zone" not in ar_title
    assert not any("a" <= c.lower() <= "z" for c in ar_title + ar_body)
    log = rig.outbox.push_log()
    assert log and all(r["success"] == 2 for r in log)      # both phones, one log line per alert
