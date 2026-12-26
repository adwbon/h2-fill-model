"""Blind check on the HyTransfer 40 L Type III tank (aluminium liner), with measured inlet histories. Nothing is fitted.

Primary choices, fixed before the first run:
* Fills EXP01 (-20 C fuel) and EXP02 (0 C, then about -30 to -38 C) of Melideo et al. 2015: measured inlet temperature, measured
  start temperature. TT3 (gas) and TC7 (liner/composite) are single sensors near the top of the tank, not averages.
* Wall properties measured on this tank (Bourgeois et al. 2017, Table 3), varying with temperature.
* Geometry: 40 L, 267 mm bore, 329 mm outside; the 31 mm wall is split 5.1/25.9 mm by the proportions of Melideo's Fig. 8. This
  gives 41.2 kg against a published 41.5 kg; the 290 mm bore quoted elsewhere gives only 23.4 kg and is rejected.
* In-tank pressure: the published curve is the inlet line, which leads the tank at the start. It is used from 18 s on, joined
  smoothly to 2 MPa at t = 0.
* Calibrated h_scale, as everywhere else. No bosses: the sources disagree on whether they are separate, and none sizes them.

Diagnostics: liner 4 and 6 mm, h_scale band, pressure start-up, inlet +/-2 K, nominal instead of measured inlet, the
rejected 290 mm geometry, and the correlation of Bourgeois et al. (partly fitted to this very tank, so not blind).
Fig. 8(b) of Bourgeois et al. has averaged sensors but no inlet history (-20 C assumed), so it is secondary.

An aluminium liner conducts so well that this tests gas-side convection and heat capacity more than conduction. Three errors
are reported: gas, liner/composite, and the gas-to-liner gap. Similar gas and liner errors point to heat capacity or inlet
energy; a wrong gap points to convection.

An energy balance on the measurements alone (no convection model, h2fill.type3_40l.energy_balance) then shows how much of the
heat leaving the gas the liner and composite can hold. It was added after the first run, to explain its result.

Outputs: results/validation_type3_40l.csv, results/type3_40l_energy_balance.csv, figures/fig14_validation_type3_40l.png
Run:  python scripts/validate_type3_40l.py   (after validate_woodfield.py and validate_hytransfer_measured.py)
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import FillScenario, get_props, simulate  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402
from h2fill import type3_40l as t3  # noqa: E402

C0 = t3.C0
PRIMARY = "primary"
T_CMP = 190.0  # s, last measured point of both fills
# name: (tank arguments, scenario arguments, h: "best", "lo", "hi" or "published")
VARIANTS = {
    PRIMARY: ({}, {}, "best"),
    "liner 4 mm": (dict(liner_t=0.004), {}, "best"),
    "liner 6 mm": (dict(liner_t=0.006), {}, "best"),
    "h_scale band low": ({}, {}, "lo"),
    "h_scale band high": ({}, {}, "hi"),
    "published correlation (not blind)": ({}, {}, "published"),
    "pressure joined at 8 s": ({}, dict(bridge_s=8.0), "best"),
    "pressure joined at 40 s": ({}, dict(bridge_s=40.0), "best"),
    "raw inlet-line pressure": ({}, dict(bridge_s=None), "best"),
    "inlet 2 K colder": ({}, dict(dT_inlet=-2.0), "best"),
    "inlet 2 K warmer": ({}, dict(dT_inlet=2.0), "best"),
    "nominal inlet temperature": ({}, dict(nominal_inlet=True), "best"),
    "290 mm bore, 4 + 15 mm (rejected)": (dict(D=0.290, liner_t=0.004, comp_t=0.015), {}, "best"),
}


BALANCE = {  # reading or geometry shifts for the energy balance
    PRIMARY: {}, "liner 4 mm": dict(liner=0.004), "liner 6 mm": dict(liner=0.006), "inlet 2 K colder": dict(dT_inlet=-2.0),
    "gas 2 K hotter than TT3": dict(dT_gas=2.0), "gas 2 K colder than TT3": dict(dT_gas=-2.0),
    "liner 3 K hotter than TC7": dict(dT_liner=3.0), "pressure joined at 8 s": dict(bridge_s=8.0),
    "pressure joined at 40 s": dict(bridge_s=40.0)}


def balance_job(a):
    fill, name = a
    kw = dict(BALANCE[name])
    tank = t3.tank(kw.pop("liner")) if "liner" in kw else None
    t, b = t3.measured_balance(fill, get_props(), tank, **kw)
    return [dict(fill=fill, case=name, t_s=x, **{k: float(np.interp(x, t, v)) for k, v in b.items()}) for x in (20, 60, 100, 150, 190)]


def scenario_fig8b(P_end=75e6):
    """20 to 750 bar at -20 C (caption). The gas starts to warm at 14 s and peaks at 219 s; straight pressure ramp."""
    t, P = np.linspace(14.0, 219.0, 20), np.linspace(2e6, P_end, 20)
    return FillScenario(T_amb=19.5 + C0, T_fuel=-20.0 + C0, p_schedule=(t, P), h_ext=6.0)


def job(a):
    fill, name, hs = a
    tk, sk, h = VARIANTS[name]
    kw = dict(h_scale=1.0, h_model="injector", d_inj=0.003) if h == "published" else dict(h_scale=hs[h])
    sc = scenario_fig8b() if fill == "Fig. 8b" else t3.scenario(fill, **sk)
    r = simulate(t3.tank(**tk), sc, props=get_props(), **kw)
    return r.t, r.T_gas - C0, r.T_interface - C0, r.T_outer - C0, r.mdot * 1e3, r.h_conv, r.m


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
    hs = dict(best=h, lo=float(b.h_lo), hi=float(b.h_hi))
    print(f"Wall mass: {t3.wall_mass(t3.tank()):.1f} kg (published {t3.VESSEL_MASS_KG}); 290 mm bore: "
          f"{t3.wall_mass(t3.tank(D=0.290, liner_t=0.004, comp_t=0.015)):.1f} kg")
    keys = [(f, v, hs) for f in t3.FILLS for v in VARIANTS] + [("Fig. 8b", PRIMARY, hs), ("Fig. 8b", "published correlation (not blind)", hs)]
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        bal = ex.map(balance_job, [(f, c) for f in t3.FILLS for c in BALANCE])
        out = dict(zip([k[:2] for k in keys], ex.map(job, keys)))
    rows = []
    for (f, v), (t, Tg, Ti, To, md, hc, m) in out.items():
        if f == "Fig. 8b":
            d, tc, c = t3.fig8b(), 214.0, ("T_gas_C", "T_interface_C", "T_outer_C")
        else:
            d, tc, c = t3.measured(f), T_CMP, ("T_gas_TT3_C", "T_interface_TC7_C", "T_outer_EWT2_C")
        at = lambda y, x=t: float(np.interp(tc, x, y))  # noqa: E731
        e = [at(q) - at(d[n].values, d.t_s.values) for q, n in zip((Tg, Ti, To), c)]
        w = (d.t_s >= t[0] + 20) & (d.t_s <= tc)
        diff = [np.interp(d.t_s[w], t, q) - d[n][w] for q, n in zip((Tg, Ti), c)]
        early = [float(np.interp(t[0] + 20, t, q) - np.interp(t[0] + 20, d.t_s, d[n])) for q, n in zip((Tg, Ti), c)]
        rows.append(dict(fill=f, variant=v, err_gas_K=e[0], err_liner_K=e[1], err_gap_K=e[0] - e[1], err_outer_K=e[2],
                         err_gas_20s_K=early[0], err_liner_20s_K=early[1],
                         bias_gas_K=diff[0].mean(), bias_liner_K=diff[1].mean(), rmse_gas_K=np.sqrt((diff[0] ** 2).mean()),
                         rmse_liner_K=np.sqrt((diff[1] ** 2).mean()), mdot_mean_gps=(m[-1] - m[0]) / (t[-1] - t[0]) * 1e3,
                         mdot_max_gps=md[1:].max(), h_100s=float(np.interp(t[0] + 100, t, hc)), h_end=float(np.interp(tc - 10, t, hc))))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "validation_type3_40l.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(df.round(2).to_string(index=False))
    bal = pd.DataFrame([r for b in bal for r in b])
    bal["missing_share"] = bal.missing / bal.left_gas
    bal.to_csv(ROOT / "results" / "type3_40l_energy_balance.csv", index=False)
    print("Energy balance on the measurements (kJ):")
    print(bal[(bal.case == PRIMARY) | (bal.t_s == 190)].round(2).to_string(index=False))
    e = bal[(bal.t_s == 190) & bal.case.isin([PRIMARY, "liner 4 mm"])]
    for r in e.itertuples():
        d = t3.measured(r.fill)
        rise = d.T_gas_TT3_C.iloc[-1] - d.T_gas_TT3_C.iloc[0]
        spare = t3.VESSEL_MASS_KG - t3.wall_mass(t3.tank(**({} if r.case == PRIMARY else dict(liner_t=0.004))))
        print(f"{r.fill}, {r.case}: aluminium needed to hold the missing heat, even if as hot as the gas: "
              f"{r.missing * 1e3 / 900 / rise:.1f} kg; vessel mass left over: {spare:.1f} kg")
    d8 = t3.fig8b()
    for q in ("gas", "interface"):
        print(f"Authors' own model (no bosses), Fig. 8b at 214 s, {q}: {np.interp(214, d8.t_s, d8[f'authors_T_{q}_C'] - d8[f'T_{q}_C']):+.1f} K")
    # The Fig. 8 captions say 750 bar, but the stated end criterion (100 % SoC) would need about 815 bar, as in EXP01/02
    props = get_props()
    for P_end in (75e6, 81.5e6):
        r = simulate(t3.tank(), scenario_fig8b(P_end), props=props, h_scale=h)
        s = hy.scenario_fig8a()
        s.p_schedule = (s.p_schedule[0], 2e6 + (s.p_schedule[1] - 2e6) * (P_end - 2e6) / 73e6)
        C = pd.read_csv(ROOT / "results" / "validation_hytransfer_measured_boss.csv").heat_capacity_J_per_K.iloc[0]
        r4, d4 = simulate(hy.measured_tank(C), s, props=props, h_scale=h), hy.fig8a()
        print(f"Fig. 8 fills ending at {P_end / 1e6:.1f} MPa: 40 L gas error {np.interp(214, r.t, r.T_gas) - C0 - np.interp(214, d8.t_s, d8.T_gas_C):+.1f} K, "
              f"36 L gas error {np.interp(168, r4.t, r4.T_gas) - C0 - np.interp(168, d4.t_s, d4.T_gas_C):+.1f} K")
    plot(out, bal)


def plot(out, bal):
    INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"
    plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID,
                         "grid.color": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "font.size": 9.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "legend.frameon": False})
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), width_ratios=[1, 1, 0.75], layout="constrained")
    axes[1].sharey(axes[0])
    titles = {"EXP01": "EXP01: -20 C fuel", "EXP02": "EXP02: 0 C fuel, then -30 to -38 C"}
    for ax, f in zip(axes, t3.FILLS):
        d, r = t3.measured(f), out[f, PRIMARY]
        for q, n, col, lab in ((r[1], "T_gas_TT3_C", BLUE, "gas"), (r[2], "T_interface_TC7_C", ORANGE, "liner/composite"), (r[3], "T_outer_EWT2_C", INK2, "outer surface")):
            ax.plot(r[0], q, color=col, lw=2, label=f"Model, {lab}")
            ax.plot(d.t_s, d[n], "o", color=col, mec=INK, ms=5, label=f"Measured, {lab}")
        ax.set_title(titles[f], loc="left", fontweight="bold", color=INK)
        ax.set_xlabel("Time (s)")
    axes[0].set_ylabel("Temperature (C)")
    ax = axes[2]
    b = bal[(bal.case == PRIMARY) & (bal.t_s == 190)].set_index("fill")
    left = np.zeros(2)
    for part, col, lab in (("liner", ORANGE, "Liner"), ("composite", INK2, "Composite"), ("missing", BLUE, "Unaccounted for")):
        v = b[part].values
        ax.bar(b.index, v, 0.55, bottom=left, color=col, edgecolor=SURF, linewidth=2)
        for i in range(2):
            ax.text(i, left[i] + v[i] / 2, f"{lab}\n{v[i]:.0f} kJ", ha="center", va="center", color="white", fontsize=9)
        left += v
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Heat that left the gas by 190 s (kJ)")
    ax.set_title("Heat balance (measured fills)", loc="left", fontweight="bold", color=INK)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    fig.savefig(ROOT / "figures" / "fig14_validation_type3_40l.png", dpi=200)


if __name__ == "__main__":
    main()
