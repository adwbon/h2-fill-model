"""Hydrogen property backends.

Two interchangeable backends expose the same small interface:

* ``CoolPropH2``  - full Helmholtz EOS (Leachman et al.) via CoolProp. Default when installed.
* ``AbelNoble``   - built-in approximation (Abel-Noble real-gas EOS, ideal-gas cv(T)).
                    Good to ~1 % in density at 70 MPa; used so the model runs without CoolProp.

All quantities are SI: K, Pa, kg/m3, J/kg, J/kg/K.
"""
from __future__ import annotations

import numpy as np

R_UNIVERSAL = 8.314462618
M_H2 = 2.01588e-3
R_H2 = R_UNIVERSAL / M_H2  # ~4124.5 J/kg/K


class AbelNoble:
    """P (v - b) = R T with b = 7.75e-3 m3/kg. Internal energy depends on T only."""

    name = "Abel-Noble (built-in approximation)"
    b = 7.75e-3

    # Approximate ideal-gas cv of H2 (J/kg/K); quadratic fit. Replace with CoolProp for real work.
    _T = np.array([200.0, 250.0, 300.0, 350.0])
    _cv = np.array([9570.0, 9930.0, 10190.0, 10310.0])

    def __init__(self) -> None:
        self._cvp = np.poly1d(np.polyfit(self._T, self._cv, 2))
        self._up = self._cvp.integ()
        self._u300 = float(self._up(300.0))

    # --- state functions ------------------------------------------------
    def P(self, T: float, rho: float) -> float:
        return rho * R_H2 * T / (1.0 - self.b * rho)

    def rho_PT(self, P: float, T: float) -> float:
        return P / (R_H2 * T + self.b * P)

    def u(self, T: float, rho: float) -> float:
        return float(self._up(T)) - self._u300

    def cv(self, T: float, rho: float) -> float:
        return float(self._cvp(T))

    def h_TP(self, T: float, P: float) -> float:
        return self.u(T, 0.0) + R_H2 * T + self.b * P

    # --- derivatives ----------------------------------------------------
    def dP_dT(self, T: float, rho: float) -> float:
        return rho * R_H2 / (1.0 - self.b * rho)

    def dP_drho(self, T: float, rho: float) -> float:
        return R_H2 * T / (1.0 - self.b * rho) ** 2

    def du_drho(self, T: float, rho: float) -> float:
        return 0.0

    # --- transport (rough correlations, ignore pressure dependence) -----
    def transport(self, T: float, rho: float, P: float) -> dict:
        cv = self.cv(T, rho)
        cp = cv + R_H2
        return {
            "mu": 8.76e-6 * (T / 293.15) ** 0.69,
            "k": 0.186 * (T / 300.0) ** 0.85,
            "cp": cp,
            "beta": R_H2 / (R_H2 * T + self.b * P),
        }


class CoolPropH2:
    """CoolProp HEOS backend for normal hydrogen."""

    name = "CoolProp (HEOS, Hydrogen)"

    def __init__(self) -> None:
        import CoolProp as cp  # noqa: N813

        self._cp = cp
        self._as = cp.AbstractState("HEOS", "Hydrogen")

    def _rt(self, T: float, rho: float):
        self._as.update(self._cp.DmassT_INPUTS, rho, T)
        return self._as

    def P(self, T, rho):
        return self._rt(T, rho).p()

    def rho_PT(self, P, T):
        self._as.update(self._cp.PT_INPUTS, P, T)
        return self._as.rhomass()

    def u(self, T, rho):
        return self._rt(T, rho).umass()

    def cv(self, T, rho):
        return self._rt(T, rho).cvmass()

    def h_TP(self, T, P):
        self._as.update(self._cp.PT_INPUTS, P, T)
        return self._as.hmass()

    def dP_dT(self, T, rho):
        a = self._rt(T, rho)
        return a.first_partial_deriv(self._cp.iP, self._cp.iT, self._cp.iDmass)

    def dP_drho(self, T, rho):
        a = self._rt(T, rho)
        return a.first_partial_deriv(self._cp.iP, self._cp.iDmass, self._cp.iT)

    def du_drho(self, T, rho):
        a = self._rt(T, rho)
        return a.first_partial_deriv(self._cp.iUmass, self._cp.iDmass, self._cp.iT)

    def transport(self, T, rho, P):
        a = self._rt(T, rho)
        return {
            "mu": a.viscosity(),
            "k": a.conductivity(),
            "cp": a.cpmass(),
            "beta": a.isobaric_expansion_coefficient(),
        }


def get_props(prefer: str = "auto"):
    """Return a property backend. prefer: 'auto' | 'coolprop' | 'abel-noble'."""
    if prefer in ("auto", "coolprop"):
        try:
            return CoolPropH2()
        except ImportError:
            if prefer == "coolprop":
                raise
    return AbelNoble()
