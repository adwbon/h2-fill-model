"""Optional separate dome wall (built-in property backend, for speed)."""
from dataclasses import replace

import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill.tank import _Wall

SC = FillScenario(fill_time_s=200.0, T_fuel=273.15)
T = TankSpec(0.036)


def end(tank, **kw):
    return simulate(tank, SC, props=AbelNoble(), h_scale=5.0, **kw).T_gas[-1]


def test_wall_heat_capacity_matches_the_geometry():
    r0, r2 = T.D / 2, T.D / 2 + T.liner_t + T.comp_t
    dome = _Wall(T, 8.0, "sphere", T.dome_area, T.liner_t, T.comp_t, 3, 12)
    r1 = r0 + T.liner_t
    exact = 4 / 3 * np.pi * ((r1 ** 3 - r0 ** 3) * T.liner.rho * T.liner.cp + (r2 ** 3 - r1 ** 3) * T.comp.rho * T.comp.cp)
    assert dome.C.sum() == pytest.approx(exact)
    assert T.dome_area < T.area


def test_sphere_conduction_matches_the_steady_solution():
    w = _Wall(T, 8.0, "sphere", T.dome_area, T.liner_t, T.comp_t, 3, 12)
    R = w.R_in_half.sum() + w.R_out_half.sum()
    a, b, c = T.D / 2, T.D / 2 + T.liner_t, T.D / 2 + T.liner_t + T.comp_t
    assert R == pytest.approx(((1 / a - 1 / b) / T.liner.k + (1 / b - 1 / c) / T.comp.k) / (4 * np.pi))


def test_heat_leaving_the_gas_is_stored_or_lost():
    for shape in ("planar", "cylinder", "sphere"):
        w = _Wall(T, 8.0, shape, 0.2, T.liner_t, T.comp_t, 3, 12)
        Tw = np.linspace(340.0, 300.0, w.N)
        Q, dT = w.rates(360.0, 400.0, Tw, 293.15)
        assert Q == pytest.approx((w.C * dT).sum() + (Tw[-1] - 293.15) * w.const[2])


def test_thicker_domes_cool_the_gas_and_equal_ones_barely_matter():
    fine = dict(n_liner=6, n_comp=24)  # on the default 12-node grid, 100 mm of composite is resolved too coarsely
    base, same = end(T, **fine), end(replace(T, dome_comp_t=T.comp_t), **fine)
    assert abs(same - base) < 1.0
    assert end(replace(T, dome_comp_t=0.1), **fine) <= same + 0.01


def test_dome_wall_needs_the_hemisphere_geometry():
    with pytest.raises(ValueError):
        end(replace(T, planar=True, dome_comp_t=0.03))
