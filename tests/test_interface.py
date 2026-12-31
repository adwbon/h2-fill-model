"""The web app: same numbers as the published results, readable errors, and exports that can be read back."""
import io
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from h2fill import large
from h2fill.interface import (
    ALUMINIUM_WALL, CAVEATS, CAVEATS_LARGE, CUSTOM, LARGE, STEEL_WALL, TESTED, TESTED_LARGE, TESTED_TYPE3, VEHICLE, VESSELS, WALLS, Inputs, outside_tests, problems, run, with_type)
from h2fill.tank import HDPE_LINER, CFRP_RADIAL

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("CoolProp")


@pytest.fixture(scope="module")
def eight():
    return run(Inputs(n_tanks=8))


@pytest.mark.parametrize("n", [1, 8])
def test_matches_the_published_geometry_study(n, eight):
    g = pd.read_csv(ROOT / "results" / "geometry_study.csv")
    g = g[(g.series == "N tanks, wall thickness ~ D") & (g.n_tanks == n)].iloc[0]
    r = (eight if n == 8 else run(Inputs())).results
    assert r["peak_gas_C"] == pytest.approx(g.T_gas_max_C, abs=0.01)
    assert r["state_of_charge_pct"] == pytest.approx(100 * g.SOC, abs=0.01)
    assert r["end_pressure_MPa"] == pytest.approx(g.P_end_MPa, abs=0.01) and r["fill_duration_s"] == pytest.approx(g.t_end_s, abs=0.1)
    assert r["peak_flow_g_per_s"] == pytest.approx(g.mdot_peak_total_gps, rel=1e-3)
    assert r["warmest_fuel_C"] == pytest.approx(g.T_fuel_max_for_85C_C, abs=0.1)


def test_matches_the_published_injector_sizes(eight):
    h = pd.read_csv(ROOT / "results" / "hot_spot_tank_count.csv")
    row = h[(h.n_tanks == 8) & (h.fill_s == 180)].iloc[0]
    assert eight.results["largest_mixed_injector_mm"] == pytest.approx(row.d_max_5mps_mm, abs=0.02)


def test_matches_the_published_map():
    m = pd.read_csv(ROOT / "results" / "precooling_map.csv").set_index(["amb_C", "P0_MPa", "fill_s"])
    assert (m.soc > 1 - 1e-6).all() and (m[m.status == "ok"].T_gas_max_C - 85).abs().max() < 0.05
    for amb, p0, ft in ((50, 2, 120), (20, 20, 300), (-10, 5, 180)):
        r = run(Inputs(ambient_C=amb, start_MPa=p0, fill_time_s=ft)).results
        assert r["warmest_fuel_status"] == m.loc[(amb, p0, ft), "status"]
        assert r["warmest_fuel_C"] == pytest.approx(m.loc[(amb, p0, ft), "T_fuel_max_C"], abs=0.1)


def test_exports_can_be_read_back(eight):
    d = pd.read_csv(io.BytesIO(eight.csv()))
    assert list(d.columns) == list(eight.series.columns)
    assert d.gas_C.max() == pytest.approx(eight.results["peak_gas_C"], abs=0.01)
    assert d.hydrogen_total_kg.iloc[-1] - d.hydrogen_total_kg.iloc[0] == pytest.approx(eight.results["hydrogen_added_kg"], abs=1e-3)
    saved = json.loads(eight.json())
    assert Inputs(**saved["inputs"]) == eight.inputs
    assert saved["caveats"] and saved["model"]["h_scale"] and saved["outside_tested_range"]
    assert eight.png().startswith(b"\x89PNG")


