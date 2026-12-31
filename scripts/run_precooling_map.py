"""Phase 2: how much pre-cooling a complete 70 MPa fill needs, across ambient temperature, initial pressure and fill time,
with a Monte Carlo over the uncertain model inputs.

Output quantity: the warmest constant fuel temperature that fills the tank completely with peak gas temperature <= 85 C
(``h2fill.precool.required_fuel_temp``). Colder = more pre-cooling needed.

1. Deterministic map: every (ambient, initial pressure, fill time) grid point, calibrated h_scale, nominal wall.
2. Monte Carlo at one initial pressure (default 2 MPa, the hottest case): h_scale log-uniform over the band the
   calibration cannot rule out (results/h_scale_band.csv, written by scripts/validate_woodfield.py) and the
   four wall properties uniform over the span of cited sources (h2fill.tank.TYPE_IV_SOURCES); Latin hypercube,
   the same samples at every grid point.

Fill time is the time to reach 70 MPa. Pressure then keeps rising until the tank is 100 % full (h2fill.tank.complete_fill).

Tank: single 125 L Type IV, L/D 2 (the baseline of the geometry study). Initial gas and wall at ambient.
Run scripts/validate_woodfield.py first.

Run:  python scripts/run_precooling_map.py [--n-samples 400] [--workers 8] [--skip-mc] [--quick]
"""
import argparse
import os
import sys
import time
from pathlib import Path

for _v in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")  # one thread per worker process

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle
from multiprocessing import get_context
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import TankSpec, complete_fill, get_props  # noqa: E402
from h2fill.precool import (  # noqa: E402
    C0, J2601_T40_C, LO_FUEL_C, WALL_FACTORS, WALL_RANGES, nominal_wall, required_fuel_temp, sample_inputs,
    tank_with_properties,
)

AMB_C = [-40, -30, -20, -10, 0, 10, 20, 30, 40, 50]
P0_MPA = [2, 5, 10, 20]
FILL_S = [120, 180, 300, 450, 600]
QUICK = dict(amb=[-20, 20, 40], p0=[2, 20], fill=[180, 600])
VOLUME_M3, LAM = 0.125, 2.0
INPUTS = ("h_scale",) + WALL_FACTORS

INK, INK2, GRID, SURF, MUTED = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#ecebe7"
BLUE_RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]  # light -> dark
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "text.color": INK,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 9.5, "axes.titlesize": 10.5,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
})

_PROPS = None


def _init(backend):
    global _PROPS
    _PROPS = get_props(backend)


def _solve(task):
    """task: (key, amb_C, p0_MPa, fill_s, inputs dict). Runs in a worker process."""
    key, amb, p0, ft, x, guess = task
    tank = tank_with_properties(TankSpec(VOLUME_M3, LAM), **{k: x[k] for k in WALL_FACTORS})
    sc = complete_fill(amb + C0, p0 * 1e6, ft)
    out = required_fuel_temp(tank, sc, _PROPS, h_scale=x["h_scale"], guess_C=guess)
    return key, dict(amb_C=amb, P0_MPa=p0, fill_s=ft, **x, **out)


