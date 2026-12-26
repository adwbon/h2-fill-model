"""HyTransfer 40 L Type III tank: inputs, pressure start-up and the energy balance (built-in backend, for speed)."""
import numpy as np
import pytest

from h2fill import AbelNoble, simulate
from h2fill import type3_40l as t3


def test_geometry_reproduces_the_published_mass_and_the_other_bore_does_not():
    t = t3.tank()
    assert t.D + 2 * (t.liner_t + t.comp_t) == pytest.approx(0.329)
    assert t3.wall_mass(t) == pytest.approx(t3.VESSEL_MASS_KG, abs=1.0)
    assert t3.wall_mass(t3.tank(D=0.290, liner_t=0.004, comp_t=0.015)) < 25


def test_digitized_data_match_the_published_end_values():
    for f, end in (("EXP01", (60.38, 55.42, 21.49)), ("EXP02", (62.56, 58.20, 23.90))):
        d = t3.measured(f)
        assert len(d) == 20
        assert d.iloc[-1][["T_gas_TT3_C", "T_interface_TC7_C", "T_outer_EWT2_C"]].tolist() == pytest.approx(end, abs=0.5)


def test_start_up_pressure_is_smooth_and_joins_the_inlet_curve():
    t, P = t3.tank_pressure("EXP01")
    assert P[0] == 2e6 and np.all(np.diff(P) >= 0) and P[-1] == pytest.approx(81.5e6, rel=0.01)
    assert t[1] == t3.BRIDGE_S and P[1] == pytest.approx(9.8e6, rel=0.05)


def test_energy_balance_closes_on_a_simulated_fill():
    """Fed with the model's own temperatures, in which nothing is missing, the balance must find nothing missing."""
    props, tank, sc = AbelNoble(), t3.tank(), t3.scenario("EXP01")
    r = simulate(tank, sc, props=props, h_scale=5.0)
    b = t3.energy_balance(tank, props, r.t, r.P, r.T_gas, np.interp(r.t, *sc.T_fuel), r.T_interface, sc.T_amb)
    assert abs(b["missing"][-1]) < 0.02 * b["left_gas"][-1]
