"""Tests for the Phase 2 pre-cooling solver and Monte Carlo inputs (built-in property backend, for speed)."""
import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill.precool import C0, h_scale_band, perturbed_tank, required_fuel_temp, sample_inputs

P = AbelNoble()
TANK = TankSpec(0.125)
HS = 5.0


def test_solution_sits_on_the_limit():
    sc = FillScenario(T_amb=293.15, fill_time_s=180.0)
    out = required_fuel_temp(TANK, sc, P, h_scale=HS)
    assert out["status"] == "ok"
    assert abs(out["T_gas_max_C"] - (sc.T_limit - C0)) < 0.2
    warmer = simulate(TANK, FillScenario(T_amb=293.15, T_fuel=out["T_fuel_max_C"] + C0 + 3.0), props=P, h_scale=HS)
    assert warmer.T_gas_max > sc.T_limit  # 3 K warmer fuel breaks the limit


def test_hotter_ambient_and_faster_fill_need_more_precooling():
    base = required_fuel_temp(TANK, FillScenario(T_amb=293.15, fill_time_s=180.0), P, h_scale=HS)["T_fuel_max_C"]
    hot = required_fuel_temp(TANK, FillScenario(T_amb=313.15, fill_time_s=180.0), P, h_scale=HS)["T_fuel_max_C"]
    fast = required_fuel_temp(TANK, FillScenario(T_amb=293.15, fill_time_s=120.0), P, h_scale=HS)["T_fuel_max_C"]
    assert hot < base and fast < base


def test_status_edges():
    cold_slow = required_fuel_temp(TANK, FillScenario(T_amb=253.15, P0=20e6, fill_time_s=600.0), P, h_scale=HS)
    assert cold_slow["status"] == "none_needed" and cold_slow["T_fuel_max_C"] == pytest.approx(-20.0)
    # gas starts above the limit, so no fuel temperature can satisfy it
    hot_start = required_fuel_temp(TANK, FillScenario(T_amb=323.15, T_limit=320.0), P, h_scale=HS)
    assert hot_start["status"] == "infeasible" and np.isnan(hot_start["T_fuel_max_C"])


def test_samples_respect_ranges_and_log_uniform_h():
    s = sample_inputs(400, (3.0, 12.0), seed=1)
    assert s["h_scale"].min() >= 3.0 and s["h_scale"].max() <= 12.0
    assert np.median(s["h_scale"]) == pytest.approx(6.0, rel=0.05)  # geometric mean of 3 and 12
    for k in ("liner_k", "liner_rhocp", "comp_k", "comp_rhocp"):
        assert 0.8 <= s[k].min() and s[k].max() <= 1.2


def test_perturbed_tank_scales_only_the_requested_property():
    t = perturbed_tank(TANK, comp_k=1.2, liner_rhocp=0.8)
    assert t.comp.k == pytest.approx(1.2 * TANK.comp.k) and t.comp.rho == TANK.comp.rho
    assert t.liner.rho * t.liner.cp == pytest.approx(0.8 * TANK.liner.rho * TANK.liner.cp)
    assert t.liner.k == TANK.liner.k and t.volume_m3 == TANK.volume_m3


def test_h_scale_band_interpolates_crossings():
    h = np.array([1.0, 2.0, 4.0, 8.0, 16.0])
    rmse = np.array([3.0, 1.5, 1.0, 1.25, 2.0])
    lo, hi, best = h_scale_band(h, rmse, 0.5)
    assert best == 4.0
    assert lo == pytest.approx(2.0)  # rmse at 2.0 equals the threshold exactly
    assert hi == pytest.approx(8.0 * 2.0 ** (1.0 / 3.0))  # one third of the way from 8 to 16 in log h
