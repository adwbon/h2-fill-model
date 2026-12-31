"""Lumped-gas / 1-D wall model of a hydrogen tank, from vehicle tanks to trailer vessels, during (and after) a fill.

Governing equations (see docs/model.md for the assumptions)
-------------------------------------------------------------------
Gas (uniform T_g, rho = m/V), open-system energy balance:

    m c_v dT_g/dt = mdot (h_in - u - rho du/drho|_T) - Q_gw

Mass:                dm/dt = mdot
Pressure schedule:   dP/dt prescribed (linear ramp, or a measured P(t)) -> solved for mdot each step
or constant flow:     mdot prescribed -> pressure follows from the mass and temperature
Wall:                C_i dT_i/dt = conduction in/out of node i  (liner + composite layers),
                     radial-cylindrical (default) or planar slab
Gas-wall heat flux:  Q_gw = (T_g - T_w0) / (1/(h A) + R_half-node)

``h`` is either a mixed natural/forced convection correlation with calibration multiplier ``h_scale``
(default), a constant (``h_model="constant"``, as assumed by Woodfield et al. 2008), or the injector correlation of
Bourgeois et al. 2017 (``h_model="injector"``, used only for the HyTransfer 36 L tank it was measured on), or the one Roy Chowdhury et al.
2026 fitted to a 1544 L tank (``h_model="large_tank"``, used only for large vessels).
After the fill ends, ``t_after`` seconds of hold (mdot = 0) can be simulated.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence, Union

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

from .props import get_props

G = 9.81
T_REF_SOC = 288.15  # K, 15 C
P_NWP = 70e6  # Pa
P_MAX = 1.25 * P_NWP  # Pa, 87.5 MPa: the highest pressure allowed in a 70 MPa tank
T_GAS_LIMIT = 358.15  # K, 85 C


# --------------------------------------------------------------------------- inputs
@dataclass
class Layer:
    k: float  # W/m/K
    rho: float  # kg/m3
    cp: float  # J/kg/K
    # Optional temperature dependence: multipliers on k and cp as functions of an array of temperatures (K). None (the
    # default, used in every main result) keeps the property constant. See h2fill.wallprops.
    k_factor: Optional[Callable] = None
    cp_factor: Optional[Callable] = None


# Generic Type IV wall: the values used by Kuroki et al. (2023), stated there to be close to those set in
# SAE J2601 (2014). T. Kuroki et al., "Temperature Rise on Liner Surfaces of Fuel Cell Electric Vehicle Tanks during
# Fueling Process", Energy Technology 11(9), 2300239 (2023), doi:10.1002/ente.202300239, Table 1.
# CFRP conductivity is the through-thickness (radial) value.
HDPE_LINER = Layer(k=0.50, rho=945.0, cp=2100.0)
CFRP_RADIAL = Layer(k=0.50, rho=1494.0, cp=1120.0)

# Cited Type IV property sets, (k W/m/K, rho kg/m3, cp J/kg/K). The Monte Carlo samples each property uniformly over
# the span of these sources (see h2fill.precool.WALL_RANGES). New sets must be appended: h2fill.hytransfer picks by position.
# The last set was measured from 23 to 100 C; its 40 C row is used, because constants at that temperature best reproduce the
# model's own result with the full temperature dependence (scripts/measured_wall_precooling.py). Xie et al. 2024 also give
# constants for that tank (composite rho*cp 1.07 MJ/m3K); they are left out because the measurement supersedes them.
TYPE_IV_SOURCES = {
    "Kuroki et al. 2023 (SAE J2601 values), doi:10.1002/ente.202300239": dict(
        liner=(0.50, 945.0, 2100.0), comp=(0.50, 1494.0, 1120.0)),
    "Molkov, Dadashzadeh & Makarov 2019, JRC 29 L tank, doi:10.1016/j.ijhydene.2018.12.115": dict(
        liner=(0.385, 945.0, 1580.0), comp=(0.74, 1494.0, 1120.0)),
    "Melideo & Desideri 2024, JRC 29 L tank, doi:10.1016/j.ijhydene.2024.05.444": dict(
        liner=(0.51, 950.0, 1850.0), comp=(0.69, 1578.0, 1298.0)),
    "Bourgeois et al. 2017, HyTransfer 36 L tank, measured, 40 C row, doi:10.1016/j.ijhydene.2017.01.165": dict(
        liner=(0.38, 954.0, 2090.0), comp=(0.54, 1442.0, 1010.0)),
}

# Woodfield, Monde & Takano (2008), Table 2 (cp derived from k = a * rho * cp). Type III vessels.
AL_LINER_WOODFIELD = Layer(k=180.0, rho=2700.0, cp=180.0 / (74.4e-6 * 2700.0))
FRP_WOODFIELD = Layer(k=0.55, rho=1530.0, cp=0.55 / (0.45e-6 * 1530.0))


@dataclass
class TankSpec:
    """Cylinder with hemispherical domes. lam = cylinder length / inner diameter.

    If ``area_in`` is given it overrides the inner surface area implied by (volume, lam) while the
    diameter (characteristic length for convection) still follows from (volume, lam). With
    ``planar=True`` the wall is a flat slab of that area, as in the Woodfield et al. model.
    """

    volume_m3: float
    lam: float = 2.0
    liner_t: float = 0.004  # m
    comp_t_over_D: float = 0.10  # composite thickness scales with D (hoop stress: t ~ P D)
    comp_t_fixed: Optional[float] = None  # m; overrides the scaling (decouples wall mass from size)
    liner: Layer = field(default_factory=lambda: HDPE_LINER)
    comp: Layer = field(default_factory=lambda: CFRP_RADIAL)
    area_in: Optional[float] = None  # m2, optional override
    planar: bool = False
    # Optional lumped metal heat sink for the end bosses (off by default). Total gas-wetted area (m2) and total heat
    # capacity (J/K). The boss is one node at uniform temperature, exchanging heat with the gas at the same h as the
    # liner, with no internal conduction resistance and no loss to ambient. That overstates how fast a real boss
    # absorbs heat, so it is meant for bounding studies, not as a calibrated sub-model.
    boss_area: float = 0.0
    boss_heat_capacity: float = 0.0
    # Optional separate wall for the two hemispherical domes (off by default: one cylindrical wall covers the whole inner
    # area). Setting either thickness gives the domes their own spherical wall, in parallel with the cylinder's. Both see
    # the same gas temperature and h. An unset thickness is the same as the cylinder's.
    dome_liner_t: Optional[float] = None  # m
    dome_comp_t: Optional[float] = None  # m

    @property
    def D(self) -> float:
        return (self.volume_m3 / (np.pi * (self.lam / 4.0 + 1.0 / 6.0))) ** (1.0 / 3.0)

    @property
    def area(self) -> float:
        if self.area_in is not None:
            return self.area_in
        return np.pi * self.D ** 2 * (self.lam + 1.0)

    @property
    def has_dome_wall(self) -> bool:
        return self.dome_liner_t is not None or self.dome_comp_t is not None

    @property
    def dome_area(self) -> float:
        """Inner area of the two hemispherical domes (one sphere)."""
        return np.pi * self.D ** 2

    @property
    def s_over_v(self) -> float:
        return self.area / self.volume_m3

    @property
    def comp_t(self) -> float:
        return self.comp_t_fixed if self.comp_t_fixed is not None else self.comp_t_over_D * self.D


def lam_from_area(volume_m3: float, area_m2: float) -> float:
    """Cylinder/dome aspect ratio L/D whose inner area equals ``area_m2`` for the given volume."""

    def f(lam):
        D = (volume_m3 / (np.pi * (lam / 4.0 + 1.0 / 6.0))) ** (1.0 / 3.0)
        return np.pi * D ** 2 * (lam + 1.0) - area_m2

    return brentq(f, 0.0, 50.0)


TempInput = Union[float, Callable[[float], float], tuple]


@dataclass
class FillScenario:
    T_amb: float = 293.15  # K; outside air, and initial gas and wall temperature unless T_init is given
    T_fuel: TempInput = 233.15  # K constant, or callable t(s)->K, or (t_array, T_array)
    P0: float = 2e6  # Pa initial tank pressure
    P_final: float = P_NWP
    fill_time_s: float = 180.0  # linear pressure ramp (ignored when p_schedule is given)
    h_ext: float = 8.0  # W/m2/K outer surface to ambient
    T_limit: float = T_GAS_LIMIT  # K (85 C)
    p_schedule: Optional[tuple] = None  # (t_array_s, P_array_Pa): measured pressure history
    # kg/s into this tank: a constant flow instead of a pressure schedule (fill_time_s is then ignored). The fill ends at P_final or
    # at one of the stops below.
    mdot: Optional[float] = None
    t_after: float = 0.0  # s of hold (no flow) simulated after the fill ends
    T_init: Optional[float] = None  # K; initial gas and wall temperature if different from T_amb
    p_nwp: float = P_NWP  # Pa; rated (settled) pressure at 15 C, which defines 100 % state of charge
    # Stop the fill early once the state of charge (gas density over that at p_nwp and 15 C) reaches this value, e.g. 1.0.
    # None (the default, used by every validation) always fills to the final pressure. The studies use ``complete_fill``.
    soc_stop: Optional[float] = None
    # Stop the fill early once the gas reaches this temperature (K). None (the default, used by every validation) lets it go on.
    T_stop: Optional[float] = None


def complete_fill(T_amb: float, P0: float, time_to_nwp_s: float, T_limit: float = T_GAS_LIMIT, p_nwp: float = P_NWP, **kw) -> FillScenario:
    """A fill that ends when the tank is full, as used by all the studies.

    Pressure rises in a straight line, reaching 70 MPa after ``time_to_nwp_s``, and keeps rising at that rate until the first of:
    100 % state of charge, gas at ``T_limit`` (85 C), or 87.5 MPa. The last is a backstop: a full tank at 85 C is at 87.3 MPa.
    For vessels with another rated pressure ``p_nwp``, the same rule applies with 1.25 times that pressure.
    """
    if not P0 < p_nwp:
        raise ValueError(f"the starting pressure must be below {p_nwp / 1e6:g} MPa")
    p_max = 1.25 * p_nwp
    return FillScenario(T_amb=T_amb, P0=P0, P_final=p_max, fill_time_s=time_to_nwp_s * (p_max - P0) / (p_nwp - P0), T_limit=T_limit,
                        T_stop=T_limit, soc_stop=1.0, p_nwp=p_nwp, **kw)


def complete_fill_at_flow(T_amb: float, P0: float, mdot: float, T_limit: float = T_GAS_LIMIT, p_nwp: float = P_NWP, **kw) -> FillScenario:
    """As ``complete_fill``, with a constant flow ``mdot`` (kg/s into this tank) instead of a steady pressure rise."""
    if not mdot > 0:
        raise ValueError("the flow must be above zero")
    if not P0 < p_nwp:
        raise ValueError(f"the starting pressure must be below {p_nwp / 1e6:g} MPa")
    return FillScenario(T_amb=T_amb, P0=P0, P_final=1.25 * p_nwp, mdot=mdot, T_limit=T_limit, T_stop=T_limit, soc_stop=1.0, p_nwp=p_nwp, **kw)


@dataclass
class FillResult:
    t: np.ndarray
    T_gas: np.ndarray
    T_wall_in: np.ndarray
    P: np.ndarray
    m: np.ndarray
    mdot: np.ndarray
    h_conv: np.ndarray
    T_gas_max: float
    t_at_max: float
    T_gas_final: float
    m_final: float
    soc: float
    mdot_peak: float
    backend: str
    t_fill_end: float = 0.0
    stopped_at_soc: bool = False  # the fill ended at sc.soc_stop, before the final pressure
    stopped_at_T: bool = False  # the fill ended at sc.T_stop, before the final pressure
    T_interface: Optional[np.ndarray] = None  # liner/composite interface
    T_outer: Optional[np.ndarray] = None  # outer surface
    Q_wall: Optional[np.ndarray] = None  # W, heat flow from the gas into the wall(s)
    Q_boss: Optional[np.ndarray] = None  # W, heat flow from the gas into the optional boss
    T_boss: Optional[np.ndarray] = None  # only when the tank has a boss


# --------------------------------------------------------------------------- model
def _build_wall(tank: TankSpec, n_liner: int, n_comp: int, grade: float = 1.25, liner_t=None, comp_t=None):
    """Return face coordinates and layer index for each node (inner -> outer).

    Coordinates are radii (cylindrical) or distance from the inner surface (planar).
    """
    liner_t = tank.liner_t if liner_t is None else liner_t
    comp_t = tank.comp_t if comp_t is None else comp_t
    x0 = 0.0 if tank.planar else tank.D / 2.0
    faces = [x0]
    layer_id = []
    dl = liner_t / n_liner
    for _ in range(n_liner):
        faces.append(faces[-1] + dl)
        layer_id.append(0)
    w = grade ** np.arange(n_comp)
    dc = comp_t * w / w.sum()
    for d in dc:
        faces.append(faces[-1] + d)
        layer_id.append(1)
    return np.array(faces), np.array(layer_id)


class _Wall:
    """1-D finite-volume wall (liner + composite) over inner area A, heated by the gas and cooled by the ambient."""

    def __init__(self, tank: TankSpec, h_ext, shape: str, A, liner_t, comp_t, n_liner, n_comp):
        self.A, self.n_liner = A, n_liner
        faces, self.lid = _build_wall(tank, n_liner, n_comp, liner_t=liner_t, comp_t=comp_t)
        self.N = N = len(self.lid)
        self.layers = [tank.liner, tank.comp]
        k = np.array([self.layers[i].k for i in self.lid])
        rho_cp = np.array([self.layers[i].rho * self.layers[i].cp for i in self.lid])
        rc = 0.5 * (faces[:-1] + faces[1:])
        if shape == "planar":
            def Rcond(a, b, kk):
                return (b - a) / (kk * A)

            self.C = rho_cp * A * (faces[1:] - faces[:-1])
            A_out = A
        elif shape == "cylinder":
            Leq = A / (2.0 * np.pi * faces[0])  # equivalent length so wall area scales like the real tank

            def Rcond(a, b, kk):
                return np.log(b / a) / (2 * np.pi * kk * Leq)

            self.C = rho_cp * np.pi * (faces[1:] ** 2 - faces[:-1] ** 2) * Leq
            A_out = 2 * np.pi * faces[-1] * Leq
        else:  # sphere
            omega = A / faces[0] ** 2  # solid angle (4 pi for two hemispherical domes)

            def Rcond(a, b, kk):
                return (1.0 / a - 1.0 / b) / (omega * kk)

            self.C = rho_cp * omega / 3.0 * (faces[1:] ** 3 - faces[:-1] ** 3)
            A_out = omega * faces[-1] ** 2
        self.R_in_half = np.array([Rcond(faces[i], rc[i], k[i]) for i in range(N)])
        self.R_out_half = np.array([Rcond(rc[i], faces[i + 1], k[i]) for i in range(N)])
        self.R_ext = 1.0 / (h_ext * A_out)
        # node-to-node conductances (W/K), series of two half-cells across each shared face
        self.const = (self.R_in_half[0], 1.0 / (self.R_out_half[:-1] + self.R_in_half[1:]),
                      1.0 / (self.R_out_half[-1] + self.R_ext), self.C)
        self.varies = any(f is not None for la in self.layers for f in (la.k_factor, la.cp_factor))

    def factors(self, Tw, which):
        f = np.ones(self.N)
        for i, la in enumerate(self.layers):
            fn = getattr(la, which)
            if fn is not None:
                f[self.lid == i] = fn(Tw[self.lid == i])
        return f

    def coefficients(self, Tw):
        """Inner half-node resistance, node-to-node conductances, outer conductance, node heat capacities."""
        if not self.varies:
            return self.const
        fk = self.factors(Tw, "k_factor")
        r_in, r_out = self.R_in_half / fk, self.R_out_half / fk
        return (r_in[0], 1.0 / (r_out[:-1] + r_in[1:]), 1.0 / (r_out[-1] + self.R_ext),
                self.C * self.factors(Tw, "cp_factor"))

    def rates(self, Tg, h, Tw, T_amb):
        """Heat flow from the gas (W) and node temperature rates (K/s)."""
        R0, G, G_out, C = self.coefficients(Tw)
        Q = (Tg - Tw[0]) / (1.0 / (h * self.A) + R0)
        flow = np.empty(self.N + 1)
        flow[0] = Q
        flow[1:self.N] = (Tw[:-1] - Tw[1:]) * G
        flow[self.N] = (Tw[-1] - T_amb) * G_out
        return Q, (flow[:-1] - flow[1:]) / C

    def interface_and_outer(self, Y, T_amb):
        """Liner/composite interface and outer-surface temperature histories from node histories Y (N x time)."""
        i = self.n_liner - 1  # last liner node; the interface lies between it and the first composite node
        fk = np.array([self.factors(Y[:, j], "k_factor") for j in range(Y.shape[1])]).T
        g_a, g_b = fk[i] / self.R_out_half[i], fk[i + 1] / self.R_in_half[i + 1]
        r_last = self.R_out_half[-1] / fk[-1]
        return (g_a * Y[i] + g_b * Y[i + 1]) / (g_a + g_b), Y[-1] - (Y[-1] - T_amb) * r_last / (r_last + self.R_ext)


def _as_func(T: TempInput) -> Callable[[float], float]:
    if callable(T):
        return T
    if isinstance(T, tuple):
        tt, TT = np.asarray(T[0], float), np.asarray(T[1], float)
        return lambda t: float(np.interp(t, tt, TT))
    return lambda t: float(T)


def simulate(
    tank: TankSpec,
    sc: FillScenario,
    props=None,
    h_scale: float = 1.0,
    h_model: str = "correlation",
    h_fill: float = 500.0,
    h_after: float = 250.0,
    d_inj: float = 0.003,
    n_liner: int = 3,
    n_comp: int = 12,
    c_nat: float = 0.10,
    n_out: int = 400,
    rtol: float = 1e-6,
) -> FillResult:
    props = props or get_props()
    V = tank.volume_m3
    D = tank.D
    A = tank.area
    Tin_fn = _as_func(sc.T_fuel)

    if tank.has_dome_wall:
        if tank.planar or tank.area_in is not None:
            raise ValueError("a separate dome wall needs the cylinder-with-hemispheres geometry (no planar or area_in)")
        walls = [_Wall(tank, sc.h_ext, "cylinder", A - tank.dome_area, tank.liner_t, tank.comp_t, n_liner, n_comp),
                 _Wall(tank, sc.h_ext, "sphere", tank.dome_area, tank.dome_liner_t or tank.liner_t,
                       tank.dome_comp_t or tank.comp_t, n_liner, n_comp)]
    else:
        walls = [_Wall(tank, sc.h_ext, "planar" if tank.planar else "cylinder", A, tank.liner_t, tank.comp_t, n_liner, n_comp)]
    main = walls[0]  # wall temperatures reported in the result are those of the cylinder
    N = main.N
    NW = N * len(walls)

    # ---- pressure schedule or constant flow -----------------------------------------------------
    if sc.mdot is not None:
        if sc.p_schedule is not None:
            raise ValueError("give either a constant flow or a pressure history, not both")
        P0 = sc.P0
        T_start = sc.T_amb if sc.T_init is None else sc.T_init
        # long enough to pass P_final even if the gas stays very cold; the event below ends the fill there
        t_start, t_end = 0.0, V * (props.rho_PT(sc.P_final, 200.0) - props.rho_PT(P0, T_start)) / sc.mdot
    elif sc.p_schedule is not None:
        ts, Ps = np.asarray(sc.p_schedule[0], float), np.asarray(sc.p_schedule[1], float)
        pch = PchipInterpolator(ts, Ps)
        dpch = pch.derivative()
        t_start, t_end = float(ts[0]), float(ts[-1])
        P0 = float(Ps[0])
        dPdt = lambda t: float(dpch(min(max(t, t_start), t_end)))  # noqa: E731
    else:
        t_start, t_end = 0.0, sc.fill_time_s
        P0 = sc.P0
        rate = (sc.P_final - sc.P0) / sc.fill_time_s
        dPdt = lambda t: rate  # noqa: E731

    def h_conv(Tg, Tw0, rho, P, mdot, filling):
        if h_model == "constant":
            return h_scale * (h_fill if filling else h_after)
        tr = props.transport(Tg, rho, P)
        mu, kg, cp, beta = tr["mu"], tr["k"], tr["cp"], tr["beta"]
        Pr = mu * cp / kg
        if h_model == "injector" and filling:
            # Bourgeois et al. 2017, Eq. 31: Nu_D = 0.17 Re_d^0.67, Re on injector diameter; h_scale not applied
            return 0.17 * (4.0 * max(mdot, 1e-6) / (np.pi * mu * d_inj)) ** 0.67 * kg / D
        nu = mu / rho
        alpha = kg / (rho * cp)
        Ra = G * beta * max(abs(Tg - Tw0), 0.05) * D ** 3 / (nu * alpha)
        if h_model == "large_tank":
            # Roy Chowdhury et al. 2026, Eq. 3 with a = 0.01, b = 0.352, c = 0.035, d = 0.67; Re on injector diameter; h_scale not applied
            return (0.01 * Ra ** 0.352 + 0.035 * (4.0 * max(mdot, 0.0) / (np.pi * mu * d_inj)) ** 0.67) * kg / D
        h_n = c_nat * Ra ** (1.0 / 3.0) * kg / D
        Re = 4.0 * max(mdot, 0.0) / (np.pi * D * mu)
        h_f = 0.023 * Re ** 0.8 * Pr ** 0.4 * kg / D
        return h_scale * (h_n ** 3 + h_f ** 3) ** (1.0 / 3.0)

    last = {"mdot": 0.0}
    implicit_h = h_model in ("injector", "large_tank")  # h depends strongly on the flow
    has_boss = tank.boss_area > 0.0 and tank.boss_heat_capacity > 0.0

    def make_rhs(filling: bool, full: bool = False):
        def rhs(t, y):
            Tg, m = y[0], y[1]
            Tw = y[2:2 + NW]
            rho = m / V
            P = props.P(Tg, rho)
            cv = props.cv(Tg, rho)

            def exchange(md):
                """Convection at mass flow md, and the heat flows and gas temperature rate it causes."""
                h = h_conv(Tg, Tw[0], rho, P, md, filling)
                parts = [w.rates(Tg, h, Tw[j * N:(j + 1) * N], sc.T_amb) for j, w in enumerate(walls)]
                Q = sum(q for q, _ in parts)
                Q_boss = h * tank.boss_area * (Tg - y[2 + NW]) if has_boss else 0.0
                return h, parts, Q, Q_boss, -(Q + Q_boss) / (m * cv)

            fixed = sc.mdot is not None and filling
            h, parts, Q, Q_boss, b0 = exchange(sc.mdot if fixed else last["mdot"] if filling and not implicit_h else 0.0)

            if filling:
                u = props.u(Tg, rho)
                urho = props.du_drho(Tg, rho)
                h_in = props.h_TP(Tin_fn(t), P)
                Pt = props.dP_dT(Tg, rho)
                Pr_ = props.dP_drho(Tg, rho)
                a = (h_in - u - rho * urho) / (m * cv)
                mdot = sc.mdot if fixed else (dPdt(t) - Pt * b0) / (Pt * a + Pr_ / V)
                if implicit_h and not fixed:
                    # h depends directly on the flow, so the two are solved together (the lagged value used by the
                    # default correlation makes this one too rough for the integrator)
                    for _ in range(50):
                        h, parts, Q, Q_boss, b0 = exchange(mdot)
                        new = (dPdt(t) - Pt * b0) / (Pt * a + Pr_ / V)
                        done = abs(new - mdot) <= 1e-12 + 1e-10 * abs(new)
                        mdot = new
                        if done:
                            break
                last["mdot"] = mdot
                dTg = a * mdot + b0
            else:
                mdot = 0.0
                dTg = b0

            if full:
                return P, mdot, h, Q, Q_boss

            out = np.empty_like(y)
            out[0], out[1], out[2:2 + NW] = dTg, mdot, np.concatenate([d for _, d in parts])
            if has_boss:
                out[2 + NW] = Q_boss / tank.boss_heat_capacity
            return out

        return rhs

    T0 = sc.T_amb if sc.T_init is None else sc.T_init
    rho0 = props.rho_PT(P0, T0)
    y0 = np.concatenate([[T0, rho0 * V], np.full(NW, T0), [T0] if has_boss else []])

    n1 = n_out if sc.t_after <= 0 else max(int(n_out * (t_end - t_start) / (t_end - t_start + sc.t_after)), 50)
    t1 = np.linspace(t_start, t_end, n1)
    m_ref = props.rho_PT(sc.p_nwp, T_REF_SOC) * V  # mass at 100 % state of charge
    events = []
    if sc.soc_stop is not None:
        if y0[1] >= sc.soc_stop * m_ref:
            raise ValueError("the tank already starts at or above soc_stop")

        def full_event(t, y):
            return y[1] - sc.soc_stop * m_ref

        events.append(full_event)
    if sc.T_stop is not None:
        if T0 >= sc.T_stop:
            raise ValueError("the tank already starts at or above T_stop")

        def hot_event(t, y):
            return y[0] - sc.T_stop

        events.append(hot_event)
    if sc.mdot is not None:
        def pressure_event(t, y):
            return props.P(y[0], y[1] / V) - sc.P_final

        events.append(pressure_event)
    for e in events:
        e.terminal, e.direction = True, 1.0
    sol1 = solve_ivp(make_rhs(True), (t_start, t_end), y0, method="BDF", t_eval=None if sc.mdot is not None else t1, rtol=rtol, atol=1e-8,
                     events=events or None, dense_output=sc.mdot is not None)
    if not sol1.success:
        raise RuntimeError(f"integration failed: {sol1.message}")
    T_all, Y_all = sol1.t, sol1.y
    stopped = sol1.status == 1
    stopped_by = None
    if stopped:  # end the record exactly where the fill stopped
        k = next(j for j, te in enumerate(sol1.t_events) if len(te))
        stopped_by, t_end = events[k].__name__, float(sol1.t_events[k][-1])
        keep = T_all < t_end
        T_all, Y_all = np.append(T_all[keep], t_end), np.column_stack([Y_all[:, keep], sol1.y_events[k][-1]])
    if sc.mdot is not None:  # the end was not known beforehand, so space the output evenly over the actual fill
        T_all = np.linspace(t_start, t_end, n1)
        Y_all = np.column_stack([sol1.sol(T_all[:-1]), Y_all[:, -1]])
    fill_mask = np.ones(T_all.size, bool)

    if sc.t_after > 0:
        t2 = np.linspace(t_end, t_end + sc.t_after, max(n_out - n1, 50) + 1)[1:]
        sol2 = solve_ivp(make_rhs(False), (t_end, t_end + sc.t_after), Y_all[:, -1], method="BDF",
                         t_eval=t2, rtol=rtol, atol=1e-8)
        if not sol2.success:
            raise RuntimeError(f"hold-phase integration failed: {sol2.message}")
        T_all = np.concatenate([T_all, sol2.t])
        Y_all = np.concatenate([Y_all, sol2.y], axis=1)
        fill_mask = np.concatenate([fill_mask, np.zeros(sol2.t.size, bool)])

    n_tot = T_all.size
    P = np.empty(n_tot)
    mdot = np.empty(n_tot)
    hc, Qw, Qb = np.empty(n_tot), np.empty(n_tot), np.empty(n_tot)
    last["mdot"] = 0.0
    for j in range(n_tot):
        P[j], mdot[j], hc[j], Qw[j], Qb[j] = make_rhs(bool(fill_mask[j]), full=True)(T_all[j], Y_all[:, j])

    Tg = Y_all[0]
    m = Y_all[1]
    T_if, T_out = main.interface_and_outer(Y_all[2:2 + N], sc.T_amb)
    j = int(np.argmax(Tg))
    return FillResult(
        t=T_all,
        T_gas=Tg,
        T_wall_in=Y_all[2],
        P=P,
        m=m,
        mdot=mdot,
        h_conv=hc,
        T_gas_max=float(Tg[j]),
        t_at_max=float(T_all[j]),
        T_gas_final=float(Tg[-1]),
        m_final=float(m[-1]),
        soc=float(m[-1] / m_ref),
        mdot_peak=float(np.max(mdot)),
        backend=props.name,
        t_fill_end=float(t_end),
        stopped_at_soc=stopped_by == "full_event",
        stopped_at_T=stopped_by == "hot_event",
        T_interface=T_if,
        T_outer=T_out,
        Q_wall=Qw,
        Q_boss=Qb,
        T_boss=Y_all[2 + NW] if has_boss else None,
    )


def max_fuel_temp(
    tank: TankSpec,
    sc: FillScenario,
    props=None,
    bracket=(203.15, 313.15),
    **kw,
) -> float:
    """Warmest constant fuel temperature (K) that keeps peak gas temperature <= sc.T_limit.

    Returns nan if even the coldest bracket end violates the limit; bracket[1] if the warmest is fine.
    ``sc.T_stop`` is ignored: with it, no fill would ever exceed the limit.
    """
    props = props or get_props()

    def f(Tf: float) -> float:
        s = FillScenario(**{**sc.__dict__, "T_fuel": Tf, "T_stop": None})
        return simulate(tank, s, props=props, **kw).T_gas_max - sc.T_limit

    lo, hi = bracket
    if f(lo) > 0:
        return float("nan")
    if f(hi) <= 0:
        return hi
    return brentq(f, lo, hi, xtol=0.05)
