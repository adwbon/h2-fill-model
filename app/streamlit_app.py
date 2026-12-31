"""Web app for one tank fill. Run from the repository root:  streamlit run app/streamlit_app.py

All calculations are in h2fill.interface; this file is only the page.
"""
import sys
from pathlib import Path

import altair as alt
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from h2fill.interface import CAVEATS, COLOURS, CUSTOM, P_MAX_MPA, T_LIMIT_C, TEMPERATURES, TOO_COLD_C, WALLS, Inputs, problems, run  # noqa: E402

st.set_page_config(page_title="Hydrogen Tank Fill Simulator", layout="wide")
D = Inputs()


# --------------------------------------------------------------------------- inputs
def number(label, low, high, value, step, help=None):
    return st.number_input(label, float(low), float(high), float(value), float(step), format="%g", help=help)


def read_inputs() -> Inputs:
    st.header("Tanks")
    volume = number("Total volume (L)", 10, 1000, D.total_volume_L, 5, "All tanks together. 125 L holds about 5 kg at 70 MPa.")
    n = int(st.number_input("Number of tanks", 1, 12, D.n_tanks, 1, help="Identical tanks filled at the same time, sharing the volume and the flow."))
    lam = number("Length / diameter", 0, 8, D.length_over_diameter, 0.5, "Straight section over inner diameter. 0 is a sphere; the ends are hemispheres.")
    injector = number("Injector diameter (mm)", 1, 25, D.injector_mm, 0.5,
                      "Inner diameter of the gas inlet in each tank, usually 3-4 mm. Used only to check mixing; it does not change the temperatures.")
    with st.expander("Tank wall"):
        wall = st.selectbox("Material", [*WALLS, CUSTOM])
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

    st.header("Surroundings")
    ambient = number("Ambient temperature (°C)", -40, 60, D.ambient_C, 5)
    same = st.checkbox("Tank starts at ambient temperature", True)
    start_C = None if same else number("Starting tank temperature (°C)", -40, 80, 35, 5, "For example, a car parked in the sun.")
    return Inputs(volume, n, lam, liner_mm, composite_mm, wall, liner, composite, injector, ambient, start_C, fuel, p0, seconds, stop, p1)


def custom_layer(name, start):
    k = number(f"{name} conductivity (W/m/K)", 0.01, 500, start.k, 0.05)
    rho = number(f"{name} density (kg/m³)", 100, 10000, start.rho, 10)
    cp = number(f"{name} heat capacity (J/kg/K)", 100, 5000, start.cp, 10)
    return k, rho, cp


# --------------------------------------------------------------------------- results
def line_chart(series, columns, unit, height, limit=None, zero=False):
    """Lines with a crosshair that reads out every value at the pointer."""
    d = series[["time_s", *columns]].rename(columns=columns)
    names = list(columns.values())
    x = alt.X("time_s:Q", title="Time (s)", scale=alt.Scale(nice=False), axis=alt.Axis(grid=False))
    colour = alt.Color("line:N", title=None, sort=names, scale=alt.Scale(domain=names, range=list(COLOURS[:len(names)])),
                       legend=alt.Legend(orient="top", labelLimit=300) if len(names) > 1 else None)
    base = alt.Chart(d)
    long = base.transform_fold(names, as_=["line", "value"])
    y = alt.Y("value:Q", title=unit, scale=alt.Scale(zero=zero))
    near = alt.selection_point(nearest=True, on="pointermove", fields=["time_s"], empty=False, clear="pointerout")
    rule = base.mark_rule(color="#9c9c9c").encode(
        x=x, opacity=alt.condition(near, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("time_s:Q", title="Time (s)", format=".0f"), *(alt.Tooltip(f"{n}:Q", format=".1f") for n in names)],
    ).add_params(near)
    layers = [long.mark_line(strokeWidth=2).encode(x=x, y=y, color=colour), rule,
              long.mark_point(filled=True, size=70, stroke="white", strokeWidth=2).encode(
                  x=x, y=y, color=colour, opacity=alt.condition(near, alt.value(1), alt.value(0)))]
    if limit is not None:
        lim = alt.Chart(alt.Data(values=[{"y": limit, "text": f"{limit:.0f} °C gas limit"}]))
        layers += [lim.mark_rule(strokeDash=[5, 4], color="#666666").encode(y="y:Q"),
                   lim.mark_text(align="left", dx=6, dy=-8, color="#666666").encode(x=alt.value(0), y="y:Q", text="text:N")]
    st.altair_chart(alt.layer(*layers).properties(height=height), width="stretch")


