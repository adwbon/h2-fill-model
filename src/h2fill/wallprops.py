"""Optional temperature dependence of the wall properties. Data and sources: ``data/wall_temperature_dependence``.

Every function returned here is a multiplier equal to 1 at the anchor temperature, to be applied to a cited constant.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from .tank import Layer, TankSpec

DATA = Path(__file__).resolve().parents[2] / "data" / "wall_temperature_dependence"
C0 = 273.15
M_CH2 = 14.027e-3  # kg/mol
T_ANCHOR = 25.0 + C0
COMP_CP = {"AS4/3501-6": (25.0, 0.9417, 175.0, 1.4096), "high": (20.0, 0.87, 80.0, 1.13), "low": (-20.0, 923.0, 100.0, 984.0)}
LINER_K_RISING = (15.0, 0.260, 45.0, 0.296)  # FSRI database; extrapolated above 45 C
COMP_K = (25.0, 0.6127, 175.0, 0.7377)


def polyethylene_cp(sample: str = "SRM1475"):
    """cp(T) in J/kg/K, interpolated in the calorimetry table."""
    d = pd.read_csv(DATA / "polyethylene_heat_capacity.csv")
    d = d[d["sample"] == sample]
    T, cp = d.T_K.values, d.cp_J_per_mol_K.values / M_CH2
    return lambda x: np.interp(x, T, cp)


def polyethylene_k(x, rho: float = 0.945):
    """Woo et al. 1995: W/m/K, x in K, valid below 135 C."""
    return 0.17 + 5.0 * (rho - 0.9) - 0.001 * (np.asarray(x) - C0)


def _line(p):
    T1, y1, T2, y2 = p
    return lambda x: y1 + (np.asarray(x) - C0 - T1) * (y2 - y1) / (T2 - T1)


def _multiplier(f, T_anchor):
    ref = float(f(T_anchor))
    return lambda x: f(x) / ref


def temperature_dependent(tank: TankSpec, liner_cp: bool = True, liner_k: bool | str = True, comp_cp: str | None = "AS4/3501-6",
                          comp_k: bool = True, T_anchor: float = T_ANCHOR, sample: str = "SRM1475",
                          absolute_liner_cp: bool = False) -> TankSpec:
    """Copy of ``tank`` whose cited constants vary with temperature. ``absolute_liner_cp`` replaces the liner's cited heat
    capacity by the measured polyethylene curve instead of scaling it; ``liner_k="rising"`` uses the one source that reports
    liner conductivity increasing with temperature."""
    L, W = tank.liner, tank.comp
    cp = polyethylene_cp(sample)
    kl = _line(LINER_K_RISING) if liner_k == "rising" else polyethylene_k
    base = float(cp(T_anchor)) if absolute_liner_cp else L.cp
    return replace(
        tank,
        liner=Layer(L.k, L.rho, base, k_factor=_multiplier(kl, T_anchor) if liner_k else None,
                    cp_factor=_multiplier(cp, T_anchor) if liner_cp else None),
        comp=Layer(W.k, W.rho, W.cp, k_factor=_multiplier(_line(COMP_K), T_anchor) if comp_k else None,
                   cp_factor=_multiplier(_line(COMP_CP[comp_cp]), T_anchor) if comp_cp else None))
