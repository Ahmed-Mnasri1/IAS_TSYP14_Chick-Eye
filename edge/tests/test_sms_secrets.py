"""Real SMS numbers come from the git-ignored config/secrets.local.yaml, never from a committed file."""
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from spg.config import (DEFAULT_CONFIG_DIR, REPO_ROOT, Config, ConfigError, load_sms_recipients)

TOOL = Path(__file__).resolve().parents[1] / "tools" / "export_firmware_config.py"
REAL = ["+21650123456", "+21698765432", "+33612345678"]


def _tool():
    spec = importlib.util.spec_from_file_location("export_firmware_config", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def config_dir(tmp_path):
    d = tmp_path / "config"
    shutil.copytree(DEFAULT_CONFIG_DIR, d, ignore=shutil.ignore_patterns("secrets.local.yaml"))
    return d


def _write_secrets(d: Path, numbers) -> None:
    (d / "secrets.local.yaml").write_text(yaml.safe_dump({"sms": {"recipients": numbers}}), encoding="utf-8")


def test_no_secrets_file_means_no_real_numbers(config_dir):
    assert load_sms_recipients(config_dir) is None


def test_real_numbers_are_loaded_in_list_order(config_dir):
    _write_secrets(config_dir, REAL)
    assert load_sms_recipients(config_dir) == REAL


@pytest.mark.parametrize("numbers", [
    [],                                  # nobody to text
    [f"+2165012345{i}" for i in range(6)],   # more than 5
    ["21650123456"],                     # no +
    ["+216 50 123 456"],                 # spaces
    ["+0216501234"],                     # leading 0
    ["+2165012345678901"],               # too long
    [21650123456],                       # unquoted: YAML reads a number
    ["+21600000000"],                    # the placeholder
    ["+21650123456", "+21650123456"],    # twice
    "+21650123456",                      # not a list
])
def test_bad_secrets_are_refused(config_dir, numbers):
    _write_secrets(config_dir, numbers)
    with pytest.raises(ConfigError):
        load_sms_recipients(config_dir)


def test_the_template_has_the_right_shape_and_cannot_be_used_as_is(config_dir):
    example = yaml.safe_load((DEFAULT_CONFIG_DIR / "secrets.local.example.yaml").read_text(encoding="utf-8"))
    assert len(example["sms"]["recipients"]) == 3          # farmer, helper, team member
    shutil.copy(DEFAULT_CONFIG_DIR / "secrets.local.example.yaml", config_dir / "secrets.local.yaml")
    with pytest.raises(ConfigError, match="placeholder"):
        load_sms_recipients(config_dir)


def test_committed_header_never_holds_the_real_numbers(config_dir):
    _write_secrets(config_dir, REAL)
    tool = _tool()
    header = tool.render(Config.load(config_dir))
    for n in REAL:
        assert n not in header
    committed = json.loads(re.search(r'R"SPG\((.*)\)SPG"', header).group(1))
    assert committed["safety"]["sms"]["recipients"] == ["+21600000000"]


def test_a_real_number_in_safety_yaml_is_refused(config_dir):
    path = config_dir / "safety.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace('["+21600000000"]', '["+21650123456"]'),
                    encoding="utf-8")
    with pytest.raises(ConfigError, match="secrets.local.yaml"):
        _tool().render(Config.load(config_dir))


def test_secrets_header_is_written_then_removed_with_the_file(config_dir, tmp_path, monkeypatch):
    tool = _tool()
    monkeypatch.setenv("SPG_CONFIG_DIR", str(config_dir))
    monkeypatch.setattr(tool, "OUT", tmp_path / "spg_config_json.h")
    monkeypatch.setattr(tool, "SECRETS_OUT", tmp_path / "spg_secrets_local.h")
    _write(config_dir, {"phone_gateway": GATEWAY})   # backend: the default, phone_gateway (D10)
    tool.main()
    text = tool.SECRETS_OUT.read_text(encoding="utf-8")
    assert json.loads(re.search(r'R"SPG\((.*)\)SPG"', text).group(1)) == REAL
    for n in REAL:
        assert n not in tool.OUT.read_text(encoding="utf-8")
    (config_dir / "secrets.local.yaml").unlink()
    tool.main()
    assert not tool.SECRETS_OUT.exists()          # never flash a stale list of numbers


def test_git_ignores_both_secret_files_but_not_the_template():
    git = shutil.which("git")
    if git is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("needs a git checkout")

    def ignored(rel: str) -> bool:
        return subprocess.run([git, "check-ignore", "-q", rel], cwd=REPO_ROOT).returncode == 0

    assert ignored("config/secrets.local.yaml")
    assert ignored("firmware/include/spg_secrets_local.h")
    assert not ignored("config/secrets.local.example.yaml")


