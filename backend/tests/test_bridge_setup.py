"""Real project vs emulator: the emulator must never address the real project, and the key checker
must catch a key that git would commit, without ever showing the key."""
import json

import pytest

from bridge.check_key import ROOT, problems
from bridge.main import EMULATOR_PROJECT, choose_project
from spg.config import Config

REAL = "smart-poultry-guardian"


def test_config_names_the_real_project():
    assert Config.load().farm["cloud"]["project_id"] == REAL


def test_with_the_emulator_the_real_project_is_never_used():
    assert choose_project(None, REAL, emulator=True) == EMULATOR_PROJECT
    assert choose_project(REAL, REAL, emulator=True) == EMULATOR_PROJECT
    assert choose_project("demo-other", REAL, emulator=True) == "demo-other"


def test_without_the_emulator_the_configured_project_is_used():
    assert choose_project(None, REAL, emulator=False) == REAL
    assert choose_project("other-project", REAL, emulator=False) == "other-project"


@pytest.fixture
def key_in_secrets():
    d = ROOT / "secrets"
    created = not d.exists()
    d.mkdir(exist_ok=True)
    k = d / "pytest-key-check.json"
    yield k
    k.unlink(missing_ok=True)
    if created:
        d.rmdir()


def write(path, **over):
    path.write_text(json.dumps({"type": "service_account", "project_id": REAL, "private_key": "SECRET-VALUE", **over}),
                    encoding="utf-8")


def test_good_key_in_secrets_passes(key_in_secrets):
    write(key_in_secrets)
    assert problems(key_in_secrets, REAL) == []


def test_key_outside_the_ignored_folder_is_flagged(tmp_path):
    outside = ROOT / "backend" / "pytest-not-ignored.json"
    write(outside)
    try:
        assert any("does NOT ignore" in p for p in problems(outside, REAL))
    finally:
        outside.unlink()


def test_wrong_project_or_wrong_file_is_flagged(key_in_secrets):
    write(key_in_secrets, project_id="someone-else")
    assert any("someone-else" in p for p in problems(key_in_secrets, REAL))
    key_in_secrets.write_text(json.dumps({"project_info": {}}), encoding="utf-8")   # google-services.json
    assert any("not a service-account key" in p for p in problems(key_in_secrets, REAL))
    key_in_secrets.write_text("{not json", encoding="utf-8")
    assert any("not a readable JSON" in p for p in problems(key_in_secrets, REAL))


def test_no_message_ever_contains_the_key(key_in_secrets):
    write(key_in_secrets, project_id="someone-else")
    assert not any("SECRET-VALUE" in p for p in problems(key_in_secrets, REAL))
