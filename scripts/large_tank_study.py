"""Does the model hold for the largest measured tanks (531 and 1544 L), and how fast can hydrogen trailer vessels be filled?

1. Blind check on published experiments: ten fills of a 1544 L, 250 bar ferry tank (Roy Chowdhury et al. 2026 and a DOE report) and three
   of a 531 L tank (Carrere et al. 2021, Gonin et al. 2023), with the usual calibrated correlation and with the one Roy Chowdhury et al. fitted to
   their tank. For that correlation only the 531 L tank is independent. Nothing is tuned here.
2. Four trailer vessels: the shortest time to fill each completely without the gas passing the vessel's own temperature rating, for a
   range of ambient and supply temperatures. The flow is constant, as is usual for trailers. The same calibration is used as for vehicle
   tanks.
3. Sensitivities: a 7 K margin for the model's largest error in part 1, vessels packed together, the large-tank correlation, heat loss outside, wall data, starting
   pressure and temperature limit.

A fill ends when the vessel is full, as in the other studies (h2fill.tank.complete_fill), but with the vessel's own rated pressure and
temperature. Fills shorter than 15 minutes are not searched.

Outputs: results/large_tank_validation.csv, large_tank_validation_sensitivity.csv, trailer_shortest_fill.csv, trailer_peak_temperature.csv,
         trailer_sensitivity.csv, figures/fig17_large_tank_validation.png, figures/fig18_trailer_fills.png
Run:  python scripts/large_tank_study.py   (after scripts/validate_woodfield.py; about two minutes)
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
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
from h2fill import complete_fill_at_flow, get_props, large, simulate  # noqa: E402
from h2fill.hytransfer import measured_layers  # noqa: E402
from h2fill.interface import calibration  # noqa: E402
from h2fill.mixing import largest_mixed_injector  # noqa: E402
from h2fill.tank import TYPE_IV_SOURCES, Layer  # noqa: E402

C0 = 273.15
H, H_LO, H_HI = calibration()
LARGE, USUAL, OPEN = "large-tank correlation", "usual calibration", "large-tank correlation, no injector"
CONV = {LARGE: dict(h_model="large_tank", d_inj=0.005), USUAL: dict(h_scale=H),
        OPEN: dict(h_model="large_tank", d_inj=1e3)}  # no jet: buoyancy only
AMB_C = (0, 10, 20, 30, 40)
SUPPLY = {"ambient": lambda a: a, "ambient + 10": lambda a: a + 10.0, "0 C": lambda a: 0.0, "-20 C": lambda a: -20.0}
TIMES_H = (0.5, 1, 2, 4, 8)
FASTEST_H = 0.25


def walls():
    s = list(TYPE_IV_SOURCES.items())
    out = {k.split(",")[0]: (Layer(*v["liner"]), Layer(*v["comp"])) for k, v in s[1:3]}
    return {**out, "measured 36 L wall": measured_layers()}


# --------------------------------------------------------------------------- 1. validation
def validate(p):
    rows, traces, sens = [], {}, []

    def one(name, tank, sc, d, t, conv, label, store, **extra):
        kw = dict(CONV[conv])
        if name.startswith("531") and conv == LARGE:
            kw["d_inj"] = 0.003
        r = simulate(tank, sc, props=p, **{**kw, **extra})
        g = np.interp(t, r.t, r.T_gas) - C0
        e = g - d.T_gas_mean_C.values
        out = dict(fill=name, convection=label, fill_min=float(t[-1]) / 60.0, T_end_measured_C=d.T_gas_mean_C.iloc[-1], T_end_model_C=g[-1], err_end_K=e[-1], err_mean_K=e[1:].mean(),
                   h_mean=float(np.mean(r.h_conv[1:])), SOC_model=r.soc)
        if "T_interface_mean_C" in d:
            q = d.T_interface_mean_C.notna().values
            out["err_interface_last_K"] = float((np.interp(t[q], r.t, r.T_interface) - C0 - d.T_interface_mean_C.values[q])[-1])
        store.append(out)
        return r

    fills = [(f"1544 L, fill {e}", large.FERRY.tank, lambda h=8.0, e=e: large.ferry_fill(e, h), 60.0) for e in large.FERRY_FILLS]
    fills.append(("531 L, fill 1", large.tank_531, lambda h=17.0: large.fill_531(h), 1.0))
    fills += [(f"531 L, fill {n}", large.tank_531, lambda h=17.0, k=k: large.fast_fill_531(k, h), 1.0) for n, k in ((2, "A"), (3, "B"))]
    for name, tank, fill, unit in fills:
        sc, d = fill()
        t = (d.t_min if "t_min" in d else d.t_s).values * unit
        for conv in (USUAL, LARGE):
            r = one(name, tank(), sc, d, t, conv, conv, rows)
            traces[(name, conv)] = (r.t, r.T_gas - C0, t, d.T_gas_mean_C.values)
        for x, lab in ((H_LO, "band low"), (H_HI, "band high"), (1.0, "uncalibrated (1.0)")):
            one(name, tank(), sc, d, t, USUAL, f"h_scale {lab}", sens, h_scale=x)
        for wall, (a, b) in walls().items():
            for conv in (USUAL, LARGE):
                one(name, tank(liner=a, comp=b), sc, d, t, conv, f"{conv}; {wall}", sens)
        for conv in (USUAL, LARGE):
            one(name, tank(liner_t=0.008), sc, d, t, conv, f"{conv}; 8 mm liner", sens)
            for h in ((4.0, 12.0) if unit == 60.0 else (8.0, 25.0)):
                one(name, tank(), fill(h)[0], d, t, conv, f"{conv}; outside {h:g} W/m2K", sens)
        if abs(sc.T_amb - sc.T_init) > 1:  # the wall may have started nearer the ambient temperature than the gas did
            for conv in (USUAL, LARGE):
                one(name, tank(), replace(sc, T_init=sc.T_amb), d, t, conv, f"{conv}; start at ambient", sens)
        if name == "531 L, fill 1":
            for conv in (USUAL, LARGE):
                one(name, tank(comp_t=0.018), sc, d, t, conv, f"{conv}; 18 mm composite", sens)
    return pd.DataFrame(rows), pd.DataFrame(sens), traces


# --------------------------------------------------------------------------- 2. and 3. trailers
def job(a):
    kind, i, amb, sup, conv, opt = a
    v, p = large.TRAILER[i], get_props()
    Tf = SUPPLY[sup](amb)
    opt = dict(opt)
    label, wall, hours, conv = opt.pop("label", ""), opt.pop("wall", None), opt.pop("hours", None), opt.pop("conv", conv)
    tank = None if wall is None else v.tank(liner=walls()[wall][0], comp=walls()[wall][1])
    key = dict(vessel=v.name, amb_C=amb, supply=sup, T_supply_C=Tf, convection=conv)
    if kind == "peak":
        m = v.volume_m3 * (p.rho_PT(v.p_nwp, 288.15) - p.rho_PT(2e6, amb + C0))
        sc = complete_fill_at_flow(amb + C0, 2e6, m / (hours * 3600.0), T_limit=v.T_limit_C + C0, p_nwp=v.p_nwp, T_fuel=Tf + C0)
        r = simulate(v.tank(), sc, props=p, **CONV[conv])
        return dict(**key, hours_to_full=hours, fill_h=r.t_fill_end / 3600, T_gas_max_C=r.T_gas_max - C0, soc=r.soc, stopped_hot=r.stopped_at_T)
    r = large.shortest_fill(v, amb, Tf, p, tank=tank, hours=(FASTEST_H, 48.0), **CONV[conv], **opt)
    q = r.pop("result")
    return dict(**key, case=label, limit_C=opt.get("T_limit_C", v.T_limit_C), **r, mean_flow_g_per_s=r["kg_per_h"] / 3.6, d_max_5mps_mm=1e3 * largest_mixed_injector(q, Tf + C0, p))


def trailers():
    n = range(len(large.TRAILER))
    main = [("short", i, a, s, USUAL, ()) for i in n for a in AMB_C for s in SUPPLY]
    main += [("short", i, a, "ambient", c, ()) for i in n for a in AMB_C for c in (LARGE, OPEN)]
    peak = [("peak", i, a, "ambient", USUAL, (("hours", t),)) for i in n for a in (20, 40) for t in TIMES_H]
    sens = []
    for i in n:
        v = large.TRAILER[i]
        cases = [dict(label="base"), dict(label="7 K margin", T_limit_C=v.T_limit_C - 7), dict(label="packed trailer and 7 K margin", h_ext=4.0, T_limit_C=v.T_limit_C - 7), dict(label=LARGE, conv=LARGE), dict(label="no injector", conv=OPEN), dict(label="outside 4 W/m2K", h_ext=4.0), dict(label="outside 12 W/m2K", h_ext=12.0),
                 dict(label="start at 5 MPa", P0=5e6), dict(label="start at 1 MPa", P0=1e6)]
        if v.steel_t is None:
            cases += [dict(label="65 C limit", T_limit_C=65.0)] + [dict(label=w, wall=w) for w in walls()]
        sens += [("short", i, a, "ambient", USUAL, tuple(c.items())) for a in (20, 40) for c in cases]
    with ProcessPoolExecutor(max_workers=max(1, min(4, (os.cpu_count() or 2) - 1))) as ex:
        out = list(ex.map(job, main + peak + sens, chunksize=2))
    a, b = len(main), len(main) + len(peak)
    return pd.DataFrame(out[:a]).drop(columns="case"), pd.DataFrame(out[a:b]), pd.DataFrame(out[b:])


# --------------------------------------------------------------------------- figures
INK, INK2, GRID, SURF, BLUE, ORANGE, AQUA, YELLOW = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834", "#1baf7a", "#d28e05"
plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID, "grid.color": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "font.size": 9.5, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 10.5,
                     "axes.titleweight": "bold", "axes.titlelocation": "left"})


def plot_validation(traces):
    names = ["1544 L, fill 1", "1544 L, fill 4", "531 L, fill 1"]
    titles = ["1,544 L ferry tank, fill 1", "1,544 L ferry tank, fill 4", "531 L tank, fill 1 (used for neither correlation)"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), layout="constrained")
    for ax, n, title in zip(axes, names, titles):
        for conv, col in ((USUAL, ORANGE), (LARGE, BLUE)):
            t, g, tm, m = traces[(n, conv)]
            ax.plot(t / 60, g, color=col, lw=2, label=f"Model, {conv}")
        ax.plot(tm / 60, m, "o", color=INK, ms=4, label="Measured, mean of sensors")
        ax.set(xlabel="Time (min)", ylabel="Gas temperature (C)", title=title)
    axes[0].legend(loc="lower right")
    fig.savefig(ROOT / "figures" / "fig17_large_tank_validation.png", dpi=200)
    plt.close(fig)


def plot_trailers(sf):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), layout="constrained", sharey=True)
    base = sf[sf.convection == USUAL]
    for ax, sup, title in ((axes[0], "ambient", "Supply at ambient temperature"), (axes[1], "0 C", "Supply chilled to 0 C")):
        for v, col, mk in zip(large.TRAILER, (ORANGE, YELLOW, BLUE, AQUA), "osD^"):
            d = base[(base.vessel == v.name) & (base.supply == sup)].sort_values("amb_C")
            ax.plot(d.amb_C, d.fill_h, color=col, marker=mk, lw=2, ms=6, label=f"{v.name}, {v.T_limit_C:.0f} C limit")
        ax.axhline(4, color=INK2, lw=1, ls="--")
        ax.text(0, 0.42, "0.25 h: fastest fill searched", color=INK2, fontsize=9)
        ax.text(0, 4.15, "Typical terminal fill, about 4 h", color=INK2, fontsize=9)
        ax.set(xlabel="Ambient temperature (C)", title=title, ylim=(0, 4.6), xticks=AMB_C)
    axes[0].set_ylabel("Shortest complete fill (h)")
    axes[1].legend(loc="center left", bbox_to_anchor=(0.0, 0.6))
    fig.savefig(ROOT / "figures" / "fig18_trailer_fills.png", dpi=200)
    plt.close(fig)


def main():
    p = get_props()
    val, vs, traces = validate(p)
    sf, pk, sn = trailers()
    for n, d in (("large_tank_validation", val), ("large_tank_validation_sensitivity", vs), ("trailer_shortest_fill", sf), ("trailer_peak_temperature", pk),
                 ("trailer_sensitivity", sn)):
        d.to_csv(ROOT / "results" / f"{n}.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 300)
    print(val.round(2).to_string(index=False))
    print(vs.pivot_table(index="convection", columns="fill", values="err_end_K", sort=False).round(1).to_string())
    for c in (USUAL, LARGE, OPEN):
        d = sf[sf.convection == c]
        print(f"\nShortest complete fill (h), {c}\n" + d.pivot_table(index=["vessel", "supply"], columns="amb_C", values="fill_h", sort=False).round(2).to_string())
    print("\nstatus", sf.status.value_counts().to_dict())
    print(sf[(sf.convection == USUAL) & (sf.supply == "ambient")][["vessel", "amb_C", "status", "fill_h", "kg", "kg_per_h", "mean_flow_g_per_s", "T_gas_max_C", "T_outer_max_C", "P_end_MPa", "h_mean", "d_max_5mps_mm"]].round(1).to_string(index=False))
    print(pk.pivot_table(index=["vessel", "amb_C"], columns="hours_to_full", values="T_gas_max_C", sort=False).round(1).to_string())
    print(pk.pivot_table(index=["vessel", "amb_C"], columns="hours_to_full", values="soc", sort=False).round(2).to_string())
    print(sn.pivot_table(index=["vessel", "amb_C"], columns="case", values="fill_h", sort=False).round(2).to_string())
    plot_validation(traces)
    plot_trailers(sf)


if __name__ == "__main__":
    main()
