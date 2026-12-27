"""Will the gas stay well mixed during a fill? The published inlet-speed rule, applied to simulated fills.

The model has one gas temperature. Real tanks filled horizontally stay close to that as long as the gas enters fast enough;
below about 5 m/s warm gas collects at the top. The rule comes from Terada et al. 2008 (SAE 2008-01-0463, 65 L) and was confirmed
for 37 to 531 L by Bourgeois et al. 2017 (doi:10.1016/j.ijhydene.2017.01.165), who saw the onset between 4 and 7 m/s. It holds for a
single axial injector.
"""
from __future__ import annotations

import numpy as np

V_CRITICAL = 5.0  # m/s
V_ONSET_RANGE = (4.0, 7.0)  # m/s, Bourgeois et al. 2017, 37 L and 40 L tanks


def _flow_over_density(result, T_fuel, props) -> tuple:
    """Times (s) and volume flow (m3/s) of the entering gas while filling, at the inlet temperature and tank pressure."""
    fill = result.t <= result.t_fill_end
    t = result.t[fill]
    T = np.array([T_fuel(x) for x in t]) if callable(T_fuel) else np.full(t.size, float(T_fuel))
    rho = np.array([props.rho_PT(P, x) for P, x in zip(result.P[fill], T)])
    return t, result.mdot[fill] / rho


def inlet_speed(result, T_fuel, d_inj: float, props) -> tuple:
    """Times (s) and mean speed (m/s) of the gas leaving an injector of inner diameter ``d_inj`` (m), while filling."""
    t, q = _flow_over_density(result, T_fuel, props)
    return t, 4.0 * q / (np.pi * d_inj ** 2)


def largest_mixed_injector(result, T_fuel, props, v_critical: float = V_CRITICAL) -> float:
    """Largest injector diameter (m) that keeps the inlet speed at or above ``v_critical`` until the flow stops."""
    _, q = _flow_over_density(result, T_fuel, props)
    return float(np.sqrt(4.0 * q[1:].min() / (np.pi * v_critical)))