def test_own_wall_values_give_the_same_answer_as_the_same_cited_ones():
    layers = {k: tuple(getattr(x, a) for a in ("k", "rho", "cp")) for k, x in (("custom_liner", HDPE_LINER), ("custom_composite", CFRP_RADIAL))}
    i = Inputs(wall=CUSTOM, **layers)
    assert run(i).results["peak_gas_C"] == pytest.approx(run(Inputs()).results["peak_gas_C"], abs=1e-6)
    saved = json.loads(run(i).json())["inputs"]
    assert run(Inputs(**saved)).results["peak_gas_C"] == pytest.approx(run(i).results["peak_gas_C"], abs=1e-6)


def test_every_wall_runs():
    peaks = {w: run(Inputs(wall=w)).results["peak_gas_C"] for w in WALLS}
    assert len(set(peaks.values())) == len(WALLS)


def test_bad_inputs_are_explained():
    ok = Inputs()
    assert problems(ok) == []
    for bad, word in ((dict(final_MPa=1.0, stop_when_full=False), "higher"), (dict(start_MPa=75.0), "below 70 MPa"), (dict(start_MPa=69.0, start_C=0.0), "already full"), (dict(start_C=90.0), "starts at"),
                      (dict(wall=CUSTOM), "both wall layers"), (dict(fill_time_s=0.0), "above zero"), (dict(n_tanks=30), "at least 5 L")):
        i = replace(ok, **bad)
        assert word in " ".join(problems(i))
        with pytest.raises(ValueError, match=word):
            run(i)


def test_a_stalled_run_is_stopped():
    with pytest.raises(RuntimeError, match="stopped after"):
        run(Inputs(), time_limit_s=0.0)


def test_inputs_beyond_the_tests_are_named():
    assert outside_tests(Inputs(), 82.0) == [] and outside_tests(Inputs(), 12.0) == []  # stopping early is not a new regime
    assert len(outside_tests(Inputs(n_tanks=8, fuel_C=-50.0, fill_time_s=60.0, start_C=60.0), 87.5)) == len(TESTED)


def test_tested_ranges_match_the_data():
    data = ROOT / "data"
    eq = pd.read_csv(data / "jrc_type4_29L" / "equilibrium_fills.csv")
    cold = pd.read_csv(data / "jrc_type4_29L" / "precooled_fills.csv")
    p36 = pd.read_csv(data / "hytransfer_36L" / "jrc_histories.csv").query("quantity == 'P_MPa'")
    w = pd.read_csv(ROOT / "results" / "validation_woodfield.csv")
    assert TESTED["tank_L"] == (29.0, large.tank_type3().volume_m3 * 1e3) and w.volume_L.max() < 322
    assert TESTED["fuel_C"][0] == min(eq.T_delivery_C.min(), cold.T_precool_C.min())
    assert TESTED["fuel_C"][1] == pytest.approx(w.T_inlet_C.max(), abs=0.5)
    assert TESTED["start_C"] == (cold.T_initial_C.min(), eq.T_initial_C.max())
    assert TESTED["final_MPa"] == (pytest.approx(w.p_final_MPa.min(), abs=0.1), p36.value.max())
    assert TESTED["fill_s"][1] == pytest.approx(w.fill_time_s.max(), abs=1)
    assert TESTED["fill_s"][0] == pytest.approx(p36[p36.flow_gps == 8].t_s.max(), abs=10)


@pytest.mark.parametrize("given, ended_by", [(dict(), "full"), (dict(fuel_C=20.0), "temperature"), (dict(n_tanks=8, fuel_C=20.0), "temperature"),
                                             (dict(n_tanks=8, ambient_C=-30.0, fill_time_s=900.0), "full")])
def test_a_fill_ends_at_the_first_limit_it_reaches(given, ended_by):
    r = run(Inputs(**given))
    v, s = r.results, r.series
    assert v["ended_by"] == ended_by
    assert s.gas_C.max() <= 85.0 + 1e-6 and s.state_of_charge_pct.max() <= 100.0 + 1e-6 and s.pressure_MPa.max() <= 87.5 + 1e-3
    assert (v["peak_gas_C"] if ended_by == "temperature" else v["state_of_charge_pct"]) == pytest.approx({"temperature": 85.0, "full": 100.0}[ended_by], abs=1e-4)
    rate = (s.pressure_MPa.iloc[-1] - s.pressure_MPa.iloc[0]) / s.time_s.iloc[-1] * 60
    assert rate == pytest.approx(r.inputs.ramp_MPa_per_min, rel=1e-3)  # the ramp does not change after 70 MPa