def run_pool(tasks, backend, workers, label):
    t0, rows, n = time.time(), {}, len(tasks)
    with get_context("spawn").Pool(workers, initializer=_init, initargs=(backend,)) as pool:
        for i, (key, row) in enumerate(pool.imap_unordered(_solve, tasks, chunksize=4), start=1):
            rows[key] = row
            if i % max(n // 10, 1) == 0 or i == n:
                print(f"  {label}: {i}/{n} ({time.time() - t0:.0f} s)", flush=True)
    return pd.DataFrame([rows[k] for k in sorted(rows)])


def summarise_mc(mc: pd.DataFrame) -> pd.DataFrame:
    """Percentiles of the warmest allowed fuel temperature per grid point. 'none needed' samples count as ambient
    (a lower bound on their true value), infeasible samples as minus infinity."""
    out = []
    for (amb, p0, ft), g in mc.groupby(["amb_C", "P0_MPa", "fill_s"]):
        v = g.T_fuel_max_C.fillna(-np.inf).values
        row = dict(amb_C=amb, P0_MPa=p0, fill_s=ft, n=len(g),
                   frac_ok=float((g.status == "ok").mean()), frac_none_needed=float((g.status == "none_needed").mean()),
                   frac_infeasible=float((g.status == "infeasible").mean()), frac_soc_over_100=float((g.soc > 1.0 + 1e-6).mean()))
        for q in (5, 50, 95):
            row[f"T_fuel_max_P{q:02d}_C"] = float(np.percentile(v, q, method="inverted_cdf"))
        ok = g[g.status == "ok"]
        # share of variance from a linear fit on standardised inputs (nearly independent by design), only where every
        # sample has a solution, since "none needed" samples are censored
        if len(ok) == len(g):
            X = np.column_stack([(np.log(ok[k]) if k == "h_scale" else ok[k]) for k in INPUTS])
            X = (X - X.mean(0)) / X.std(0)
            y = ok.T_fuel_max_C.values - ok.T_fuel_max_C.mean()
            c, *_ = np.linalg.lstsq(X, y, rcond=None)
            row["linear_R2"] = float(1 - ((y - X @ c) ** 2).sum() / (y ** 2).sum())
            row.update({f"var_share_{k}": float(v) for k, v in zip(INPUTS, c ** 2 / (c ** 2).sum())})
        for k in INPUTS:
            row[f"spearman_{k}"] = float(spearmanr(ok[k], ok.T_fuel_max_C).statistic) if len(ok) > 10 else np.nan
        out.append(row)
    return pd.DataFrame(out)


# --------------------------------------------------------------------------- figures
CMAP = LinearSegmentedColormap.from_list("blue_rev", BLUE_RAMP[::-1])  # cold (more pre-cooling) = dark
NORM = Normalize(vmin=J2601_T40_C, vmax=30.0)  # colder values (none in the baseline results) clip to the darkest step


def heat_panel(ax, table: pd.DataFrame, value_col: str, amb, fills, title, status_col=None):
    """table indexed by (amb_C, fill_s). Cells: value (blue, darker = colder fuel needed), 'none' (no pre-cooling
    needed), or 'n/a' (infeasible even at LO_FUEL_C). Thick outline = colder than J2601's -40 C fuel category."""
    for i, a in enumerate(amb):
        for j, f in enumerate(fills):
            v = table.loc[(a, f), value_col]
            st = table.loc[(a, f), status_col] if status_col else ("infeasible" if not np.isfinite(v) else
                                                                     "none_needed" if v >= a - 1e-9 else "ok")
            if st == "none_needed":
                face, txt, tc = MUTED, "none", INK2
            elif st == "infeasible":
                face, txt, tc = SURF, "n/a", INK
            else:
                face, txt = CMAP(NORM(v)), f"{round(v) + 0:.0f}"  # + 0 avoids printing "-0"
                tc = "white" if NORM(v) < 0.55 else INK
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=face, edgecolor=SURF, lw=2,
                                   hatch="///" if st == "infeasible" else None))
            if st == "ok" and v < J2601_T40_C:
                ax.add_patch(Rectangle((j + 0.06, i + 0.06), 0.88, 0.88, fill=False, edgecolor=INK, lw=1.6))
            ax.text(j + 0.5, i + 0.5, txt, ha="center", va="center", fontsize=8.5, color=tc)
    ax.set_xlim(0, len(fills))
    ax.set_ylim(0, len(amb))
    ax.set_xticks(np.arange(len(fills)) + 0.5, [f"{f / 60:g}" for f in fills])
    ax.set_yticks(np.arange(len(amb)) + 0.5, [f"{a:g}" for a in amb])
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Time to 70 MPa (min)")
    ax.set_ylabel("Ambient temperature (C)")
    ax.set_title(title)


def add_colorbar(fig, axes):
    sm = plt.cm.ScalarMappable(norm=NORM, cmap=CMAP)
    cb = fig.colorbar(sm, ax=axes, fraction=0.025, pad=0.02)
    cb.set_label("Warmest allowed fuel temperature (C)", color=INK2)
    cb.outline.set_visible(False)