def verdict(r):
    v = r.results
    peak, gap = v["peak_gas_C"], abs(T_LIMIT_C - v["peak_gas_C"])
    where = f"after {v['fill_duration_s']:.0f} s, at {v['end_pressure_MPa']:.1f} MPa"
    if v["ended_by"] == "temperature":
        st.error(f"**Stopped at {T_LIMIT_C:.0f} °C, before the tank was full.** The fill ended {where}, with the tank {v['state_of_charge_pct']:.0f} % full. "
                 "Colder fuel, a longer fill or more tanks would let it fill further.")
    elif not v["within_limit"]:
        st.error(f"**Too hot.** The gas peaks at {peak:.1f} °C, {gap:.1f} °C over the {T_LIMIT_C:.0f} °C limit. Colder fuel, a longer fill or more tanks would lower it.")
    else:
        end = {"full": f"**The tank is full** {where}.", "pressure": f"**Reached {v['end_pressure_MPa']:.1f} MPa** after {v['fill_duration_s']:.0f} s, "
               f"with the tank {v['state_of_charge_pct']:.0f} % full."}[v["ended_by"]]
        if gap < TOO_COLD_C:
            st.warning(f"{end} The gas peaks at {peak:.1f} °C, close to the {T_LIMIT_C:.0f} °C limit. The model has been up to {TOO_COLD_C:.0f} °C too cold in "
                       "tests, so a real fill could reach the limit first.")
        else:
            st.success(f"{end} The gas peaks at {peak:.1f} °C, {gap:.1f} °C under the {T_LIMIT_C:.0f} °C limit.")
    if not v["well_mixed"]:
        st.warning(f"**Hot spots are possible.** Gas enters at only {v['slowest_inlet_speed_m_per_s']:.1f} m/s at its slowest, and about "
                   f"{v['required_inlet_speed_m_per_s']:.0f} m/s is needed to keep it mixed. Parts of the tank could be hotter than shown. "
                   f"The largest suitable injector is {v['largest_mixed_injector_mm']:.1f} mm.")
    if v["state_of_charge_pct"] > 100.05:
        st.warning(f"**Overfilled.** The tank ends at {v['state_of_charge_pct']:.0f} % state of charge. Turn on “Stop when full” to prevent this.")
    if r.outside_tests:
        st.info("**Beyond what the model was tested on:** " + "; ".join(r.outside_tests) + ".")
    if "CoolProp" not in r.model["properties"]:
        st.warning("CoolProp is not installed, so approximate hydrogen properties were used. Results will differ slightly from the published ones.")


