"""The HyTransfer 40 L Type III tank (aluminium liner). Data and sources: ``data/hytransfer_40L_type3``.

Two JRC fills with measured inlet temperature and pressure (Melideo et al. 2015), plus one fill without an inlet history
(Bourgeois et al. 2017, Fig. 8b). Wall properties were measured on this tank (Bourgeois et al. 2017, Table 3).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from .hytransfer import C0, measured_layers
from .jrc import lam_for_diameter
from .tank import FillScenario, TankSpec, _Wall

DATA = Path(__file__).resolve().parents[2] / "data" / "hytransfer_40L_type3"
VOLUME_M3, D_IN, D_OUT = 0.040, 0.267, 0.329  # Bourgeois 2017, Table 4 (volume, bore); Acosta et al. 2014, Table 1 (outside)
VESSEL_MASS_KG = 41.5  # Acosta et al. 2014, Table 1
LINER_SHARE = 64.0 / 391.0  # of the wall thickness, scaled from Melideo et al. 2015, Fig. 8 (pixels)
WALL_T = (D_OUT - D_IN) / 2
LINER_T = LINER_SHARE * WALL_T  # 5.1 mm
FILLS = ("EXP01", "EXP02")
BRIDGE_S = 18.0


def tank(liner_t: float = LINER_T, D: float = D_IN, comp_t: float | None = None) -> TankSpec:
    """No boss heat sink: sources disagree on whether there are separate bosses, and none gives a size."""
    liner, comp = measured_layers(DATA)
    return TankSpec(VOLUME_M3, lam=lam_for_diameter(VOLUME_M3, D), liner_t=liner_t,
                    comp_t_fixed=(D_OUT - D) / 2 - liner_t if comp_t is None else comp_t, liner=liner, comp=comp)


def wall_mass(t: TankSpec) -> float:
    """Liner plus composite mass (kg) of the cylinder with hemispherical domes."""
    r0, lc = t.D / 2, t.lam * t.D
    r1, r2 = r0 + t.liner_t, r0 + t.liner_t + t.comp_t
    shell = lambda a, b: np.pi * (b ** 2 - a ** 2) * lc + 4.0 / 3.0 * np.pi * (b ** 3 - a ** 3)  # noqa: E731
    return shell(r0, r1) * t.liner.rho + shell(r1, r2) * t.comp.rho


def inlet(fill: str) -> pd.DataFrame:
    d = pd.read_csv(DATA / "inlet.csv")
    return d[d.fill == fill].reset_index(drop=True)


def measured(fill: str) -> pd.DataFrame:
    """Gas (TT3), liner/composite (TC7) and outer (EWT2) temperatures every 10 s. Single sensors, not averages."""
    d = pd.read_csv(DATA / "temperatures.csv")
    return d[d.fill == fill].reset_index(drop=True)


def tank_pressure(fill: str, bridge_s: float | None = BRIDGE_S) -> tuple:
    """In-tank pressure history (s, Pa) from the measured inlet-line pressure.

    The line jumps from 2 to 8 MPa within 2 s while the tank, fed through a 3 mm injector, lags behind. From ``bridge_s`` on, the
    inlet curve is used (7 s running mean, made monotone); before that a smooth curve from 2 MPa at t = 0 joins on to it.
    ``bridge_s=None`` uses the inlet curve as it is."""
    d = inlet(fill)
    P = np.maximum.accumulate(d.P_inlet_bar.rolling(7, center=True, min_periods=1).mean().values)
    t = d.t_s.values
    if bridge_s is None:
        P = np.maximum.accumulate(np.r_[20.0, d.P_inlet_bar.values[1:]])
        return t, P * 1e5
    keep = np.unique(np.r_[np.where((t >= bridge_s) & ((t - bridge_s) % 6 == 0))[0], len(t) - 1])
    return np.r_[0.0, t[keep]], np.r_[20.0, P[keep]] * 1e5


def scenario(fill: str, bridge_s: float | None = BRIDGE_S, dT_inlet: float = 0.0, nominal_inlet: bool = False) -> FillScenario:
    d, T0 = inlet(fill), float(measured(fill).T_gas_TT3_C.iloc[0])
    if nominal_inlet:
        T_in = np.full(len(d), -20.0) if fill == "EXP01" else np.where(d.t_s < 75, 0.0, -40.0)
    else:
        T_in = d.T_inlet_C.values
    return FillScenario(T_amb=T0 + C0, T_fuel=(d.t_s.values, T_in + dT_inlet + C0), p_schedule=tank_pressure(fill, bridge_s), h_ext=6.0)


def fig8b() -> pd.DataFrame:
    return pd.read_csv(DATA / "bourgeois_fig8b.csv").dropna().reset_index(drop=True)


# --------------------------------------------------------------------------- energy balance on the measurements
def energy_balance(tank_: TankSpec, props, t, P, T_gas, T_in, T_liner, T_amb: float, n_comp: int = 24) -> dict:
    """Where the heat went, from histories on a common time grid ``t`` (s; Pa and K). No convection model is involved.

    The heat leaving the gas is the enthalpy delivered minus the rise in the gas's internal energy, with the mass from P and
    T_gas. The heat held by liner and composite follows from the liner/composite temperature alone: the aluminium liner is taken
    as uniform, and the composite is solved by conduction from that boundary. Returns cumulative kJ; ``missing`` is the rest."""
    V = tank_.volume_m3
    rho = np.array([props.rho_PT(a, b) for a, b in zip(P, T_gas)])
    m = rho * V
    U = m * np.array([props.u(b, r) for b, r in zip(T_gas, rho)])
    h = np.array([props.h_TP(a, b) for a, b in zip(T_in, P)])
    cum = lambda y, x: np.r_[0.0, np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(x))]  # noqa: E731
    left_gas = cum(h, m) - (U - U[0])

    nl = 3
    w = _Wall(tank_, 6.0, "cylinder", tank_.area, tank_.liner_t, tank_.comp_t, nl, n_comp)
    f = lambda x: np.interp(x, t, T_liner)  # noqa: E731

    def flows(x, y):
        T = np.r_[np.full(nl, f(x)), y]
        _, G, G_out, C = w.coefficients(T)
        fk = w.factors(T, "k_factor")[nl]
        return np.r_[(f(x) - y[0]) * fk / w.R_in_half[nl], (y[:-1] - y[1:]) * G[nl:], (y[-1] - T_amb) * G_out], C[nl:]

    def rhs(x, y):
        q, C = flows(x, y[:-1])
        return np.r_[(q[:-1] - q[1:]) / C, q[0]]

    s = solve_ivp(rhs, (t[0], t[-1]), np.r_[np.full(n_comp, T_liner[0]), 0.0], method="BDF", t_eval=t, rtol=1e-6, atol=1e-6)
    grid = np.linspace(T_liner.min() - 1.0, T_liner.max() + 1.0, 400)
    cp_int = cum(tank_.liner.cp_factor(grid) if tank_.liner.cp_factor else np.ones_like(grid), grid)
    liner = w.C[:nl].sum() * (np.interp(T_liner, grid, cp_int) - np.interp(T_liner[0], grid, cp_int))
    out = dict(left_gas=left_gas / 1e3, liner=liner / 1e3, composite=s.y[-1] / 1e3)
    out["missing"] = out["left_gas"] - out["liner"] - out["composite"]
    return out


def measured_balance(fill: str, props, tank_: TankSpec | None = None, dT_inlet=0.0, dT_gas=0.0, dT_liner=0.0, bridge_s=BRIDGE_S):
    """``energy_balance`` on a measured fill, with optional shifts of the readings (applied after the start)."""
    d, i = measured(fill), inlet(fill)
    t = np.linspace(0.0, float(d.t_s.iloc[-1]), 381)
    ramp = np.minimum(t / 20.0, 1.0)
    tp, Pp = tank_pressure(fill, bridge_s)
    T_gas = PchipInterpolator(d.t_s, d.T_gas_TT3_C)(t) + C0 + dT_gas * ramp
    T_l = PchipInterpolator(d.t_s, d.T_interface_TC7_C)(t) + C0 + dT_liner * ramp
    return t, energy_balance(tank_ or tank(), props, t, PchipInterpolator(tp, Pp)(t), T_gas,
                             np.interp(t, i.t_s, i.T_inlet_C) + C0 + dT_inlet, T_l, float(d.T_gas_TT3_C.iloc[0]) + C0)
