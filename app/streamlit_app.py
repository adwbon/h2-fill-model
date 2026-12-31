"""Web app for one fill of vehicle tanks, or of large tanks and trailer vessels. Run from the repository root:  streamlit run app/streamlit_app.py

All calculations are in h2fill.interface; this file is only the page.
"""
import sys
from pathlib import Path

import altair as alt
import streamlit as st

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
# The hosted app is updated without a restart: this page is read again, but h2fill would stay in memory as it was. Load it again if it changed.
stamp = max(f.stat().st_mtime_ns for f in (SRC / "h2fill").glob("*.py"))
if "h2fill" in sys.modules and getattr(sys.modules["h2fill"], "loaded_from", None) != stamp:
    for name in [m for m in sys.modules if m.split(".")[0] == "h2fill"]:
        del sys.modules[name]
    st.session_state.clear()  # results of the old version
from h2fill.interface import (  # noqa: E402
    CAVEATS, CAVEATS_LARGE, COLOURS, CUSTOM, LARGE, LARGE_WALLS, P_MAX_MPA, STEEL_WALL, T_LIMIT_C, TEMPERATURES, VEHICLE, VESSELS, WALLS, Inputs, problems, run, with_type)
from h2fill.large import TRAILER  # noqa: E402

sys.modules["h2fill"].loaded_from = stamp

st.set_page_config(page_title="Hydrogen Tank Fill Simulator", layout="wide")
D = Inputs()
OWN_SIZE = "My own size"
TRAILER_NAMES = {v.name for v in TRAILER}
DEFAULT_VESSEL = "Type 4 (plastic), 8,500 L, 250 bar"


# --------------------------------------------------------------------------- inputs
def number(label, low, high, value, step, help=None, key=None):
    return st.number_input(label, float(low), float(high), float(value), float(step), format="%g", help=help, key=key)


def read_inputs() -> Inputs:
    kind = st.selectbox("Type of fill", [VEHICLE, LARGE], help="Vehicle tanks: 70 MPa, filled in minutes with the pressure rising steadily. Large tanks and trailers: lower "
                        "pressure, filled over hours at a constant flow. Both use the same model and calibration.")
    return read_large() if kind == LARGE else read_vehicle()


def surroundings(example: str, kind: str) -> tuple:  # each type of fill keeps its own values
    st.header("Surroundings")
    ambient = number("Ambient temperature (°C)", -40, 60, D.ambient_C, 5, key=f"ambient {kind}")
    same = st.checkbox("Tank starts at ambient temperature", True, key=f"same {kind}")
    return ambient, None if same else number("Starting tank temperature (°C)", -40, 80, 35, 5, example, key=f"start {kind}")


