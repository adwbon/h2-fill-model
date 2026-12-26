"""Second Type IV validation: the HyTransfer 36 L tank (Hexagon). Data and sources: ``data/hytransfer_36L``.

Two laboratories filled tanks of this design:
* JRC (de Miguel et al. 2016b): eight fills, start in equilibrium at 20 C and 2 MPa, fuel at -20 C on average. Three
  were well mixed (gas uniform within 5 K), which is what a single-temperature model assumes.
* Air Liquide (Gonin et al., as replotted by Xie et al. 2024): inlet temperature and pressure given as polynomials, but the
  10 mm inlet left the gas stratified by about 51 K, so its sensor average is a weaker target.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from .jrc import lam_for_diameter
from .tank import CFRP_RADIAL, HDPE_LINER, TYPE_IV_SOURCES, FillScenario, Layer, TankSpec

DATA = Path(__file__).resolve().parents[2] / "data" / "hytransfer_36L"
C0 = 273.15
VOLUME_M3 = 0.036
LINER_T = 0.0038  # Xie et al. 2024, Table 1
# JRC sensor coordinates (Fig. 2): liner/composite interface at radius 135 mm, outer surface at 156 mm (OD 312 mm)
D_IN, COMP_T = 2 * (0.135 - LINER_T), 0.156 - 0.135
PRIMARY = "Xie et al. 2024 (this tank)"
_k = list(TYPE_IV_SOURCES)
PROPERTY_SETS = {
    PRIMARY: ((0.414, 914.0, 1799.0), (0.616, 1365.0, 783.0)),
    "SAE J2601 values": None,
    "Molkov et al. 2019 (JRC 29 L)": tuple(TYPE_IV_SOURCES[_k[1]][q] for q in ("liner", "comp")),
    "Melideo & Desideri 2024 (JRC 29 L)": tuple(TYPE_IV_SOURCES[_k[2]][q] for q in ("liner", "comp")),
}


def tank(property_set: str = PRIMARY, D: float = D_IN, comp_t: float = COMP_T) -> TankSpec:
    p = PROPERTY_SETS[property_set]
    liner, comp = (HDPE_LINER, CFRP_RADIAL) if p is None else (Layer(*p[0]), Layer(*p[1]))
    return TankSpec(VOLUME_M3, lam=lam_for_diameter(VOLUME_M3, D), liner_t=LINER_T, comp_t_fixed=comp_t, liner=liner, comp=comp)


# --------------------------------------------------------------------------- Bourgeois et al. 2017 (tank owners' own data)
# Table 4: 37 L, 270 mm inside diameter. Fig. 14: liner 4.1 mm, composite to 27 mm. These add up to 324 mm outside, against
# the published 325 mm; the geometry above gives 312 mm.
MEASURED_VOLUME_M3, MEASURED_D_IN, MEASURED_LINER_T, MEASURED_COMP_T = 0.037, 0.270, 0.0041, 0.0229
BOSS_AREA_SHARE = 0.05  # "the surface of the bosses is only 5% of the wall surface"
BOSS_HEAT_SHARE = 0.23  # "On average through the filling, the flux passing through the bosses is 23% of the total"


def measured_layers(folder: Path = DATA) -> tuple:
    """Liner and composite with the temperature-dependent properties measured on this tank (Table 3, 23-100 C). Mass is
    conserved, so density stays at its 23 C value. End values are held outside the measured range. ``folder`` selects the
    tank (the 40 L Type III tank of the same table has its own data folder)."""
    d = pd.read_csv(folder / "measured_wall_properties.csv")
    out = []
    for name in ("liner", "composite"):
        q = d[d.layer == name]
        T, cp, k = q.T_C.values + C0, q.cp_J_kgK.values.astype(float), q.k_W_mK.values
        out.append(Layer(k[0], float(q.density_kg_m3.iloc[0]), cp[0],
                         k_factor=lambda x, T=T, y=k / k[0]: np.interp(x, T, y),
                         cp_factor=lambda x, T=T, y=cp / cp[0]: np.interp(x, T, y)))
    return tuple(out)


def measured_tank(boss_heat_capacity: float = 0.0, measured_geometry: bool = True) -> TankSpec:
    """The tank with measured wall properties and, if a heat capacity is given, bosses on 5 % of the inner surface."""
    liner, comp = measured_layers()
    if measured_geometry:
        t = TankSpec(MEASURED_VOLUME_M3, lam=lam_for_diameter(MEASURED_VOLUME_M3, MEASURED_D_IN), liner_t=MEASURED_LINER_T,
                     comp_t_fixed=MEASURED_COMP_T, liner=liner, comp=comp)
    else:
        t = replace(tank(), liner=liner, comp=comp)
    if boss_heat_capacity > 0:
        a = BOSS_AREA_SHARE * t.area
        t = replace(t, area_in=t.area - a, boss_area=a, boss_heat_capacity=boss_heat_capacity)
    return t


def fig8a() -> pd.DataFrame:
    """Measured gas, interface and outer temperatures of the 3-minute fill in Fig. 8(a), with the authors' own model."""
    return pd.read_csv(DATA / "bourgeois_fig8a.csv").dropna().reset_index(drop=True)