def test_warmest_fuel_just_fills_the_tank():
    warmest = run(Inputs()).results["warmest_fuel_C"]
    assert run(Inputs(fuel_C=warmest - 0.2)).results["ended_by"] == "full"
    assert run(Inputs(fuel_C=warmest + 0.2)).results["ended_by"] == "temperature"


def test_the_pressure_limit_is_only_a_backstop():
    """A full tank at 85 C is just under 87.5 MPa, so one of the other two limits always comes first."""
    from h2fill import get_props
    p = get_props()
    assert 87.0e6 < p.P(358.15, p.rho_PT(70e6, 288.15)) < 87.5e6


def test_without_the_stop_a_cold_slow_fill_overfills():
    over = run(Inputs(n_tanks=8, ambient_C=-30.0, fill_time_s=900.0, stop_when_full=False)).results
    assert over["state_of_charge_pct"] > 100 and over["ended_by"] == "pressure"


def no_fuel_is_cold_enough(*args, **kw):
    """Hardly reachable with real inputs, because the search goes down to -70 C, so it is faked here."""
    return dict(T_fuel_max_C=float("nan"), status="infeasible")


def test_infeasible_fill_saves_as_valid_json(monkeypatch):
    monkeypatch.setattr("h2fill.interface.required_fuel_temp", no_fuel_is_cold_enough)
    assert json.loads(run(Inputs()).json())["results"]["warmest_fuel_C"] is None


# --------------------------------------------------------------------------- the page itself
@pytest.fixture
def page():
    testing = pytest.importorskip("streamlit.testing.v1")
    at = testing.AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60).run()
    assert not at.exception
    return at


def widget(widgets, label):
    return next(w for w in widgets if w.label == label)


def test_page_runs_only_when_asked(page):
    assert page.metric[0].value == "63.5 °C" and page.metric[1].value == "-17.7 °C"
    widget(page.number_input, "Number of tanks").set_value(8).run()
    assert page.metric[0].value == "63.5 °C" and "previous run" in " ".join(w.value for w in page.warning)
    page.button[0].click().run()
    assert page.metric[0].value == "54.6 °C" and "previous run" not in " ".join(w.value for w in page.warning)
    assert "The tank is full" in page.success[0].value
    assert "Hot spots are possible" in " ".join(w.value for w in page.warning)


def test_results_can_be_updated_from_the_notice(page):
    widget(page.number_input, "Number of tanks").set_value(8).run()
    widget(page.button, "Update results").click().run()
    assert page.metric[0].value == "54.6 °C" and [b.label for b in page.button] == ["Run simulation"]


def test_page_explains_a_bad_input(page):
    widget(page.checkbox, "Stop when full").uncheck().run()
    widget(page.number_input, "Final pressure (MPa)").set_value(10.0)
    widget(page.number_input, "Starting pressure (MPa)").set_value(12.0)
    page.button[0].click().run()
    assert not page.exception and "higher than the starting pressure" in page.error[0].value
    assert len(page.metric) == 0


def test_page_says_when_a_fill_is_too_hot_or_close(page):
    for fuel, word in ((20.0, "Stopped at 85 °C"), (-18.0, "close to the 85 °C limit")):
        widget(page.number_input, "Fuel temperature (°C)").set_value(fuel)
        page.button[0].click().run()
        assert word in " ".join(m.value for m in [*page.error, *page.warning])


