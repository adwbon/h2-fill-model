"""Blind check on a second Type IV tank, the HyTransfer 36 L (see src/h2fill/hytransfer.py). Nothing is fitted.

Compares end-of-fill mean gas temperature and, for the JRC fills, the measured temperature between liner and composite.
The variants below the property sets are diagnostics; boss sizes are illustrative and not from any source.

Outputs: results/validation_hytransfer.csv, figures/fig9_validation_hytransfer.png
Run:  python scripts/validate_hytransfer.py   (after scripts/validate_woodfield.py)
"""
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import get_props, simulate  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402

INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "text.color": INK,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID, "axes.grid": True,
    "grid.color": GRID, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9.5,
    "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
})


def main():
    props = get_props()
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
    d = pd.read_csv(hy.DATA / "jrc_end_of_fill.csv").set_index(["injector", "flow_gps"])
    al = pd.read_csv(hy.DATA / "airliquide_temperature.csv")
    al_end = float(al.T_gas_C.iloc[-1])
    base = hy.tank()
    jrc2, jrc8 = d.loc[("3 mm", 2)], d.loc[("3 mm", 8)]
    fills = {  # name: (scenario, measured gas C, measured interface C, time of comparison s)
        "JRC 3 mm, 2 g/s": (hy.scenario_jrc(2), jrc2.T_gas_mean_C, jrc2.T_liner_interface_C, 660.0),
        "JRC 3 mm, 8 g/s": (hy.scenario_jrc(8), jrc8.T_gas_mean_C, jrc8.T_liner_interface_C, 186.0),
        "Air Liquide 10 mm, 2 g/s": (hy.scenario_airliquide(), al_end, np.nan, float(al.t_s.iloc[-1]))}
    boss = lambda c: replace(base, boss_area=0.01, boss_heat_capacity=c)  # noqa: E731
    variants = [(s, hy.tank(s), h, 0.0) for s in hy.PROPERTY_SETS] + [
        ("h_scale band low", base, float(b.h_lo), 0.0), ("h_scale band high", base, float(b.h_hi), 0.0),
        ("h_scale 1000", base, 1000.0, 0.0), ("Xie geometry (27.8 mm composite)", hy.tank(comp_t=0.0278, D=0.2618), h, 0.0),
        ("inlet 5 K colder (JRC)", base, h, -5.0), ("inlet 5 K warmer (JRC)", base, h, 5.0),
        ("liner conductivity +30 %", replace(base, liner=replace(base.liner, k=1.3 * base.liner.k)), h, 0.0),
        ("liner 5 mm thick", replace(base, liner_t=0.005), h, 0.0),
        ("boss 1.0 kJ/K, 0.01 m2", boss(1000.0), h, 0.0), ("boss 2.5 kJ/K, 0.01 m2", boss(2500.0), h, 0.0)]
    rows, runs = [], {}
    for name, tank, hs, dT in variants:
        for fill, (sc, Tg, Ti, t_end) in fills.items():
            if dT and fill.startswith("JRC"):
                sc = replace(sc, T_fuel=sc.T_fuel + dT)
            elif dT:
                continue
            r = simulate(tank, sc, props=props, h_scale=hs)
            runs[name, fill] = r
            g, i = (float(np.interp(t_end, r.t, q)) - hy.C0 for q in (r.T_gas, r.T_interface))
            rows.append(dict(variant=name, fill=fill, T_gas_model_C=g, T_gas_measured_C=Tg, err_gas_K=g - Tg,
                             T_interface_model_C=i, T_interface_measured_C=Ti, err_interface_K=i - Ti))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "validation_hytransfer.csv", index=False)
    pv = df.pivot_table(index="variant", columns="fill", values=["err_gas_K", "err_interface_K"], sort=False)
    pd.set_option("display.width", 220)
    print(pv.round(1).to_string())

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.6), sharey=True, layout="constrained")
    for ax, (fill, (sc, Tg, Ti, t_end)) in zip(axes, fills.items()):
        r = runs[hy.PRIMARY, fill]
        ax.plot(r.t, r.T_gas - hy.C0, color=BLUE, lw=2, label="Model, gas")
        if np.isfinite(Ti):
            t, T = hy.jrc_history(int(fill[-5]), "T_gas_C")
            ax.plot(t, T, "o", color=INK, ms=5, label="Measured gas" + (" (6 mm injector)" if "8 g/s" in fill else ""))
            ax.plot(r.t, r.T_interface - hy.C0, color=ORANGE, lw=2, label="Model, liner/composite interface")
            ax.plot([t_end], [Ti], "s", color=ORANGE, mec=INK, ms=8, label="Measured interface (end)")
            ax.plot([t_end], [Tg], "D", color=BLUE, mec=INK, ms=7, label="Measured gas mean (end)")
        else:
            ax.plot(al.t_s, al.T_gas_C, "o", color=INK, ms=5, label="Measured, mean of 10 sensors")
        ax.set_title(fill)
        ax.set_xlabel("Time (s)")
        ax.legend(loc="lower right", fontsize=8.5)
    axes[0].set_ylabel("Temperature (C)")
    fig.suptitle("Blind prediction of the HyTransfer 36 L Type IV tank", x=0.01, ha="left", fontweight="bold")
    fig.savefig(ROOT / "figures" / "fig9_validation_hytransfer.png", dpi=200)


if __name__ == "__main__":
    main()
