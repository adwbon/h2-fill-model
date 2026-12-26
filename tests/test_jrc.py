"""Tests for the JRC Type IV validation inputs (built-in property backend, for speed)."""
import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill import jrc

P = AbelNoble()


def test_initial_temperature_can_differ_from_ambient():
    t = TankSpec(0.03)
    cold_start = simulate(t, FillScenario(T_amb=293.15, T_init=263.15, fill_time_s=200.0), props=P, h_scale=5.0)
    warm_start = simulate(t, FillScenario(T_amb=293.15, fill_time_s=200.0), props=P, h_scale=5.0)
    assert cold_start.T_gas[0] == pytest.approx(263.15)
    assert cold_start.T_wall_in[0] == pytest.approx(263.15)
    assert warm_start.T_gas[0] == pytest.approx(293.15)
    assert cold_start.T_gas_final < warm_start.T_gas_final


def test_jrc_tank_geometry_matches_the_published_dimensions():
    t = jrc.tank()
    assert t.D == pytest.approx(0.230, rel=1e-6)
    assert t.volume_m3 == pytest.approx(0.0289)
    assert (t.liner_t + t.comp_t) * 2 == pytest.approx(0.279 - 0.230)  # wall adds up to (OD - ID)
    external_length = t.lam * t.D + t.D + 2 * (t.liner_t + t.comp_t)
    assert external_length == pytest.approx(0.827, abs=0.01)  # published external length, bosses aside


def test_property_sets_are_the_cited_ones():
    m = jrc.tank("Molkov et al. 2019 (this tank)")
    assert (m.liner.k, m.liner.rho, m.liner.cp) == (0.385, 945.0, 1580.0)
    assert (m.comp.k, m.comp.rho, m.comp.cp) == (0.74, 1494.0, 1120.0)


def test_soc_to_final_temperature_round_trip():
    P_end, T = 70e6, 320.0
    soc = P.rho_PT(P_end, T) / jrc.RHO_SOC_REF
    assert jrc.final_T_from_soc(soc, P_end, P) == pytest.approx(T, abs=1e-3)


def test_precooled_data_load_and_derived_columns():
    d = jrc.load_precooled(P)
    assert len(d) == 6
    assert np.all(d.fill_time_s.between(200, 270))
    assert np.all(d.T_final_C > d.T_initial_C)  # fills heat the gas even with -30 C fuel
    r = jrc.load_repeat()
    assert r["T_final_C"] == (86.9, 2.9) and r["fill_time_s"][0] == 253


def test_boss_heat_sink_is_off_by_default_and_cools_when_on():
    from dataclasses import replace
    t = TankSpec(0.03)
    sc = FillScenario(fill_time_s=200.0)
    off = simulate(t, sc, props=P, h_scale=5.0)
    zero_cap = simulate(replace(t, boss_area=0.01), sc, props=P, h_scale=5.0)  # area without capacity: still off
    small = simulate(replace(t, boss_area=0.005, boss_heat_capacity=1000.0), sc, props=P, h_scale=5.0)
    large = simulate(replace(t, boss_area=0.005, boss_heat_capacity=5000.0), sc, props=P, h_scale=5.0)
    assert zero_cap.T_gas_final == pytest.approx(off.T_gas_final, abs=1e-6)
    assert large.T_gas_final < small.T_gas_final < off.T_gas_final
    # the boss absorbs heat, so the tank holds more gas at the same end pressure
    assert large.m_final > off.m_final


def test_transient_data_and_scenarios_are_consistent():
    a, b = jrc.load_transient("A"), jrc.load_transient("B")
    assert len(b) == 14  # diamond markers in the source figure
    assert a.T_gas_C.iloc[-1] == pytest.approx(89.8, abs=0.5) and b.T_gas_C.iloc[-1] == pytest.approx(97.0, abs=0.7)
    for d in (a, b):
        assert np.all(np.diff(d.t_s) > 0) and np.all(np.diff(d.T_gas_C) > -0.3) and d.notna().all().all()
    t, p = jrc.scenario_fill_A().p_schedule
    assert p[0] == 2e6 and 76e6 < p[-1] < 79e6 and np.all(np.diff(p) >= 0)


def test_equilibrium_fills_start_uniform_and_generic_wall_is_within_published_range():
    import pandas as pd
    d = jrc.load_equilibrium()
    assert len(d) == 10
    sc = jrc.scenario_equilibrium(d.iloc[0], fillA_shape=True)
    assert sc.T_init is None and sc.T_amb == pytest.approx(293.15)
    assert sc.p_schedule[0][-1] == pytest.approx(270.0) and sc.p_schedule[1][-1] == pytest.approx(77e6)
    w = pd.read_csv(jrc.DATA.parent / "type_iv_dimensions.csv")
    t = TankSpec(0.125)
    assert w.liner_mm.min() <= t.liner_t * 1e3 <= w.liner_mm.max()
    r = w.composite_mm / w.inner_diameter_mm
    assert r.min() <= t.comp_t_over_D <= r.max()
