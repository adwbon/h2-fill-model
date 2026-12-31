"""Large tanks (244 to 1544 L) with measured fills to test the model on, and hydrogen trailer vessels.

Data and sources: ``data/large_tanks``. Every choice below was fixed before the first run, except the wall of the 244 L tank,
which was first derived from its weight (still available) and then matched to its published heat capacities.

The wall layers of the plastic-lined vessels are not published. The liner is taken as 5 mm (the generic value of the PRHYDE project
for large tanks) and the composite thickness follows from the published weight, outside diameter and water volume. The nominal
wall properties are the SAE J2601 values used everywhere else in the project.

Tank types: 1 all steel, 2 steel or aluminium with hoop wrapping, 3 metal liner fully wrapped in composite, 4 plastic liner fully
wrapped. Types 3 and 4 are tested here on measured fills; type 1 is only predicted and type 2 is left out.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from scipy.optimize import brentq, fsolve

from .tank import AL_LINER_WOODFIELD, CFRP_RADIAL, HDPE_LINER, FillScenario, Layer, TankSpec, complete_fill_at_flow, simulate

DATA = Path(__file__).resolve().parents[2] / "data" / "large_tanks"
C0, BAR, ATM = 273.15, 1e5, 1.01325e5
LINER_T = 0.005
# 34CrMo4 (EN 1.7220, close to 4130X) at 50 C: Richter, "Die physikalischen Eigenschaften der Staehle", steel no. 41
STEEL = Layer(k=41.6, rho=7812.0, cp=468.0)


def composite_from_weight(outside_d: float, volume: float, weight: float, liner_t: float = LINER_T, boss_kg: float = 0.0,
                          liner: Layer = HDPE_LINER, comp: Layer = CFRP_RADIAL) -> tuple:
    """Composite thickness, inner diameter and length without bosses (m) of a cylinder with hemispherical ends that has the given
    outside diameter (m), water volume (m3) and weight (kg). ``boss_kg`` of the weight is end fittings."""
    def shape(c):
        D = outside_d - 2 * (liner_t + c)
        return D, (volume - np.pi * D ** 3 / 6) / (np.pi * D ** 2 / 4)

    def excess(c):
        D, L = shape(c)

        def shell(a, b):
            return np.pi / 4 * (b * b - a * a) * L + np.pi / 6 * (b ** 3 - a ** 3)

        return liner.rho * shell(D, D + 2 * liner_t) + comp.rho * shell(D + 2 * liner_t, outside_d) + boss_kg - weight

    c = brentq(excess, 0.001, 0.12)
    D, L = shape(c)
    return c, D, L + outside_d


def cylinder(volume: float, D: float, **kw) -> TankSpec:
    """Tank of given volume (m3) and inner diameter (m)."""
    return TankSpec(volume, lam=4.0 * (volume / (np.pi * D ** 3) - 1.0 / 6.0), **kw)


@dataclass(frozen=True)
class Vessel:
    name: str
    volume_m3: float
    p_nwp: float  # Pa
    T_limit_C: float  # highest gas temperature the maker or standard allows (assumed for the 1745 L and 322 L vessels)
    outside_d: float  # m
    length_m: float  # published, with end fittings
    steel_t: Optional[float] = None  # m; wall of a steel tube
    weight_kg: Optional[float] = None
    kind: int = 4  # tank type: 1 steel, 3 metal liner, 4 plastic liner

    def tank(self, liner_t: float = LINER_T, boss_kg: float = 0.0, liner: Layer = HDPE_LINER, comp: Layer = CFRP_RADIAL) -> TankSpec:
        """The other arguments apply to type 4 only."""
        if self.kind == 3:
            return tank_type3(self.volume_m3, self.outside_d)
        if self.steel_t is not None:  # one metal: the model's two layers are both steel
            return cylinder(self.volume_m3, self.outside_d - 2 * self.steel_t, liner_t=self.steel_t / 4, comp_t_fixed=0.75 * self.steel_t,
                            liner=STEEL, comp=STEEL)
        c, D, _ = composite_from_weight(self.outside_d, self.volume_m3, self.weight_kg, liner_t, boss_kg)
        return cylinder(self.volume_m3, D, liner_t=liner_t, comp_t_fixed=c, liner=liner, comp=comp)


FERRY = Vessel("Type 4 ferry tank, 1,544 L, 250 bar", 1.544, 25e6, 82.0, 0.653, 5.689, weight_kg=342)
# the 322 L tank tested below; 85 C is the usual limit for vehicle tanks
TYPE3_322 = Vessel("Type 3 (aluminium), 322 L, 350 bar", 0.322, 35e6, 85.0, 0.415, 3.165, weight_kg=140, kind=3)
TRAILER = (
    Vessel("Type 1 (steel), 2,577 L, 166 bar", 2.577, 16.55e6, 65.0, 0.559, 12.19, steel_t=0.0136, kind=1),
    Vessel("Type 1 (steel), 2,210 L, 250 bar", 2.210, 25e6, 65.0, 0.559, 10.985, steel_t=0.0184, kind=1),
    Vessel("Type 4 (plastic), 1,745 L, 250 bar", 1.745, 25e6, 82.0, 0.693, 5.690, weight_kg=347),
    Vessel("Type 4 (plastic), 8,500 L, 250 bar", 8.500, 25e6, 82.0, 1.087, 11.67, weight_kg=2175),
)

# --------------------------------------------------------------------------- measured fills
FERRY_AMBIENT_C = {1: 25.0, 2: 17.0, 3: 37.0, 4: 33.4, 5: 27.5, 6: 19.0, 7: 22.8, 8: 21.4, 9: 12.8, 10: 7.0}
FERRY_REPORT_TEST = {6: 5, 7: 7, 8: 8, 9: 9, 10: 11}  # fills 6-10 here: test number in the DOE report they come from
FERRY_FILLS = tuple(FERRY_AMBIENT_C)


def ferry_fill(experiment: int, h_ext: float = 8.0) -> tuple:
    """Scenario and measured history of one ferry-tank fill, with the measured in-tank pressure and inlet temperature. The gas and
    wall start at the measured mean gas temperature."""
    if experiment in FERRY_REPORT_TEST:
        d = pd.read_csv(DATA / "ferry_1544L_more_fills.csv").query("test == @FERRY_REPORT_TEST[@experiment]")
    else:
        d = pd.read_csv(DATA / "ferry_1544L_fills.csv").query("experiment == @experiment")
    t = d.t_min.values * 60.0
    P = np.maximum.accumulate(d.P_barg.values * BAR + ATM + 1.0 * np.arange(len(d)))  # strictly rising
    sc = FillScenario(T_amb=FERRY_AMBIENT_C[experiment] + C0, T_init=float(d.T_gas_mean_C.iloc[0]) + C0, T_fuel=(t, d.T_inlet_C.values + C0),
                      p_schedule=(t, P), h_ext=h_ext, p_nwp=FERRY.p_nwp)
    return sc, d


# 531 L tank: 500 mm bore (Bourgeois et al. 2017, Table 4). Its weight is not published, so the composite is scaled from the maker's
# other 500 bar vessel (347 L, 520 mm, 180 kg) by diameter.
def tank_531(liner_t: float = LINER_T, comp_t: Optional[float] = None, liner: Layer = HDPE_LINER, comp: Layer = CFRP_RADIAL) -> TankSpec:
    if comp_t is None:
        c, D, _ = composite_from_weight(0.520, 0.347, 180.0, liner_t)
        comp_t = c / D * 0.500
    return cylinder(0.531, 0.500, liner_t=liner_t, comp_t_fixed=comp_t, liner=liner, comp=comp)


def fill_531(h_ext: float = 17.0) -> tuple:
    """The 103-minute fill: 29.24 to 463 bar at 0.07 bar/s (straight line, as described), measured inlet temperature. Outside: the
    authors give 12 W/m2K for the wind that day, plus radiation at emissivity 0.8 (about 5)."""
    d = pd.read_csv(DATA / "carrere_531L_fill.csv")
    t = np.array([0.0, 6200.0])
    sc = FillScenario(T_amb=28.0 + C0, T_init=28.4 + C0, T_fuel=(d.t_s.values, d.T_inlet_C.values + C0), p_schedule=(t, np.array([29.24, 463.0]) * BAR),
                      h_ext=h_ext, p_nwp=50e6)
    return sc, d


# 244 to 350 L vehicle tanks filled at ZBT for the PRHYDE project, and a 320 L one at HyCentA. Published for the first two: outside
# diameter (maker) and heat capacity of liner and composite (Ammouri et al. 2023, Table 2).
def wall_from_heat_capacity(outside_d: float, volume: float, liner_J_K: float, comp_J_K: float, liner: Layer, comp: Layer) -> tuple:
    """Liner and composite thickness (m) that give the published heat capacities (J/K) at the published outside diameter and volume."""
    def miss(x):
        tl, tc = x
        D = outside_d - 2 * (tl + tc)
        L = (volume - np.pi * D ** 3 / 6) / (np.pi * D ** 2 / 4)

        def shell(a, b):
            return np.pi / 4 * (b * b - a * a) * L + np.pi / 6 * (b ** 3 - a ** 3)

        return [liner.rho * liner.cp * shell(D, D + 2 * tl) / liner_J_K - 1, comp.rho * comp.cp * shell(D + 2 * tl, outside_d) / comp_J_K - 1]

    tl, tc = fsolve(miss, [0.005, 0.03])
    return float(tl), float(tc)


def tank_244(derived: bool = False, bore: Optional[float] = None, liner: Layer = HDPE_LINER, comp: Layer = CFRP_RADIAL) -> TankSpec:
    """Type 4, 244 L, 700 bar. ``derived``: wall from the weight and a 5 mm liner, as for the other plastic-lined tanks, instead of
    the published heat capacities. ``bore`` (m): the same heat capacities in a narrower, longer tank (the nominal one is 15 % shorter than
    published, end fittings included)."""
    if bore is not None:
        L = (0.244 - np.pi * bore ** 3 / 6) / (np.pi * bore ** 2 / 4)

        def grow(d, J_K, layer):  # thickness of a layer of heat capacity J_K outside diameter d
            return brentq(lambda t: layer.rho * layer.cp * (np.pi / 4 * ((d + 2 * t) ** 2 - d * d) * L + np.pi / 6 * ((d + 2 * t) ** 3 - d ** 3)) - J_K, 1e-4, 0.2)

        tl = grow(bore, 37e3, HDPE_LINER)
        return cylinder(0.244, bore, liner_t=tl, comp_t_fixed=grow(bore + 2 * tl, 169e3, CFRP_RADIAL), liner=liner, comp=comp)
    if derived:
        tc, _, _ = composite_from_weight(0.530, 0.244, 188.0)
        tl = LINER_T
    else:
        tl, tc = wall_from_heat_capacity(0.530, 0.244, 37e3, 169e3, HDPE_LINER, CFRP_RADIAL)
    return cylinder(0.244, 0.530 - 2 * (tl + tc), liner_t=tl, comp_t_fixed=tc, liner=liner, comp=comp)


def tank_type3(volume: float = 0.322, outside_d: float = 0.415, liner: Layer = AL_LINER_WOODFIELD, comp: Layer = CFRP_RADIAL) -> TankSpec:
    """Type 3, 350 bar: the 322 L tank, or the 320 L one (417 mm), whose wall is not published and is taken to be the same."""
    tl, tc = wall_from_heat_capacity(0.415, 0.322, 40e3, 107e3, AL_LINER_WOODFIELD, CFRP_RADIAL)
    return cylinder(volume, outside_d - 2 * (tl + tc), liner_t=tl, comp_t_fixed=tc, liner=liner, comp=comp)


def tank_350(liner: Layer = HDPE_LINER, comp: Layer = CFRP_RADIAL) -> TankSpec:
    """Type 4, 500 bar, 341 L by the maker's figure. Wall not published: taken from another maker's 347 L, 500 bar vessel."""
    tc, D, _ = composite_from_weight(0.520, 0.347, 180.0)
    return cylinder(0.341, D, liner_t=LINER_T, comp_t_fixed=tc, liner=liner, comp=comp)


ZBT = {("322L_type3", 1): 22.5, ("322L_type3", 12): 17.7, ("244L_type4", 2): 12.5, ("244L_type4", 14): 15.0,
       ("350L_type4", 26): 5.5}  # ambient (C): not published, taken as the inlet temperature before the fill


def zbt_fill(tank: str, test: int, h_ext: float = 8.0) -> tuple:
    """Scenario, and the times (s) and mean gas temperatures (C) measured, for one fill at ZBT with its measured tank pressure and inlet
    temperature. The gas and wall start at the measured mean gas temperature."""
    d = pd.read_csv(DATA / "zbt_histories.csv").query("tank == @tank and test == @test")
    (tp, P), (ti, Ti), (tg, Tg) = (d[d.quantity == q][["t_s", "value"]].to_numpy().T for q in ("P_barg", "T_inlet_C", "T_gas_mean_C"))
    sc = FillScenario(T_amb=ZBT[tank, test] + C0, T_init=Tg[0] + C0, T_fuel=(ti, Ti + C0), p_schedule=(tp, P * BAR + ATM), h_ext=h_ext,
                      p_nwp={"322L_type3": 35e6, "244L_type4": 70e6, "350L_type4": 50e6}[tank])
    return sc, tg, Tg


def hycenta_fill(row, props, inlet: str = "ramp", mass_error_kg: float = 0.0, expansion: float = 0.01) -> tuple:
    """Scenario and mean gas temperature (C) for one row of ``klopcic_320L_type3.csv``: 30 to 350 bar at a steady rate.

    The temperature is not a sensor reading. It follows from the hydrogen added, the pressure and the volume, which grows by
    ``expansion``. The inlet history of fills 4-12 is described but not given in numbers: "ramp" goes from 5 C to the target in 3 minutes,
    "target" is at the target all along, "slow" reaches it only at the end. Fills 1-3 had no chilling."""
    Ta, V, t = row.T_ambient_C + C0, 0.320, 320.0 / row.ramp_actual_bar_per_min * 60.0
    m = V * props.rho_PT(3e6, Ta) + row.mass_added_kg + mass_error_kg
    T = brentq(lambda x: props.P(x, m / (V * (1 + expansion))) - 35e6, 180.0, 500.0) - C0
    Tf = row.T_supply_C + C0
    if row.test > 3 and inlet != "target":
        Tf = (np.array([0.0, 180.0 if inlet == "ramp" else t, 1e5]), np.array([5.0 + C0, Tf, Tf]))
    return FillScenario(T_amb=Ta, T_fuel=Tf, P0=3e6, P_final=35e6, fill_time_s=t, p_nwp=35e6), T


def fast_fill_531(fill: str, h_ext: float = 17.0) -> tuple:
    """Two 28-minute fills of the same tank ("A" and "B"), with measured pressure and inlet temperature. Ambient is not published; the tank
    is taken to start at it."""
    d = pd.read_csv(DATA / "hytransfer_531L_fast_fills.csv").query("fill == @fill")
    t, T0 = d.t_s.values, float(d.T_gas_mean_C.iloc[0]) + C0
    P = np.maximum.accumulate(d.P_MPa.values * 1e6 + np.arange(len(d)))
    return FillScenario(T_amb=T0, T_init=T0, T_fuel=(t, d.T_inlet_C.values + C0), p_schedule=(t, P), h_ext=h_ext, p_nwp=50e6), d


# --------------------------------------------------------------------------- trailers
def fastest_fill(tank: TankSpec, T_amb_C: float, T_fuel_C: float, props, p_nwp: float, T_limit_C: float, P0: float = 2e6, h_ext: float = 8.0,
                 T_init_C: Optional[float] = None, hours=(0.05, 48.0), **kw) -> dict:
    """Highest constant flow that fills the vessel completely without the gas passing its temperature limit.

    Peak temperature rises with flow. The search covers fills lasting between the two ``hours``. Status: ``ok``; ``any_speed`` if even
    the fastest of them stays below the limit; ``never`` if the slowest does not. Flow is per vessel."""
    T0 = (T_amb_C if T_init_C is None else T_init_C) + C0
    m = tank.volume_m3 * (props.rho_PT(p_nwp, 288.15) - props.rho_PT(P0, T0))  # hydrogen needed
    cache = {}

    def run(x):  # x: log of the fill time in hours
        if x not in cache:
            sc = complete_fill_at_flow(T_amb_C + C0, P0, m / (float(np.exp(x)) * 3600.0), T_limit=T_limit_C + C0, p_nwp=p_nwp, T_fuel=T_fuel_C + C0,
                                       h_ext=h_ext, T_init=None if T_init_C is None else T0)
            cache[x] = simulate(tank, replace(sc, T_stop=None), props=props, **kw)  # with the stop, no fill would pass the limit
        return cache[x]

    def over(x):
        return run(x).T_gas_max - C0 - T_limit_C

    a, b = np.log(hours[0]), np.log(hours[1])
    if over(a) <= 0:
        x, status = a, "any_speed"
    elif over(b) > 0:
        x, status = b, "never"
    else:
        x, status = brentq(over, a, b, xtol=1e-3), "ok"
    r = run(x)
    return dict(status=status, fill_h=r.t_fill_end / 3600.0, T_gas_max_C=r.T_gas_max - C0, T_outer_max_C=float(r.T_outer.max()) - C0, soc=r.soc,
                P_end_MPa=float(r.P[-1]) / 1e6, kg=float(r.m[-1] - r.m[0]), kg_per_h=float(r.m[-1] - r.m[0]) / (r.t_fill_end / 3600.0),
                h_mean=float(np.mean(r.h_conv[1:])), result=r)


def shortest_fill(vessel: Vessel, T_amb_C: float, T_fuel_C: float, props, tank: Optional[TankSpec] = None, T_limit_C: Optional[float] = None, **kw) -> dict:
    """``fastest_fill`` for one of the vessels above, at its own rated pressure and temperature limit."""
    return fastest_fill(tank or vessel.tank(), T_amb_C, T_fuel_C, props, vessel.p_nwp, vessel.T_limit_C if T_limit_C is None else T_limit_C, **kw)
