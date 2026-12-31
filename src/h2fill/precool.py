"""Phase 2 helpers: required pre-cooling over operating conditions, and Monte Carlo inputs.

"Required pre-cooling" is expressed as the warmest constant fuel (dispenser outlet) temperature that keeps the
peak gas temperature at or below the 85 C limit. Each solve reports one of three statuses:

* ``ok``           the limit is reached at some fuel temperature between ``lo_C`` and ambient
* ``none_needed``  fuel at ambient temperature (no pre-cooling) already stays under the limit
* ``infeasible``   even fuel at ``lo_C`` overshoots the limit (a slower fill or lower final pressure is needed)

The studies pass a ``tank.complete_fill`` scenario, so the answer is the warmest fuel that still fills the tank to 100 % state of
charge before the gas reaches the limit. ``sc.T_stop`` is ignored here: with it, no fill would ever exceed the limit. The SOC,
pressure and time at the end of the solution's fill are returned.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy.optimize import brentq
from scipy.stats import qmc

from .tank import TYPE_IV_SOURCES, FillScenario, Layer, TankSpec, simulate

C0 = 273.15
LO_FUEL_C = -70.0  # coldest fuel temperature searched; J2601's coldest standard category (T40) is -40 C
J2601_T40_C = -40.0

# Monte Carlo inputs. h_scale bounds come from the calibration profile at run time. Wall properties are sampled as
# absolute values (k in W/m/K, rho*cp in J/m3/K), uniform between the lowest and highest cited value
# (tank.TYPE_IV_SOURCES). Only four sources, two describing the same tank and one of them measured: a span of the
# literature, not a statistical distribution.
WALL_FACTORS = ("liner_k", "liner_rhocp", "comp_k", "comp_rhocp")


def _span(layer: str, prop: str) -> tuple:
    vals = []
    for s in TYPE_IV_SOURCES.values():
        k, rho, cp = s[layer]
        vals.append(k if prop == "k" else rho * cp)
    return (min(vals), max(vals))


WALL_RANGES = {"liner_k": _span("liner", "k"), "liner_rhocp": _span("liner", "rhocp"),
               "comp_k": _span("comp", "k"), "comp_rhocp": _span("comp", "rhocp")}


def _end(r) -> dict:
    """State at the end of the fill (before any hold)."""
    i = int(np.searchsorted(r.t, r.t_fill_end))
    return dict(soc=r.soc, P_end_MPa=float(r.P[min(i, len(r.P) - 1)]) / 1e6, t_end_s=r.t_fill_end, stopped_at_soc=r.stopped_at_soc)


def required_fuel_temp(tank: TankSpec, sc: FillScenario, props, h_scale: float, lo_C: float = LO_FUEL_C,
                       xtol: float = 0.05, guess_C: float | None = None, guess_width: float = 3.0) -> dict:
    """Warmest fuel temperature (C) meeting ``sc.T_limit``, with status, SOC and peak temperature at the solution.

    ``guess_C`` only saves time: if the limit is crossed within ``guess_width`` of it, the search starts there; otherwise the
    full range is searched as usual. Peak temperature rises with fuel temperature, so the answer is the same."""
    sc = replace(sc, T_stop=None)
    hi_K = sc.T_amb  # no pre-cooling: fuel delivered at ambient temperature
    lo_K = lo_C + C0

    cache = {}  # brentq re-evaluates the bracket ends and we re-run the root; avoid repeating those simulations

    def run(Tf):
        if Tf not in cache:
            cache[Tf] = simulate(tank, replace(sc, T_fuel=Tf), props=props, h_scale=h_scale)
        return cache[Tf]

    def f(Tf):
        return run(Tf).T_gas_max - sc.T_limit

    if hi_K <= lo_K:
        raise ValueError("ambient temperature must be warmer than the coldest fuel temperature searched")
    if guess_C is not None:
        a, b = max(lo_K, guess_C + C0 - guess_width), min(hi_K, guess_C + C0 + guess_width)
        if a < b and f(a) < 0 < f(b):
            Tf = brentq(f, a, b, xtol=xtol)
            r = run(Tf)
            return dict(T_fuel_max_C=Tf - C0, status="ok", T_gas_max_C=r.T_gas_max - C0, **_end(r))
    r_hi = run(hi_K)
    if r_hi.T_gas_max <= sc.T_limit:
        return dict(T_fuel_max_C=hi_K - C0, status="none_needed", T_gas_max_C=r_hi.T_gas_max - C0, **_end(r_hi))
    r_lo = run(lo_K)
    if r_lo.T_gas_max > sc.T_limit:
        return dict(T_fuel_max_C=np.nan, status="infeasible", T_gas_max_C=r_lo.T_gas_max - C0, **_end(r_lo))
    Tf = brentq(f, lo_K, hi_K, xtol=xtol)
    r = run(Tf)
    return dict(T_fuel_max_C=Tf - C0, status="ok", T_gas_max_C=r.T_gas_max - C0, **_end(r))


def scaled_layer(layer: Layer, k_factor: float, rhocp_factor: float) -> Layer:
    """Layer with conductivity and volumetric heat capacity scaled (heat capacity via density, cp unchanged)."""
    return Layer(k=layer.k * k_factor, rho=layer.rho * rhocp_factor, cp=layer.cp)


def perturbed_tank(base: TankSpec, liner_k=1.0, liner_rhocp=1.0, comp_k=1.0, comp_rhocp=1.0) -> TankSpec:
    return replace(base, liner=scaled_layer(base.liner, liner_k, liner_rhocp),
                   comp=scaled_layer(base.comp, comp_k, comp_rhocp))


def tank_with_properties(base: TankSpec, liner_k, liner_rhocp, comp_k, comp_rhocp) -> TankSpec:
    """Tank with absolute wall properties (k in W/m/K, rho*cp in J/m3/K). Density is kept; cp carries rho*cp."""
    return replace(base, liner=Layer(k=liner_k, rho=base.liner.rho, cp=liner_rhocp / base.liner.rho),
                   comp=Layer(k=comp_k, rho=base.comp.rho, cp=comp_rhocp / base.comp.rho))


def nominal_wall(base: TankSpec) -> dict:
    return dict(liner_k=base.liner.k, liner_rhocp=base.liner.rho * base.liner.cp,
                comp_k=base.comp.k, comp_rhocp=base.comp.rho * base.comp.cp)


def sample_inputs(n: int, h_bounds: tuple, seed: int = 20261126, wall_ranges: dict = None) -> dict:
    """Latin-hypercube samples: h_scale log-uniform on ``h_bounds``; each wall property uniform on its
    ``wall_ranges`` interval (default WALL_RANGES, the span of the cited sources).

    Returns a dict of arrays, one entry per input, each of length n.
    """
    wall_ranges = wall_ranges or WALL_RANGES
    u = qmc.LatinHypercube(d=1 + len(WALL_FACTORS), seed=seed).random(n)
    lo, hi = np.log(h_bounds[0]), np.log(h_bounds[1])
    out = {"h_scale": np.exp(lo + u[:, 0] * (hi - lo))}
    for j, name in enumerate(WALL_FACTORS, start=1):
        a, b = wall_ranges[name]
        out[name] = a + (b - a) * u[:, j]
    return out


def h_scale_band(h: np.ndarray, rmse: np.ndarray, delta_K: float) -> tuple:
    """Range of h_scale whose RMSE is within ``delta_K`` of the minimum, by linear interpolation on a sorted profile.

    Returns (lo, hi, h_best). An end of the band that reaches the edge of the profile is returned as that edge.
    """
    order = np.argsort(h)
    h, rmse = np.asarray(h, float)[order], np.asarray(rmse, float)[order]
    j = int(np.argmin(rmse))
    thr = rmse[j] + delta_K

    def crossing(idx_range):
        prev = j
        for i in idx_range:
            if rmse[i] > thr:
                # interpolate in log h between prev (inside) and i (outside)
                x0, x1 = np.log(h[prev]), np.log(h[i])
                y0, y1 = rmse[prev], rmse[i]
                return float(np.exp(x0 + (thr - y0) * (x1 - x0) / (y1 - y0)))
            prev = i
        return float(h[idx_range[-1]]) if len(idx_range) else float(h[j])

    return crossing(list(range(j - 1, -1, -1))), crossing(list(range(j + 1, len(h)))), float(h[j])