def test_page_with_a_final_pressure_instead(page):
    widget(page.checkbox, "Stop when full").uncheck().run()
    page.button[0].click().run()
    assert page.metric[0].value == "60.9 °C" and page.metric[1].value == "-13.2 °C" and "Reached 70.0 MPa" in page.success[0].value
    widget(page.number_input, "Fuel temperature (°C)").set_value(20.0)
    page.button[0].click().run()
    assert "Too hot" in page.error[0].value


def test_page_with_every_optional_input(page):
    widget(page.selectbox, "Material").set_value(CUSTOM)
    widget(page.checkbox, "Composite thickness: 10 % of diameter").uncheck()
    widget(page.checkbox, "Tank starts at ambient temperature").uncheck().run()
    page.button[0].click().run()
    assert not page.exception and not page.error and len(page.metric) == 4


def test_page_when_no_fuel_is_cold_enough(page, monkeypatch):
    monkeypatch.setattr("h2fill.interface.required_fuel_temp", no_fuel_is_cold_enough)
    page.button[0].click().run()
    assert not page.exception and page.metric[1].value == "None"


def test_large_tanks_get_a_wider_warning_margin():
    assert Inputs(total_volume_L=205.0).could_be_too_cold_by_C == 3.0 < Inputs(total_volume_L=1000.0).could_be_too_cold_by_C
    v = pd.read_csv(ROOT / "results" / "large_tank_validation.csv")
    worst = v[v.convection == "usual calibration"].err_end_K.min()
    assert Inputs(total_volume_L=1000.0).could_be_too_cold_by_C == pytest.approx(-worst, abs=0.5)


# --------------------------------------------------------------------------- large tanks and trailers
TITAN = Inputs(fill_type=LARGE, vessel="Type 4 (plastic), 8,500 L, 250 bar", total_volume_L=34000.0, n_tanks=4, fuel_C=20.0, injector_mm=5.0, rated_MPa=25.0, limit_C=82.0)


def test_large_fill_has_constant_flow_and_its_own_limits():
    r = run(TITAN)
    v, s = r.results, r.series
    assert s.flow_total_g_per_s.iloc[1:].to_numpy() == pytest.approx(150 / 3.6)
    assert v["hydrogen_added_kg"] == pytest.approx(150 * v["fill_duration_s"] / 3600, rel=1e-6)
    assert v["ended_by"] == "full" and v["limit_C"] == 82.0 and v["end_pressure_MPa"] < 1.25 * 25
    assert "warmest_fuel_C" not in v and v["fastest_flow_kg_per_h"] > 150
    hot = run(replace(TITAN, ambient_C=40.0, fuel_C=40.0, flow_kg_per_h=400.0)).results
    assert hot["ended_by"] == "temperature" and hot["peak_gas_C"] == pytest.approx(82.0, abs=1e-4)


@pytest.mark.parametrize("name", ["Type 4 (plastic), 8,500 L, 250 bar", "Type 1 (steel), 2,210 L, 250 bar"])
def test_large_fill_matches_the_trailer_study(name):
    d = pd.read_csv(ROOT / "results" / "trailer_shortest_fill.csv")
    d = d[(d.vessel == name) & (d.amb_C == 40) & (d.supply == "ambient") & (d.convection == "usual calibration")].iloc[0]
    v = run(replace(TITAN, vessel=name, n_tanks=3, ambient_C=40.0, fuel_C=40.0, limit_C=float(d.limit_C))).results
    assert v["fastest_flow_kg_per_h"] == pytest.approx(3 * d.kg_per_h, rel=2e-3) and v["fastest_fill_h"] == pytest.approx(d.fill_h, rel=2e-3)


def test_fastest_flow_just_fills_the_vessels():
    hot = replace(TITAN, ambient_C=40.0, fuel_C=40.0)
    q = run(hot).results["fastest_flow_kg_per_h"]
    assert run(replace(hot, flow_kg_per_h=0.98 * q)).results["ended_by"] == "full"
    assert run(replace(hot, flow_kg_per_h=1.02 * q)).results["ended_by"] == "temperature"


