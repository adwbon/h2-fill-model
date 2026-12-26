"""HyTransfer 36 L tank again, now with wall properties, geometry and boss data measured on this tank
(Bourgeois et al. 2017, doi:10.1016/j.ijhydene.2017.01.165). Nothing is fitted to a temperature.

Steps are added one at a time: measured wall properties, the authors' geometry, then bosses on 5 % of the inner surface. The
boss heat capacity is not published; it is solved so that the bosses take 23 % of the heat over the Fig. 8(a) fill, which is
the share the paper reports. Everything is run twice: with the calibrated h_scale (primary, as everywhere else) and with the
paper's own convection correlation, which was measured on this tank.

The JRC and Air Liquide fills are those of scripts/validate_hytransfer.py; Fig. 8(a) is new (gas, interface, outer surface).

Outputs: results/validation_hytransfer_measured.csv, results/validation_hytransfer_measured_boss.csv,
         figures/fig13_validation_hytransfer_measured.png
Run:  python scripts/validate_hytransfer_measured.py   (after scripts/validate_woodfield.py)
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _v in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import get_props, simulate  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402

C0 = hy.C0
T_END = {"Bourgeois Fig. 8a, 8 g/s": hy.FIG8A_END_S, "JRC 8 g/s": 186.0, "JRC 2 g/s": 660.0, "Air Liquide 2 g/s": None}
INJ = {"Air Liquide 2 g/s": 0.010}  # m; the others have a 3 mm injector
H_CAL, H_PUB = "calibrated h_scale", "published correlation"
STEPS = ("earlier result", "measured properties", "+ authors' geometry", "+ bosses")


def heat_share(r, t_end):
    m = r.t <= t_end
    w, b = (float(np.sum(0.5 * (q[m][1:] + q[m][:-1]) * np.diff(r.t[m]))) for q in (r.Q_wall, r.Q_boss))
    return b / (b + w), b, w


def scenario(fill, **kw):
    if fill.startswith("Bourgeois"):
        return hy.scenario_fig8a(**kw)
    return hy.scenario_airliquide() if fill.startswith("Air") else hy.scenario_jrc(int(fill.split()[1]), **kw)


def h_kw(h_model, fill, h):
    return dict(h_scale=h) if h_model == H_CAL else dict(h_scale=1.0, h_model="injector", d_inj=INJ.get(fill, 0.003))


def size_boss(a):
    """Heat capacity (J/K) for which the bosses take 23 % of the heat over the Fig. 8(a) fill."""
    h_model, geom, h = a
    fill, sc, props = "Bourgeois Fig. 8a, 8 g/s", hy.scenario_fig8a(), get_props()
    run = lambda c: simulate(hy.measured_tank(c, geom), sc, props=props, **h_kw(h_model, fill, h))  # noqa: E731
    f = lambda lc: heat_share(run(np.exp(lc)), hy.FIG8A_END_S)[0] - hy.BOSS_HEAT_SHARE  # noqa: E731
    c = np.inf
    if f(np.log(1e5)) > 0:
        c = float(np.exp(brentq(f, np.log(300.0), np.log(1e5), xtol=0.005)))
    r = run(min(c, 1e5))
    s, b, w = heat_share(r, hy.FIG8A_END_S)
    q = lambda y, t: float(np.interp(t, r.t, y))  # noqa: E731
    return dict(convection=h_model, authors_geometry=geom, boss_area_m2=hy.measured_tank(1.0, geom).boss_area,
                heat_capacity_J_per_K=c, aluminium_equivalent_kg=c / 900.0, share=s, heat_boss_kJ=b / 1e3, heat_wall_kJ=w / 1e3,
                boss_flow_60s_W=q(r.Q_boss, 60), boss_flow_160s_W=q(r.Q_boss, 160), wall_flow_160s_W=q(r.Q_wall, 160),
                h_60s=q(r.h_conv, 60), h_160s=q(r.h_conv, 160), T_boss_end_C=q(r.T_boss, hy.FIG8A_END_S) - C0)


def job(a):
    fill, step, h_model, cap, h, kw = a
    tank = {STEPS[0]: lambda: hy.tank(), STEPS[1]: lambda: hy.measured_tank(0.0, False), STEPS[2]: lambda: hy.measured_tank(),
            STEPS[3]: lambda: hy.measured_tank(cap)}[step]()
    r = simulate(tank, scenario(fill, **kw), props=get_props(), **h_kw(h_model, fill, h))
    return r.t, r.T_gas - C0, r.T_interface - C0, r.T_outer - C0


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
    d = pd.read_csv(hy.DATA / "jrc_end_of_fill.csv").set_index(["injector", "flow_gps"])
    al = pd.read_csv(hy.DATA / "airliquide_temperature.csv")
    f8 = hy.fig8a()
    at = lambda c: float(np.interp(hy.FIG8A_END_S, f8.t_s, f8[c]))  # noqa: E731
    meas = {"Bourgeois Fig. 8a, 8 g/s": (at("T_gas_C"), at("T_interface_C"), at("T_outer_C")),
            "JRC 8 g/s": (*d.loc[("3 mm", 8), ["T_gas_mean_C", "T_liner_interface_C"]], np.nan),
            "JRC 2 g/s": (*d.loc[("3 mm", 2), ["T_gas_mean_C", "T_liner_interface_C"]], np.nan),
            "Air Liquide 2 g/s": (float(al.T_gas_C.iloc[-1]), np.nan, np.nan)}
    T_END["Air Liquide 2 g/s"] = float(al.t_s.iloc[-1])
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        sz = pd.DataFrame(ex.map(size_boss, [(m, True, x) for m, x in ((H_CAL, h), (H_PUB, h), (H_CAL, float(b.h_lo)), (H_CAL, float(b.h_hi)))]))
        sz.insert(1, "h_scale", [h, np.nan, float(b.h_lo), float(b.h_hi)])
        sz.to_csv(ROOT / "results" / "validation_hytransfer_measured_boss.csv", index=False)
        C = sz.heat_capacity_J_per_K.clip(upper=1e5).tolist()
        jobs, labels = [], []

        def add(fill, step, m, cap, x, variant, **kw):
            jobs.append((fill, step, m, cap, x, kw))
            labels.append(dict(fill=fill, step=step, convection=m, variant=variant))

        for fill in T_END:
            for m, cap in ((H_CAL, C[0]), (H_PUB, C[1])):
                for s in STEPS:
                    add(fill, s, m, cap, h, "")
            add(fill, STEPS[3], H_CAL, C[2], float(b.h_lo), "h_scale band low")
            add(fill, STEPS[3], H_CAL, C[3], float(b.h_hi), "h_scale band high")
            if not fill.startswith("Air"):
                for dT in (-5.0, 5.0):
                    add(fill, STEPS[3], H_PUB, C[1], h, f"inlet {dT:+.0f} K", T_inlet_C=-20.0 + dT)
        add("Bourgeois Fig. 8a, 8 g/s", STEPS[3], H_PUB, C[1], h, "JRC pressure shape", shape="jrc")
        out = list(ex.map(job, jobs, chunksize=2))
    rows = []
    for lab, r in zip(labels, out):
        e = [float(np.interp(T_END[lab["fill"]], r[0], q)) - m for q, m in zip(r[1:], meas[lab["fill"]])]
        row = dict(**lab, err_gas_K=e[0], err_interface_K=e[1], err_outer_K=e[2])
        if lab["fill"].startswith("Bourgeois"):
            m = (f8.t_s > 12) & (f8.t_s <= r[0][-1])
            for q, c, n in ((r[1], "T_gas_C", "gas"), (r[2], "T_interface_C", "interface")):
                row[f"rmse_{n}_K"] = float(np.sqrt(np.mean((np.interp(f8.t_s[m], r[0], q) - f8[c][m]) ** 2)))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "validation_hytransfer_measured.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(sz.round(3).T.to_string())
    print(df[df.variant == ""].pivot_table(index=["convection", "step"], columns="fill", values=["err_gas_K", "err_interface_K"], sort=False).round(1).to_string())
    print(df[df.fill.str.startswith("Bourg") | (df.variant != "")].drop(columns="step").round(2).to_string())
    g = df[(df.variant == "") & (df.convection == H_CAL)].groupby("step", sort=False)
    print(g[["err_gas_K", "err_interface_K"]].agg(["mean", "min", "max"]).round(2).to_string())
    print("Authors' own model at the end of the Fig. 8a fill, gas/interface error (K):", round(at("authors_T_gas_C") - at("T_gas_C"), 2),
          round(at("authors_T_interface_C") - at("T_interface_C"), 2))
    plot(f8, labels, out, df)


def plot(f8, labels, out, df):
    INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"
    plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID,
                         "grid.color": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "font.size": 9.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "legend.frameon": False})
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), width_ratios=[1.35, 1], layout="constrained")
    ax = axes[0]
    ax.plot(f8.t_s, f8.T_gas_C, ".", color=INK, ms=4, label="Measured (gas, interface, outer surface)")
    ax.plot(f8.t_s, f8.T_interface_C, ".", color=INK, ms=4)
    ax.plot(f8.t_s, f8.T_outer_C, ".", color=INK, ms=4)
    for step, col, ls, lab in ((STEPS[0], BLUE, "--", "Earlier result"), (STEPS[3], ORANGE, "-", "Measured wall + bosses")):
        i = next(j for j, x in enumerate(labels) if x == dict(fill="Bourgeois Fig. 8a, 8 g/s", step=step, convection=H_CAL, variant=""))
        for k in (1, 2, 3):
            ax.plot(out[i][0], out[i][k], ls, color=col, lw=2, label=lab if k == 1 else None)
    ax.set(xlabel="Time (s)", ylabel="Temperature (C)")
    ax.set_title("3-minute fill, Bourgeois et al. Fig. 8(a), calibrated h_scale", loc="left", fontweight="bold", color=INK)
    ax = axes[1]
    x = df[(df.variant == "") & (df.convection == H_CAL)]
    y, ticks = 0, []
    for fill in reversed(list(T_END)):
        for q, n in (("err_interface_K", "interface"), ("err_gas_K", "gas")):
            v = [float(x[(x.fill == fill) & (x.step == s)][q].iloc[0]) for s in (STEPS[0], STEPS[3])]
            if np.isfinite(v[0]):
                ax.hlines(y, *v, color=GRID, lw=3)
                ax.plot(v[0], y, "o", color=BLUE, ms=8)
                ax.plot(v[1], y, "D", color=ORANGE, ms=7)
                ticks.append((y, f"{fill}, {n}"))
                y += 1
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks(*zip(*ticks), color=INK)
    ax.set_xlabel("End of fill, model minus measured (K)")
    ax.set_title("End-of-fill error", loc="left", fontweight="bold", color=INK)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    fig.savefig(ROOT / "figures" / "fig13_validation_hytransfer_measured.png", dpi=200)


if __name__ == "__main__":
    main()
