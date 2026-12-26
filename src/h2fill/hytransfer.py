"""Second Type IV validation: the HyTransfer 36 L tank (Hexagon). Data and sources: ``data/hytransfer_36L``.

Two laboratories filled tanks of this design:
* JRC (de Miguel et al. 2016b): eight fills, start in equilibrium at 20 C and 2 MPa, fuel at -20 C on average. Three
  were well mixed (gas uniform within 5 K), which is what a single-temperature model assumes.
* Air Liquide (Gonin et al., as replotted by Xie et al. 2024): inlet temperature and pressure given as polynomials, but the
  10 mm inlet left the gas stratified by about 51 K, so its sensor average is a weaker target.
"""
from __future__ import annotations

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
