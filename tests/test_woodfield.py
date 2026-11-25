"""Tests for the fill-hold phase, pressure-schedule input and the Woodfield et al. (2008) replication."""
import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill.woodfield import C0, effective_inlet_from_enthalpy, load_case, run_case

P = AbelNoble()


def test_hold_phase_conserves_mass_and_cools():
    tank = TankSpec(0.125)
    r = simulate(tank, FillScenario(t_after=300.0), props=P)
    fill = r.t <= r.t_fill_end
    assert np.allclose(r.m[~fill], r.m[fill][-1], rtol=1e-6)  # no flow after the fill
    assert r.T_gas[-1] < r.T_gas[fill][-1] - 2.0  # gas cools against the wall
    assert np.all(r.mdot[~fill] == 0.0)


def test_measured_pressure_schedule_is_followed():
    t = np.array([0.0, 60.0, 120.0, 200.0])
    Ppa = np.array([2e6, 20e6, 45e6, 70e6])
    r = simulate(TankSpec(0.125), FillScenario(p_schedule=(t, Ppa)), props=P)
    assert abs(np.interp(60.0, r.t, r.P) - 20e6) < 0.3e6
    assert abs(r.P[-1] - 70e6) < 0.2e6


def test_time_varying_inlet_temperature_is_used():
    t = np.array([0.0, 180.0])
    cold = simulate(TankSpec(0.125), FillScenario(T_fuel=(t, np.array([233.15, 233.15]))), props=P)
    warm = simulate(TankSpec(0.125), FillScenario(T_fuel=(t, np.array([293.15, 293.15]))), props=P)
    assert warm.T_gas_max > cold.T_gas_max + 10


def test_replicates_authors_model_vessel_A():
    """Our implementation of the authors' stated model, driven by their measured pressure and inlet
    temperature, should reproduce THEIR calculated gas-temperature curve (Fig. 5a) to a few kelvin."""
    cd = load_case("A_5min")
    r0 = run_case(cd, "measured", P)
    Tin = effective_inlet_from_enthalpy(cd, r0, P)
    r = run_case(cd, Tin, P)
    c = cd.calc[(cd.calc.t_s > cd.t_start + 15) & (cd.calc.t_s < cd.t_end + 100)]
    e = np.interp(c.t_s, r.t, r.T_gas - C0) - c.T_C.values
    assert np.sqrt(np.mean(e ** 2)) < 3.0
    assert abs(r.T_gas_max - C0 - cd.calc.T_C.max()) < 2.0


def test_woodfield_cases_load_sanely():
    for name, p_final in [("A_5min", 40.0), ("B_5min", 40.4), ("C_10min", 79.5)]:
        cd = load_case(name)
        assert abs(cd.p_sched[1][-1] / 1e6 - p_final) < 1.0
        assert cd.t_end > cd.t_start + 100
        assert -10 < cd.T0_K - C0 < 25
