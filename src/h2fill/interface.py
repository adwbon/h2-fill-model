"""One simulated fill in everyday units (L, mm, MPa, °C), with a summary, a time series and files to download.

Used by the web app (``app/streamlit_app.py``), but has no web code in it, so it also works from a script:

    from h2fill.interface import LARGE, Inputs, run
    r = run(Inputs(n_tanks=8))
    r.results["peak_gas_C"], r.series
    run(Inputs(fill_type=LARGE, vessel="Type 4 (plastic), 8,500 L, 250 bar", n_tanks=4, flow_kg_per_h=150, fuel_C=20, rated_MPa=25, limit_C=82))

Two types of fill, with the same model and the same calibration: vehicle tanks (70 MPa, pressure rises steadily) and large tanks or trailer
vessels (constant flow, with their own rated pressure and temperature limit).
"""
from __future__ import annotations

import io
import json
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from .large import FERRY, STEEL, TRAILER, TYPE3_322, fastest_fill
from .mixing import V_CRITICAL, inlet_speed, largest_mixed_injector
from .precool import LO_FUEL_C, required_fuel_temp
from .props import get_props
from .tank import AL_LINER_WOODFIELD, FRP_WOODFIELD, P_NWP, P_MAX, T_GAS_LIMIT, T_REF_SOC, TYPE_IV_SOURCES, FillScenario, Layer, TankSpec, complete_fill, complete_fill_at_flow, simulate

ROOT = Path(__file__).resolve().parents[2]
C0 = 273.15
T_LIMIT_C = round(T_GAS_LIMIT - C0, 6)
P_NOMINAL_MPA, P_MAX_MPA = P_NWP / 1e6, P_MAX / 1e6  # 70 and 87.5 MPa
VEHICLE, LARGE = "Vehicle tank (steady pressure rise)", "Large tank or trailer (constant flow)"
VESSELS = {v.name: v for v in (*TRAILER, FERRY, TYPE3_322)}
FASTEST_FILL_H = 0.25  # shorter fills are not searched when looking for the highest flow
FASTEST_SMALL_FILL_H = 0.05  # the same for vessels up to 322 L, which were tested in fills of 3 to 10 minutes
PACKED_H_EXT, OPEN_H_EXT = 4.0, 8.0  # W/m2K outside; vessels packed close together lose less heat
TOO_COLD_C = 3.0  # the most the model has under-predicted a measured gas temperature, tanks up to 322 L (36 L tank)
TOO_COLD_LARGE_C = 7.0  # the same for larger tanks (1544 L, docs/size-or-time.md)


def _cited(start: str) -> tuple:
    source = next(s for s in TYPE_IV_SOURCES if s.startswith(start))
    v = TYPE_IV_SOURCES[source]
    return Layer(*v["liner"]), Layer(*v["comp"]), source


CUSTOM = "My own values"
WALLS = {  # name shown to the user: (liner, composite, source)
    "Plastic liner, generic (SAE J2601 values)": _cited("Kuroki"),
    "Plastic liner, measured on a 36 L tank": _cited("Bourgeois"),
    "Plastic liner, 29 L tank (Molkov et al. 2019)": _cited("Molkov"),
    "Plastic liner, 29 L tank (Melideo & Desideri 2024)": _cited("Melideo"),
    "Aluminium liner (Woodfield et al. 2008)": (AL_LINER_WOODFIELD, FRP_WOODFIELD, "Woodfield, Monde & Takano 2008, Table 2"),
}
DEFAULT_WALL = next(iter(WALLS))
STEEL_WALL = "Steel (34CrMo4)"  # large tanks only; both layers of the model are steel
ALUMINIUM_WALL = "Aluminium liner, generic composite"  # large tanks only: the wall the 322 L type 3 tank was tested with
LARGE_WALLS = {**{k: v for k, v in WALLS.items() if k.startswith("Plastic")},
               ALUMINIUM_WALL: (AL_LINER_WOODFIELD, WALLS[DEFAULT_WALL][1], f"liner: Woodfield et al. 2008, Table 2; composite: {WALLS[DEFAULT_WALL][2]}"),
               STEEL_WALL: (STEEL, STEEL, "Richter, steel no. 41 (34CrMo4) at 50 C")}