def read_large() -> Inputs:
    st.header("Vessels")
    name = st.selectbox("Vessel", [*VESSELS, OWN_SIZE], index=list(VESSELS).index(DEFAULT_VESSEL), help="Real vessels with published sizes, or enter your own. Type 1: all steel. Type 3: aluminium liner fully wrapped in composite. Type 4: the same with a plastic liner.")
    given = {}
    if name == OWN_SIZE:
        each = number("Volume of each vessel (L)", 200, 10000, 2000, 100)
        given["length_over_diameter"] = number("Length / diameter", 0, 25, 8, 1, "Straight section over inner diameter.")
        given["wall"] = st.selectbox("Wall", list(LARGE_WALLS), format_func=with_type, help="Type 1: all steel. Type 3: aluminium liner fully wrapped in composite. Type 4: the same with a plastic liner.")
        if given["wall"] == STEEL_WALL:
            wall = number("Wall thickness (mm)", 4, 60, 16, 1)
            given.update(liner_mm=wall / 4, composite_mm=3 * wall / 4)  # the model's two layers, both steel
        else:
            given["liner_mm"] = number("Liner thickness (mm)", 2, 20, 5, 1)
            given["composite_mm"] = number("Composite thickness (mm)", 5, 100, 17, 1)
        rated = number("Rated pressure (MPa)", 10, 70, 25, 1, "Settled pressure at 15 °C. This is what counts as 100 % full.")
        limit = number("Highest gas temperature allowed (°C)", 40, 85, 65, 1, "From the vessel's approval: often 65 °C for steel tubes, 82 °C for plastic-lined trailer vessels and 85 °C for vehicle tanks.")
    else:
        v = VESSELS[name]
        each, rated, limit, given["vessel"] = v.volume_m3 * 1e3, v.p_nwp / 1e6, v.T_limit_C, name
        st.caption(f"{v.outside_d * 1e3:.0f} mm wide, {v.length_m:.1f} m long. Rated {rated * 10:.0f} bar ({rated:g} MPa), gas limit {limit:.0f} °C.")
    n = int(st.number_input("Number of vessels", 1, 30, 4, 1, help="Identical vessels filled at the same time, sharing the flow."))
    injector = number("Injector diameter (mm)", 1, 100, 5, 1, "Inner diameter of the gas inlet in each vessel. Used only for the inlet speed; it does not change the temperatures. If there is no "
                      "injector, enter the size of the opening.")
    packed = st.checkbox("Packed closely together", name in TRAILER_NAMES, key=f"packed {name}", help="As on a trailer. Packed vessels lose less heat than one in open air: this halves the heat loss outside.")

    st.header("Fill")
    flow = number("Flow, all vessels (kg/h)", 1, 5000, 150, 10, "Constant during the fill and shared equally. Trailers typically take about 4 hours.")
    fuel = number("Supply temperature (°C)", -40, 70, 20, 5, "Of the hydrogen entering the vessels, constant during the fill.")
    p0 = number("Starting pressure (MPa)", 0.5, 60, D.start_MPa, 0.5)
    stop = st.checkbox("Stop when full", True, help=f"The fill ends when the vessels are 100 % full (the gas density at {rated:g} MPa and 15 °C), the gas reaches {limit:.0f} °C, or the pressure "
                       f"reaches {1.25 * rated:.1f} MPa, whichever comes first. Turn it off to set the final pressure yourself.")
    p1 = D.final_MPa if stop else number("Final pressure (MPa)", 1, 1.25 * rated, rated, 1, "The fill ends here, even if the gas is over its limit or the vessels are not full.")
    ambient, start_C = surroundings("For example, a trailer parked in the sun.", LARGE)
    return Inputs(total_volume_L=each * n, n_tanks=n, injector_mm=injector, ambient_C=ambient, start_C=start_C, fuel_C=fuel, start_MPa=p0, stop_when_full=stop, final_MPa=p1,
                  fill_type=LARGE, flow_kg_per_h=flow, rated_MPa=rated, limit_C=limit, packed=packed, **given)


def read_vehicle() -> Inputs:
    st.header("Tanks")
    volume = number("Total volume (L)", 10, 1000, D.total_volume_L, 5, "All tanks together. 125 L holds about 5 kg at 70 MPa.")
    n = int(st.number_input("Number of tanks", 1, 12, D.n_tanks, 1, help="Identical tanks filled at the same time, sharing the volume and the flow."))
    lam = number("Length / diameter", 0, 8, D.length_over_diameter, 0.5, "Straight section over inner diameter. 0 is a sphere; the ends are hemispheres.")
    injector = number("Injector diameter (mm)", 1, 25, D.injector_mm, 0.5,
                      "Inner diameter of the gas inlet in each tank, usually 3-4 mm. Used only to check mixing; it does not change the temperatures.")
    with st.expander("Tank wall"):
        wall = st.selectbox("Material", [*WALLS, CUSTOM], format_func=with_type, help="Type 4: plastic liner fully wrapped in composite. Type 3: the same with a metal liner.")
        liner = composite = None
        if wall == CUSTOM:
            start = next(iter(WALLS.values()))
            liner, composite = (custom_layer(name, layer) for name, layer in (("Liner", start[0]), ("Composite", start[1])))
        liner_mm = number("Liner thickness (mm)", 1, 20, D.liner_mm, 0.5)
        scaled = st.checkbox("Composite thickness: 10 % of diameter", True, help="Wider tanks need thicker walls to hold the same pressure.")
        composite_mm = None if scaled else number("Composite thickness (mm)", 5, 100, 30, 1)

    st.header("Fill")
    fuel = number("Fuel temperature (°C)", -70, 60, D.fuel_C, 5, "At the tank inlet, constant during the fill.")
    seconds = number("Fill time (s)", 60, 3600, D.fill_time_s, 30, "Time to go from the starting pressure to 70 MPa, or to the final pressure if you set "
                     "one. This sets how fast the pressure rises.")
    p0 = number("Starting pressure (MPa)", 1, 80, D.start_MPa, 1)
    stop = st.checkbox("Stop when full", D.stop_when_full, help=f"The pressure keeps rising until the tank is 100 % full (the gas density at 70 MPa and 15 °C), the gas "
                       f"reaches {T_LIMIT_C:.0f} °C, or the pressure reaches {P_MAX_MPA:g} MPa, whichever comes first. Turn it off to set the final pressure yourself.")
    p1 = D.final_MPa if stop else number("Final pressure (MPa)", 10, 87.5, D.final_MPa, 5, "The fill ends here, even if the gas is over 85 °C or the tank is not full.")

    ambient, start_C = surroundings("For example, a car parked in the sun.", VEHICLE)
    return Inputs(volume, n, lam, liner_mm, composite_mm, wall, liner, composite, injector, ambient, start_C, fuel, p0, seconds, stop, p1)


