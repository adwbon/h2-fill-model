"""Do the metal end bosses explain the Type IV over-prediction, if sized from a published heat share?

The HyTransfer final webinar (Air Liquide, 7 Dec 2016, slide "Type IV - impact of bosses") says the bosses take 23 % of the
heat passing through the wall in a 3-minute fill of the 36 L tank. The boss here is sized from that share only. No measured
gas or wall temperature of any validation fill is used in the sizing, so the temperatures remain predictions.

One share cannot fix both the wetted area and the heat capacity, so the area is swept and the capacity solved for each; the
result is a range, not a chosen boss. "Share" is read as heat accumulated over the fill; the alternative (heat flow at the
end of the fill) is also run. The boss area is taken out of the liner area, so the total inner area is unchanged.

The 29 L tank has no published share and steel bosses, so applying 23 % to it is a what-if, not a validation.

Outputs: results/boss_heat_share_sizing.csv, results/boss_heat_share_study.csv, figures/fig12_boss_heat_share.png
Run:  python scripts/boss_heat_share_study.py   (after scripts/validate_woodfield.py; about a minute)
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

from h2fill import FillScenario, get_props, jrc, simulate  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402

C0 = 273.15
SHARE = 0.23
AREAS = (0.01, 0.015, 0.02, 0.03, 0.045)  # m2; 0.045 is the pair of bosses of a 350 L tank (ICHS 2021 paper 167, Table 2)
CP = {"HyTransfer 36 L": 900.0, "JRC 29 L": 500.0}  # J/kg/K, aluminium and stainless steel, only to express capacity as mass
C_MAX = 5e4  # J/K; "cannot reach the share" above this
JRC19_RATIO = (52.6 - 11.3) / (83.1 - 16.9)  # aluminium boss of JRC's 19 L tank, end of a 310 s fill (Acosta 2014, Table 2)
NO_BOSS = "no boss (as elsewhere)"


def with_boss(t, area, cap):
    return replace(t, area_in=t.area - area, boss_area=area, boss_heat_capacity=cap)


def base_tank(tname):
    return jrc.tank() if tname == "JRC 29 L" else hy.tank()


def reference_fill(tname):
    """The fill on which the share is imposed. 36 L: the webinar's 3-minute case (2 to 75 MPa, -20 C fuel, 20 C start).
    29 L: its closest equilibrium-start fill (200 s, -17 C fuel, 20 C start)."""
    if tname == "JRC 29 L":
        return next(sc for n, f, sc, *_ in fills() if f == "200 s, -17 C fuel, 20 C start")
    return FillScenario(T_amb=20 + C0, T_fuel=-20 + C0, P0=2e6, P_final=75e6, fill_time_s=180.0, h_ext=6.0)


def shares(r):
    w, b = (float(np.sum(0.5 * (q[1:] + q[:-1]) * np.diff(r.t))) for q in (r.Q_wall, r.Q_boss))
    return dict(accumulated=b / (b + w), end=r.Q_boss[-1] / (r.Q_boss[-1] + r.Q_wall[-1])), w, b


def size(a):
    """Heat capacity (J/K) giving the boss SHARE of the heat on the reference fill, for one wetted area."""
    tname, area, reading, h = a
    t, sc, props = base_tank(tname), reference_fill(tname), get_props()
    run = lambda c: simulate(with_boss(t, area, c), sc, props=props, h_scale=h)  # noqa: E731
    f = lambda lc: shares(run(np.exp(lc)))[0][reading] - SHARE  # noqa: E731
    out = dict(tank=tname, boss_area_m2=area, share_reading=reading, h_scale=h)
    if f(np.log(C_MAX)) < 0:
        return dict(out, heat_capacity_J_per_K=np.nan)
    c = float(np.exp(brentq(f, np.log(100.0), np.log(C_MAX), xtol=0.005)))
    r = run(c)
    s, w, b = shares(r)
    return dict(out, heat_capacity_J_per_K=c, equivalent_mass_kg=c / CP[tname], share_accumulated=s["accumulated"],
                share_end=s["end"], heat_boss_kJ=b / 1e3, heat_wall_kJ=w / 1e3,
                boss_rise_over_gas_rise=(r.T_boss[-1] - r.T_boss[0]) / (r.T_gas[-1] - r.T_gas[0]))


def predict(a):
    i, area, cap, h = a
    tname, _, sc, t_end, _, _ = fills()[i]
    t = base_tank(tname)
    r = simulate(t if area == 0 else with_boss(t, area, cap), sc, props=get_props(), h_scale=h)
    te = r.t[-1] if t_end is None else t_end
    return float(np.interp(te, r.t, r.T_gas)) - C0, float(np.interp(te, r.t, r.T_interface)) - C0


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
    jobs = [(t, a, "accumulated", h) for t in CP for a in AREAS]
    jobs += [("HyTransfer 36 L", a, "end", h) for a in AREAS]
    jobs += [("HyTransfer 36 L", 0.03, "accumulated", float(x)) for x in (b.h_lo, b.h_hi)]
    all_fills = fills()
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        sz = pd.DataFrame(list(ex.map(size, jobs)))
        sz.to_csv(ROOT / "results" / "boss_heat_share_sizing.csv", index=False)
        keys, meta = [], []
        for i, f in enumerate(all_fills):
            keys.append((i, 0.0, 0.0, h))
            meta.append((NO_BOSS, 0.0, h))
            for s in sz[(sz.tank == f[0]) & sz.heat_capacity_J_per_K.notna()].itertuples():
                keys.append((i, s.boss_area_m2, s.heat_capacity_J_per_K, s.h_scale))
                meta.append((s.share_reading, s.boss_area_m2, s.h_scale))
        out = list(ex.map(predict, keys, chunksize=2))
    df = pd.DataFrame([dict(tank=all_fills[k[0]][0], fill=all_fills[k[0]][1], share_reading=m[0], boss_area_m2=m[1], h_scale=m[2],
                            err_gas_K=o[0] - all_fills[k[0]][4], err_interface_K=o[1] - all_fills[k[0]][5])
                       for k, m, o in zip(keys, meta, out)])
    df.to_csv(ROOT / "results" / "boss_heat_share_study.csv", index=False)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)
    print(sz.round(3).to_string())
    print(f"Boss rise / gas rise measured on the JRC 19 L tank (aluminium, outside sensor): {JRC19_RATIO:.2f}")
    idx = ["share_reading", "h_scale", "boss_area_m2"]
    print(df[df.tank != "JRC 29 L"].pivot_table(index=idx, columns="fill", values=["err_gas_K", "err_interface_K"], sort=False).round(1).to_string())
    print(df[df.tank == "JRC 29 L"].groupby(idx, sort=False).err_gas_K.agg(["mean", "min", "max"]).round(1).to_string())
    plot(df, h)


def plot(df, h):
    INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"
    plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID,
                         "grid.color": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK, "font.size": 9.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True, "legend.frameon": False})
    d = df[df.h_scale == h]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.6), width_ratios=[2.2, 1], layout="constrained")
    for ax, q, title in ((axes[0], "err_gas_K", "Gas temperature, end of fill"), (axes[1], "err_interface_K", "Liner/composite interface")):
        x = d.dropna(subset=[q])
        lab = list(dict.fromkeys(zip(x.tank, x.fill)))
        for y, (t, f) in enumerate(reversed(lab)):
            g = x[(x.tank == t) & (x.fill == f)]
            v = g[g.share_reading == "accumulated"][q]
            ax.plot(g[g.share_reading == NO_BOSS][q], [y], "o", color=BLUE, ms=8, label="No boss (as elsewhere)" if y == 0 else None)
            ax.hlines(y, v.min(), v.max(), color=ORANGE, lw=7, label=f"Boss takes {SHARE:.0%} of the heat, any wetted area" if y == 0 else None)
        ax.axvline(0, color=INK, lw=1)
        ax.grid(True)
        ax.set_yticks(range(len(lab)), [f"{t}{' (what-if)' if t.startswith('JRC') else ''}: {f}" for t, f in reversed(lab)])
        ax.set_ylim(-0.7, len(lab) - 0.3)
        ax.set_xlabel("Model minus measured (K)")
        ax.set_title(title, loc="left", fontweight="bold", color=INK)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2)
    fig.savefig(ROOT / "figures" / "fig12_boss_heat_share.png", dpi=200)


if __name__ == "__main__":
    main()