def with_type(wall: str) -> str:
    """Wall name with the usual tank type number: 1 all steel, 3 metal liner and 4 plastic liner, both fully wrapped in composite.
    "Plastic liner" is dropped, to fit the menu."""
    kind = {"Steel": 1, "Aluminium": 3, "Plastic": 4}.get(wall.split()[0])
    short = wall.removeprefix("Plastic liner, ")
    return f"Type {kind}: {short[0].lower()}{short[1:]}" if kind else wall


MIN_TANK_L = 5.0  # each; far below any vehicle tank
TIME_LIMIT_S = 20.0  # a normal run takes well under a second; extreme inputs can stall the integrator
# Span of the fills the model was compared with (docs/validation-*.md): tank size, fill time, fuel temperature, starting
# temperature, final pressure. The shortest fill took 186 s, given here as 3 minutes (one
# fill of the 322 L tank took 151 s, but ended only 66 % full). Each range is checked on its own.
TESTED = dict(tank_L=(29.0, 322.0), fill_s=(180.0, 1200.0), fuel_C=(-40.0, 44.0), start_C=(-13.5, 50.0), final_MPa=(39.9, 84.0))
# The same for large type 4 tanks (docs/large-tanks.md). Fuel temperature is the average over each fill. The size range starts at the 244 L
# tank; the others come from the 531 and 1544 L tanks alone, because a 5-minute fill of 244 L says little about a trailer vessel.
TESTED_LARGE = dict(tank_L=(244.0, 1544.0), fill_h=(0.3, 1.7), fuel_C=(-26.0, 21.0), start_C=(3.5, 41.4), final_MPa=(14.8, 46.7))
# The same for a type 3 (aluminium-lined) tank filled at constant flow: the 39, 40, 130, 205 and 322 L tanks.
TESTED_TYPE3 = dict(tank_L=(39.0, 322.0), fill_h=(0.04, 0.33), fuel_C=(-19.0, 44.0), start_C=(-5.1, 36.0), final_MPa=(24.3, 81.8))

CAVEATS = (
    "Results are for a generic tank. This is not a fuelling recommendation.",
    "Against published tests on six tanks of 29 to 205 L (types 3 and 4) the model usually predicted gas that is too hot: by 3 to 8 °C on most fills, by "
    "up to 27 °C on one thick-walled tank, and up to 3 °C too cold on another. On 244 and 322 L tanks (four fills) it was within 2 °C, and on 531 and 1,544 L "
    "tanks 2 to 7 °C too cold. Comparisons between designs are more reliable than absolute temperatures.",
    "The gas has one temperature. Hot spots are checked with a mixing rule, not calculated.",
    "The calibration uncertainty covers only the gas-to-wall heat transfer, not the wall properties or the errors above.",
    "Metal end fittings, extra wall in the domes and changing fuel temperature are left out. Pressure rises in a straight line.",
)
CAVEATS_LARGE = (
    "Model results, not a filling procedure. Always use the limits in the vessel's own approval.",
    "The model and its calibration are the same as for vehicle tanks. On the two largest tanks it was tested on (type 4, 531 and 1,544 L, 13 fills) "
    "it predicted gas that is 2 to 7 °C too cold, in fast and slow fills alike, so allow for that near the limit. On 244 L (type 4) and 322 L (type 3) tanks, filled in 3 to "
    "10 minutes, it was within 2 °C (four fills).",
    "No measured fill of a type 1 (steel) vessel was found to test it on, and none of a type 3 tank above 322 L.",
    "The gas has one temperature. Long vessels can have hotter gas at the top or the far end, above all without an injector.",
    "The calibration uncertainty covers only the gas-to-wall heat transfer, not the wall properties or the errors above.",
    "Flow and supply temperature are constant. Piping, valves and compressor limits are left out.",
)


