"""Station side of a fill: heat the pre-cooler removes, electricity for it, and compression work.

The station is reduced to three steps: hydrogen is compressed into a high-pressure store at ambient temperature, throttled to
the tank pressure (constant enthalpy), and cooled to the fuel temperature. Hydrogen warms when throttled from high pressure, so
the gas reaches the cooler hotter than ambient. No heat loss, pressure drop or equipment warm-up is modelled.

Sources: docs/station.md.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import brentq

C0 = 273.15
KWH = 3.6e6  # J
P_STORE = 88e6  # Pa; refuelling pressure for 700 bar vehicles in DOE Program Record 9013
EVAP_APPROACH_K, COND_APPROACH_K = 5.0, 10.0  # assumed: refrigerant below the fuel, and above ambient
ETA_ISENTROPIC, ETA_MOTOR = 0.56, 0.92  # DOE Program Record 9013, small station compressors
MAX_STAGE_RATIO = 2.2  # assumed
STANDBY_KWH_PER_DAY = 54.0  # measured, heat exchanger kept at -40 C at 25 C ambient (Elgowainy, DOE Annual Progress Report 2015)


def temperature_from_enthalpy(h: float, P: float, props) -> float:
    return brentq(lambda T: props.h_TP(T, P) - h, 150.0, 500.0, xtol=1e-4)


def uncooled_fuel_temperature(T_amb: float, props, P_store: float = P_STORE):
    """Fuel temperature (K) as a function of tank pressure (Pa) when the station has no cooler at all."""
    h = props.h_TP(T_amb, P_store)
    return lambda P: temperature_from_enthalpy(h, P, props)


def cooling(result, T_fuel: float, T_amb: float, props, P_store: float = P_STORE, ambient_cooler: bool = False,
            cascade_margin: float | None = None) -> dict:
    """Heat (kWh) and mean and peak rate (kW) taken out by the chiller during a simulated fill, and hydrogen dispensed (kg).

    ``ambient_cooler``: air first cools the throttled gas back to ambient, for free, and the chiller does the rest.
    ``cascade_margin``: the gas always comes from a store only this far (Pa) above the tank pressure, the least throttling possible.
    """
    fill = result.t <= result.t_fill_end
    t, P, mdot, m = result.t[fill], result.P[fill], np.maximum(result.mdot[fill], 0.0), result.m[fill]
    h_out = np.array([props.h_TP(T_fuel, p) for p in P])
    if ambient_cooler:
        h_in = np.array([props.h_TP(T_amb, p) for p in P])
    elif cascade_margin is not None:
        h_in = np.array([props.h_TP(T_amb, min(p + cascade_margin, P_store)) for p in P])
    else:
        h_in = np.full(t.size, props.h_TP(T_amb, P_store))
    q = np.maximum(mdot * (h_in - h_out), 0.0)[1:]  # the first point is the instant before flow starts
    dh = np.maximum(h_in - h_out, 0.0)
    heat = float(np.sum(0.5 * (dh[1:] + dh[:-1]) * np.diff(m))) / KWH
    kg = float(m[-1] - m[0])
    return dict(heat_kWh=heat, dispensed_kg=kg, heat_kWh_per_kg=heat / kg, mean_kW=heat * 3600.0 / (t[-1] - t[0]), peak_kW=float(q.max()) / 1e3)


def cop_published(T_amb: float) -> float:
    """Chiller COP of a -40 C station against ambient temperature: 1.6 exp(-0.018 T), T in C (Elgowainy et al. 2017)."""
    return 1.6 * float(np.exp(-0.018 * (T_amb - C0)))


def cop_carnot_scaled(T_amb: float, T_fuel: float) -> float:
    """The same chiller at another fuel temperature, assuming it keeps its share of the ideal (Carnot) COP at -40 C."""
    def ideal(T):
        cold, hot = T - EVAP_APPROACH_K, T_amb + COND_APPROACH_K
        return cold / (hot - cold)

    return cop_published(T_amb) * ideal(T_fuel) / ideal(-40.0 + C0)


# --------------------------------------------------------------------------- compression (needs CoolProp)
def _state():
    import CoolProp as cp

    return cp, cp.AbstractState("HEOS", "Hydrogen")


def isothermal_work(P1: float, P2: float, T: float = 298.15) -> float:
    """Least work (kWh/kg) to compress hydrogen at constant temperature."""
    cp, a = _state()
    a.update(cp.PT_INPUTS, P1, T)
    h1, s1 = a.hmass(), a.smass()
    a.update(cp.PT_INPUTS, P2, T)
    return (a.hmass() - h1 - T * (a.smass() - s1)) / KWH


def compression_work(P1: float, P2: float, T: float = 298.15, eta_isentropic: float = ETA_ISENTROPIC, eta_drive: float = ETA_MOTOR,
                     stages: int | None = None) -> float:
    """Electricity (kWh/kg) for equal-ratio stages with cooling back to ``T`` after each."""
    cp, a = _state()
    n = stages or int(np.ceil(np.log(P2 / P1) / np.log(MAX_STAGE_RATIO)))
    r, w = (P2 / P1) ** (1.0 / n), 0.0
    for i in range(n):
        p = P1 * r ** i
        a.update(cp.PT_INPUTS, p, T)
        h, s = a.hmass(), a.smass()
        a.update(cp.PSmass_INPUTS, p * r, s)
        w += (a.hmass() - h) / eta_isentropic
    return w / eta_drive / KWH
