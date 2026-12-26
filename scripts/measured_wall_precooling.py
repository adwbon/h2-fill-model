"""Pre-cooling with the wall measured on the HyTransfer 36 L tank, against the nominal (SAE J2601) wall.

For the same generic 125 L tank and 2 MPa start as the Monte Carlo, finds the warmest allowed fuel temperature with
* the nominal constants,
* the measured properties varying with temperature (Bourgeois et al. 2017, Table 3), and
* the measured properties held at their 23, 40 or 60 C row. The row that best reproduces the temperature-dependent result is the
  one used as a constant set in the Monte Carlo (h2fill.tank.TYPE_IV_SOURCES). No experiment is involved in that choice.

Output: results/measured_wall_precooling.csv
Run:  python scripts/measured_wall_precooling.py   (after scripts/validate_woodfield.py; a few minutes)
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

for _v in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import FillScenario, TankSpec, get_props  # noqa: E402
from h2fill.hytransfer import measured_layers  # noqa: E402
from h2fill.precool import C0, required_fuel_temp  # noqa: E402
from h2fill.tank import Layer  # noqa: E402

AMB_C, FILL_S = (-10, 0, 10, 20, 30, 40, 50), (120, 180, 300, 450, 600)  # below -10 C no pre-cooling is needed
NAMES = ("nominal", "measured_T", "measured_23C", "measured_40C", "measured_60C")


def tank(name):
    base = TankSpec(0.125, 2.0)
    if name == "nominal":
        return base
    liner, comp = measured_layers()
    if name != "measured_T":
        T = float(name[9:11]) + C0
        liner, comp = (Layer(la.k * float(la.k_factor(T)), la.rho, la.cp * float(la.cp_factor(T))) for la in (liner, comp))
    return replace(base, liner=liner, comp=comp)


def job(a):
    name, amb, ft, h = a
    r = required_fuel_temp(tank(name), FillScenario(T_amb=amb + C0, fill_time_s=ft), get_props(), h_scale=h)
    return r["T_fuel_max_C"], r["status"], r["T_gas_max_C"]


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    keys = [(n, a, f, h) for a in AMB_C for f in FILL_S for n in NAMES]
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        out = list(ex.map(job, keys, chunksize=2))
    d = pd.DataFrame([dict(amb_C=a, fill_s=f, wall=n, T=o[0], status=o[1], T_gas_max_C=o[2]) for (n, a, f, _), o in zip(keys, out)])
    off = (d[d.status == "ok"].T_gas_max_C - 85.0).abs().max()
    print(f"Largest distance of a solution from the 85 C limit: {off:.3f} K")
    assert off < 0.05, "a solve did not converge"
    p = d.pivot(index=["amb_C", "fill_s"], columns="wall", values="T")[list(NAMES)]
    p.columns = [f"T_fuel_max_{c}_C" for c in p.columns]
    ok = d.pivot(index=["amb_C", "fill_s"], columns="wall", values="status")
    p["all_need_precooling"] = (ok == "ok").all(axis=1)
    p.reset_index().to_csv(ROOT / "results" / "measured_wall_precooling.csv", index=False)
    print(p.round(2).to_string())
    q = p[p.all_need_precooling]
    f = ROOT / "results" / "precooling_mc_summary.csv"
    if f.exists():
        P5 = pd.read_csv(f).set_index(["amb_C", "fill_s"]).T_fuel_max_P05_C
        c = pd.DataFrame({"P5": P5, "constants_40C": q["T_fuel_max_measured_40C_C"], "varying": q["T_fuel_max_measured_T_C"]}).dropna()
        print("Points where the measured wall lies below the Monte Carlo 5th percentile:")
        print(c[c.varying < c.P5].round(2).to_string())
        print("Constants at 40 C, furthest below P5 (K):", round(float((c.P5 - c.constants_40C).max()), 2))
    ref = q["T_fuel_max_measured_T_C"]
    print("Measured k(T), cp(T) minus nominal (K): mean, min, max", (ref - q["T_fuel_max_nominal_C"]).agg(["mean", "min", "max"]).round(2).tolist())
    for T in ("23", "40", "60"):
        e = q[f"T_fuel_max_measured_{T}C_C"] - ref
        print(f"Constants at {T} C minus temperature-dependent (K): mean {e.mean():+.2f}, largest {e.abs().max():.2f}")


if __name__ == "__main__":
    main()
