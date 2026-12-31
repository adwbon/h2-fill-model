"""The web app: same numbers as the published results, readable errors, and exports that can be read back."""
import io
import json
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

from h2fill.interface import CUSTOM, TESTED, WALLS, Inputs, outside_tests, problems, run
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
    assert TESTED["tank_L"] == (29.0, w.volume_L.max())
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