@dataclass(frozen=True)
class Inputs:
    total_volume_L: float = 125.0
    n_tanks: int = 1
    length_over_diameter: float = 2.0  # straight section over inner diameter
    liner_mm: float = 4.0
    composite_mm: Optional[float] = None  # None: 10 % of the inner diameter, as in the geometry study
    wall: str = DEFAULT_WALL
    # (k W/m/K, density kg/m3, cp J/kg/K); used only when wall is CUSTOM
    custom_liner: Optional[tuple] = None
    custom_composite: Optional[tuple] = None
    injector_mm: float = 4.0  # only used for the mixing check
    ambient_C: float = 20.0
    start_C: Optional[float] = None  # gas and wall before the fill; None: same as ambient
    fuel_C: float = -40.0
    start_MPa: float = 2.0
    fill_time_s: float = 180.0  # from the starting pressure to 70 MPa, or to final_MPa if stop_when_full is off
    # On: pressure keeps rising at the same rate until the tank is 100 % full, the gas reaches 85 C or the pressure reaches
    # 87.5 MPa, whichever comes first. Off: the fill ends at final_MPa, whatever the temperature and state of charge.
    stop_when_full: bool = True
    final_MPa: float = 70.0  # only used when stop_when_full is off
    # Large tanks and trailers only. The flow is constant and shared by all vessels; fill_time_s is not used.
    fill_type: str = VEHICLE
    vessel: Optional[str] = None  # one of VESSELS, which sets size and wall; None: the sizes given above
    flow_kg_per_h: float = 150.0
    rated_MPa: float = P_NOMINAL_MPA  # settled pressure at 15 C that counts as full
    limit_C: float = T_LIMIT_C
    packed: bool = False  # vessels close together

    @property
    def is_large(self) -> bool:
        return self.fill_type == LARGE

    @property
    def each_L(self) -> float:
        return VESSELS[self.vessel].volume_m3 * 1e3 if self.is_large and self.vessel else self.total_volume_L / self.n_tanks

    @property
    def rated(self) -> float:
        """Rated pressure (MPa)."""
        return self.rated_MPa if self.is_large else P_NOMINAL_MPA

    @property
    def limit(self) -> float:
        """Highest gas temperature allowed (C)."""
        return self.limit_C if self.is_large else T_LIMIT_C

    @property
    def initial_C(self) -> float:
        return self.ambient_C if self.start_C is None else self.start_C

    @property
    def ramp_MPa_per_min(self) -> float:
        end = P_NOMINAL_MPA if self.stop_when_full else self.final_MPa
        return 60.0 * (end - self.start_MPa) / self.fill_time_s

    @property
    def could_be_too_cold_by_C(self) -> float:
        return TOO_COLD_LARGE_C if self.is_large or self.each_L > TESTED["tank_L"][1] else TOO_COLD_C

    @property
    def expected_error(self) -> Optional[str]:
        """Which way the result is probably wrong, for tanks larger than those the model gets about right."""
        if self.each_L <= TESTED["tank_L"][1]:
            return None
        text = f"The real gas is probably hotter than shown. On the two largest tanks tested (type 4, 531 and 1,544 L), the model was 2 to {TOO_COLD_LARGE_C:.0f} °C too cold, in fast and slow fills alike"
        if self.layers()[0] is STEEL:
            return text + ". Steel vessels have never been tested, so for them this is only the best guess."
        if self.layers()[0] is AL_LINER_WOODFIELD:
            return text + ". No type 3 tank this large has been tested, so here it is only the best guess."
        return text + (". This vessel is larger still." if self.each_L > TESTED_LARGE["tank_L"][1] else ".")

    def layers(self) -> tuple:
        if self.wall == CUSTOM:
            return Layer(*self.custom_liner), Layer(*self.custom_composite), "entered by the user"
        if self.is_large and self.vessel:
            return LARGE_WALLS[{1: STEEL_WALL, 3: ALUMINIUM_WALL, 4: DEFAULT_WALL}[VESSELS[self.vessel].kind]]
        return (LARGE_WALLS if self.is_large else WALLS)[self.wall]

    def tank(self) -> TankSpec:
        """One of the ``n_tanks`` identical tanks."""
        if self.is_large and self.vessel:
            return VESSELS[self.vessel].tank()
        liner, comp, _ = self.layers()
        return TankSpec(self.total_volume_L / 1000.0 / self.n_tanks, self.length_over_diameter, liner_t=self.liner_mm / 1000.0,
                        comp_t_fixed=None if self.composite_mm is None else self.composite_mm / 1000.0, liner=liner, comp=comp)

    def scenario(self) -> FillScenario:
        given = dict(T_amb=self.ambient_C + C0, T_fuel=self.fuel_C + C0, P0=self.start_MPa * 1e6,
                     T_init=None if self.start_C is None else self.start_C + C0)
        if self.is_large:
            given.update(mdot=self.flow_kg_per_h / 3600.0 / self.n_tanks, p_nwp=self.rated_MPa * 1e6, T_limit=self.limit_C + C0,
                         h_ext=PACKED_H_EXT if self.packed else OPEN_H_EXT)
            return complete_fill_at_flow(**given) if self.stop_when_full else FillScenario(P_final=self.final_MPa * 1e6, **given)
        if self.stop_when_full:
            return complete_fill(time_to_nwp_s=self.fill_time_s, **given)
        return FillScenario(P_final=self.final_MPa * 1e6, fill_time_s=self.fill_time_s, **given)


