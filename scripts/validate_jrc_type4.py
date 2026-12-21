"""Blind Type IV validation: JRC GasTeF fills of a 29 L Type IV tank (Acosta et al. 2014, Tables 3 and 5).

Nothing is fitted here. h_scale comes from scripts/validate_woodfield.py (best fit and the band the calibration cannot
rule out), and the wall properties are the two published sets for this tank plus the generic SAE J2601 set.
See src/h2fill/jrc.py for the assumptions the source does not pin down (repeat-fill inlet temperature, room
temperature, wall starting at the gas temperature).

Outputs: results/validation_jrc_type4.csv and figures/fig7_validation_jrc_type4.png
Run:  python scripts/validate_jrc_type4.py [--backend auto|coolprop|abel-noble]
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
from h2fill import jrc  # noqa: E402

INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
SET_STYLE = {  # categorical order: blue, orange, aqua
    "Molkov et al. 2019 (this tank)": ("#2a78d6", "o"),
    "Melideo & Desideri 2024 (this tank)": ("#eb6834", "s"),
    "SAE J2601 values (generic nominal)": ("#1baf7a", "^"),
}
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "text.color": INK,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9.5,
    "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
})


def cases(props):
    """(name, kind, scenario, measured T_final C, measured sd or None, measured SoC %, inlet label)."""
    out = []
    r = jrc.load_repeat()
    lo, mid, hi = jrc.REPEAT_INLET_C
    for Tin, tag in ((lo, "lo"), (mid, "mid"), (hi, "hi")):
        sc = jrc.scenario(Tin, r["T_initial_C"][0], r["P_initial_MPa"][0], r["P_final_MPa"][0], r["fill_time_s"][0])
        out.append(dict(case="repeat (12 tests)", inlet_case=tag, kind="repeat", sc=sc, T_inlet_C=Tin,
                        T_initial_C=r["T_initial_C"][0], meas_T_final_C=r["T_final_C"][0],
                        meas_sd_C=r["T_final_C"][1], meas_SoC_pct=np.nan, fill_time_s=r["fill_time_s"][0],
                        P_end_MPa=r["P_final_MPa"][0]))
    for i, row in jrc.load_precooled(props).iterrows():
        sc = jrc.scenario(row.T_precool_C, row.T_initial_C, row.P_initial_MPa, row.P_end_MPa, row.fill_time_s)
        out.append(dict(case=f"pre-cooled {i + 1}", inlet_case="mid", kind="precooled", sc=sc, T_inlet_C=row.T_precool_C,
                        T_initial_C=row.T_initial_C, meas_T_final_C=row.T_final_C, meas_sd_C=np.nan,
                        meas_SoC_pct=row.SoC_pct, fill_time_s=row.fill_time_s, P_end_MPa=row.P_end_MPa))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="auto")
    args = ap.parse_args()
    props = get_props(args.backend)
    print("Property backend:", props.name)

    vf, bf = ROOT / "results" / "validation_woodfield.csv", ROOT / "results" / "h_scale_band.csv"
    if not (vf.exists() and bf.exists()):
        sys.exit("Run scripts/validate_woodfield.py first")
    h_best = float(pd.read_csv(vf).h_scale.dropna().iloc[0])
    b = pd.read_csv(bf).iloc[0]
    h_values = {"band low": float(b.h_lo), "best fit": h_best, "band high": float(b.h_hi)}
    print("h_scale:", {k: round(v, 2) for k, v in h_values.items()})

    rows = []
    for c in cases(props):
        for pset in jrc.PROPERTY_SETS:
            t = jrc.tank(pset)
            for hname, h in h_values.items():
                p = jrc.predict(t, c["sc"], props, h)
                rows.append(dict({k: v for k, v in c.items() if k != "sc"}, property_set=pset, h_case=hname,
                                 h_scale=h, model_T_final_C=p["T_final_C"], model_SoC_pct=p["SoC_pct"],
                                 err_T_final_K=p["T_final_C"] - c["meas_T_final_C"],
                                 model_dT_K=p["T_final_C"] - c["T_initial_C"]))
    df = pd.DataFrame(rows)
    (ROOT / "results").mkdir(exist_ok=True)
    df.to_csv(ROOT / "results" / "validation_jrc_type4.csv", index=False)

    pd.set_option("display.width", 220)
    main_rows = df[(df.property_set == jrc.PRIMARY_SET) & (df.inlet_case == "mid")]
    print(main_rows.pivot_table(index=["case", "T_inlet_C", "T_initial_C", "meas_T_final_C"], columns="h_case",
                                values="err_T_final_K", sort=False).round(1).to_string())
    print("\nError (K) by property set, best-fit h_scale, central inlet:")
    print(df[(df.h_case == "best fit") & (df.inlet_case == "mid")].pivot_table(
        index="case", columns="property_set", values="err_T_final_K", sort=False).round(1).to_string())
    rep = df[(df.kind == "repeat") & (df.h_case == "best fit") & (df.property_set == jrc.PRIMARY_SET)]
    print("\nRepeat fills, inlet sensitivity (best fit, primary set):",
          rep[["T_inlet_C", "model_T_final_C", "err_T_final_K"]].round(1).to_dict("records"))

    # figure: predicted vs measured final temperature
    fig, ax = plt.subplots(figsize=(6.6, 5.6))
    lo, hi = 25, 110
    ax.plot([lo, hi], [lo, hi], color=INK2, lw=1, ls="--")
    ax.text(101, 98, "model = measured", ha="center", va="center", color=INK2, fontsize=8.5, rotation=45)
    for pset, (color, marker) in SET_STYLE.items():
        g = df[(df.property_set == pset) & (df.inlet_case == "mid")]
        best = g[g.h_case == "best fit"].set_index("case")
        lo_h = g[g.h_case == "band low"].set_index("case").model_T_final_C
        hi_h = g[g.h_case == "band high"].set_index("case").model_T_final_C
        primary = pset == jrc.PRIMARY_SET
        x = best.meas_T_final_C.values
        y = best.model_T_final_C.values
        yerr = np.vstack([y - hi_h.loc[best.index].values, lo_h.loc[best.index].values - y])
        ax.errorbar(x, y, yerr=yerr if primary else None, fmt=marker, ms=8 if primary else 6, color=color,
                    mfc=color if primary else SURF, mec=color, mew=1.6, ecolor=color, elinewidth=1.4, capsize=3,
                    label=pset + (",\n  bar = h_scale band (mostly hidden by the marker)" if primary else ""), zorder=3 if primary else 2)
    # repeat-fill measurement spread and inlet-temperature sensitivity for the primary set
    rep_all = df[(df.kind == "repeat") & (df.h_case == "best fit") & (df.property_set == jrc.PRIMARY_SET)]
    xm, sd = rep_all.meas_T_final_C.iloc[0], rep_all.meas_sd_C.iloc[0]
    ax.errorbar([xm], [rep_all[rep_all.inlet_case == "mid"].model_T_final_C.iloc[0]], xerr=[[sd], [sd]], fmt="none",
                ecolor=INK2, elinewidth=1.2, capsize=3, zorder=1)
    ax.annotate("12 repeat fills, no pre-cooling\n(horizontal bar: test-to-test SD)", (xm, rep_all.model_T_final_C.max()),
                xytext=(-200, -55), textcoords="offset points", fontsize=8.5, color=INK2,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    pc = df[(df.kind == "precooled") & (df.h_case == "best fit") & (df.property_set == jrc.PRIMARY_SET)]
    ax.annotate("6 fills with fuel at about -30 C", (pc.meas_T_final_C.min(), pc.model_T_final_C.min()),
                xytext=(10, -30), textcoords="offset points", fontsize=8.5, color=INK2,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal")
    ax.set_xlabel("Measured final gas temperature (C)")
    ax.set_ylabel("Predicted final gas temperature (C)")
    ax.set_title("Blind prediction of a 29 L Type IV tank (JRC data), no retuning")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    (ROOT / "figures").mkdir(exist_ok=True)
    fig.savefig(ROOT / "figures" / "fig7_validation_jrc_type4.png", dpi=200)
    print("Wrote results/validation_jrc_type4.csv and figures/fig7_validation_jrc_type4.png")


if __name__ == "__main__":
    main()
