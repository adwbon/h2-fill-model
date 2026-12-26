"""Type IV validation against JRC GasTeF fills of a 29 L tank (Acosta et al. 2014, open access).

Data: ``data/jrc_type4_29L`` (hand-transcribed tables; see its README for sources and caveats).
Only end-of-fill quantities are available, so the comparison is of final tank-averaged gas temperature (and SoC).
This is a blind prediction: h_scale comes from the Woodfield calibration and is not retuned here.

Assumptions not given by the source, stated so they can be varied:
* inlet gas temperature of the repeat (not pre-cooled) fills: 22-25 C, the range reported for non-pre-cooled cycles
  of the same tank in the same facility (de Miguel et al., ICHS 2013, Table 3); central value 23.5 C;
* the tank wall starts at the reported initial gas temperature (no separate wall temperature is reported);
* room (sleeve) temperature 20 C; outside heat transfer coefficient 6 W/m2K as used for this tank by
  Molkov et al. (2019) and Xie et al. (2023). Both barely matter during a 3-4 minute fill;
* each pre-cooled fill uses a constant inlet temperature equal to the reported pre-cooling temperature;
* linear pressure ramp at the reported average pressure ramp rate.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .tank import HDPE_LINER, CFRP_RADIAL, TYPE_IV_SOURCES, FillScenario, Layer, TankSpec, simulate

DATA = Path(__file__).resolve().parents[2] / "data" / "jrc_type4_29L"
C0 = 273.15

VOLUME_M3 = 0.0289  # storage volume at 70 MPa
D_IN = 0.230  # m
LINER_T = 0.0027  # m, Xie et al. 2023, Table 1
COMP_T = 0.0218  # m, same
H_EXT = 6.0  # W/m2K
T_ROOM = 293.15  # K, assumed
RHO_SOC_REF = 40.22  # kg/m3, "fill density" used for H2 capacity in Acosta et al. 2014, Table 1
REPEAT_INLET_C = (22.0, 23.5, 25.0)  # assumed band and central value, see module docstring

PROPERTY_SETS = {
    "Molkov et al. 2019 (this tank)": "Molkov, Dadashzadeh & Makarov 2019, JRC 29 L tank, doi:10.1016/j.ijhydene.2018.12.115",
    "Melideo & Desideri 2024 (this tank)": "Melideo & Desideri 2024, JRC 29 L tank, doi:10.1016/j.ijhydene.2024.05.444",
    "SAE J2601 values (generic nominal)": None,
}
PRIMARY_SET = "Molkov et al. 2019 (this tank)"


def lam_for_diameter(volume_m3: float, D: float) -> float:
    """Cylinder L/D giving inner diameter D for the volume (cylinder with hemispherical domes, as in TankSpec)."""
    return 4.0 * (volume_m3 / (np.pi * D ** 3) - 1.0 / 6.0)


def tank(property_set: str = PRIMARY_SET) -> TankSpec:
    key = PROPERTY_SETS[property_set]
    if key is None:
        liner, comp = HDPE_LINER, CFRP_RADIAL
    else:
        s = TYPE_IV_SOURCES[key]
        liner, comp = Layer(*s["liner"]), Layer(*s["comp"])
    return TankSpec(VOLUME_M3, lam=lam_for_diameter(VOLUME_M3, D_IN), liner_t=LINER_T, comp_t_fixed=COMP_T,
                    liner=liner, comp=comp)


def final_T_from_soc(soc: float, P: float, props) -> float:
    """Gas temperature (K) at which density at pressure P equals soc * RHO_SOC_REF."""
    target = soc * RHO_SOC_REF
    return brentq(lambda T: props.rho_PT(P, T) - target, 150.0, 450.0)


def load_repeat() -> dict:
    d = pd.read_csv(DATA / "repeat_fills.csv").set_index("quantity")
    return {q: (float(d.loc[q, "mean"]), float(d.loc[q, "sd"])) for q in d.index}


def load_precooled(props) -> pd.DataFrame:
    d = pd.read_csv(DATA / "precooled_fills.csv")
    d["P_initial_MPa"] = 2.0
    d["fill_time_s"] = (d.P_end_MPa - d.P_initial_MPa) / d.APRR_MPa_per_min * 60.0
    d["T_final_C"] = [final_T_from_soc(s / 100.0, p * 1e6, props) - C0 for s, p in zip(d.SoC_pct, d.P_end_MPa)]
    return d


def scenario(T_inlet_C: float, T_initial_C: float, P0_MPa: float, Pf_MPa: float, fill_time_s: float) -> FillScenario:
    return FillScenario(T_amb=T_ROOM, T_init=T_initial_C + C0, T_fuel=T_inlet_C + C0, P0=P0_MPa * 1e6,
                        P_final=Pf_MPa * 1e6, fill_time_s=fill_time_s, h_ext=H_EXT)


def predict(t: TankSpec, sc: FillScenario, props, h_scale: float) -> dict:
    """End-of-fill gas temperature (C) and SoC on the same basis as the measurements."""
    r = simulate(t, sc, props=props, h_scale=h_scale)
    rho_end = r.m_final / t.volume_m3
    return dict(T_final_C=float(r.T_gas_final - C0), SoC_pct=100.0 * rho_end / RHO_SOC_REF,
                T_peak_C=float(r.T_gas_max - C0))


# --------------------------------------------------------------------------- time-resolved fills (digitized)
# Experiments of de Miguel et al. 2016, replotted by later authors; see scripts/digitize_demiguel2016.py.
FILL_B_INITIAL_C = (20.0, 30.0)  # Molkov et al. Table 3 says 20 C; first plotted point (0.6 s) reads 30 C; original paper: 20 C


def load_transient(fill: str) -> pd.DataFrame:
    """Measured mean gas temperature, columns t_s and T_gas_C. fill: 'A' or 'B'."""
    return pd.read_csv(DATA / f"fill{fill}_temperature.csv")[["t_s", "T_gas_C"]]


def scenario_fill_A() -> FillScenario:
    """Xie et al. 2023: 30 C start, 0 C inlet (constant), digitized in-tank pressure from 2 MPa."""
    p = pd.read_csv(DATA / "fillA_pressure.csv")
    P = np.maximum.accumulate(np.r_[2.0, p.P_MPa]) * 1e6
    return FillScenario(T_amb=T_ROOM, T_init=30.0 + C0, T_fuel=0.0 + C0, p_schedule=(np.r_[0.0, p.t_s], P), h_ext=H_EXT)


def scenario_fill_B(T_initial_C: float = FILL_B_INITIAL_C[0]) -> FillScenario:
    """Molkov et al. 2019, Table 3 and Fig. 4(a): 25 C inlet, straight 2-77 MPa ramp in 250 s."""
    return scenario(25.0, T_initial_C, 2.0, 77.0, 250.0)


# --------------------------------------------------------------------------- equilibrium-start fills
def load_equilibrium() -> pd.DataFrame:
    """de Miguel et al. 2016, Table 3 (Type IV): ten fills, 2-77 MPa, started with gas, wall and sleeve in equilibrium."""
    return pd.read_csv(DATA / "equilibrium_fills.csv")


def scenario_equilibrium(row, fillA_shape: bool = False) -> FillScenario:
    """The sleeve is heated to the start temperature, so it is also the ambient. Linear pressure ramp by default; the
    paper says the real profile is not linear, so ``fillA_shape`` rescales Fill A's digitized profile instead."""
    T0 = row.T_initial_C + C0
    sc = FillScenario(T_amb=T0, T_fuel=row.T_delivery_C + C0, P0=2e6, P_final=77e6, fill_time_s=row.fill_time_s,
                      h_ext=H_EXT)
    if fillA_shape:
        t, P = scenario_fill_A().p_schedule
        sc.p_schedule = (t / t[-1] * row.fill_time_s, 2e6 + (P - P[0]) / (P[-1] - P[0]) * 75e6)
    return sc