@dataclass
class Run:
    inputs: Inputs
    results: dict
    series: pd.DataFrame
    outside_tests: list
    model: dict

    def csv(self) -> bytes:
        return self.series.to_csv(index=False, float_format="%.6g").encode()

    def json(self) -> bytes:
        """Everything needed to repeat the run: ``Inputs(**d["inputs"])``."""
        d = dict(inputs=asdict(self.inputs), results=self.results, model=self.model, outside_tested_range=self.outside_tests, expected_error=self.inputs.expected_error,
                 caveats=CAVEATS_LARGE if self.inputs.is_large else CAVEATS)
        return json.dumps(d, indent=2, allow_nan=False, ensure_ascii=False).encode()

    def png(self) -> bytes:
        return _figure(self)

    def file_stem(self) -> str:
        i = self.inputs
        if i.is_large:
            return f"h2fill_{i.n_tanks}x{i.each_L:.0f}L_{i.flow_kg_per_h:g}kgph_supply{i.fuel_C:.0f}C"
        return f"h2fill_{i.n_tanks}x{round(i.total_volume_L / i.n_tanks, 1):g}L_{i.fill_time_s:.0f}s_fuel{i.fuel_C:.0f}C"


class _Deadline:
    """Property backend that gives up after ``seconds``, so that no input can leave the page waiting for ever."""

    def __init__(self, props, seconds: float):
        self._props, self._end, self._seconds = props, time.monotonic() + seconds, seconds
        self.name = props.name

    def __getattr__(self, attr):
        if time.monotonic() > self._end:
            raise RuntimeError(f"stopped after {self._seconds:.0f} s without an answer")
        return getattr(self._props, attr)