def test_large_fill_uses_the_same_calibration_and_says_how_it_errs():
    r = run(TITAN)
    assert r.model["h_scale"] == run(Inputs()).model["h_scale"]
    saved = json.loads(r.json())
    assert Inputs(**saved["inputs"]) == TITAN and "too cold" in " ".join(saved["caveats"])
    assert TITAN.could_be_too_cold_by_C == 7.0
    assert "hotter than shown" in saved["expected_error"] and "larger still" in saved["expected_error"]
    assert any("Steel" in x for x in run(replace(TITAN, vessel="Type 1 (steel), 2,577 L, 166 bar", rated_MPa=16.55, limit_C=65.0)).outside_tests)
    assert r.png().startswith(b"\x89PNG") and "8500L" in r.file_stem()


def test_packed_vessels_get_hotter():
    assert run(replace(TITAN, packed=True)).results["peak_gas_C"] > run(TITAN).results["peak_gas_C"]


def test_own_vessel_same_as_the_listed_one():
    v = VESSELS["Type 1 (steel), 2,210 L, 250 bar"]
    t = v.tank()
    listed = replace(TITAN, vessel=v.name, limit_C=65.0)
    own = replace(listed, vessel=None, total_volume_L=4 * 2210.0, length_over_diameter=t.lam, liner_mm=18.4 / 4, composite_mm=18.4 * 0.75, wall=STEEL_WALL)
    assert run(own).results["peak_gas_C"] == pytest.approx(run(listed).results["peak_gas_C"], abs=1e-4)


def test_bad_large_inputs_are_explained():
    for bad, word in ((dict(start_MPa=30.0), "below 25 MPa"), (dict(flow_kg_per_h=0.0), "above zero"), (dict(start_C=85.0), "starts at"), (dict(vessel="?"), "Unknown vessel"),
                      (dict(fill_type="?"), "Unknown type")):
        with pytest.raises(ValueError, match=word):
            run(replace(TITAN, **bad))


def test_large_tested_ranges_match_the_data():
    fills = [large.ferry_fill(n)[0] for n in large.FERRY_FILLS] + [large.fill_531()[0]] + [large.fast_fill_531(k)[0] for k in "AB"]
    mean = [np.trapezoid(s.T_fuel[1], s.T_fuel[0]) / s.T_fuel[0][-1] - 273.15 for s in fills]
    hours, start, end = ([f(s) for s in fills] for f in (lambda s: s.p_schedule[0][-1] / 3600, lambda s: s.T_init - 273.15, lambda s: s.p_schedule[1][-1] / 1e6))
    for key, data, tol in (("fuel_C", mean, 1), ("fill_h", hours, 0.05), ("start_C", start, 0.1), ("final_MPa", end, 0.1)):
        assert TESTED_LARGE[key] == (pytest.approx(min(data), abs=tol), pytest.approx(max(data), abs=tol)), key
    assert TESTED_LARGE["tank_L"] == (large.tank_244().volume_m3 * 1e3, large.FERRY.volume_m3 * 1e3)


def test_walls_and_vessels_carry_their_type_number():
    assert [with_type(w)[:7] for w in WALLS] == ["Type 4:"] * 4 + ["Type 3:"] and with_type(next(iter(WALLS))) == "Type 4: generic (SAE J2601 values)" and with_type(STEEL_WALL) == "Type 1: steel (34CrMo4)" and with_type(CUSTOM) == CUSTOM
    assert all(name.startswith(f"Type {v.kind}") and (v.kind == 1) == bool(v.steel_t) for name, v in VESSELS.items())


TYPE3 = replace(TITAN, vessel=large.TYPE3_322.name, total_volume_L=4 * 322.0, rated_MPa=35.0, limit_C=85.0)


