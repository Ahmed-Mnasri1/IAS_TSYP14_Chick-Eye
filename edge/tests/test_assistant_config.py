"""The Assistant's fixed recommendations (config/assistant.yaml) and the app's copy of them."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("assistant_config", ROOT / "tools" / "assistant_config.py")
ac = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ac)


def test_every_alarm_and_situation_has_steps_in_both_languages():
    data = ac.build()
    recs = data["recommendations"]
    for key in [*data["priorities"], *ac.EXTRA]:
        assert recs[key]["en"] and len(recs[key]["en"]) == len(recs[key]["ar"]), key


def test_user_named_situations_exist():
    recs = ac.build()["recommendations"]
    for key in ("fan_stopped", "battery_low", "too_hot", "too_cold"):
        assert key in recs


def test_arabic_steps_are_arabic():
    recs = ac.build()["recommendations"]
    for key, v in recs.items():
        for step in v["ar"]:
            assert any("؀" <= ch <= "ۿ" for ch in step), (key, step)


def test_validate_catches_mistakes():
    prios = {"fan_stopped": "critical"}
    good = {"en": ["a"], "ar": ["ب"]}
    base = {k: good for k in ac.EXTRA}
    assert ac.validate({**base, "fan_stopped": good}, prios) == []
    assert "no steps for fan_stopped" in ac.validate(base, prios)
    assert any("not an alarm type" in p for p in ac.validate({**base, "fan_stoped": good, "fan_stopped": good}, prios))
    uneven = {"en": ["a", "b"], "ar": ["ب"]}
    assert any("different number" in p for p in ac.validate({**base, "fan_stopped": uneven}, prios))
    assert any("needs steps" in p for p in ac.validate({**base, "fan_stopped": {"en": ["a"]}}, prios))


def test_app_asset_is_up_to_date():
    assert ac.ASSET.read_text(encoding="utf-8") == ac.render(), (
        "run: python tools/assistant_config.py"
    )


@pytest.mark.parametrize("word", ["fan_pct", "set_fan", "sendManual", "sendAuto"])
def test_assistant_config_has_no_commands(word):
    # read-only: the config holds texts only, nothing the app could send to the fan
    assert word not in ac.SOURCE.read_text(encoding="utf-8")
