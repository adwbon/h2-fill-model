"""Large tanks: rated pressures other than 70 MPa, vessel geometry, the measured fills, and the shortest-fill solver."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from h2fill import AbelNoble, FillScenario, TankSpec, complete_fill, complete_fill_at_flow, get_props, large, simulate

ROOT = Path(__file__).resolve().parents[1]
P = AbelNoble()


def test_full_means_the_vessels_own_rated_pressure():
    sc = complete_fill(293.15, 2e6, 7200.0, T_limit=355.15, p_nwp=25e6, T_fuel=293.15)
    r = simulate(large.TRAILER[2].tank(), sc, props=P, h_model="large_tank", d_inj=0.005)
    assert sc.P_final == pytest.approx(1.25 * 25e6) and np.interp(7200.0, r.t, r.P) == pytest.approx(25e6, rel=1e-3)
    assert r.stopped_at_soc and r.m[-1] / large.TRAILER[2].volume_m3 == pytest.approx(P.rho_PT(25e6, 288.15), rel=1e-5)
    with pytest.raises(ValueError):
        complete_fill(293.15, 30e6, 7200.0, p_nwp=25e6)


def test_rated_pressure_does_not_change_vehicle_fills():
    a, b = (simulate(TankSpec(0.125), s, props=P, h_scale=5.0) for s in (FillScenario(), FillScenario(p_nwp=70e6)))
    assert a.soc == b.soc and np.array_equal(a.T_gas, b.T_gas)


@pytest.mark.parametrize("v", [large.FERRY, large.TYPE3_322, *large.TRAILER], ids=lambda v: v.name)
def test_vessel_geometry_matches_what_is_published(v):
    t = v.tank()
    wall = t.liner_t + t.comp_t
    assert t.D + 2 * wall == pytest.approx(v.outside_d, abs=1e-6)
    length = (t.lam + 1.0) * t.D + 2 * wall  # without end fittings
    assert 0.94 * v.length_m < length < v.length_m
    if v.weight_kg and v.kind == 4:
        L, r = t.lam * t.D, t.D / 2
        shell = lambda a, b: np.pi * (b * b - a * a) * L + 4 / 3 * np.pi * (b ** 3 - a ** 3)  # noqa: E731
        kg = t.liner.rho * shell(r, r + t.liner_t) + t.comp.rho * shell(r + t.liner_t, r + wall)
        assert kg == pytest.approx(v.weight_kg, rel=1e-6)


def test_digitized_fills_match_the_values_stated_in_the_papers():
    d = pd.read_csv(large.DATA / "ferry_1544L_fills.csv").groupby("experiment")
    first, last = d.first(), d.last()
    assert first.T_gas_mean_C.tolist() == pytest.approx([24.5, 11.5, 38.7, 41, 37], abs=0.5)
    assert last.loc[2, "T_gas_mean_C"] == pytest.approx(76.2, abs=0.3) and last.loc[5, "T_gas_mean_C"] == pytest.approx(75, abs=0.5)
    assert last.loc[1, "P_barg"] == pytest.approx(300.1, abs=1.5) and last.loc[2, "P_barg"] == pytest.approx(299.4, abs=1.5)
    c = pd.read_csv(large.DATA / "carrere_531L_fill.csv")
    assert np.interp(250, c.t_s, c.T_inlet_C) == pytest.approx(0, abs=1.5)  # "about 250 s to reach 0 C"


def test_fill_level_matches_the_published_one():
    """State of charge at the end depends on pressure, volume and temperature together, so it checks the digitized data."""
    p = get_props()
    if "CoolProp" not in p.name:
        pytest.skip("needs CoolProp")
    for e, soc in ((1, 1.0), (2, 1.0), (3, 0.52), (4, 0.67), (5, 1.0), (6, 1.0), (7, 1.0), (8, 1.0), (9, 1.0), (10, 1.0)):
        sc, _ = large.ferry_fill(e)
        assert simulate(large.FERRY.tank(), sc, props=p, h_model="large_tank", d_inj=0.005).soc == pytest.approx(soc, abs=0.02)


def test_saved_validation_says_which_way_the_model_errs():
    v = pd.read_csv(ROOT / "results" / "large_tank_validation.csv").pivot(index="fill", columns="convection", values="err_end_K")
    assert v["usual calibration"].between(-7, -1.75).all()  # too cold on every large-tank fill
    assert v["large-tank correlation"].abs().max() < 3


def test_shortest_fill_ends_full_at_the_limit():
    v = large.TRAILER[2]
    kw = dict(h_scale=5.0)
    r = large.shortest_fill(v, 40, 40, P, **kw)
    assert r["status"] == "ok" and r["T_gas_max_C"] == pytest.approx(v.T_limit_C, abs=0.1) and r["soc"] == pytest.approx(1.0, abs=1e-6)
    assert large.shortest_fill(v, 40, 0, P, **kw)["fill_h"] < r["fill_h"]  # chilled supply is faster
    assert large.shortest_fill(v, 0, 0, P, hours=(1.0, 48.0), **kw)["status"] == "any_speed"
    assert large.shortest_fill(replace(v, T_limit_C=41.0), 40, 40, P, hours=(0.25, 1.0), **kw)["status"] == "never"


def test_constant_flow_fill():
    tank, sc = TankSpec(0.125), complete_fill_at_flow(293.15, 2e6, 0.02, T_fuel=233.15)
    r = simulate(tank, sc, props=P, h_scale=5.0)
    assert r.stopped_at_soc and np.allclose(r.mdot, 0.02) and r.m[-1] - r.m[0] == pytest.approx(0.02 * r.t_fill_end, rel=1e-6)
    same = simulate(tank, FillScenario(T_fuel=233.15, p_schedule=(r.t, r.P)), props=P, h_scale=5.0)  # replaying the pressure gives the flow back
    assert same.T_gas[-1] == pytest.approx(r.T_gas[-1], abs=0.1) and same.m[-1] == pytest.approx(r.m[-1], rel=1e-3)
    to_70 = simulate(tank, FillScenario(T_fuel=233.15, mdot=0.02), props=P, h_scale=5.0)
    assert to_70.P[-1] == pytest.approx(70e6, rel=1e-6) and not to_70.stopped_at_soc
    with pytest.raises(ValueError):
        complete_fill_at_flow(293.15, 2e6, 0.0)


# --------------------------------------------------------------------------- types 3 and 4, 244 to 350 L
def test_walls_match_the_published_heat_capacities_and_weights():
    for t, liner_J_K, comp_J_K, kg, length in ((large.tank_type3(), 40e3, 107e3, 140.0, 3.165), (large.tank_244(), 37e3, 169e3, 188.0, 2.154)):
        L, r, w = t.lam * t.D, t.D / 2, t.liner_t + t.comp_t
        shell = lambda a, b: np.pi * (b * b - a * a) * L + 4 / 3 * np.pi * (b ** 3 - a ** 3)  # noqa: E731
        m = t.liner.rho * shell(r, r + t.liner_t), t.comp.rho * shell(r + t.liner_t, r + w)
        assert (m[0] * t.liner.cp, m[1] * t.comp.cp) == pytest.approx((liner_J_K, comp_J_K), rel=1e-6)
        assert 0.85 * kg < sum(m) <= 1.01 * kg  # neither input: what is missing is end fittings
        assert 0.84 * length < L + t.D + 2 * w < length  # the 244 L tank is 15 % short, see the next test
    assert large.tank_type3(0.320, 0.417).D + 2 * (large.tank_type3().liner_t + large.tank_type3().comp_t) == pytest.approx(0.417)


def test_narrower_244_L_tank_has_the_published_length():
    a, b = large.tank_244(), large.tank_244(bore=0.400)
    assert b.D == 0.400 and (b.lam + 1) * b.D + 2 * (b.liner_t + b.comp_t) == pytest.approx(2.154, abs=0.01)
    cap = lambda t: t.comp.rho * t.comp.cp * ((np.pi / 4 * (((d := t.D + 2 * t.liner_t) + 2 * t.comp_t) ** 2 - d * d)) * t.lam * t.D + np.pi / 6 * ((d + 2 * t.comp_t) ** 3 - d ** 3))  # noqa: E731
    assert cap(a) == pytest.approx(169e3, rel=1e-6) and cap(b) == pytest.approx(169e3, rel=1e-6)
    s = pd.read_csv(ROOT / "results" / "tank_type_sensitivity.csv")
    assert s[s.case.str.startswith("400 mm bore")].err_end_K.abs().max() < 2


@pytest.mark.parametrize("key", large.ZBT, ids=lambda k: f"{k[0]}-{k[1]}")
def test_zbt_histories_are_usable(key):
    sc, t, T = large.zbt_fill(*key)
    assert np.all(np.diff(sc.p_schedule[0]) > 0) and np.all(np.diff(sc.p_schedule[1]) > 0) and np.all(np.diff(t) > 0) and np.all(np.diff(sc.T_fuel[0]) > 0)
    assert T[0] == pytest.approx(sc.T_init - 273.15) and t[-1] <= sc.p_schedule[0][-1] + 1


def test_temperature_from_hydrogen_added():
    """The mass, pressure and volume of the 320 L fills give a mean temperature near the two sensor readings."""
    p = get_props()
    if "CoolProp" not in p.name:
        pytest.skip("needs CoolProp")
    k = pd.read_csv(large.DATA / "klopcic_320L_type3.csv")
    T = np.array([large.hycenta_fill(r, p)[1] for r in k.itertuples()])
    assert np.abs(T - k.T_back_C).max() < 10
    r = next(k.itertuples())
    assert large.hycenta_fill(r, p, mass_error_kg=0.1)[1] < T[0] < large.hycenta_fill(r, p, expansion=0.02)[1]


def test_saved_type_3_and_4_results():
    v = pd.read_csv(ROOT / "results" / "tank_type_validation.csv")
    u, c = (v[v.case == n].set_index(["tank", "fill"]).err_end_K for n in ("usual calibration", "large-tank correlation"))
    for tank in ("322 L", "244 L"):
        assert u[tank].abs().max() < 2 and (c[tank] > 3).all()
    k = pd.read_csv(ROOT / "results" / "tank_type_320L_fills.csv")
    late = k[k.fill > 3]
    assert late.err_K.mean() == pytest.approx(1.3, abs=0.1) and k[k.fill <= 3].err_K.mean() == pytest.approx(6.4, abs=0.1)
    assert late.err_inlet_target_K.mean() == pytest.approx(-2.7, abs=0.1) and late.err_inlet_slow_K.mean() == pytest.approx(3.7, abs=0.1)
    h = pd.read_csv(ROOT / "results" / "tank_type_hottest_sensor.csv")
    assert h[h.model_minus_hottest_K > 0].test.tolist() == [8]  # one fill reads above even the hottest sensor


# --------------------------------------------------------------------------- size or fill time
def test_added_ferry_fills_match_the_report():
    d = pd.read_csv(large.DATA / "ferry_1544L_more_fills.csv").groupby("test").last()
    for test, T, P in ((5, 73.5, None), (6, 76.2, 299.4), (7, 77.0, 300.1), (8, 76.0, 299.2), (9, 67.0, 291.2), (10, 77.0, 300.1), (11, 49.5, 272.8)):
        assert d.T_gas_mean_C[test] == pytest.approx(T, abs=1.3 if test == 10 else 0.4)  # the report rounds test 10; the paper's figure gives 78.1
        assert P is None or d.P_barg[test] == pytest.approx(P, abs=3 if test == 11 else 1)
    first = pd.read_csv(large.DATA / "ferry_1544L_fills.csv").groupby("experiment").last()
    assert d.T_gas_mean_C[6] == pytest.approx(first.T_gas_mean_C[2], abs=0.3) and d.T_gas_mean_C[10] == pytest.approx(first.T_gas_mean_C[1], abs=0.3)


@pytest.mark.parametrize("fill", ["A", "B"])
def test_fast_531_fills_are_usable(fill):
    sc, d = large.fast_fill_531(fill)
    assert np.all(np.diff(sc.p_schedule[1]) > 0) and 1600 < d.t_s.iloc[-1] < 1700 and sc.T_amb == sc.T_init


def test_slower_fills_of_the_same_tank_do_not_read_colder():
    d = pd.read_csv(ROOT / "results" / "size_or_time.csv").query("case == 'usual calibration'").set_index("fill")
    e, t = d.err_end_K, d.fill_min
    assert t["531 L, fill 1"] > 3.5 * t["531 L, fill 2"] and abs(e["531 L, fill 1"] - e[["531 L, fill 2", "531 L, fill 3"]].mean()) < 0.5
    usual = [f"1544 L, fill {n}" for n in (1, 5, 6, 7, 8)]
    assert t["1544 L, fill 10"] > 2 * t[usual].max() and abs(e["1544 L, fill 10"] - e[usual].mean()) < 2
    s = pd.read_csv(ROOT / "results" / "size_or_time_slow_fill.csv").set_index(["fill", "case"]).err_end_K["1544 L, fill 10"]
    assert (s - e[usual].mean()).min() > -2  # nor clearly colder with other heat loss or ambient temperature
    assert e[d.volume_L > 500].max() < -1.5 < e[d.volume_L < 400].min()  # both large tanks read cold, the others do not


def test_closed_tank_keeps_its_mass():
    h = pd.read_csv(ROOT / "results" / "size_or_time_hold.csv")
    assert (h.relative_to_end - 1).abs().max() < 0.005 and h.T_sensors_too_hot_K.max() < 1.7


def test_smaller_tank_does_not_turn_cold_when_filled_slowly():
    z = pd.read_csv(ROOT / "results" / "size_or_time_244L.csv").pivot(index="case", columns="fill_min", values="err_if_mean_is_hottest_K")
    assert (z[27.32] - z[5.67] > 3).all()