def problems(i: Inputs, props=None) -> list:
    """Reasons these inputs cannot be simulated, in words a user can act on."""
    out = []
    if i.fill_type not in (VEHICLE, LARGE):
        return [f"Unknown type of fill: {i.fill_type}."]
    if i.is_large and i.vessel and i.vessel not in VESSELS:
        return [f"Unknown vessel: {i.vessel}."]
    if i.is_large and min(i.flow_kg_per_h, i.rated_MPa) <= 0:
        return ["Flow and rated pressure must be above zero."]
    if i.wall == CUSTOM:
        given = (i.custom_liner or ()) + (i.custom_composite or ())
        if len(given) != 6 or min(given) <= 0:
            out.append("Enter conductivity, density and heat capacity above zero for both wall layers.")
    elif i.wall not in (LARGE_WALLS if i.is_large else WALLS):
        out.append(f"Unknown wall: {i.wall}.")
    if min(i.total_volume_L, i.liner_mm, i.injector_mm, i.fill_time_s, i.start_MPa) <= 0 or i.n_tanks < 1:
        out.append("Volume, tank count, thicknesses, injector diameter, starting pressure and fill time must be above zero.")
    elif i.total_volume_L / i.n_tanks < MIN_TANK_L:
        out.append(f"Each tank must hold at least {MIN_TANK_L:.0f} L. Use fewer tanks or a larger total volume.")
    if i.composite_mm is not None and i.composite_mm <= 0:
        out.append("Composite thickness must be above zero.")
    if i.length_over_diameter < 0:
        out.append("Length over diameter cannot be negative.")
    if i.stop_when_full and i.start_MPa >= i.rated:
        out.append(f"Starting pressure must be below {i.rated:g} MPa.")
    if not i.stop_when_full and i.final_MPa <= i.start_MPa:
        out.append("Final pressure must be higher than the starting pressure.")
    if i.initial_C >= i.limit:
        out.append(f"The tank already starts at or above {i.limit:.0f} °C.")
    if not out and (i.stop_when_full or i.is_large):
        props = props or get_props()
        if props.rho_PT(i.start_MPa * 1e6, i.initial_C + C0) >= props.rho_PT(i.rated * 1e6, T_REF_SOC):
            out.append("The tank is already full at this starting pressure and temperature. Lower the starting pressure.")
    return out


def outside_tests(i: Inputs, end_MPa: float, duration_s: float = 0.0) -> list:
    """Inputs, and the pressure and time the fill ended at, beyond anything the model was compared with."""
    if i.is_large:
        type3 = i.layers()[0] is AL_LINER_WOODFIELD
        tested = TESTED_TYPE3 if type3 else TESTED_LARGE
        checks = (("Type 3 vessel size" if type3 else "Vessel size", i.each_L, "L each", "tank_L"), ("Fill time", duration_s / 3600.0, "h", "fill_h"), ("Supply temperature", i.fuel_C, "°C", "fuel_C"),
                  ("Starting temperature", i.initial_C, "°C", "start_C"), ("Final pressure", end_MPa, "MPa", "final_MPa"))
        digits = {"fill_h": 2} if type3 else {}  # type 3 tanks were filled in minutes
        out = [f"{name} {x:,g} {unit} (tested: {a:,g} to {b:,g})" for name, v, unit, key in checks for a, b in [tested[key]] for x in [round(v, digits.get(key, 1))]
               if not a <= x <= b]
        return out + (["Steel wall (never tested)"] if i.layers()[0] is STEEL else [])
    checks = (("Tank size", i.total_volume_L / i.n_tanks, "L each", "tank_L"), ("Fill time", i.fill_time_s, "s", "fill_s"),
              ("Fuel temperature", i.fuel_C, "°C", "fuel_C"), ("Starting temperature", i.initial_C, "°C", "start_C"),
              ("Final pressure", end_MPa, "MPa", "final_MPa"))
    return [f"{name} {round(v, 1):g} {unit} (tested: {TESTED[key][0]:g} to {TESTED[key][1]:g})" for name, v, unit, key in checks
            if v > TESTED[key][1] or (v < TESTED[key][0] and not (key == "final_MPa" and i.stop_when_full))]


