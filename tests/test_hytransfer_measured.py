"""Measured properties of the HyTransfer 36 L tank and the injector convection option (built-in backend, for speed)."""
import numpy as np
import pytest

from h2fill import AbelNoble, simulate
from h2fill import hytransfer as hy


def test_measured_layers_reproduce_the_table():
    liner, comp = hy.measured_layers()
    assert liner.cp * float(liner.cp_factor(80 + hy.C0)) == pytest.approx(2660)
    assert liner.k * float(liner.k_factor(100 + hy.C0)) == pytest.approx(0.29)
    assert comp.cp * float(comp.cp_factor(60 + hy.C0)) == pytest.approx(1069)
    assert comp.k * float(comp.k_factor(23 + hy.C0)) == pytest.approx(0.53)


def test_measured_geometry_matches_the_published_outside_diameter():
    t = hy.measured_tank()
    assert t.D == pytest.approx(0.270)
    assert t.D + 2 * (t.liner_t + t.comp_t) == pytest.approx(0.325, abs=0.002)


def test_boss_replaces_five_percent_of_the_surface():
    t, b = hy.measured_tank(), hy.measured_tank(2000.0)
    assert b.boss_area == pytest.approx(0.05 * t.area) and b.boss_area + b.area == pytest.approx(t.area)


def test_injector_correlation_is_solved_consistently_with_the_flow():
    r = simulate(hy.measured_tank(2000.0), hy.scenario_fig8a(), props=AbelNoble(), h_scale=1.0, h_model="injector")
    i = int(np.searchsorted(r.t, 100.0))
    tr = AbelNoble().transport(r.T_gas[i], r.m[i] / 0.037, r.P[i])
    h = 0.17 * (4 * r.mdot[i] / (np.pi * tr["mu"] * 0.003)) ** 0.67 * tr["k"] / 0.270
    assert r.h_conv[i] == pytest.approx(h, rel=1e-6)
    fill_s = hy.FIG8A_END_S - hy.FIG8A_START_S
    assert (r.m_final - r.m[0]) / fill_s == pytest.approx(0.008, rel=0.05)  # the paper's 8 g/s average


def test_fig8a_data_are_complete():
    d = hy.fig8a()
    assert len(d) > 90 and d.T_gas_C.max() == pytest.approx(77.7, abs=0.5)
    assert (d.T_gas_C[d.t_s > 20] > d.T_interface_C[d.t_s > 20]).all()