def custom_layer(name, start):
    k = number(f"{name} conductivity (W/m/K)", 0.01, 500, start.k, 0.05)
    rho = number(f"{name} density (kg/m³)", 100, 10000, start.rho, 10)
    cp = number(f"{name} heat capacity (J/kg/K)", 100, 5000, start.cp, 10)
    return k, rho, cp


# --------------------------------------------------------------------------- results
def line_chart(series, columns, unit, height, limit=None, zero=False, hours=False):
    """Lines with a crosshair that reads out every value at the pointer."""
    d = series[["time_s", *columns]].rename(columns=columns).rename(columns={"time_s": "t"})
    label, fmt = ("Time (h)", ".2f") if hours else ("Time (s)", ".0f")
    if hours:
        d["t"] = d["t"] / 3600.0
    names = list(columns.values())
    x = alt.X("t:Q", title=label, scale=alt.Scale(nice=False), axis=alt.Axis(grid=False))
    colour = alt.Color("line:N", title=None, sort=names, scale=alt.Scale(domain=names, range=list(COLOURS[:len(names)])),
                       legend=alt.Legend(orient="top", labelLimit=300) if len(names) > 1 else None)
    base = alt.Chart(d)
    long = base.transform_fold(names, as_=["line", "value"])
    y = alt.Y("value:Q", title=unit, scale=alt.Scale(zero=zero))
    near = alt.selection_point(nearest=True, on="pointermove", fields=["t"], empty=False, clear="pointerout")
    rule = base.mark_rule(color="#9c9c9c").encode(
        x=x, opacity=alt.condition(near, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("t:Q", title=label, format=fmt), *(alt.Tooltip(f"{n}:Q", format=".1f") for n in names)],
    ).add_params(near)
    layers = [long.mark_line(strokeWidth=2).encode(x=x, y=y, color=colour), rule,
              long.mark_point(filled=True, size=70, stroke="white", strokeWidth=2).encode(
                  x=x, y=y, color=colour, opacity=alt.condition(near, alt.value(1), alt.value(0)))]
    if limit is not None:
        lim = alt.Chart(alt.Data(values=[{"y": limit, "text": f"{limit:.0f} °C gas limit"}]))
        layers += [lim.mark_rule(strokeDash=[5, 4], color="#666666").encode(y="y:Q"),
                   lim.mark_text(align="left", dx=6, dy=-8, color="#666666").encode(x=alt.value(0), y="y:Q", text="text:N")]
    st.altair_chart(alt.layer(*layers).properties(height=height), width="stretch")


def percent(x: float) -> str:
    """Whole percent, but 99.5 is not shown as 100."""
    return f"{x:.1f}" if 99.0 < x < 99.95 else f"{x:.0f}"


def duration(seconds: float) -> str:
    return f"{seconds / 3600:.1f} h" if seconds >= 1800 else f"{seconds / 60:.0f} min"


