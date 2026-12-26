"""Do temperature-dependent wall properties explain the Type IV over-prediction? Nothing is fitted.

Repeats the blind checks on both Type IV tanks with published cp(T) and k(T) shapes (see
data/wall_temperature_dependence) applied to each tank's own published constants, and shows how far the headline geometry
result and the Type III calibration case would move. h_scale is not re-calibrated.

Outputs: results/wall_temperature_dependence.csv, results/wall_temperature_dependence_headline.csv,
         figures/fig10_wall_temperature_dependence.png
Run:  python scripts/wall_temperature_dependence.py   (after scripts/validate_woodfield.py; a minute or two)
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _v in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")  # one thread per worker process

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import FillScenario, TankSpec, get_props, jrc, simulate, woodfield  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402
from h2fill.wallprops import C0, temperature_dependent  # noqa: E402

CONST, FULL = "constant", "all vary (primary)"
OFF = dict(liner_cp=False, liner_k=False, comp_cp=None, comp_k=False)
VARIANTS = {
    CONST: None,
    FULL: {},
    "liner cp only": {**OFF, "liner_cp": True},
    "composite cp only": {**OFF, "comp_cp": "AS4/3501-6"},
    "conductivities only": {**OFF, "liner_k": True, "comp_k": True},
    "all, liner k constant": dict(liner_k=False),
    "all, liner k rising (most favourable)": dict(liner_k="rising"),
    "all, composite cp slope high": dict(comp_cp="high"),
    "all, composite cp slope low": dict(comp_cp="low"),
    "all, high-MW polyethylene": dict(sample="high_MW"),
    "all, anchored at 50 C": dict(T_anchor=50.0 + C0),
    "all, measured liner cp itself": dict(absolute_liner_cp=True),
}
OTHER_SETS = ("SAE J2601", "Melideo", "Molkov")


def pick(sets, name):
    return next(s for s in sets if s.startswith(name))


def fills():
    """(tank name, fill, scenario, end time s, measured gas C, measured interface C)"""
    out = [("JRC 29 L", f"{r.fill_time_s:g} s, {r.T_delivery_C:g} C fuel, {r.T_initial_C:g} C start", jrc.scenario_equilibrium(r),
            None, r.T_final_C, np.nan) for r in jrc.load_equilibrium().itertuples(index=False)]
    d = pd.read_csv(hy.DATA / "jrc_end_of_fill.csv").set_index(["injector", "flow_gps"])
    for flow, t_end in ((2, 660.0), (8, 186.0)):
        m = d.loc[("3 mm", flow)]
        out.append(("HyTransfer 36 L", f"JRC {flow} g/s", hy.scenario_jrc(flow), t_end, m.T_gas_mean_C, m.T_liner_interface_C))
    al = pd.read_csv(hy.DATA / "airliquide_temperature.csv")
    out.append(("HyTransfer 36 L", "Air Liquide 2 g/s", hy.scenario_airliquide(), float(al.t_s.iloc[-1]),
                float(al.T_gas_C.iloc[-1]), np.nan))
    return out


BASE = {"JRC 29 L": (jrc.tank, jrc.PROPERTY_SETS, jrc.PRIMARY_SET), "HyTransfer 36 L": (hy.tank, hy.PROPERTY_SETS, hy.PRIMARY)}


def vary(tank, variant):
    kw = VARIANTS[variant]
    return tank if kw is None else temperature_dependent(tank, **kw)


def job(a):
    """One simulation, built inside the worker because the inputs contain functions. Returns end-of-fill gas and
    interface temperature and the peak gas temperature (C)."""
    kind, i, pset, variant, h = a
    if kind == "fill":
        tname, _, sc, t_end, _, _ = fills()[i]
        make, sets, primary = BASE[tname]
        tank = make(primary if pset == "primary" else pick(sets, pset))
    else:  # headline geometry result: 125 L in i tanks, as scripts/run_geometry_study.py
        tank, sc, t_end = TankSpec(0.125 / i, 2.0), FillScenario(T_amb=20 + C0, T_fuel=-40 + C0, fill_time_s=180.0), None
    r = simulate(vary(tank, variant), sc, props=get_props(), h_scale=h)
    t = r.t[-1] if t_end is None else t_end
    return float(np.interp(t, r.t, r.T_gas)) - C0, float(np.interp(t, r.t, r.T_interface)) - C0, r.T_gas_max - C0


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    all_fills = fills()
    keys = []
    for i, f in enumerate(all_fills):
        keys += [("fill", i, "primary", v, h) for v in VARIANTS]
        keys += [("fill", i, s, v, h) for s in OTHER_SETS for v in (CONST, FULL)
                 if not (s == "Molkov" and f[0] == "JRC 29 L")]  # that is already the primary set there
    runs = [(dict(tank=all_fills[i][0], fill=all_fills[i][1], property_set=s, variant=v), *all_fills[i][4:])
            for _, i, s, v, _ in keys]
    head = [("geometry", n, "", v, h) for n in (1, 8) for v in (CONST, FULL)]
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        out = list(ex.map(job, keys + head, chunksize=4))
    df = pd.DataFrame([{**k, "T_gas_measured_C": Tg, "err_gas_K": o[0] - Tg, "err_interface_K": o[1] - Ti}
                       for (k, Tg, Ti), o in zip(runs, out)])
    df.to_csv(ROOT / "results" / "wall_temperature_dependence.csv", index=False)

    rows = [dict(case=f"geometry study, {n} tank(s), peak gas C", variant=v, value=o[2])
            for (_, n, _, v, _), o in zip(head, out[len(runs):])]
    # Type III calibration case: only the fibre-reinforced layer varies (the liner is aluminium)
    cd = woodfield.load_case("A_5min")
    t0 = woodfield.tank_for
    try:
        for v in (CONST, FULL):
            if v == FULL:
                woodfield.tank_for = lambda *a, **k: temperature_dependent(t0(*a, **k), liner_cp=False, liner_k=False)
            r = woodfield.run_case(cd, "measured", get_props(), h_model="correlation", h_scale=h)
            rows.append(dict(case="Type III calibration case A_5min, peak error K", variant=v,
                             value=r.T_gas_max - C0 - cd.meas.mean_C.max()))
    finally:
        woodfield.tank_for = t0
    hd = pd.DataFrame(rows)
    hd.to_csv(ROOT / "results" / "wall_temperature_dependence_headline.csv", index=False)

    pr = df[df.property_set == "primary"]
    pd.set_option("display.width", 240)
    print(pr[pr.tank == "JRC 29 L"].groupby("variant", sort=False).err_gas_K.agg(["mean", "min", "max"]).round(1).to_string())
    print(pr[pr.tank != "JRC 29 L"].pivot_table(index="variant", columns="fill", values=["err_gas_K", "err_interface_K"], sort=False).round(1).to_string())
    print(df.groupby(["tank", "property_set", "variant"], sort=False).err_gas_K.agg(["mean", "min", "max"]).round(1).to_string())
    print(pr[(pr.tank == "JRC 29 L") & pr.variant.isin([CONST, FULL])].pivot_table(index="fill", columns="variant", values="err_gas_K", sort=False).round(1).to_string())
    print(hd.round(2).to_string())
    plot(pr)


def plot(pr):
    INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"
    plt.rcParams.update({
        "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "text.color": INK,
        "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK, "axes.edgecolor": GRID, "axes.grid": True,
        "grid.color": GRID, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9.5, "axes.axisbelow": True,
        "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False})
    piv = pr.pivot_table(index=["tank", "fill"], columns="variant", values="err_gas_K", sort=False)
    itf = pr.dropna(subset=["err_interface_K"]).pivot_table(index=["tank", "fill"], columns="variant", values="err_interface_K", sort=False)
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), width_ratios=[2.2, 1], layout="constrained")
    for ax, p, title in ((axes[0], piv, "Gas temperature, end of fill"), (axes[1], itf, "Liner/composite interface")):
        y = np.arange(len(p))[::-1]
        ax.hlines(y, p[FULL], p[CONST], color=GRID, lw=3)
        ax.plot(p[CONST], y, "o", color=BLUE, ms=8, label="Constant properties")
        ax.plot(p[FULL], y, "D", color=ORANGE, ms=7, label="Temperature-dependent")
        ax.axvline(0, color=INK, lw=1)
        ax.set_yticks(y, [f"{t}: {f}" for t, f in p.index])
        ax.set_ylim(-0.7, len(p) - 0.3)
        ax.set_xlim(min(0, p[[CONST, FULL]].values.min()) - 0.7, p[[CONST, FULL]].values.max() + 0.7)
        ax.set_xlabel("Model minus measured (K)")
        ax.set_title(title)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2)
    fig.suptitle("Blind Type IV error with constant and temperature-dependent wall properties", x=0.01, ha="left", fontweight="bold")
    fig.savefig(ROOT / "figures" / "fig10_wall_temperature_dependence.png", dpi=200)


if __name__ == "__main__":
    main()