def note(values, statuses):
    """Footnote describing only the cell types that actually appear."""
    v = np.asarray(values, float)
    parts = ["Cell value: warmest fuel temperature (C) that fills the tank completely with peak gas <= 85 C. Darker = more pre-cooling."]
    if np.any(v[np.isfinite(v)] < J2601_T40_C):
        parts.append("Outlined: colder than -40 C (beyond J2601's coldest fuel category).")
    if "none_needed" in set(statuses):
        parts.append("'none': fuel at ambient temperature already meets the limit (no pre-cooling).")
    if "infeasible" in set(statuses):
        parts.append(f"'n/a': not achievable even with {LO_FUEL_C:.0f} C fuel.")
    return " ".join(parts)


def plot_map(det, amb, p0s, fills, h_scale, path):
    n = len(p0s)
    ncol = 2 if n > 1 else 1
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(6.0 * ncol + 1.0, 0.42 * len(amb) * nrow + 1.4 * nrow), squeeze=False,
                             layout="constrained")
    for ax, p0 in zip(axes.flat, p0s):
        t = det[det.P0_MPa == p0].set_index(["amb_C", "fill_s"])
        heat_panel(ax, t, "T_fuel_max_C", amb, fills, f"Initial pressure {p0:g} MPa", status_col="status")
    for ax in list(axes.flat)[n:]:
        ax.set_visible(False)
    add_colorbar(fig, axes)
    fig.suptitle(f"Pre-cooling needed to fill a 125 L Type IV tank completely (h_scale = {h_scale:.1f})",
                 x=0.01, ha="left", fontweight="bold")
    fig.text(0.01, -0.01, note(det.T_fuel_max_C, det.status), fontsize=8, color=INK2, wrap=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_mc(det, summ, amb, fills, p0, band, n, path):
    fig, axes = plt.subplots(1, 3, figsize=(17.5, 0.42 * len(amb) + 2.2), layout="constrained")
    t_det = det[det.P0_MPa == p0].set_index(["amb_C", "fill_s"])
    t_mc = summ.set_index(["amb_C", "fill_s"])
    heat_panel(axes[0], t_det, "T_fuel_max_C", amb, fills, "Calibrated h_scale (nominal)", status_col="status")
    heat_panel(axes[1], t_mc, "T_fuel_max_P50_C", amb, fills, "Monte Carlo median")
    heat_panel(axes[2], t_mc, "T_fuel_max_P05_C", amb, fills, "Monte Carlo 5th percentile (95 % of cases OK)")
    add_colorbar(fig, axes)
    fig.suptitle(f"Uncertainty in required pre-cooling, initial pressure {p0:g} MPa: {n} samples, h_scale log-uniform "
                 f"{band[0]:.1f}-{band[1]:.1f}, wall properties over cited range", x=0.01, ha="left", fontweight="bold")
    st = ["infeasible" if f > 0 else "none_needed" if n > 0 else "ok" for f, n in zip(summ.frac_infeasible, summ.frac_none_needed)]
    fig.text(0.01, -0.02, note(summ.T_fuel_max_P05_C.replace(-np.inf, np.nan), st), fontsize=8, color=INK2)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_from_saved(args):
    tag = args.tag or ("_quick" if args.quick else "")
    det = pd.read_csv(ROOT / "results" / f"precooling_map{tag}.csv")
    h_scale = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    amb, p0s, fills = sorted(det.amb_C.unique()), sorted(det.P0_MPa.unique()), sorted(det.fill_s.unique())
    plot_map(det, amb, p0s, fills, h_scale, ROOT / "figures" / f"fig5_precooling_map{tag}.png")
    sf = ROOT / "results" / f"precooling_mc_summary{tag}.csv"
    if sf.exists():
        summ = pd.read_csv(sf)
        b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
        p0 = float(summ.P0_MPa.iloc[0])
        plot_mc(det, summ, amb, fills, p0, (float(b.h_lo), float(b.h_hi)), int(summ.n.iloc[0]),
                ROOT / "figures" / f"fig6_precooling_mc{tag}.png")
    print("Redrew figures from saved results")


# --------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="auto")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--n-samples", type=int, default=400)
    ap.add_argument("--mc-p0-mpa", type=float, default=2.0)
    ap.add_argument("--seed", type=int, default=20261126)
    ap.add_argument("--skip-mc", action="store_true")
    ap.add_argument("--quick", action="store_true", help="small grid and 16 samples, for a smoke test")
    ap.add_argument("--tag", default="", help="suffix for output file names")
    ap.add_argument("--plot-only", action="store_true", help="redraw figures from the saved results CSVs")
    args = ap.parse_args()
    if args.plot_only:
        return plot_from_saved(args)

    print("Property backend:", get_props(args.backend).name)
    vf, bf = ROOT / "results" / "validation_woodfield.csv", ROOT / "results" / "h_scale_band.csv"
    if not (vf.exists() and bf.exists()):
        sys.exit("Run scripts/validate_woodfield.py first (needs results/validation_woodfield.csv and h_scale_band.csv)")
    h_scale = float(pd.read_csv(vf).h_scale.dropna().iloc[0])
    b = pd.read_csv(bf).iloc[0]
    band = (float(b.h_lo), float(b.h_hi))
    print(f"h_scale nominal {h_scale:.2f}; Monte Carlo band {band[0]:.2f}-{band[1]:.2f}")

    amb, p0s, fills = (QUICK["amb"], QUICK["p0"], QUICK["fill"]) if args.quick else (AMB_C, P0_MPA, FILL_S)
    n_samples = 16 if args.quick else args.n_samples
    tag = args.tag or ("_quick" if args.quick else "")
    nominal = dict(h_scale=h_scale, **nominal_wall(TankSpec(VOLUME_M3, LAM)))

    tasks = [((a, p, f), a, p, f, nominal, None) for a in amb for p in p0s for f in fills]
    print(f"Deterministic map: {len(tasks)} grid points on {args.workers} workers")
    det = run_pool(tasks, args.backend, args.workers, "map").sort_values(["P0_MPa", "amb_C", "fill_s"])
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "figures").mkdir(exist_ok=True)
    det.to_csv(ROOT / "results" / f"precooling_map{tag}.csv", index=False)
    pd.set_option("display.width", 200)
    print(det.pivot_table(index=["P0_MPa", "amb_C"], columns="fill_s", values="T_fuel_max_C").round(1).to_string())
    print("status counts:", det.status.value_counts().to_dict(), "| filled completely:", int(det.stopped_at_soc.sum()))
    plot_map(det, amb, p0s, fills, h_scale, ROOT / "figures" / f"fig5_precooling_map{tag}.png")

    if args.skip_mc:
        return
    p0 = args.mc_p0_mpa
    if p0 not in p0s:
        sys.exit(f"--mc-p0-mpa {p0} is not on the grid {p0s}")
    s = sample_inputs(n_samples, band, seed=args.seed)
    near = det[(det.P0_MPa == p0) & (det.status == "ok")].set_index(["amb_C", "fill_s"]).T_fuel_max_C.to_dict()
    tasks = [((a, f, i), a, p0, f, {k: float(s[k][i]) for k in INPUTS}, near.get((a, f)))
             for a in amb for f in fills for i in range(n_samples)]
    print(f"Monte Carlo: {len(amb) * len(fills)} points x {n_samples} samples = {len(tasks)} solves")
    mc = run_pool(tasks, args.backend, args.workers, "MC")
    mc = mc.drop(columns=["P_end_MPa", "t_end_s", "stopped_at_soc"])
    mc.insert(0, "sample", np.tile(np.arange(n_samples), len(amb) * len(fills)))
    mc.to_csv(ROOT / "results" / f"precooling_mc_samples{tag}.csv", index=False)
    summ = summarise_mc(mc)
    summ.to_csv(ROOT / "results" / f"precooling_mc_summary{tag}.csv", index=False)
    cols = ["amb_C", "fill_s", "T_fuel_max_P05_C", "T_fuel_max_P50_C", "T_fuel_max_P95_C", "frac_infeasible",
            "frac_none_needed", "frac_soc_over_100"] + [f"spearman_{k}" for k in INPUTS]
    print(summ[cols].round(2).to_string(index=False))
    plot_mc(det, summ, amb, fills, p0, band, n_samples, ROOT / "figures" / f"fig6_precooling_mc{tag}.png")
    print("Wrote results/precooling_*.csv and figures/fig5, fig6")


if __name__ == "__main__":
    main()
