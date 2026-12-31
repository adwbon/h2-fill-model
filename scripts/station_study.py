"""What does pre-cooling cost at the station, and how much do more, smaller tanks save?

Choices fixed before the first run (later changed: every fill now ends when the tank is full, not at 70 MPa):
* Station: one 88 MPa store at ambient temperature, throttled to the tank pressure, then one chiller that does all the cooling.
  Variants: a 95 MPa store; an ideal cascade (store always 5 MPa above the tank); an ambient cooler ahead of the chiller.
* Chiller electricity in two ways, as a range: the published COP of -40 C stations at every fuel temperature, and that COP
  scaled with the ideal (Carnot) COP at the actual fuel temperature.
* Compression: 56 % isentropic and 92 % motor efficiency (DOE Program Record 9013), stage ratio at most 2.2, cooling to 25 C between
  stages, from 2 or 20 MPa. Checked against published figures; misses are reported, not tuned away.
* Tank counts as in the geometry study (125 L, 20 C, 2 to 70 MPa in 3 min, then on until full). Two ways to run the station: always -40 C fuel, or the
  warmest fuel each tank count allows (all then end full, at 85 C).
* Standby energy (keeping the heat exchanger cold) is reported separately.

It also reruns the pre-cooling map with no cooler at all, because "no pre-cooling needed" there assumes fuel at ambient
temperature, while throttled hydrogen arrives warmer.

Outputs: results/station_{checks,map,tank_count,saving,no_cooler,standby}.csv, figures/fig16_station.png
Run:  python scripts/station_study.py   (after run_precooling_map.py and run_geometry_study.py; about a minute)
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
from h2fill import TankSpec, complete_fill, get_props, simulate  # noqa: E402
from h2fill import station as st  # noqa: E402

C0 = st.C0
LAYOUTS = {"primary": {}, "95 MPa store": dict(P_store=95e6), "ideal cascade": dict(cascade_margin=5e6), "ambient cooler first": dict(ambient_cooler=True)}


def electricity(c, T_amb, T_fuel):
    return dict(cop_published=st.cop_published(T_amb), cop_scaled=st.cop_carnot_scaled(T_amb, T_fuel),
                elec_published_kWh_per_kg=c["heat_kWh_per_kg"] / st.cop_published(T_amb),
                elec_scaled_kWh_per_kg=c["heat_kWh_per_kg"] / st.cop_carnot_scaled(T_amb, T_fuel))


def map_job(a):
    amb, p0, ft, Tf, status, h = a
    props, Ta = get_props(), amb + C0
    sc = complete_fill(Ta, p0 * 1e6, ft, T_fuel=Tf + C0)
    key = dict(amb_C=amb, P0_MPa=p0, fill_s=ft, status=status, T_fuel_C=Tf)
    r = simulate(TankSpec(0.125, 2.0), sc, props=props, h_scale=h)
    rows = []
    for name, kw in LAYOUTS.items():
        c = st.cooling(r, Tf + C0, Ta, props, **kw)
        # no electricity where the map needs no pre-cooling: an air cooler would do, and the COP formula is not meant for it
        rows.append(dict(**key, layout=name, **c, **(electricity(c, Ta, Tf + C0) if status == "ok" else {})))
    # no cooler: the fuel temperature follows from the store enthalpy and the (straight) pressure ramp
    P = np.linspace(p0 * 1e6, sc.P_final, 40)
    f = st.uncooled_fuel_temperature(Ta, props)
    T = np.array([f(p) for p in P])
    warm = replace(sc, T_fuel=((P - P[0]) / (P[-1] - P[0]) * sc.fill_time_s, T))
    q = simulate(TankSpec(0.125, 2.0), warm, props=props, h_scale=h)
    go_on = simulate(TankSpec(0.125, 2.0), replace(warm, T_stop=None), props=props, h_scale=h)  # how hot a complete fill would get
    return rows, dict(**key, T_inlet_start_C=T[0] - C0, T_inlet_end_C=T[-1] - C0, T_gas_max_C=go_on.T_gas_max - C0, soc_at_stop=q.soc, ok_without_cooler=not q.stopped_at_T)


def tank_job(a):
    n, mode, Tf, h = a
    props, Ta = get_props(), 293.15
    r = simulate(TankSpec(0.125 / n, 2.0), complete_fill(Ta, 2e6, 180.0, T_fuel=Tf + C0), props=props, h_scale=h)
    rows = []
    for name, kw in LAYOUTS.items():
        c = st.cooling(r, Tf + C0, Ta, props, **kw)
        for k in ("heat_kWh", "dispensed_kg", "mean_kW", "peak_kW"):
            c[k] *= n
        rows.append(dict(n_tanks=n, mode=mode, T_fuel_C=Tf, T_gas_max_C=r.T_gas_max - C0, soc=r.soc, layout=name, **c, **electricity(c, Ta, Tf + C0)))
    return rows


def checks():
    p = get_props()
    dT = lambda Ta, P: (p.h_TP(Ta + C0, P) - p.h_TP(-40 + C0, P)) / st.KWH  # noqa: E731
    R9013, ANL = "DOE Program Record 9013", "DOE/Argonne tank assessment 2010"
    return pd.DataFrame([
        ("Isothermal work, 2 to 35 MPa", R9013, 1.05, st.isothermal_work(2e6, 35e6)),
        ("Isothermal work, 2 to 70 MPa", R9013, 1.36, st.isothermal_work(2e6, 70e6)),
        ("Isothermal work, 2 to 88 MPa", R9013, 1.47, st.isothermal_work(2e6, 88e6)),
        ("Station compressor, 2 to 88 MPa", R9013, 3.0, st.compression_work(2e6, 88e6)),
        ("Compressor, 2 to 18 MPa, 5 stages", ANL, 1.6, st.compression_work(2e6, 18e6, eta_isentropic=0.65, eta_drive=0.97 * 0.90, stages=5)),
        ("Compressor, 18 to 87.5 MPa, 4 stages", ANL, 1.3, st.compression_work(18e6, 87.5e6, eta_isentropic=0.65, eta_drive=0.97 * 0.90, stages=4)),
        ("Heat to cool from 35 to -40 C, no throttling", "Elgowainy, DOE APR 2015", 0.3, dT(35, 40e6)),
    ], columns=["quantity", "source", "published_kWh_per_kg", "model_kWh_per_kg"])


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    m = pd.read_csv(ROOT / "results" / "precooling_map.csv")
    g = pd.read_csv(ROOT / "results" / "geometry_study.csv")
    g = g[g.series == "N tanks, wall thickness ~ D"]
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        a = list(ex.map(map_job, [(r.amb_C, r.P0_MPa, r.fill_s, r.T_fuel_max_C, r.status, h) for r in m.itertuples()], chunksize=4))
        b = list(ex.map(tank_job, [(int(r.n_tanks), mode, Tf, h) for r in g.itertuples()
                                   for mode, Tf in (("-40 C fuel", -40.0), ("warmest allowed fuel", r.T_fuel_max_for_85C_C))]))
    mp, nc, tc = pd.DataFrame([x for r, _ in a for x in r]), pd.DataFrame([x for _, x in a]), pd.DataFrame([x for r in b for x in r])
    ck = checks()
    sb = pd.DataFrame([dict(kg_per_day=k, standby_kWh_per_kg=st.STANDBY_KWH_PER_DAY / k) for k in (20, 50, 100, 200, 500, 1000)])
    for n, d in (("checks", ck), ("map", mp), ("no_cooler", nc), ("tank_count", tc), ("standby", sb)):
        d.to_csv(ROOT / "results" / f"station_{n}.csv", index=False)

    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    print(ck.round(2).to_string(index=False))
    comp = {p: st.compression_work(p * 1e6, st.P_STORE) for p in (2, 20)}
    w = tc[(tc["mode"] == "warmest allowed fuel")].set_index(["layout", "n_tanks"])
    sv = pd.DataFrame([dict(layout=lay, supply_MPa=p, compression_kWh_per_kg=c, cop=k, saving_1_to_8_kWh_per_kg=w.loc[(lay, 1), f"elec_{k}_kWh_per_kg"] - w.loc[(lay, 8), f"elec_{k}_kWh_per_kg"],
                            saving_share_of_fill_energy=(w.loc[(lay, 1), f"elec_{k}_kWh_per_kg"] - w.loc[(lay, 8), f"elec_{k}_kWh_per_kg"]) / (c + w.loc[(lay, 1), f"elec_{k}_kWh_per_kg"]))
                       for lay in LAYOUTS for p, c in comp.items() for k in ("published", "scaled")])
    sv.to_csv(ROOT / "results" / "station_saving.csv", index=False)
    print(sv.round(3).to_string(index=False))
    print("Compression to 88 MPa (kWh/kg):", {k: round(v, 2) for k, v in comp.items()})
    show = ["n_tanks", "T_fuel_C", "dispensed_kg", "soc", "heat_kWh_per_kg", "peak_kW", "mean_kW", "elec_published_kWh_per_kg", "elec_scaled_kWh_per_kg"]
    for (mode, lay), d in tc.groupby(["mode", "layout"], sort=False):
        print(f"\n{mode} | {lay}\n" + d[show].round(3).to_string(index=False))
    p = mp[(mp.status == "ok")]
    print(f"\nMap, {p.groupby('layout').size().iloc[0]} points needing pre-cooling:")
    print(p.groupby("layout", sort=False)[["heat_kWh_per_kg", "peak_kW", "elec_published_kWh_per_kg", "elec_scaled_kWh_per_kg"]].agg(["min", "mean", "max"]).round(3).T.to_string())
    z = nc[nc.status == "none_needed"]
    print(f"\nNo cooler at all: {int(z.ok_without_cooler.sum())} of {len(z)} 'none needed' points stay under 85 C; {int(nc.ok_without_cooler.sum())} of 200 overall")
    print(z[~z.ok_without_cooler].groupby("amb_C").size().to_dict(), "by ambient;", "inlet start/end range",
          z.T_inlet_start_C.agg(["min", "max"]).round(0).tolist(), z.T_inlet_end_C.agg(["min", "max"]).round(0).tolist(), "| hottest", round(z.T_gas_max_C.max(), 1), "C, least full at the 85 C stop", round(z.soc_at_stop.min(), 3))
    print(sb.round(2).to_string(index=False))
    plot(tc, comp)


def plot(tc, comp):
    INK, INK2, GRID, SURF, BLUE, ORANGE, AQUA = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834", "#1baf7a"
    plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID,
                         "grid.color": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "font.size": 9.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "legend.frameon": False})
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), layout="constrained")
    t = tc[tc.layout == "primary"]
    for mode, col in (("-40 C fuel", BLUE), ("warmest allowed fuel", ORANGE)):
        d = t[t["mode"] == mode]
        lo, hi = (d[["elec_published_kWh_per_kg", "elec_scaled_kWh_per_kg"]].agg(q, axis=1) for q in ("min", "max"))
        axes[0].fill_between(d.n_tanks, lo, hi, color=col, alpha=0.25, lw=0)
        axes[0].plot(d.n_tanks, (lo + hi) / 2, "o-", color=col, lw=2, label=mode[0].upper() + mode[1:])
        axes[1].plot(d.n_tanks, d.peak_kW, "o-", color=col, lw=2, label=mode[0].upper() + mode[1:])
    axes[0].set(xlabel="Number of tanks (125 L in total)", ylabel="Chiller electricity (kWh/kg)", ylim=(0, None))
    axes[0].set_title("Pre-cooling electricity", loc="left", fontweight="bold", color=INK)
    axes[0].legend(loc="lower left", title="Band: two ways to estimate efficiency", alignment="left")
    axes[1].set(xlabel="Number of tanks (125 L in total)", ylabel="Peak cooling rate (kW)", ylim=(0, None))
    axes[1].set_title("Peak heat removal, 3 min fill", loc="left", fontweight="bold", color=INK)
    axes[1].legend(loc="lower left")
    ax = axes[2]
    w = t[t["mode"] == "warmest allowed fuel"].set_index("n_tanks")
    for i, n in enumerate((1, 8)):
        e = float(w.loc[n, ["elec_published_kWh_per_kg", "elec_scaled_kWh_per_kg"]].mean())
        ax.bar(i, comp[2], 0.55, color=INK2, label="Compression from 2 MPa" if i == 0 else None)
        ax.bar(i, e, 0.55, bottom=comp[2], color=ORANGE, edgecolor=SURF, linewidth=1.5, label="Pre-cooling, warmest allowed fuel" if i == 0 else None)
        ax.text(i, comp[2] / 2, f"{comp[2]:.1f}", ha="center", va="center", color="white")
        ax.text(i, comp[2] + e + 0.05, f"+{e:.2f}", ha="center", va="bottom", color=INK)
    ax.set_xticks([0, 1], ["1 tank", "8 tanks"], color=INK)
    ax.set(ylabel="Electricity (kWh/kg)", ylim=(0, 4.6))
    ax.grid(axis="x", visible=False)
    ax.set_title("Against compression", loc="left", fontweight="bold", color=INK)
    ax.legend(loc="upper right")
    fig.savefig(ROOT / "figures" / "fig16_station.png", dpi=200)


if __name__ == "__main__":
    main()
