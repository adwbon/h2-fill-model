"""Inlet speed and the 5 m/s mixing rule (built-in property backend, for speed)."""
import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill.mixing import inlet_speed, largest_mixed_injector

P, TF = AbelNoble(), 253.15
R = simulate(TankSpec(0.125), FillScenario(T_amb=293.15, T_fuel=TF, fill_time_s=300.0, t_after=60.0), props=P, h_scale=5.0)


def test_speed_follows_the_flow_and_the_injector_area():
    t, v3 = inlet_speed(R, TF, 0.003, P)
    _, v6 = inlet_speed(R, TF, 0.006, P)
    assert np.allclose(v3, 4 * v6)
    assert t[-1] <= R.t_fill_end  # the hold after the fill is left out
    i = len(t) // 2
    assert v3[i] * np.pi / 4 * 0.003 ** 2 * P.rho_PT(R.P[i], TF) == pytest.approx(R.mdot[i])


def test_largest_mixed_injector_sits_on_the_critical_speed():
    d = largest_mixed_injector(R, TF, P)
    assert inlet_speed(R, TF, d, P)[1][1:].min() == pytest.approx(5.0)
    assert largest_mixed_injector(R, TF, P, 7.0) < d < largest_mixed_injector(R, TF, P, 4.0)


def test_slower_fills_need_smaller_injectors():
    slow = simulate(TankSpec(0.125), FillScenario(T_amb=293.15, T_fuel=TF, fill_time_s=600.0), props=P, h_scale=5.0)
    assert largest_mixed_injector(slow, TF, P) < largest_mixed_injector(R, TF, P)


def test_variable_inlet_temperature_is_accepted():
    a = inlet_speed(R, TF, 0.004, P)[1]
    assert np.allclose(inlet_speed(R, lambda t: TF, 0.004, P)[1], a)
