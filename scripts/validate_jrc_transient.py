"""Blind comparison with two time-resolved JRC fills of the 29 L Type IV tank (experiments: de Miguel et al. 2016).

Nothing is fitted: same tank, property sets and h_scale as scripts/validate_jrc_type4.py. Also runs, as diagnostics only,
the h_scale band, a near-infinite h_scale and two illustrative boss heat sinks (sizes are not from any source).

Outputs: results/validation_jrc_transient.csv, figures/fig8_validation_jrc_transient.png
Run:  python scripts/validate_jrc_transient.py   (after scripts/validate_woodfield.py)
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
from h2fill import AbelNoble, get_props, jrc, simulate  # noqa: E402

INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
COLORS = dict(zip(jrc.PROPERTY_SETS, ("#2a78d6", "#eb6834", "#1baf7a")))
T_FROM = 30.0  # s; earlier points are excluded from the statistics (thermocouple lag, uncertain in-tank pressure)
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
    base = jrc.tank()
    variants = [(s, jrc.tank(s), h, props) for s in jrc.PROPERTY_SETS] + [
        ("primary, h_scale band low", base, float(b.h_lo), props),
        ("primary, h_scale band high", base, float(b.h_hi), props),
        ("primary, h_scale 1000", base, 1000.0, props),
        ("primary, Abel-Noble gas", base, h, AbelNoble()),
        ("primary, boss 1.0 kJ/K 0.01 m2", replace(base, boss_area=0.01, boss_heat_capacity=1000.0), h, props),
        ("primary, boss 2.5 kJ/K 0.01 m2", replace(base, boss_area=0.01, boss_heat_capacity=2500.0), h, props)]
    fills = [("A", 30.0, jrc.scenario_fill_A())] + [("B", T, jrc.scenario_fill_B(T)) for T in jrc.FILL_B_INITIAL_C]

    rows, curves = [], {}
    for fill, Ti, sc in fills:
        m = jrc.load_transient(fill)
        for name, tank, hs, pr in variants:
            r = simulate(tank, sc, props=pr, h_scale=hs)
            curves[fill, Ti, name] = r
            e = np.interp(m.t_s, r.t, r.T_gas - jrc.C0) - m.T_gas_C.values
            late = m.t_s.values >= T_FROM
            i40 = int(np.argmin(np.abs(m.t_s.values - 40.0)))
            rows.append(dict(fill=fill, T_initial_C=Ti, variant=name, h_scale=hs, err_40s_K=e[i40], err_end_K=e[-1],
                             growth_40s_to_end_K=e[-1] - e[i40], mean_err_K=e[late].mean(),
                             rmse_K=np.sqrt(np.mean(e[late] ** 2)), T_end_model_C=r.T_gas_final - jrc.C0,
                             T_end_measured_C=m.T_gas_C.iloc[-1]))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "validation_jrc_transient.csv", index=False)
    pd.set_option("display.width", 200)
    print(df.round(1).to_string(index=False))

    # Consistency of the published data: Fill B and the 12 repeat fills are nominally almost the same fill
    q = {k: v[0] for k, v in jrc.load_repeat().items()}
    mb = df[(df.fill == "B") & (df.T_initial_C == 20.0) & (df.variant == jrc.PRIMARY_SET)].iloc[0]
    rep = jrc.predict(base, jrc.scenario(jrc.REPEAT_INLET_C[1], q["T_initial_C"], q["P_initial_MPa"], q["P_final_MPa"],
                                         q["fill_time_s"]), props, h)["T_final_C"]
    print(f"\nFill B minus repeat fills, final gas temperature: measured {mb.T_end_measured_C - q['T_final_C']:+.1f} K, "
          f"model {mb.T_end_model_C - rep:+.1f} K")

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7), sharex="col", height_ratios=[2, 1], layout="constrained")
    for j, (fill, title) in enumerate([("A", "Fill A: 30 C start, 0 C inlet, 188 s"),
                                       ("B", "Fill B: 20 C start (stated), 25 C inlet, 250 s")]):
        m = jrc.load_transient(fill)
        ax, dx = axes[0, j], axes[1, j]
        ax.plot(m.t_s, m.T_gas_C, color=INK, lw=2.4, marker="D" if fill == "B" else None, ms=5, label="Measured (digitized)")
        dx.axhline(0, color=INK2, lw=1)
        dx.axvspan(0, T_FROM, color=GRID, lw=0)
        runs = [(fill, 30.0 if fill == "A" else 20.0, s, "-", s) for s in jrc.PROPERTY_SETS]
        if fill == "B":
            runs.append((fill, 30.0, jrc.PRIMARY_SET, "--", "Molkov et al. 2019 set, 30 C start"))
        for f, Ti, s, ls, lab in runs:
            r = curves[f, Ti, s]
            ax.plot(r.t, r.T_gas - jrc.C0, color=COLORS[s], ls=ls, lw=1.8, label=lab)
            dx.plot(m.t_s, np.interp(m.t_s, r.t, r.T_gas - jrc.C0) - m.T_gas_C, color=COLORS[s], ls=ls, lw=1.8)
        ax.set_title(title)
        ax.set_ylabel("Gas temperature (C)")
        ax.legend(loc="lower right", fontsize=8.5)
        dx.set_ylim(-6, 14)
        dx.set_ylabel("Model - measured (K)")
        dx.set_xlabel("Time (s)   (grey: excluded from statistics)")
    fig.suptitle("Blind prediction of two time-resolved JRC fills, 29 L Type IV tank", x=0.01, ha="left", fontweight="bold")
    fig.savefig(ROOT / "figures" / "fig8_validation_jrc_transient.png", dpi=200)


if __name__ == "__main__":
    main()
