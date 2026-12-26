"""Optional stop at a given state of charge (built-in property backend, for speed)."""
from dataclasses import replace

import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill.precool import required_fuel_temp

P, TANK = AbelNoble(), TankSpec(0.125)
COLD = FillScenario(T_amb=233.15, T_fuel=233.15, P0=20e6, fill_time_s=600.0)  # passes 100 % before 70 MPa


def test_cold_fill_stops_at_full_and_before_the_final_pressure():
    free, stop = (simulate(TANK, replace(COLD, soc_stop=s), props=P, h_scale=5.0) for s in (None, 1.0))
    assert free.soc > 1.0 and not free.stopped_at_soc and free.t_fill_end == 600.0
    assert stop.stopped_at_soc and stop.soc == pytest.approx(1.0, abs=1e-6)
    assert stop.t[-1] == stop.t_fill_end < 600.0 and stop.P[-1] < 70e6
    # up to the stop, both are the same fill
    assert stop.T_gas[-1] == pytest.approx(np.interp(stop.t_fill_end, free.t, free.T_gas), abs=0.02)


def test_stop_does_nothing_to_a_fill_that_never_gets_there():
    sc = FillScenario(T_amb=293.15, T_fuel=253.15)
    a, b = (simulate(TANK, replace(sc, soc_stop=s), props=P, h_scale=5.0) for s in (None, 1.0))
    assert not b.stopped_at_soc and b.t_fill_end == a.t_fill_end
    assert b.T_gas_max == pytest.approx(a.T_gas_max, abs=1e-6) and b.soc == pytest.approx(a.soc, abs=1e-9)


def test_hold_after_an_early_stop_keeps_the_mass():
    r = simulate(TANK, replace(COLD, soc_stop=1.0, t_after=120.0), props=P, h_scale=5.0)
    assert r.t[-1] == pytest.approx(r.t_fill_end + 120.0) and np.all(np.diff(r.t) > 0)
    hold = r.t > r.t_fill_end
    assert np.all(r.mdot[hold] == 0) and np.allclose(r.m[hold], r.m[hold][0])
    assert r.soc == pytest.approx(1.0, abs=1e-6)


def test_solver_reports_the_end_of_the_fill():
    out = required_fuel_temp(TANK, replace(COLD, soc_stop=1.0), P, h_scale=5.0)
    assert out["status"] == "none_needed" and out["stopped_at_soc"]
    assert out["P_end_MPa"] < 70 and out["t_end_s"] < 600


def test_a_tank_that_is_already_full_is_rejected():
    with pytest.raises(ValueError):
        simulate(TANK, replace(COLD, soc_stop=0.2), props=P, h_scale=5.0)