def verdict(r):
    v, large = r.results, r.inputs.is_large
    peak, limit = v["peak_gas_C"], v["limit_C"]
    gap = abs(limit - peak)
    took = duration(v["fill_duration_s"]) if large else f"{v['fill_duration_s']:.0f} s"
    noun, is_, remedy = ("vessels", "are", "Colder supply or a lower flow") if large else ("tank", "is", "Colder fuel, a longer fill or more tanks")
    where = f"after {took}, at {v['end_pressure_MPa']:.1f} MPa"
    if v["ended_by"] == "temperature":
        st.error(f"**Stopped at {limit:.0f} °C, before the {noun} {'were' if large else 'was'} full.** The fill ended {where}, with the {noun} {percent(v['state_of_charge_pct'])} % full. "
                 f"{remedy} would let {'them' if large else 'it'} fill further.")
    elif not v["within_limit"]:
        st.error(f"**Too hot.** The gas peaks at {peak:.1f} °C, {gap:.1f} °C over the {limit:.0f} °C limit. {remedy} would lower it.")
    else:
        end = {"full": f"**The {noun} {is_} full** {where}.", "pressure": f"**Reached {v['end_pressure_MPa']:.1f} MPa** after {took}, "
               f"with the {noun} {percent(v['state_of_charge_pct'])} % full."}[v["ended_by"]]
        if gap < r.inputs.could_be_too_cold_by_C:
            st.warning(f"{end} The gas peaks at {peak:.1f} °C, close to the {limit:.0f} °C limit. The model has been up to {r.inputs.could_be_too_cold_by_C:.0f} °C too cold in "
                       "tests, so a real fill could reach the limit first.")
        else:
            st.success(f"{end} The gas peaks at {peak:.1f} °C, {gap:.1f} °C under the {limit:.0f} °C limit.")
    if not v["well_mixed"]:
        st.warning(f"**Hot spots are possible.** Gas enters at only {v['slowest_inlet_speed_m_per_s']:.1f} m/s at its slowest, and about "
                   f"{v['required_inlet_speed_m_per_s']:.0f} m/s is needed to keep it mixed. Parts of the {noun} could be hotter than shown. "
                   f"The largest suitable injector is {v['largest_mixed_injector_mm']:.1f} mm." + (" That rule has only been tested on tanks up to 531 L." if large else ""))
    if v["state_of_charge_pct"] > 100.05:
        st.warning(f"**Overfilled.** The {noun} end{'' if large else 's'} at {v['state_of_charge_pct']:.0f} % state of charge. Turn on “Stop when full” to prevent this.")
    if r.inputs.expected_error:
        st.warning(f"**Likely too cold.** {r.inputs.expected_error}")
    if r.outside_tests:
        st.info("**Beyond what the model was tested on:** " + "; ".join(r.outside_tests) + ".")
    if "CoolProp" not in r.model["properties"]:
        st.warning("CoolProp is not installed, so approximate hydrogen properties were used. Results will differ slightly from the published ones.")


def headline(r):
    v, large, full = r.results, r.inputs.is_large, r.inputs.stop_when_full
    limit = f"{v['limit_C']:.0f} °C"
    a, b, c, d = st.columns(4)
    a.metric("Peak gas", f"{v['peak_gas_C']:.1f} °C", help="Highest temperature of the gas, treated as well mixed.")
    a.caption("the fill stopped here" if v["ended_by"] == "temperature" else
              f"{v['peak_gas_low_C']:.1f} to {v['peak_gas_high_C']:.1f} °C from the calibration alone")
    if large:
        status, flow, hours = v["fastest_flow_status"], v["fastest_flow_kg_per_h"], v["fastest_fill_h"]
        b.metric("Fastest flow (kg/h)", {"any_speed": f"over {flow:,.0f}", "never": "None"}.get(status, f"{flow:,.0f}"),
                 help=f"The highest constant flow, for all vessels together, that fills them completely without the gas going over {limit}, with everything else unchanged. In tests on the two largest tanks the real gas was 2 to 7 °C hotter than this model.")
        b.caption({"any_speed": f"heat is not the limit: even a {hours * 60:.0f} min fill stays under {limit}", "never": f"even a {hours:.0f} h fill would pass {limit}"}.get(
            status, f"fills them in {duration(hours * 3600)} at {limit}. An upper bound: real gas may be hotter"))
    else:
        status = v["warmest_fuel_status"]
        b.metric("Warmest fuel", {"none_needed": "Ambient", "infeasible": "None"}.get(status, f"{v['warmest_fuel_C'] or 0:.1f} °C"),
                 help=f"The warmest fuel that lets the fill finish without the gas going over {limit}, with everything else unchanged.")
        b.caption({"none_needed": "Fuel at ambient temperature is cold enough. Hydrogen warms as it leaves high-pressure storage, so an air cooler may still be needed.",
                   "infeasible": f"Even {v['coldest_fuel_searched_C']:.0f} °C fuel is too warm. Fill more slowly."}.get(
                       status, f"fills the tank without passing {limit}" if full else f"keeps the gas at {limit}"))
    c.metric("State of charge", f"{percent(v['state_of_charge_pct'])} %", help=f"Gas density compared with {r.inputs.rated:g} MPa at 15 °C.")
    c.caption(f"{v['state_of_charge_low_pct']:.0f} to {v['state_of_charge_high_pct']:.0f} % from the calibration alone" if v["ended_by"] == "temperature"
              else f"at {v['end_pressure_MPa']:.1f} MPa")
    d.metric("Hydrogen added", f"{v['hydrogen_added_kg']:,.0f} kg" if large else f"{v['hydrogen_added_kg']:.2f} kg")
    d.caption(f"in {duration(v['fill_duration_s'])}, all vessels" if large else f"peak flow {v['peak_flow_g_per_s']:.0f} g/s in total")