FIG8A_START_S, FIG8A_END_S, FIG8A_T0_C = 6.0, 168.0, 22.6


def scenario_fig8a(shape: str = "linear", T_inlet_C: float = -20.0) -> FillScenario:
    """20 to 750 bar, fuel at -20 C (caption). Start and end are read from the curves: gas begins to warm at 6 s and peaks at
    168 s, which also matches 8 g/s into 37 L. The pressure history is not published: a straight ramp, or the shape of the
    JRC 8 g/s history (``shape="jrc"``)."""
    if shape == "jrc":
        t, P = jrc_history(8, "P_MPa")
        t = FIG8A_START_S + (t - t[0]) / (t[-1] - t[0]) * (FIG8A_END_S - FIG8A_START_S)
        P = 2.0 + (P - P[0]) / (P[-1] - P[0]) * 73.0
    else:
        t, P = np.linspace(FIG8A_START_S, FIG8A_END_S, 20), np.linspace(2.0, 75.0, 20)
    return FillScenario(T_amb=FIG8A_T0_C + C0, T_fuel=T_inlet_C + C0, p_schedule=(t, P * 1e6), h_ext=6.0, t_after=38.0)


def jrc_history(flow: int, quantity: str) -> tuple:
    d = pd.read_csv(DATA / "jrc_histories.csv")
    d = d[(d.flow_gps == flow) & (d.quantity == quantity)]
    return d.t_s.values.astype(float), d.value.values.astype(float)


def scenario_jrc(flow: int, T_inlet_C: float = -20.0) -> FillScenario:
    t, P = jrc_history(flow, "P_MPa")
    return FillScenario(T_amb=20.0 + C0, T_fuel=T_inlet_C + C0, p_schedule=(t, P * 1e6), h_ext=6.0)


def airliquide_inlet_C(t: float) -> float:
    """Xie et al. 2024, Eqs. 2-4 (fit to the measured inlet temperature, +/-1 C)."""
    if t <= 9:
        return 18.0
    if t <= 367.86:
        return float(np.polyval([7.482119e-12, 9.236679e-10, -4.912091e-6, 2.151379e-3, -3.872621e-1, 20.89487], t))
    return float(np.polyval([6.188786e-11, -1.536808e-7, 1.515832e-4, -7.417808e-2, 17.99985, -1739.682], t))


def airliquide_P_MPa(t):
    """Xie et al. 2024, Eq. 1."""
    t = np.asarray(t, float)
    return np.where(t <= 26, np.polyval([7.541799e-5, -2.454048e-3, 9.873172e-2, 2.034875], t), 1.109529e-1 * t + 1.383734)


def scenario_airliquide() -> FillScenario:
    t = np.unique(np.r_[np.linspace(0, 26, 14), np.linspace(30, 620, 60)])
    return FillScenario(T_amb=18.0 + C0, T_fuel=lambda q: airliquide_inlet_C(q) + C0, h_ext=6.0,
                        p_schedule=(t, np.maximum.accumulate(airliquide_P_MPa(t)) * 1e6))
