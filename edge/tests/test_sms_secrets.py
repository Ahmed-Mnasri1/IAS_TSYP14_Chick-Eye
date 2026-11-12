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
    _write_secrets(config_dir, REAL)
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