def exports(r):
    st.subheader("Export")
    a, b, c = st.columns(3)
    stem, (csv, json, png) = r.file_stem(), st.session_state.files
    a.download_button("Time series (CSV)", csv, f"{stem}.csv", "text/csv", on_click="ignore", width="stretch")
    b.download_button("Inputs and results (JSON)", json, f"{stem}.json", "application/json", on_click="ignore", width="stretch")
    c.download_button("Charts (PNG)", png, f"{stem}.png", "image/png", on_click="ignore", width="stretch")


def details(r):
    v, i = r.results, r.inputs
    rows = {"Volume of each": f"{v['tank_volume_L']:,.1f} L", "Inner diameter": f"{v['inner_diameter_mm']:.0f} mm", "Straight length": f"{v['straight_length_mm']:,.0f} mm"}
    if i.layers()[0] is i.layers()[1]:
        rows["Wall thickness"] = f"{v['wall_mm']:.1f} mm"
    else:
        rows.update({"Liner thickness": f"{v['wall_mm'] - v['composite_mm']:.1f} mm", "Composite thickness": f"{v['composite_mm']:.1f} mm"})
    rows.update({"Wall area per volume": f"{v['wall_area_per_volume_per_m']:.1f} m²/m³", "Hottest inner wall": f"{v['peak_inner_wall_C']:.1f} °C",
                 "Slowest inlet speed": f"{v['slowest_inlet_speed_m_per_s']:.1f} m/s", "Largest suitable injector": f"{v['largest_mixed_injector_mm']:.1f} mm"})
    if i.is_large:
        rows.update({"Flow into each vessel": f"{i.flow_kg_per_h / i.n_tanks:,.1f} kg/h", "Fill duration": f"{v['fill_duration_s'] / 3600:.2f} h"})
    else:
        rows.update({"Pressure rise": f"{i.ramp_MPa_per_min:.1f} MPa/min", "Fill duration": f"{v['fill_duration_s']:.0f} s"})
    rows["Wall properties from"] = r.model["wall_source"]
    with st.expander("Tank size and other results"):
        st.table(rows)
    with st.expander("Data table"):
        st.dataframe(r.series, hide_index=True, width="stretch")


# --------------------------------------------------------------------------- page
st.title("Hydrogen Tank Fill Simulator")
st.write("How hot does the gas get, and how cold or how slow must the fill be? Choose the type of fill on the left, describe it, then run the simulation.")

with st.sidebar:
    go = st.button("Run simulation", type="primary", width="stretch")
    inputs = read_inputs()


def simulate_now():
    bad = problems(inputs)
    if bad:
        for text in bad:
            st.error(text)
        st.stop()
    try:
        with st.spinner("Simulating"):
            r = run(inputs)
            st.session_state.files = r.csv(), r.json(), r.png()
            st.session_state.run = r
    except (RuntimeError, ValueError) as e:
        st.error(f"The simulation could not finish with these inputs. Try less extreme values. ({e})")
        st.stop()


if go or "run" not in st.session_state or st.session_state.run.inputs.fill_type != inputs.fill_type:  # a new type of fill runs straight away
    simulate_now()
elif st.session_state.run.inputs != inputs:
    st.warning("You changed the inputs. The results below are from the previous run.")
    if st.button("Update results"):
        simulate_now()
        st.rerun()

result = st.session_state.run
large = result.inputs.is_large
headline(result)
verdict(result)
line_chart(result.series, TEMPERATURES, "Temperature (°C)", 340, limit=result.inputs.limit, hours=large)
left, right = st.columns(2)
with left:
    st.markdown("**Pressure in each vessel**" if large else "**Tank pressure**")
    line_chart(result.series, {"pressure_MPa": "Pressure"}, "MPa", 200, zero=True, hours=large)
with right:
    if large:
        st.markdown("**How full the vessels are**")
        line_chart(result.series, {"state_of_charge_pct": "Full"}, "%", 200, zero=True, hours=True)
    else:
        st.markdown("**Hydrogen flow, all tanks**")
        line_chart(result.series.iloc[1:], {"flow_total_g_per_s": "Flow"}, "g/s", 200, zero=True)
exports(result)
details(result)
st.subheader("How far to trust this")
st.markdown("\n".join(f"- {c}" for c in (CAVEATS_LARGE if large else CAVEATS)))
