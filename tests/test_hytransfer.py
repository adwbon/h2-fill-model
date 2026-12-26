"""HyTransfer 36 L inputs and the wall-temperature outputs (built-in property backend, for speed)."""
import numpy as np
import pandas as pd
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, simulate
from h2fill import hytransfer as hy


def test_interface_and_outer_temperatures_lie_between_their_neighbours():
    r = simulate(TankSpec(0.036), FillScenario(fill_time_s=300.0), props=AbelNoble(), h_scale=5.0)
    assert r.T_interface[0] == pytest.approx(293.15) and r.T_outer[0] == pytest.approx(293.15)
    assert r.T_gas[-1] > r.T_wall_in[-1] > r.T_interface[-1] > r.T_outer[-1] >= 293.1


def test_tank_matches_published_dimensions():
    t = hy.tank()
    assert t.D / 2 + t.liner_t == pytest.approx(0.135)
    assert 2 * (t.D / 2 + t.liner_t + t.comp_t) == pytest.approx(0.312)
    assert t.D == pytest.approx(0.2618, abs=0.002)  # Xie et al. 2024: 325 mm outer minus walls


def test_boundary_conditions_match_the_papers():
    assert hy.airliquide_inlet_C(367.8) == pytest.approx(hy.airliquide_inlet_C(367.9), abs=0.5)  # Eqs. 3 and 4 meet
    assert float(hy.airliquide_P_MPa(620)) == pytest.approx(71, abs=1.5)
    t, P = hy.jrc_history(2, "P_MPa")
    d = pd.read_csv(hy.DATA / "jrc_end_of_fill.csv")
    assert np.all(np.diff(P) > 0) and P[-1] == 82 and len(d) == 8
    assert (d.T_gas_max_C - d.T_gas_min_C)[d.well_mixed].max() < 5
