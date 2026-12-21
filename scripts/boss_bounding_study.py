"""Can the tank's metal end bosses explain the Type IV over-prediction? A bounding study, not a fit.

No published source gives the boss size, mass or gas-wetted area of the JRC 29 L tank, so nothing here is used in the
validation numbers. Instead, the bosses are modelled as an optional lumped heat sink (``TankSpec.boss_area`` and
``boss_heat_capacity``). That sink is deliberately generous: one node at uniform temperature, no internal conduction
resistance, and the same gas-side h as the liner. It is swept over:

* heat capacity: 1.0 kJ/K (about 2 kg of stainless steel) up to 5.2 kJ/K, the ceiling if all of the vessel mass not
  accounted for by the modelled liner and composite (about 10.4 kg of the published 32.9 kg) were stainless steel;
* wetted area: 0 to 0.166 m2 (0.166 m2 is the entire area of both end domes).

For each case the script reports the error at each setting and the wetted area that would close the gap, if any.

Outputs: results/boss_bounding_study.csv
Run:  python scripts/boss_bounding_study.py   (after scripts/validate_woodfield.py)
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import get_props  # noqa: E402
from h2fill import jrc  # noqa: E402

CP_STEEL = 500.0  # J/kg/K, stainless steel (Xie et al. 2024 use 500 for 316L)
VESSEL_MASS_KG = 32.9  # Acosta et al. 2014, Table 1
HEAT_CAPACITIES = (1000.0, 2500.0, None)  # J/K; None = ceiling from the mass budget
AREAS = (0.0, 0.005, 0.01, 0.02, 0.05, 0.166)  # m2


def modelled_wall_mass(t) -> float:
    """Liner plus composite mass of the modelled cylinder with hemispherical domes (kg)."""
    r0 = t.D / 2
    r1, r2 = r0 + t.liner_t, r0 + t.liner_t + t.comp_t
    lc = t.lam * t.D

    def shell(ra, rb):
        return np.pi * (rb ** 2 - ra ** 2) * lc + 4.0 / 3.0 * np.pi * (rb ** 3 - ra ** 3)

    return shell(r0, r1) * t.liner.rho + shell(r1, r2) * t.comp.rho


def main():
    props = get_props()
    h_scale = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    base = jrc.tank()
    spare = VESSEL_MASS_KG - modelled_wall_mass(base)
    ceiling = spare * CP_STEEL
    print(f"Vessel mass not in the modelled liner and composite: {spare:.1f} kg -> ceiling {ceiling / 1000:.1f} kJ/K")

    r = jrc.load_repeat()
    cases = [("repeat (12 tests)", jrc.scenario(23.5, r["T_initial_C"][0], r["P_initial_MPa"][0], r["P_final_MPa"][0],
                                                 r["fill_time_s"][0]), r["T_final_C"][0])]
    for i, row in jrc.load_precooled(props).iterrows():
        cases.append((f"pre-cooled {i + 1}", jrc.scenario(row.T_precool_C, row.T_initial_C, row.P_initial_MPa,
                                                          row.P_end_MPa, row.fill_time_s), row.T_final_C))

    def err(area, cap, sc, meas):
        t = replace(base, boss_area=area, boss_heat_capacity=cap)
        return jrc.predict(t, sc, props, h_scale)["T_final_C"] - meas

    rows = []
    for cap in HEAT_CAPACITIES:
        cap_val = ceiling if cap is None else cap
        label = f"{cap_val / 1000:.1f} kJ/K" + (" (mass-budget ceiling)" if cap is None else "")
        for name, sc, meas in cases:
            errs = {f"err_K_A{a:g}": err(a, cap_val, sc, meas) for a in AREAS}
            try:
                a_req = brentq(lambda a: err(a, cap_val, sc, meas), 0.0, 0.166, xtol=1e-4)
            except ValueError:
                a_req = np.nan  # cannot be closed even with both end domes entirely steel
            rows.append(dict(heat_capacity=label, heat_capacity_J_per_K=cap_val, case=name, measured_T_final_C=meas,
                             **errs, area_to_close_gap_m2=a_req))
    df = pd.DataFrame(rows)
    (ROOT / "results").mkdir(exist_ok=True)
    df.to_csv(ROOT / "results" / "boss_bounding_study.csv", index=False)
    pd.set_option("display.width", 220)
    print(df.drop(columns=["heat_capacity_J_per_K"]).round(3).to_string(index=False))
    print("Wrote results/boss_bounding_study.csv")


if __name__ == "__main__":
    main()
