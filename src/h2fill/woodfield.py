"""Validation cases from Woodfield, Monde & Takano (2008), J. Therm. Sci. Technol. 3(2), 241-253.

Vessels (their Table 1) were filled at Powertech (Vancouver) with hydrogen from supply banks.
The figures give measured pressure history, measured gas temperatures at four thermocouples
(TD near the inlet, TA/TE mid-vessel, TB far end), and for the first case the measured inlet
temperature (their Fig. 3). Digitized values live in ``data/woodfield2008``; see
``scripts/digitize_woodfield2008.py`` for how they were extracted from the paper's vector figures.

Authors' model assumptions reproduced here: planar 1-D wall (liner + FRP, zero contact resistance),
constant gas-to-wall h = 500 W/m2K during filling and 250 W/m2K afterwards, outside h = 4.5 W/m2K,
uniform initial temperature (assumed equal to ambient).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from .props import get_props
from .tank import AL_LINER_WOODFIELD, FRP_WOODFIELD, FillScenario, TankSpec, lam_from_area, simulate

DATA = Path(__file__).resolve().parents[2] / "data" / "woodfield2008"
C0 = 273.15

# their Table 1
VESSELS = {
    "A": dict(V=0.205, area=2.33, frp=0.017, liner=0.00425, nwp_mpa=35),
    "B": dict(V=0.039, area=0.685, frp=0.011, liner=0.00325, nwp_mpa=35),
    "C": dict(V=0.130, area=1.32, frp=0.0435, liner=0.00525, nwp_mpa=70),
}
CASES = ["A_5min", "A_10min", "A_20min", "B_5min", "C_10min", "C_20min"]
TC = ["T_TD_C", "T_TA_C", "T_TB_C", "T_TE_C"]


def tank_for(vessel: str, planar: bool = True) -> TankSpec:
    v = VESSELS[vessel]
    return TankSpec(
        volume_m3=v["V"],
        lam=lam_from_area(v["V"], v["area"]),
        liner_t=v["liner"],
        comp_t_fixed=v["frp"],
        liner=AL_LINER_WOODFIELD,
        comp=FRP_WOODFIELD,
        area_in=v["area"],
        planar=planar,
    )


@dataclass
class CaseData:
    name: str
    vessel: str
    t_start: float
    t_end: float
    p_sched: tuple  # (t_s, P_Pa)
    T0_K: float
    meas: pd.DataFrame  # binned: t_s, mean_C, min_C, max_C, plus each thermocouple
    calc: pd.DataFrame  # authors' calculated gas temperature: t_s, T_C
    inlet: tuple | None  # (t_s, T_K) measured inlet temperature (case A_5min only)


def _bin(df: pd.DataFrame, width: float) -> pd.DataFrame:
    out = df.copy()
    out["bin"] = (out.t_s // width) * width + width / 2
    return out


def load_case(name: str, bin_s: float = 10.0) -> CaseData:
    d = pd.read_csv(DATA / f"{name}.csv")
    vessel = name.split("_")[0]

    # --- pressure: bin, take median, enforce monotone rise up to the pressure peak (end of fill)
    P = _bin(d[d.series == "P_MPa"], bin_s).groupby("bin").value.median().sort_index()
    P = P[P.index >= 0]
    p0 = float(P.iloc[:5].median())
    rising = P[P > p0 + 0.3]
    t_start = float(rising.index[0] - bin_s)  # the bin before the first clearly-risen one
    t_end = float(P.idxmax())
    Pf = P[(P.index >= t_start) & (P.index <= t_end)]
    Pf = pd.Series(np.maximum.accumulate(Pf.values), index=Pf.index)
    t_arr = np.concatenate([[t_start], Pf.index.values])
    P_arr = np.concatenate([[p0], Pf.values]) * 1e6
    keep = np.concatenate([[True], np.diff(t_arr) > 1e-6])
    t_arr, P_arr = t_arr[keep], P_arr[keep]
    P_arr = np.maximum.accumulate(P_arr)

    # --- measured gas temperature: per-bin median per thermocouple, then mean/min/max across them
    m = _bin(d[d.series.isin(TC)], bin_s).groupby(["bin", "series"]).value.median().unstack()
    n_tc = m[TC].notna().sum(axis=1)
    m["mean_C"] = m[TC].mean(axis=1).where(n_tc >= 3)  # only where at least 3 of 4 thermocouples reported
    m["min_C"], m["max_C"] = m[TC].min(axis=1), m[TC].max(axis=1)
    m = m.rename_axis("t_s").reset_index()

    # --- fill onset and initial temperature: the earlier of (pressure rise, thermocouple rise > 2 K above baseline)
    base = d[d.series.isin(TC) & (d.t_s < 15)]
    T0C = float(base.value.median())
    hot = m[(m.mean_C > T0C + 2.0) & (m.t_s > 20)]
    if len(hot):
        t_T = float(hot.t_s.iloc[0] - bin_s)
        if t_T < t_start:
            t_start = t_T
            Pf = P[(P.index >= t_start) & (P.index <= t_end)]
            Pf = pd.Series(np.maximum.accumulate(Pf.values), index=Pf.index)
            t_arr = np.concatenate([[t_start], Pf.index.values])
            P_arr = np.maximum.accumulate(np.concatenate([[p0], Pf.values]) * 1e6)
            keep = np.concatenate([[True], np.diff(t_arr) > 1e-6])
            t_arr, P_arr = t_arr[keep], P_arr[keep]
    T0 = T0C + C0

    calc = d[d.series == "calc_gas_C"].sort_values("t_s")[["t_s", "value"]].rename(columns={"value": "T_C"})
    inlet = None
    if name == "A_5min":
        di = pd.read_csv(DATA / "A_5min_inlet.csv").sort_values("t_s")
        inlet = (di.t_s.values, di.value.values + C0)
    return CaseData(name, vessel, t_start, t_end, (t_arr, P_arr), T0, m, calc, inlet)


def run_case(cd: CaseData, tin, props=None, hold_s: float | None = None, planar: bool = True, **kw):
    """tin: 'measured' (needs cd.inlet), or a constant inlet temperature in K."""
    props = props or get_props()
    last_t = float(cd.meas.t_s.max())
    hold = (last_t - cd.t_end) if hold_s is None else hold_s
    if tin == "measured":
        T_fuel = cd.inlet
    else:
        T_fuel = float(tin)
    sc = FillScenario(T_amb=cd.T0_K, T_fuel=T_fuel, p_schedule=cd.p_sched, h_ext=4.5, t_after=max(hold, 0.0))
    kw.setdefault("h_model", "constant")
    return simulate(tank_for(cd.vessel, planar), sc, props=props, **kw)


def effective_inlet_from_enthalpy(cd: CaseData, res, props) -> float:
    """Constant inlet temperature (K) with the same mass-weighted mean enthalpy as the measured one."""
    t, mdot, P = res.t, res.mdot, res.P
    fill = t <= cd.t_end
    t, mdot, P = t[fill], np.maximum(res.mdot[fill], 0), P[fill]
    Tin = np.interp(t, *cd.inlet)
    h = np.array([props.h_TP(T, p) for T, p in zip(Tin, P)])
    hbar = np.trapezoid(mdot * h, t) / np.trapezoid(mdot, t)

    def err(T):
        hh = np.array([props.h_TP(T, p) for p in P])
        return (np.trapezoid(mdot * hh, t) / np.trapezoid(mdot, t) - hbar) ** 2

    return float(minimize_scalar(err, bounds=(230, 320), method="bounded").x)


def fit_inlet_to_authors_curve(cd: CaseData, props=None) -> float:
    """Constant inlet temperature (K) for which our replica of the authors' model best matches
    THEIR calculated gas-temperature curve over the fill (used where the paper gives no inlet data)."""
    props = props or get_props()
    c = cd.calc[(cd.calc.t_s > cd.t_start + 15) & (cd.calc.t_s < cd.t_end + 100)]

    def err(Tin):
        r = run_case(cd, Tin, props)
        Tm = np.interp(c.t_s.values, r.t, r.T_gas - C0)
        return float(np.mean((Tm - c.T_C.values) ** 2))

    return float(minimize_scalar(err, bounds=(250, 320), method="bounded", options={"xatol": 0.05}).x)


def mean_error(cd: CaseData, res):
    """Model minus measured (mean of thermocouples, >=3 reporting) for t >= fill start. Returns (error array, rows)."""
    m = cd.meas.dropna(subset=["mean_C"])
    m = m[m.t_s >= cd.t_start]
    return np.interp(m.t_s, res.t, res.T_gas - C0) - m.mean_C.values, m


def calibrate_h_scale(cd: CaseData, props=None, bounds=(0.5, 12.0)) -> float:
    """Multiplier on the generic convection correlation that minimises RMSE vs the measured mean
    gas temperature for one case that has a measured inlet temperature."""
    props = props or get_props()

    def cost(hs):
        r = run_case(cd, "measured", props, h_model="correlation", h_scale=hs)
        e, _ = mean_error(cd, r)
        return float(np.sqrt(np.mean(e ** 2)))

    return float(minimize_scalar(cost, bounds=bounds, method="bounded", options={"xatol": 0.01}).x)
