"""Physics sanity checks. Run with:  pytest -q"""
import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate, get_props


def test_abel_noble_density_70mpa_15c():
    rho = AbelNoble().rho_PT(70e6, 288.15)
    assert 39.5 < rho < 41.0  # NIST-grade value is ~40.2 kg/m3


def test_coolprop_crosscheck():
    pytest.importorskip("CoolProp")
    cp, an = get_props("coolprop"), AbelNoble()
    for P, T in [(2e6, 293.15), (35e6, 320.0), (70e6, 288.15), (70e6, 358.15)]:
        assert abs(an.rho_PT(P, T) / cp.rho_PT(P, T) - 1) < 0.03


def test_pressure_ramp_is_followed():
    tank, sc = TankSpec(0.125), FillScenario()
    r = simulate(tank, sc, props=AbelNoble())
    assert abs(r.P[-1] - sc.P_final) / sc.P_final < 1e-3
    assert np.all(np.diff(r.P) > 0)


def test_mass_matches_eos_at_end():
    tank, sc = TankSpec(0.125), FillScenario()
    p = AbelNoble()
    r = simulate(tank, sc, props=p)
    m_eos = p.rho_PT(r.P[-1], r.T_gas[-1]) * tank.volume_m3
    assert abs(r.m_final / m_eos - 1) < 1e-3


def test_adiabatic_limit_is_hotter():
    tank, sc = TankSpec(0.125), FillScenario()
    p = AbelNoble()
    base = simulate(tank, sc, props=p)
    adi = simulate(tank, sc, props=p, h_scale=1e-4)
    assert adi.T_gas_max > base.T_gas_max + 5


def test_colder_fuel_means_cooler_gas_and_higher_soc():
    tank, p = TankSpec(0.125), AbelNoble()
    warm = simulate(tank, FillScenario(T_fuel=273.15), props=p)
    cold = simulate(tank, FillScenario(T_fuel=233.15), props=p)
    assert cold.T_gas_max < warm.T_gas_max
    assert cold.soc > warm.soc