# --- how the ESP32 sends: phone gateway (prototype) or SIM800L (later) -----------------------------
from spg.config import load_sms_transport  # noqa: E402

GATEWAY = {"wifi_ssid": "Ala's hotspot", "wifi_password": r'pa"ss\word?1', "host": "auto", "port": 8080,
           "username": "sms", "password": "Xy7-kT"}


def _write(d: Path, sms: dict) -> None:
    (d / "secrets.local.yaml").write_text(yaml.safe_dump({"sms": {"recipients": REAL, **sms}}), encoding="utf-8")


def test_no_secrets_file_means_no_transport(config_dir):
    assert load_sms_transport(config_dir) is None


def test_the_phone_gateway_is_the_default_backend(config_dir):
    """D10: with no `sms.backend` in the secrets file, the committed default (phone_gateway) applies,
    so its settings are required."""
    assert yaml.safe_load((config_dir / "safety.yaml").read_text(encoding="utf-8"))["sms"]["backend"] == "phone_gateway"
    _write_secrets(config_dir, REAL)
    with pytest.raises(ConfigError, match="phone_gateway"):
        load_sms_transport(config_dir)
    _write(config_dir, {"phone_gateway": GATEWAY})
    assert load_sms_transport(config_dir) == {"backend": "phone_gateway", **GATEWAY}


def test_backend_none_means_no_transport(config_dir):
    _write(config_dir, {"backend": "none"})
    assert load_sms_transport(config_dir) is None


def test_phone_gateway_settings_are_loaded(config_dir):
    _write(config_dir, {"backend": "phone_gateway", "phone_gateway": GATEWAY})
    assert load_sms_transport(config_dir) == {"backend": "phone_gateway", **GATEWAY}


def test_sim800l_needs_no_settings(config_dir):
    _write(config_dir, {"backend": "sim800l"})
    assert load_sms_transport(config_dir) == {"backend": "sim800l"}


@pytest.mark.parametrize("change", [
    {"backend": "carrier_pigeon"},
    {"phone_gateway": None},
    {"phone_gateway": {**GATEWAY, "password": ""}},
    {"phone_gateway": {**GATEWAY, "wifi_password": "short"}},       # WPA2 needs 8 to 63
    {"phone_gateway": {**GATEWAY, "port": 70000}},
    {"phone_gateway": {**GATEWAY, "port": "8080"}},
    {"phone_gateway": {**GATEWAY, "host": "http://192.168.1.1"}},   # an address, not a URL
    {"phone_gateway": {**GATEWAY, "username": "a\nb"}},
])
def test_bad_gateway_settings_are_refused(config_dir, change):
    _write(config_dir, {"backend": "phone_gateway", "phone_gateway": GATEWAY, **change})
    with pytest.raises(ConfigError):
        load_sms_transport(config_dir)


def test_the_template_selects_the_phone_gateway_with_valid_settings(config_dir):
    shutil.copy(DEFAULT_CONFIG_DIR / "secrets.local.example.yaml", config_dir / "secrets.local.yaml")
    assert load_sms_transport(config_dir)["backend"] == "phone_gateway"


def test_secrets_header_carries_the_gateway_as_safe_c_strings(config_dir, tmp_path, monkeypatch):
    tool = _tool()
    monkeypatch.setenv("SPG_CONFIG_DIR", str(config_dir))
    monkeypatch.setattr(tool, "OUT", tmp_path / "spg_config_json.h")
    monkeypatch.setattr(tool, "SECRETS_OUT", tmp_path / "spg_secrets_local.h")
    _write(config_dir, {"backend": "phone_gateway", "phone_gateway": GATEWAY})
    tool.main()
    text = tool.SECRETS_OUT.read_text(encoding="utf-8")
    assert "#define SPG_SMS_BACKEND_PHONE_GATEWAY 1" in text and "SIM800L" not in text
    assert r'SPG_WIFI_PASSWORD[] = "pa\042ss\134word\0771";' in text     # quote, backslash, ? escaped
    assert 'SPG_WIFI_SSID[] = "Ala\'s hotspot";' in text
    assert "SPG_GATEWAY_PORT = 8080;" in text
    for secret in ("Xy7-kT",):
        assert secret not in tool.OUT.read_text(encoding="utf-8")       # never in the committed header
    _write(config_dir, {"backend": "sim800l"})
    tool.main()
    text = tool.SECRETS_OUT.read_text(encoding="utf-8")
    assert "#define SPG_SMS_BACKEND_SIM800L 1" in text and "SPG_WIFI_SSID" not in text


def test_c_string_escapes_everything_but_plain_ascii():
    c = _tool().c_string
    assert c("abc 123") == '"abc 123"'
    assert c("é") == r'"\303\251"'
    assert c("\n7") == r'"\0127"'          # 3-digit octal: the 7 after it stays a 7
