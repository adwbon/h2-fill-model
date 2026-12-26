"""Temperature-dependent wall option (built-in property backend, for speed)."""
from dataclasses import replace

import numpy as np
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill.tank import Layer
from h2fill.wallprops import C0, T_ANCHOR, polyethylene_cp, temperature_dependent

SC = FillScenario(fill_time_s=200.0, T_fuel=273.15)


def run(tank, **kw):
    return simulate(tank, SC, props=AbelNoble(), h_scale=5.0, **kw)


def test_multipliers_are_one_at_the_anchor_and_match_the_sources():
    t = temperature_dependent(TankSpec(0.036))
    for f in (t.liner.k_factor, t.liner.cp_factor, t.comp.k_factor, t.comp.cp_factor):
        assert float(f(T_ANCHOR)) == pytest.approx(1.0)
    assert float(t.comp.cp_factor(175 + C0)) == pytest.approx(1.4096 / 0.9417)
    assert float(polyethylene_cp()(301.15)) == pytest.approx(25.98 / 14.027e-3)


def test_unit_multipliers_reproduce_the_constant_property_model():
    one = lambda T: np.ones_like(T)  # noqa: E731
    base = TankSpec(0.036)
    t = replace(base, liner=replace(base.liner, k_factor=one, cp_factor=one), comp=replace(base.comp, k_factor=one, cp_factor=one))
    a, b = run(base), run(t)
    assert b.T_gas[-1] == pytest.approx(a.T_gas[-1], abs=0.02)
    assert b.T_interface[-1] == pytest.approx(a.T_interface[-1], abs=0.02)
    assert b.T_outer[-1] == pytest.approx(a.T_outer[-1], abs=0.02)


def test_constant_multipliers_equal_scaled_constants():
    """k x 1.3 and cp x 1.2 through the variable path must equal a wall built with those constants."""
    base = TankSpec(0.036)
    scaled = lambda s: (lambda T: np.full_like(T, s))  # noqa: E731
    L, W = base.liner, base.comp
    v = replace(base, liner=replace(L, k_factor=scaled(1.3), cp_factor=scaled(1.2)), comp=replace(W, k_factor=scaled(1.3), cp_factor=scaled(1.2)))
    c = replace(base, liner=Layer(1.3 * L.k, L.rho, 1.2 * L.cp), comp=Layer(1.3 * W.k, W.rho, 1.2 * W.cp))
    a, b = run(v), run(c)
    for q in ("T_gas", "T_wall_in", "T_interface", "T_outer"):
        assert getattr(a, q)[-1] == pytest.approx(getattr(b, q)[-1], abs=0.02)


def test_heat_capacity_that_rises_with_temperature_cools_the_gas():
    base = TankSpec(0.036)
    assert run(temperature_dependent(base, liner_k=False, comp_k=False)).T_gas[-1] < run(base).T_gas[-1]
