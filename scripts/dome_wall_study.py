"""Can thicker (or different) domes explain the Type IV over-prediction? Nothing is fitted.

By default one cylindrical wall covers the whole inner area. Here the two hemispherical domes get their own spherical wall
in parallel with the cylinder's, seeing the same gas temperature and h. Cases, all chosen before the first run:

* same thickness as the cylinder (isolates the change of shape);
* HyTransfer 36 L: published dome wall, 5.27 mm liner and 22.26 mm composite (its composite is thinner in the domes);
* JRC 29 L: no dome data exist, so all of the vessel's unaccounted mass (32.9 kg less the modelled wall) is added to the
  domes as composite. That leaves nothing for the steel bosses, so it is more than the tank can have;
* a double-thickness dome liner, and 100 mm of dome composite (thermally unlimited over a fill), as bounds.

Outputs: results/dome_wall_study.csv, figures/fig11_dome_wall_study.png
Run:  python scripts/dome_wall_study.py   (after scripts/validate_woodfield.py; under a minute)
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from wall_temperature_dependence import fills  # noqa: E402  (the same 13 blind fills; also limits BLAS threads)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import brentq  # noqa: E402

from boss_bounding_study import VESSEL_MASS_KG, modelled_wall_mass  # noqa: E402
from h2fill import get_props, jrc, simulate  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402

C0 = 273.15
DOME_LINER_36L, DOME_COMP_36L = 0.00527, 0.02226  # m; see data/hytransfer_36L/README.md
CYL_LINER_36L, CYL_COMP_36L = 0.00381, 0.02775  # m; same source
THICK = 0.100  # m
BASE, SAME, REAL = "one wall (as elsewhere)", "separate domes, same thickness", "dome estimate"


def dome_mass(t, liner_t, comp_t):
    """Liner and composite mass (kg) of the two hemispherical domes."""
    r0 = t.D / 2
    r1, r2 = r0 + liner_t, r0 + liner_t + comp_t
    return 4.0 / 3.0 * np.pi * ((r1 ** 3 - r0 ** 3) * t.liner.rho + (r2 ** 3 - r1 ** 3) * t.comp.rho)


def spare_mass_dome_thickness(t):
    """Dome composite thickness (m) that uses up all of the JRC vessel's unaccounted mass."""
    target = dome_mass(t, t.liner_t, t.comp_t) + VESSEL_MASS_KG - modelled_wall_mass(t)
    return brentq(lambda c: dome_mass(t, t.liner_t, c) - target, t.comp_t, 0.3)


def variants(tname):
    t = jrc.tank() if tname == "JRC 29 L" else hy.tank()
    v = {BASE: t, SAME: replace(t, dome_comp_t=t.comp_t),
         "dome liner twice as thick": replace(t, dome_liner_t=2 * t.liner_t),
         "dome composite 100 mm": replace(t, dome_comp_t=THICK)}
    if tname == "JRC 29 L":
        v[REAL] = replace(t, dome_comp_t=spare_mass_dome_thickness(t))
        v["dome liner thicker in the 36 L tank's ratio"] = replace(t, dome_liner_t=t.liner_t * DOME_LINER_36L / CYL_LINER_36L)
    else:
        v[REAL] = replace(t, dome_liner_t=DOME_LINER_36L, dome_comp_t=DOME_COMP_36L)
        x = replace(hy.tank(comp_t=CYL_COMP_36L, D=0.2618), liner_t=CYL_LINER_36L)
        v["published wall everywhere, one wall"] = x
        v["published wall everywhere, separate domes"] = replace(x, dome_liner_t=DOME_LINER_36L, dome_comp_t=DOME_COMP_36L)
    return v


def job(a):
    i, name, h = a
    tname, _, sc, t_end, _, _ = fills()[i]
    r = simulate(variants(tname)[name], sc, props=get_props(), h_scale=h)
    t = r.t[-1] if t_end is None else t_end
    return float(np.interp(t, r.t, r.T_gas)) - C0, float(np.interp(t, r.t, r.T_interface)) - C0


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    all_fills = fills()
    keys = [(i, v, h) for i, f in enumerate(all_fills) for v in variants(f[0])]
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        out = list(ex.map(job, keys, chunksize=2))
    rows = []
    for (i, v, _), (Tg, Ti) in zip(keys, out):
        tname, fill, _, _, Mg, Mi = all_fills[i]
        t = variants(tname)[v]
        dl, dc = t.dome_liner_t or t.liner_t, t.dome_comp_t or t.comp_t
        rows.append(dict(tank=tname, fill=fill, variant=v, dome_liner_mm=1e3 * dl, dome_composite_mm=1e3 * dc,
                         extra_dome_mass_kg=dome_mass(t, dl, dc) - dome_mass(t, t.liner_t, t.comp_t),
                         T_gas_measured_C=Mg, err_gas_K=Tg - Mg, err_interface_K=Ti - Mi))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "dome_wall_study.csv", index=False)
    pd.set_option("display.width", 240)
    g = df.groupby(["tank", "variant"], sort=False)
    s = g[["dome_liner_mm", "dome_composite_mm", "extra_dome_mass_kg"]].first().join(g.err_gas_K.agg(["mean", "min", "max"]))
    print(s.round(2).to_string())
    print(df[df.tank != "JRC 29 L"].pivot_table(index="variant", columns="fill", values=["err_gas_K", "err_interface_K"], sort=False).round(2).to_string())
    print("Dome share of inner area:", {n: round(t.dome_area / t.area, 3) for n, t in (("JRC 29 L", jrc.tank()), ("HyTransfer 36 L", hy.tank()))})
    plot(df)


def plot(df):
    INK, INK2, GRID, SURF, BLUE, ORANGE, AQUA = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834", "#1baf7a"
    plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID,
                         "grid.color": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK, "font.size": 9.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True, "legend.frameon": False})
    p = df.pivot_table(index=["tank", "fill"], columns="variant", values="err_gas_K", sort=False)
    y = np.arange(len(p))[::-1]
    fig, ax = plt.subplots(figsize=(9.5, 5.4), layout="constrained")
    ax.grid(True)
    for v, m, c, lab in ((BASE, "o", BLUE, "One wall, as elsewhere"),
                         (REAL, "D", ORANGE, "Dome estimate: all spare mass (29 L), published dome wall (36 L)"),
                         ("dome composite 100 mm", "s", AQUA, "Bound: 100 mm of dome composite")):
        ax.plot(p[v], y, m, color=c, ms=7.5, label=lab)
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks(y, [f"{t}: {f}" for t, f in p.index])
    ax.set_xlim(-0.5, 7)
    ax.set_xlabel("Final gas temperature, model minus measured (K)")
    ax.set_title("Dome walls do not explain the Type IV over-prediction", loc="left", fontweight="bold", color=INK)
    fig.legend(loc="outside lower center", ncols=1)
    fig.savefig(ROOT / "figures" / "fig11_dome_wall_study.png", dpi=200)


if __name__ == "__main__":
    main()
