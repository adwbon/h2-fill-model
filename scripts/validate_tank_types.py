"""Does the model hold on large tanks of both composite types, metal-lined (type 3) and plastic-lined (type 4)?

Blind check: the usual calibration, nothing tuned, on fills of tanks of 244 to 350 L that were not used before.

1. Fills with a published history of inlet temperature, tank pressure and mean gas temperature (PRHYDE project, ZBT test site):
   322 L type 3 (two fills), 244 L type 4 (two), 350 L type 4 (one, whose sensors are known to read high; not counted).
2. Twelve fills of a 320 L type 3 tank (Klopcic et al. 2024). The gas temperature follows from the hydrogen added.
3. Eleven fills with only the hottest sensor reported (NREL). One-sided check: the model's mean should not exceed it.
The 531 L and 1544 L type 4 tanks are in large_tank_study.py.

Outputs: results/tank_type_validation.csv, tank_type_320L_fills.csv, tank_type_sensitivity.csv, tank_type_hottest_sensor.csv,
         figures/fig19_tank_types.png
Run:  python scripts/validate_tank_types.py   (after validate_woodfield.py and large_tank_study.py; under a minute)
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import FillScenario, get_props, large, simulate  # noqa: E402
from h2fill.hytransfer import measured_layers  # noqa: E402
from h2fill.interface import calibration  # noqa: E402
from h2fill.tank import AL_LINER_WOODFIELD, CFRP_RADIAL, FRP_WOODFIELD, TYPE_IV_SOURCES, Layer  # noqa: E402
from h2fill import type3_40l  # noqa: E402

C0 = 273.15
H, H_LO, H_HI = calibration()
USUAL, LARGE = "usual calibration", "large-tank correlation"
CONV = {USUAL: dict(h_scale=H), LARGE: dict(h_model="large_tank", d_inj=0.006)}  # 6 mm: injector size not published
TANKS = {"322L_type3": large.tank_type3, "244L_type4": large.tank_244, "350L_type4": large.tank_350}
LABEL = {"322L_type3": "322 L", "244L_type4": "244 L", "350L_type4": "350 L"}


def walls(tank: str) -> dict:
    """Other cited wall properties, at the same thickness."""
    if tank.endswith("type3"):
        al, frp = measured_layers(type3_40l.DATA)
        return {"composite: Woodfield": dict(comp=FRP_WOODFIELD), "measured 40 L wall": dict(liner=al, comp=frp),
                "Klopcic values": dict(liner=Layer(202.0, 2700.0, 900.0), comp=Layer(1.0, 1494.0, 938.0))}
    s = list(TYPE_IV_SOURCES.items())
    out = {k.split(",")[0]: dict(liner=Layer(*v["liner"]), comp=Layer(*v["comp"])) for k, v in s[1:3]}
    a, b = measured_layers()
    return {**out, "measured 36 L wall": dict(liner=a, comp=b)}


def histories(p):
    rows, sens, traces = [], [], {}

    def one(key, tank, store, case, h_ext=8.0, **kw):
        sc, t, T = large.zbt_fill(*key, h_ext=h_ext)
        r = simulate(tank, sc, props=p, **kw)
        e = np.interp(t, r.t, r.T_gas) - C0 - T
        store.append(dict(tank=LABEL[key[0]], type=int(key[0][-1]), fill=key[1], case=case, fill_s=t[-1], T_end_measured_C=T[-1], T_end_model_C=T[-1] + e[-1],
                          err_end_K=e[-1], err_mean_K=e[1:].mean(), err_min_K=e.min(), err_max_K=e.max(), SOC_model=r.soc))
        return r.t, r.T_gas - C0, t, T

    for key in large.ZBT:
        make = TANKS[key[0]]
        for c, kw in CONV.items():
            traces[key, c] = one(key, make(), rows, c, **kw)
        for lab, h in (("low", H_LO), ("high", H_HI)):
            one(key, make(), sens, f"h_scale band {lab}", h_scale=h)
        for lab, w in walls(key[0]).items():
            one(key, make(**w), sens, lab, h_scale=H)
        for h in (4.0, 17.0):
            one(key, make(), sens, f"outside {h:g} W/m2K", h_ext=h, h_scale=H)
        if key[0] == "244L_type4":
            one(key, large.tank_244(derived=True), sens, "wall from weight, 5 mm liner", h_scale=H)
            one(key, large.tank_244(bore=0.400), sens, "400 mm bore, same heat capacities", h_scale=H)
    return pd.DataFrame(rows), pd.DataFrame(sens), traces


def hycenta(p):
    k = pd.read_csv(large.DATA / "klopcic_320L_type3.csv")
    tank, rows = large.tank_type3(0.320, 0.417), []
    for r in k.itertuples():
        sc, T = large.hycenta_fill(r, p)
        measured = [large.hycenta_fill(r, p, mass_error_kg=dm, expansion=x)[1] for dm in (-0.1, 0.1) for x in (0.0, 0.02)]
        out = dict(fill=r.test, amb_C=r.T_ambient_C, supply_C=r.T_supply_C, bar_per_min=r.ramp_actual_bar_per_min, T_from_mass_C=T, T_from_mass_low_C=min(measured),
                   T_from_mass_high_C=max(measured), T_back_sensor_C=r.T_back_C)
        for c, kw in CONV.items():
            s = simulate(tank, sc, props=p, **kw)
            tag = "" if c == USUAL else "_large_corr"
            out.update({f"T_model{tag}_C": s.T_gas_final - C0, f"err{tag}_K": s.T_gas_final - C0 - T, f"err_mass{tag}_kg": s.m_final - s.m[0] - r.mass_added_kg})
        for inlet in ("target", "slow"):
            s = simulate(tank, large.hycenta_fill(r, p, inlet=inlet)[0], props=p, **CONV[USUAL])
            out[f"err_inlet_{inlet}_K"] = s.T_gas_final - C0 - T
        rows.append(out)
    return pd.DataFrame(rows)


def hottest(p):
    """Straight pressure ramp and constant inlet temperature are assumed, so this is a rough check only."""
    rows = []
    for r in pd.read_csv(large.DATA / "nrel_zbt_fills.csv").itertuples():
        Ta = r.T_ambient_C + C0
        sc = FillScenario(T_amb=Ta, T_fuel=Ta if np.isnan(r.T_precool_C) else r.T_precool_C + C0, P0=r.P_start_MPa * 1e6, P_final=r.P_max_MPa * 1e6, fill_time_s=float(r.fill_s))
        T = simulate(TANKS[f"{r.volume_L}L_type{r.type}"](), sc, props=p, **CONV[USUAL]).T_gas_max - C0
        rows.append(dict(test=r.test, tank=f"{r.volume_L} L", type=r.type, fill_s=r.fill_s, T_hottest_sensor_C=r.T_max_C, T_model_C=T, model_minus_hottest_K=T - r.T_max_C))
    return pd.DataFrame(rows)


INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"
plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID, "grid.color": GRID, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})


def plot(rows, k, traces):
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4), layout="constrained", width_ratios=[1, 1, 1.25])
    for a, key, title in ((ax[0], ("322L_type3", 1), "Type 3, 322 L, fill 1"), (ax[1], ("244L_type4", 2), "Type 4, 244 L, fill 2")):
        t, g, tm, T = traces[key, USUAL]
        a.plot(t / 60, g, color=ORANGE, lw=2, label="Model")
        a.plot(tm / 60, T, "o", color=INK, ms=4, label="Measured, mean of 16 sensors")
        a.set(xlabel="Time (min)", ylabel="Gas temperature (C)", title=title)
    ax[0].legend(loc="lower right")
    big = pd.read_csv(ROOT / "results" / "large_tank_validation.csv").query("convection == @USUAL")
    e = rows[rows.case == USUAL].set_index(["tank", "fill"]).err_end_K
    groups = [("Type 3, 320 L\n(from mass, ±9 C)", k.err_K, 3), ("Type 3, 322 L", e["322 L"], 3), ("Type 4, 244 L", e["244 L"], 4), ("Type 4, 531 L", big[big.fill.str.startswith("531")].err_end_K, 4),
              ("Type 4, 1,544 L", big[big.fill.str.startswith("1544")].err_end_K, 4)]
    a = ax[2]
    a.axvline(0, color=INK2, lw=1)
    for i, (_, v, kind) in enumerate(groups):
        c = BLUE if kind == 3 else ORANGE
        if i == 0:  # not read from sensors
            a.plot(np.asarray(v), np.full(len(v), i), "o", mfc="none", mec=c, ms=8, mew=1.5)
        else:
            a.plot(np.asarray(v), np.full(len(v), i), "o", color=c, ms=8, mec=SURF, mew=1.5)
    a.set(yticks=range(len(groups)), yticklabels=[g[0] for g in groups], ylim=(len(groups) - 0.5, -0.5), xlim=(-10, 10), xlabel="Model minus measured, end of fill (C)",
          title="Every fill: too cold (left), too hot (right)")
    a.grid(axis="y", visible=False)
    fig.savefig(ROOT / "figures" / "fig19_tank_types.png", dpi=200)
    plt.close(fig)


def main():
    p = get_props()
    rows, sens, traces = histories(p)
    k, hot = hycenta(p), hottest(p)
    for n, d in (("tank_type_validation", rows), ("tank_type_sensitivity", sens), ("tank_type_320L_fills", k), ("tank_type_hottest_sensor", hot)):
        d.to_csv(ROOT / "results" / f"{n}.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(rows.round(2).to_string(index=False))
    print(sens.pivot_table(index="case", columns=["tank", "fill"], values="err_end_K", sort=False).round(1).to_string())
    print(k.round(2).T.to_string())
    for lab, d in (("fills 1-3", k[k.fill <= 3]), ("fills 4-12", k[k.fill > 3]), ("all", k)):
        print(lab, "mean error", d[["err_K", "err_inlet_target_K", "err_inlet_slow_K", "err_large_corr_K"]].mean().round(1).to_dict(),
              "measured low/high", (d.T_from_mass_low_C - d.T_from_mass_C).mean().round(1), (d.T_from_mass_high_C - d.T_from_mass_C).mean().round(1))
    print(hot.round(1).to_string(index=False))
    for t in (large.tank_type3(), large.tank_type3(0.320, 0.417), large.tank_244(), large.tank_244(True), large.tank_244(bore=0.4), large.tank_350()):
        w = t.liner_t + t.comp_t
        print(f"liner {t.liner_t * 1e3:.1f} mm, composite {t.comp_t * 1e3:.1f} mm, bore {t.D * 1e3:.0f} mm, length {((t.lam + 1) * t.D + 2 * w) * 1e3:.0f} mm")
    plot(rows, k, traces)


if __name__ == "__main__":
    main()
