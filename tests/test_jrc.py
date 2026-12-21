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