def test_only_large_tanks_are_said_to_read_cold():
    assert TYPE3.expected_error is None and Inputs().expected_error is None and Inputs(total_volume_L=322.0).expected_error is None
    assert "hotter than shown" in Inputs(total_volume_L=1000.0).expected_error
    own = replace(TITAN, vessel=None, total_volume_L=4 * 1000.0)
    assert "larger still" not in own.expected_error and "never been tested" in replace(own, wall=STEEL_WALL).expected_error and "No type 3" in replace(own, wall=ALUMINIUM_WALL).expected_error
    v = pd.read_csv(ROOT / "results" / "large_tank_validation.csv").query("convection == 'usual calibration'").err_end_K
    assert v.between(-7.0, -1.75).all() and len(v) == 13  # "2 to 7 °C too cold", "13 fills"


def test_type_3_vessel_is_the_validated_tank():
    r = run(TYPE3)
    assert VESSELS[TYPE3.vessel].tank() == large.tank_type3() and r.results["ended_by"] == "full" and r.results["end_pressure_MPa"] < 1.25 * 35
    assert not r.outside_tests and "Woodfield" in r.model["wall_source"] and "Kuroki" in r.model["wall_source"]
    t = large.tank_type3()
    own = replace(TYPE3, vessel=None, length_over_diameter=t.lam, liner_mm=t.liner_t * 1e3, composite_mm=t.comp_t * 1e3, wall=ALUMINIUM_WALL)
    assert run(own).results["peak_gas_C"] == pytest.approx(r.results["peak_gas_C"], abs=1e-4)
    saved = json.loads(r.json())
    assert Inputs(**saved["inputs"]) == TYPE3


def test_fastest_flow_is_searched_to_shorter_fills_for_small_vessels():
    v = run(TYPE3).results
    assert v["fastest_flow_status"] == "ok" and v["fastest_flow_kg_per_h"] > 150 and 0.05 < v["fastest_fill_h"] < 0.25
    assert run(replace(TYPE3, flow_kg_per_h=1.03 * v["fastest_flow_kg_per_h"])).results["ended_by"] == "temperature"
    quick = run(replace(TYPE3, flow_kg_per_h=1000.0))
    assert quick.outside_tests == ["Fill time 0.02 h (tested: 0.04 to 0.33)"]


def test_type_3_vessel_above_322_L_is_flagged():
    big = replace(TYPE3, vessel=None, total_volume_L=2000.0, n_tanks=1, wall=ALUMINIUM_WALL, length_over_diameter=8.0, liner_mm=5.0, composite_mm=17.0)
    assert "Type 3 vessel size 2,000 L each (tested: 39 to 322)" in run(big).outside_tests
    assert not any("Type 3" in x for x in run(replace(big, wall=next(iter(WALLS)))).outside_tests)


def test_type_3_tested_ranges_match_the_data():
    w = pd.read_csv(ROOT / "results" / "validation_woodfield.csv")
    d = pd.read_csv(ROOT / "data" / "hytransfer_40L_type3" / "inlet.csv").groupby("fill")
    z = [large.zbt_fill("322L_type3", n) for n in (1, 12)]
    z_in = [np.trapezoid(s.T_fuel[1], s.T_fuel[0]) / s.T_fuel[0][-1] - 273.15 for s, _, _ in z]
    inlet = [np.trapezoid(g.T_inlet_C, g.t_s) / g.t_s.iloc[-1] for _, g in d]
    T = TESTED_TYPE3
    assert T["tank_L"] == (w.volume_L.min(), 322.0)
    assert T["fill_h"] == (pytest.approx(min(t[-1] for _, t, _ in z) / 3600, abs=0.005), pytest.approx(w.fill_time_s.max() / 3600, abs=0.005))
    assert T["fuel_C"] == (pytest.approx(min(inlet + z_in), abs=0.6), pytest.approx(w.T_inlet_C.max(), abs=0.5))
    assert T["start_C"] == (pytest.approx(w.T0_C.min(), abs=0.1), pytest.approx(max(g[0] for _, _, g in z), abs=0.1))
    assert T["final_MPa"] == (pytest.approx(min(s.p_schedule[1][-1] for s, _, _ in z) / 1e6, abs=0.1), pytest.approx(d.P_inlet_bar.last().max() / 10, abs=0.1))