def calibration() -> tuple:
    """Calibrated convection multiplier and the range the calibration cannot rule out (saved by validate_woodfield.py)."""
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
    return h, float(b.h_lo), float(b.h_hi)


def _version() -> Optional[str]:
    try:
        p = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        return p.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def run(i: Inputs, props=None, time_limit_s: float = TIME_LIMIT_S) -> Run:
    """Simulate the fill. Raises ValueError, with a readable message, for inputs that cannot be simulated, and RuntimeError if
    the integration fails or takes longer than ``time_limit_s``."""
    props = _Deadline(props or get_props(), time_limit_s)
    bad = problems(i, props)
    if bad:
        raise ValueError(" ".join(bad))
    tank, sc, n = i.tank(), i.scenario(), i.n_tanks
    h, h_lo, h_hi = calibration()
    r, *band = (simulate(tank, sc, props=props, h_scale=x) for x in (h, h_lo, h_hi))
    peaks, socs = [x.T_gas_max - C0 for x in (r, *band)], [100.0 * x.soc for x in (r, *band)]
    ended_by = "temperature" if r.stopped_at_T else "full" if r.stopped_at_soc else "pressure"
    if i.is_large:  # the highest flow that fills the vessels completely before the gas reaches the limit
        shortest_h = FASTEST_SMALL_FILL_H if i.each_L <= TESTED_TYPE3["tank_L"][1] else FASTEST_FILL_H
        need = fastest_fill(tank, i.ambient_C, i.fuel_C, props, i.rated_MPa * 1e6, i.limit_C, P0=sc.P0, h_ext=sc.h_ext, T_init_C=i.start_C, hours=(shortest_h, 48.0), h_scale=h)
        answer = dict(fastest_flow_kg_per_h=need["kg_per_h"] * n, fastest_fill_h=need["fill_h"], fastest_flow_status=need["status"])
    else:  # with stop_when_full, the warmest fuel that still fills the tank before the gas reaches the limit
        need = required_fuel_temp(tank, sc, props, h)
        answer = dict(warmest_fuel_C=float(need["T_fuel_max_C"]), warmest_fuel_status=need["status"], coldest_fuel_searched_C=LO_FUEL_C)
    _, speed = inlet_speed(r, sc.T_fuel, i.injector_mm / 1000.0, props)
    m_full = tank.volume_m3 * props.rho_PT(sc.p_nwp, T_REF_SOC)

    peak = r.T_gas_max - C0
    results = dict(
        peak_gas_C=peak, peak_gas_low_C=min(peaks), peak_gas_high_C=max(peaks), time_of_peak_s=r.t_at_max,
        ended_by=ended_by, within_limit=bool(peak <= i.limit + 1e-6), limit_C=i.limit, final_gas_C=r.T_gas_final - C0,
        peak_inner_wall_C=float(r.T_wall_in.max()) - C0,
        state_of_charge_pct=socs[0], state_of_charge_low_pct=min(socs), state_of_charge_high_pct=max(socs), fill_duration_s=r.t_fill_end,
        end_pressure_MPa=float(r.P[-1]) / 1e6,
        hydrogen_added_kg=float(r.m[-1] - r.m[0]) * n, hydrogen_final_kg=float(r.m[-1]) * n, peak_flow_g_per_s=r.mdot_peak * n * 1e3,
        **answer,
        slowest_inlet_speed_m_per_s=float(speed[1:].min()), required_inlet_speed_m_per_s=V_CRITICAL,
        largest_mixed_injector_mm=largest_mixed_injector(r, sc.T_fuel, props) * 1e3,
        well_mixed=bool(speed[1:].min() >= V_CRITICAL),
        tank_volume_L=tank.volume_m3 * 1e3, inner_diameter_mm=tank.D * 1e3, straight_length_mm=tank.lam * tank.D * 1e3,
        composite_mm=tank.comp_t * 1e3, wall_mm=(tank.liner_t + tank.comp_t) * 1e3, wall_area_per_volume_per_m=tank.s_over_v)
    results = {k: None if isinstance(v, float) and not np.isfinite(v) else v for k, v in results.items()}
    series = pd.DataFrame({
        "time_s": r.t, "gas_C": r.T_gas - C0, "inner_wall_C": r.T_wall_in - C0, "liner_composite_interface_C": r.T_interface - C0,
        "outer_surface_C": r.T_outer - C0, "pressure_MPa": r.P / 1e6, "flow_total_g_per_s": r.mdot * n * 1e3,
        "hydrogen_total_kg": r.m * n, "state_of_charge_pct": 100.0 * r.m / m_full, "heat_to_wall_total_kW": r.Q_wall * n / 1e3})
    model = dict(code_version=_version(), properties=r.backend, wall_source=i.layers()[2], h_scale=h, h_scale_range=[h_lo, h_hi])
    return Run(i, results, series, outside_tests(i, results["end_pressure_MPa"], results["fill_duration_s"]), model)


