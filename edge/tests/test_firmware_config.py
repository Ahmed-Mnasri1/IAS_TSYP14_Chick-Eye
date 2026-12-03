"""The firmware's config header must match config/*.yaml (regenerate: tools/export_firmware_config.py)."""
import importlib.util
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "export_firmware_config.py"


def _tool():
    spec = importlib.util.spec_from_file_location("export_firmware_config", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_firmware_config_header_is_current(cfg):
    tool = _tool()
    assert tool.OUT.exists(), "run: python tools/export_firmware_config.py"
    assert tool.OUT.read_text(encoding="utf-8") == tool.render(cfg), \
        "config/*.yaml changed: run python tools/export_firmware_config.py"


def test_firmware_demo_config_header_is_current():
    tool = _tool()
    assert tool.DEMO_OUT.exists(), "run: python tools/export_firmware_config.py"
    text = tool.DEMO_OUT.read_text(encoding="utf-8")
    assert text == tool.render_demo(), "config/*.yaml or demo.yaml changed: run python tools/export_firmware_config.py"
    assert '"internet_lost_after_s":10' in text