def headline(v, full):
    a, b, c, d = st.columns(4)
    a.metric("Peak gas", f"{v['peak_gas_C']:.1f} °C", help="Highest temperature of the gas, treated as well mixed.")
    a.caption("the fill stopped here" if v["ended_by"] == "temperature" else
              f"{v['peak_gas_low_C']:.1f} to {v['peak_gas_high_C']:.1f} °C from the calibration alone")
    status = v["warmest_fuel_status"]
    b.metric("Warmest fuel", {"none_needed": "Ambient", "infeasible": "None"}.get(status, f"{v['warmest_fuel_C'] or 0:.1f} °C"),
             help=f"The warmest fuel that lets the fill finish without the gas going over {T_LIMIT_C:.0f} °C, with everything else unchanged.")
    b.caption({"none_needed": "Fuel at ambient temperature is cold enough. Hydrogen warms as it leaves high-pressure storage, so an air cooler may still be needed.",
               "infeasible": f"Even {v['coldest_fuel_searched_C']:.0f} °C fuel is too warm. Fill more slowly."}.get(status, "fills the tank without passing 85 °C" if full else "keeps the gas at 85 °C"))
    c.metric("State of charge", f"{v['state_of_charge_pct']:.0f} %", help="Gas density compared with 70 MPa at 15 °C.")
    c.caption(f"{v['state_of_charge_low_pct']:.0f} to {v['state_of_charge_high_pct']:.0f} % from the calibration alone" if v["ended_by"] == "temperature"
              else f"at {v['end_pressure_MPa']:.1f} MPa")
    d.metric("Hydrogen added", f"{v['hydrogen_added_kg']:.2f} kg")
    d.caption(f"peak flow {v['peak_flow_g_per_s']:.0f} g/s in total")


def exports(r):
    st.subheader("Export")
    a, b, c = st.columns(3)
    stem, (csv, json, png) = r.file_stem(), st.session_state.files
    a.download_button("Time series (CSV)", csv, f"{stem}.csv", "text/csv", on_click="ignore", width="stretch")
    b.download_button("Inputs and results (JSON)", json, f"{stem}.json", "application/json", on_click="ignore", width="stretch")
    c.download_button("Charts (PNG)", png, f"{stem}.png", "image/png", on_click="ignore", width="stretch")


def details(r):
    v = r.results
    with st.expander("Tank size and other results"):
        st.table({"Volume of each tank": f"{v['tank_volume_L']:.1f} L", "Inner diameter": f"{v['inner_diameter_mm']:.0f} mm",
                  "Straight length": f"{v['straight_length_mm']:.0f} mm", "Composite thickness": f"{v['composite_mm']:.1f} mm",
                  "Wall area per volume": f"{v['wall_area_per_volume_per_m']:.1f} m²/m³", "Hottest inner wall": f"{v['peak_inner_wall_C']:.1f} °C",
                  "Slowest inlet speed": f"{v['slowest_inlet_speed_m_per_s']:.1f} m/s", "Largest suitable injector": f"{v['largest_mixed_injector_mm']:.1f} mm",
                  "Pressure rise": f"{r.inputs.ramp_MPa_per_min:.1f} MPa/min", "Fill duration": f"{v['fill_duration_s']:.0f} s",
                  "Wall properties from": r.model["wall_source"]})
    with st.expander("Data table"):
        st.dataframe(r.series, hide_index=True, width="stretch")


# --------------------------------------------------------------------------- page
st.title("Hydrogen Tank Fill Simulator")
st.write("How hot does the gas get, and how cold must the fuel be? Describe the tanks and the fill on the left, then run the simulation.")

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


if go or "run" not in st.session_state:
    simulate_now()
elif st.session_state.run.inputs != inputs:
    st.warning("You changed the inputs. The results below are from the previous run.")
    if st.button("Update results"):
        simulate_now()
        st.rerun()

result = st.session_state.run
headline(result.results, result.inputs.stop_when_full)
verdict(result)
line_chart(result.series, TEMPERATURES, "Temperature (°C)", 340, limit=T_LIMIT_C)
left, right = st.columns(2)
with left:
    st.markdown("**Tank pressure**")
    line_chart(result.series, {"pressure_MPa": "Pressure"}, "MPa", 200, zero=True)
with right:
    st.markdown("**Hydrogen flow, all tanks**")
    line_chart(result.series.iloc[1:], {"flow_total_g_per_s": "Flow"}, "g/s", 200, zero=True)
exports(result)
details(result)
st.subheader("How far to trust this")
st.markdown("\n".join(f"- {c}" for c in CAVEATS))
