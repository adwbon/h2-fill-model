"""Heat-flow outputs with and without the optional boss (built-in property backend, for speed)."""
from dataclasses import replace

import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate

SC = FillScenario(fill_time_s=200.0, T_fuel=273.15)
T = TankSpec(0.036)


def run(tank):
    return simulate(tank, SC, props=AbelNoble(), h_scale=5.0)


def integral(q, t):
    return float(np.sum(0.5 * (q[1:] + q[:-1]) * np.diff(t)))


def test_boss_heat_flow_equals_the_heat_the_boss_stores():
    r = run(replace(T, area_in=T.area - 0.02, boss_area=0.02, boss_heat_capacity=2500.0))
    assert integral(r.Q_boss, r.t) == pytest.approx(2500.0 * (r.T_boss[-1] - r.T_boss[0]), rel=0.01)


def test_no_boss_means_no_boss_heat_and_a_hotter_gas():
    a = run(T)
    b = run(replace(T, area_in=T.area - 0.02, boss_area=0.02, boss_heat_capacity=2500.0))
    assert a.T_boss is None and not a.Q_boss.any()
    assert b.T_gas[-1] < a.T_gas[-1]
