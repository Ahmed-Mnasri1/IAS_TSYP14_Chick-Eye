"""The pilot pen (D1, D2, D3, provisional): the minimum ventilation must suit this pen and this fan."""
from pathlib import Path

import pytest

from spg.sim.house import HouseParams, interp
from spg.sim.runner import Simulation, load_scenario

SCEN = Path(__file__).resolve().parents[1] / "scenarios"
PILOT_DAYS = range(0, 15)      # the pilot lasts 2 weeks


@pytest.fixture
def zone(cfg):
    return cfg.zone(1)


def min_vent_m3h(cfg, zone, day):
    max_flow_m3h = zone["house"]["fan_max_flow_m3s"] * 3600
    return max_flow_m3h * cfg.age_curve.at(day).min_vent_pct / 100.0


def test_pen_volume_matches_its_dimensions(zone):
    p = zone["pen"]
    assert zone["house"]["volume_m3"] == pytest.approx(p["length_m"] * p["width_m"] * p["height_m"])


@pytest.mark.parametrize("day", PILOT_DAYS)
def test_min_vent_gives_the_birds_enough_fresh_air(cfg, zone, day):
    lim = zone["ventilation_limits"]
    weight = interp(lim["body_weight_kg"], day)
    needed = zone["bird_count"] * interp(lim["fresh_air_m3h_per_bird"], weight)
    assert min_vent_m3h(cfg, zone, day) >= needed


@pytest.mark.parametrize("day", PILOT_DAYS)
def test_min_vent_stays_under_the_draught_limit(cfg, zone, day):
    p, lim = zone["pen"], zone["ventilation_limits"]
    section_m2 = p["width_m"] * p["height_m"]
    air_speed = min_vent_m3h(cfg, zone, day) / 3600.0 / section_m2
    assert air_speed <= lim["max_mean_air_speed_m_s"]


@pytest.mark.parametrize("day", PILOT_DAYS)
def test_min_vent_keeps_the_fan_turning(cfg, zone, day):
    assert cfg.age_curve.at(day).min_vent_pct >= zone["ventilation_limits"]["fan_min_stable_pct"]


def test_simulation_uses_the_pen_and_a_scenario_can_override_it(cfg, zone):
    sim = Simulation(load_scenario(SCEN / "cold_no_heater.yaml"), cfg)
    assert sim.house.p.volume_m3 == zone["house"]["volume_m3"]
    assert sim.n_birds == 5
    assert sim.house.p.farm_heater == "none"       # set by the scenario, against "thermostat" in farm.yaml


def test_pen_parameters_are_all_known_to_the_model(zone):
    HouseParams(**zone["house"])