def test_page_reloads_the_model_after_an_update_without_a_restart(page):
    """The host replaces the files while the app is running, and old modules stay in memory."""
    old = sys.modules["h2fill.interface"]
    page.run()
    assert sys.modules["h2fill.interface"] is old
    sys.modules["h2fill"].loaded_from = 0
    page.run()
    assert not page.exception and page.metric[0].value == "63.5 °C" and sys.modules["h2fill.interface"] is not old


def test_page_runs_a_type_3_vessel(page):
    widget(page.selectbox, "Type of fill").set_value(LARGE).run()
    widget(page.selectbox, "Vessel").set_value(TYPE3.vessel).run()
    assert not widget(page.checkbox, "Packed closely together").value
    page.button[0].click().run()
    assert not page.exception and not page.error and not page.info
    widget(page.selectbox, "Vessel").set_value("My own size").run()
    widget(page.selectbox, "Wall").set_value(ALUMINIUM_WALL).run()
    page.button[0].click().run()
    assert not page.exception and "Type 3 vessel size 2,000 L" in page.info[0].value


def test_error_stated_for_the_244_and_322_L_tanks_matches_the_results():
    v = pd.read_csv(ROOT / "results" / "tank_type_validation.csv")
    v = v[(v.case == "usual calibration") & (v.tank != "350 L")]
    assert v.err_end_K.abs().max() < 2.0 and "within 2 °C" in " ".join(CAVEATS) and "within 2 °C" in " ".join(CAVEATS_LARGE)


def test_page_switches_between_the_two_types(page):
    widget(page.selectbox, "Type of fill").set_value(LARGE).run()
    assert not page.exception and [m.label for m in page.metric][1] == "Fastest flow (kg/h)" and "vessels are full" in page.success[0].value
    widget(page.selectbox, "Vessel").set_value("My own size").run()
    widget(page.selectbox, "Wall").set_value(STEEL_WALL).run()
    widget(page.checkbox, "Stop when full").uncheck().run()
    page.button[0].click().run()
    assert not page.exception and not page.error and "Reached 25.0 MPa" in " ".join(x.value for x in [*page.success, *page.warning])
    widget(page.selectbox, "Type of fill").set_value(VEHICLE).run()
    assert page.metric[1].label == "Warmest fuel" and page.metric[0].value == "63.5 °C"


def test_large_run_has_full_detail_even_when_it_stops_early():
    r = run(replace(TITAN, ambient_C=40.0, fuel_C=40.0, flow_kg_per_h=3000.0))
    assert r.results["state_of_charge_pct"] < 50 and len(r.series) == 400 and r.series.time_s.is_monotonic_increasing


def test_overfull_start_is_explained_even_without_the_stop():
    with pytest.raises(ValueError, match="already full"):
        run(replace(TITAN, rated_MPa=10.0, start_MPa=9.0, start_C=-40.0, stop_when_full=False, final_MPa=12.0))


def test_page_keeps_the_two_ambient_temperatures_apart(page):
    widget(page.selectbox, "Type of fill").set_value(LARGE).run()
    assert widget(page.checkbox, "Packed closely together").value  # trailer vessels are packed
    widget(page.number_input, "Ambient temperature (°C)").set_value(40.0).run()
    widget(page.selectbox, "Type of fill").set_value(VEHICLE).run()
    assert widget(page.number_input, "Ambient temperature (°C)").value == 20.0 and page.metric[0].value == "63.5 °C"
