"""Validate the tank model against Woodfield, Monde & Takano (2008) fill experiments.

Protocol
  1. Replicate the authors' model (constant h = 500/250 W/m2K, planar wall) as a check on our implementation.
  2. Calibrate ONE parameter (h_scale on the generic convection correlation) on vessel A, 5-minute fill,
     the only case with a measured inlet temperature.
  3. Predict the other five cases (other fill times, vessel B 39 L, vessel C 130 L at 70 MPa) with no retuning.
Inlet temperature for cases 2-6 is NOT given in the paper; a constant effective value is inferred by matching
the authors' own calculated curve (documented in results). Treat those cases as secondary.

Run:  python scripts/validate_woodfield.py [--backend auto|coolprop|abel-noble]
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import get_props  # noqa: E402
from h2fill.precool import h_scale_band  # noqa: E402
from h2fill.woodfield import (  # noqa: E402
    C0, CASES, VESSELS, calibrate_h_scale, effective_inlet_from_enthalpy, fit_inlet_to_authors_curve,
    load_case, mean_error, run_case,
)

BLUE, ORANGE, INK, INK2, GRID, SURF, BAND = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#d9d8d3"
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "text.color": INK,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9.5,
    "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
})


def stats(cd, r):
    e, m = mean_error(cd, r)
    tail = m.t_s.values > m.t_s.max() - 100
    return dict(peak_model_C=r.T_gas_max - C0, peak_meas_C=m.mean_C.max(), peak_err_K=r.T_gas_max - C0 - m.mean_C.max(),
                rmse_K=float(np.sqrt(np.mean(e ** 2))), bias_K=float(e.mean()), end_err_K=float(e[tail].mean()))


DELTA_RMSE_K = 0.6  # judgment: h_scale values within this RMSE of the best fit are treated as not ruled out by the data


def profile_h_scale(cdA, props, h_best):
    """RMSE of the calibration case over a range of h_scale. The calibration is weakly identified (a flat minimum),
    so the band of h_scale within DELTA_RMSE_K of the best fit is written out as the Monte Carlo input range."""
    hs = np.unique(np.concatenate([np.geomspace(1.0, 20.0, 21), [h_best]]))
    rmse = []
    for h in hs:
        e, _ = mean_error(cdA, run_case(cdA, "measured", props, h_model="correlation", h_scale=h))
        rmse.append(float(np.sqrt(np.mean(e ** 2))))
    rmse = np.array(rmse)
    lo, hi, _ = h_scale_band(hs, rmse, DELTA_RMSE_K)
    (ROOT / "results").mkdir(exist_ok=True)
    pd.DataFrame({"h_scale": hs, "rmse_K": rmse}).to_csv(ROOT / "results" / "h_scale_profile.csv", index=False)
    pd.DataFrame([dict(h_best=h_best, rmse_best_K=float(rmse.min()), delta_rmse_K=DELTA_RMSE_K, h_lo=lo, h_hi=hi)]).to_csv(
        ROOT / "results" / "h_scale_band.csv", index=False)
    print(f"h_scale band (RMSE within {DELTA_RMSE_K} K of best): {lo:.2f} to {hi:.2f}")
    plot_h_scale_profile(hs, rmse, lo, hi, h_best)


def plot_h_scale_profile(hs, rmse, lo, hi, h_best):
    (ROOT / "figures").mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.axvspan(lo, hi, color=BAND, lw=0, label=f"Monte Carlo range ({lo:.1f} to {hi:.1f})")
    ax.plot(hs, rmse, color=BLUE, lw=2, marker="o", ms=4, label="RMSE vs measured mean, case A 5 min")
    ax.axhline(rmse.min() + DELTA_RMSE_K, color=INK2, lw=1, ls="--")
    ax.text(hs[0] * 1.05, rmse.min() + DELTA_RMSE_K + 0.12, f"best + {DELTA_RMSE_K} K", color=INK2, fontsize=8.5)
    ax.axvline(h_best, color=INK, lw=1)
    ax.text(h_best * 1.04, rmse.min() + 0.55 * (rmse.max() - rmse.min()), f"best fit {h_best:.1f}", color=INK,
            fontsize=8.5, va="center")
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 3, 5, 10, 20], labels=["1", "2", "3", "5", "10", "20"])
    ax.set_xlabel("h_scale (multiplier on convection correlation)")
    ax.set_ylabel("RMSE (K)")
    ax.set_title("The calibration has a flat minimum: h_scale is weakly identified")
    ax.legend(loc="upper right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / "fig4_h_scale_profile.png", dpi=200)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="auto")
    args = ap.parse_args()
    props = get_props(args.backend)
    print("Property backend:", props.name)

    cdA = load_case("A_5min")
    h_scale = calibrate_h_scale(cdA, props)
    print(f"Calibrated h_scale on A_5min: {h_scale:.2f}")
    profile_h_scale(cdA, props, h_scale)

    rows, curves = [], {}
    for n in CASES:
        cd = load_case(n)
        v = VESSELS[cd.vessel]
        if n == "A_5min":
            r0 = run_case(cd, "measured", props)
            Tin = effective_inlet_from_enthalpy(cd, r0, props)
            source = "measured (Fig. 3), enthalpy-equivalent constant for replica"
            run_models = {"paper assumptions (h=500/250)": run_case(cd, "measured", props),
                          "calibrated correlation": run_case(cd, "measured", props, h_model="correlation", h_scale=h_scale)}
            Tshow = "measured"
        else:
            Tin = fit_inlet_to_authors_curve(cd, props)
            source = "inferred (fit to authors' curve)"
            run_models = {"paper assumptions (h=500/250)": run_case(cd, Tin, props),
                          "calibrated correlation": run_case(cd, Tin, props, h_model="correlation", h_scale=h_scale)}
            Tshow = f"{Tin - C0:.0f} C (inferred)"
        auth_peak_err = cd.calc.T_C.max() - cd.meas.mean_C.max()
        for label, r in run_models.items():
            s = stats(cd, r)
            rows.append(dict(case=n, vessel=cd.vessel, volume_L=v["V"] * 1e3, S_over_V=v["area"] / v["V"], p_final_MPa=cd.p_sched[1][-1] / 1e6,
                             fill_time_s=cd.t_end - cd.t_start, T0_C=cd.T0_K - C0, inlet_source=source, T_inlet_C=Tin - C0,
                             model=label, h_scale=h_scale if "corr" in label else np.nan,
                             h_mean_fill=float(np.mean(r.h_conv[r.t <= cd.t_end])), authors_peak_err_K=auth_peak_err, **s))
        curves[n] = (cd, run_models["calibrated correlation"], Tshow)

    df = pd.DataFrame(rows)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "figures").mkdir(exist_ok=True)
    df.to_csv(ROOT / "results" / "validation_woodfield.csv", index=False)
    pd.set_option("display.width", 220)
    print(df[["case", "S_over_V", "model", "T_inlet_C", "peak_meas_C", "peak_model_C", "peak_err_K", "rmse_K", "bias_K", "end_err_K", "authors_peak_err_K"]].round(1).to_string(index=False))

    fig, axes = plt.subplots(2, 3, figsize=(14, 7.2), sharey=False)
    titles = {"A_5min": "Vessel A, 205 L, 35 MPa, 5-min fill (calibration case)", "A_10min": "Vessel A, 10-min fill",
              "A_20min": "Vessel A, 20-min fill", "B_5min": "Vessel B, 39 L, 35 MPa, 5-min fill",
              "C_10min": "Vessel C, 130 L, 70 MPa, 10-min fill", "C_20min": "Vessel C, 20-min fill"}
    for ax, n in zip(axes.flat, CASES):
        cd, r, Tshow = curves[n]
        m = cd.meas
        ax.fill_between(m.t_s, m.min_C, m.max_C, color=BAND, lw=0, label="Measured, range of 4 thermocouples")
        ax.plot(m.t_s, m.mean_C, color=INK, lw=1.8, label="Measured, mean")
        ax.plot(cd.calc.t_s, cd.calc.T_C, color=INK2, lw=1.2, ls="--", label="Authors' model")
        ax.plot(r.t, r.T_gas - C0, color=BLUE, lw=2.2, label="This model (calibrated on panel 1 only)")
        ax.axvline(cd.t_end, color=GRID, lw=1.2)
        ax.set_xlim(max(cd.t_start - 40, 0), m.t_s.max())
        ax.set_title(titles[n])
        ax.text(0.97, 0.05, f"inlet: {'measured' if n == 'A_5min' else Tshow}", transform=ax.transAxes, ha="right", fontsize=8.5, color=INK2)
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Gas temperature (C)")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, fontsize=9)
    fig.suptitle("Model vs measured hydrogen temperature, Woodfield et al. (2008) tests; vertical line = end of fill", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(ROOT / "figures" / "fig3_validation_woodfield.png", dpi=200)
    print("Wrote results/validation_woodfield.csv and figures/fig3_validation_woodfield.png")


if __name__ == "__main__":
    main()