def _figure(run: Run) -> bytes:
    from matplotlib.figure import Figure  # not pyplot, which is not safe when several users run at once

    s, i, ink, ink2, grid = run.series, run.inputs, "#191919", "#666666", "#e7e7e7"
    t = s.time_s / 3600.0 if i.is_large else s.time_s
    fig = Figure(figsize=(8, 7), facecolor="white", layout="constrained")
    ax = fig.subplots(3, 1, sharex=True, height_ratios=(2.4, 1, 1))
    for (col, name), c in zip(TEMPERATURES.items(), COLOURS):
        ax[0].plot(t, s[col], color=c, lw=2, label=name)
    ax[0].axhline(i.limit, color=ink2, lw=1, ls="--", label=f"{i.limit:.0f} °C gas limit")
    ax[0].set_ylabel("Temperature (°C)", color=ink2)
    ax[0].legend(frameon=False, fontsize=9, ncols=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), labelcolor=ink)
    ax[1].plot(t, s.pressure_MPa, color=COLOURS[0], lw=2)
    ax[1].set_ylabel("Pressure (MPa)", color=ink2)
    if i.is_large:  # the flow is constant, so show how full the vessels are
        ax[2].plot(t, s.state_of_charge_pct, color=COLOURS[0], lw=2)
    else:
        ax[2].plot(t[1:], s.flow_total_g_per_s[1:], color=COLOURS[0], lw=2)
    ax[2].set_ylabel("Full (%)" if i.is_large else "Total flow (g/s)", color=ink2)
    ax[2].set_ylim(bottom=0)
    ax[2].set_xlabel("Time (h)" if i.is_large else "Time (s)", color=ink2)
    for a in ax:
        a.grid(color=grid, lw=0.8)
        a.spines[["top", "right"]].set_visible(False)
        a.spines[["left", "bottom"]].set_color("#c2c2c2")
        a.tick_params(colors=ink2)
    how = (f"{run.results['fill_duration_s'] / 3600:.1f} h at {i.flow_kg_per_h:g} kg/h, {i.fuel_C:.0f} °C supply" if i.is_large
           else f"{run.results['fill_duration_s']:.0f} s fill, {i.fuel_C:.0f} °C fuel")
    fig.suptitle(f"{i.n_tanks} × {round(i.each_L, 1):,g} L, {how}, {i.ambient_C:.0f} °C "
                 f"ambient\npeak gas {run.results['peak_gas_C']:.1f} °C, {run.results['state_of_charge_pct']:.0f} % full (model result)", fontsize=11, color=ink)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160)
    return buf.getvalue()


TEMPERATURES = {"gas_C": "Gas", "inner_wall_C": "Inner wall", "liner_composite_interface_C": "Liner/composite interface",
                "outer_surface_C": "Outer surface"}
COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600")
