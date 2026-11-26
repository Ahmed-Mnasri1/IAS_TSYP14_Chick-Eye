"""edge/tools/compare_modes.py: the three variants are what they claim to be (simulation only)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("compare_modes", ROOT / "edge" / "tools" / "compare_modes.py")
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)


def test_variants_and_d9(tmp_path):
    assert cm.main([str(ROOT / "edge" / "scenarios" / "heat_panting.yaml"), "--hours", "1", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "comparison.json").read_text(encoding="utf-8"))
    assert data["meta"]["label"] == "SIMULATION"
    v = data["rows"][0]["variants"]
    # the thermostat run never has an agent: the ESP32 fallback thermostat is in charge the whole time
    assert v["thermostat"]["pct_time_by_mode"]["FALLBACK"] == 100.0
    assert v["thermostat"]["decisions"] == 0
    # L1 runs in AUTO; L3 only logs there, and only acts in the L1+L3 run
    assert v["L1"]["pct_time_by_mode"]["AUTO"] > 95
    assert v["L1"]["l3_corrections_applied"] == 0
    assert v["L1+L3"]["l3_corrections_applied"] > 0
    # the fallback alarm comes from how the thermostat run is made: never counted as an alert
    assert all("fallback_mode" not in x["alerts_by_type"] for x in v.values())
    # low-priority events (behaviour_not_climate) are logged, never pushed
    assert v["L1+L3"]["alerts_pushed"] <= v["L1+L3"]["alerts_raised"]
    d = data["rows"][0]["d9"]["L1_vs_thermostat"]
    assert set(d) == {"delta_time_in_band_pp", "time_in_band_not_inferior", "pushed_alerts_not_more",
                      "fan_runtime_within_10pct", "mean_fan_within_10pct"}
    assert (tmp_path / "comparison.csv").exists() and (tmp_path / "comparison_time_in_band.png").exists()


def test_d9_thresholds():
    base = {"pct_time_felt_t_in_band": 80.0, "alerts_pushed": 2, "fan_runtime_h": 10.0, "mean_fan_pct": 40.0}
    ok = {"pct_time_felt_t_in_band": 75.0, "alerts_pushed": 2, "fan_runtime_h": 11.0, "mean_fan_pct": 44.0}
    bad = {"pct_time_felt_t_in_band": 74.9, "alerts_pushed": 3, "fan_runtime_h": 11.1, "mean_fan_pct": 44.1}
    assert all(v for k, v in cm.d9(ok, base).items() if k != "delta_time_in_band_pp")
    assert not any(v for k, v in cm.d9(bad, base).items() if k != "delta_time_in_band_pp")
