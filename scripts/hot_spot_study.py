"""Hot spots: which injectors keep the gas mixed on the pre-cooling map, and what would a temperature margin cost?

1. Check of the inlet-speed calculation against the speeds plotted by Bourgeois et al. 2017 (Fig. 11b) and the injector sizes
   recommended by the HyTransfer project.
2. For all 200 points of the pre-cooling map, the largest injector that keeps the inlet speed above 5 m/s until the flow stops
   (h2fill.mixing). Also with the onset at 4 and 7 m/s, and with -40 C fuel, which is denser and so enters more slowly.
3. The same storage split over 1 to 8 tanks, as in the geometry study: each injector then passes only its tank's share of the flow.
4. The map again with the gas limit lowered by 3, 5 and 10 K. 3 K covers the largest hot spot seen in the mostly mixed fills of
   the 36 L tank (2.7 K, a few sensors); 5 and 10 K are illustrative.

No hot-spot size is predicted: the only measured sizes are from one 36 L tank.

Outputs: results/hot_spot_injector_map.csv, results/hot_spot_margin_cost.csv, results/hot_spot_checks.csv, results/hot_spot_36L_fills.csv, results/hot_spot_tank_count.csv,
         figures/fig15_hot_spots.png
Run:  python scripts/hot_spot_study.py   (after scripts/run_precooling_map.py; about two minutes)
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
from h2fill import FillScenario, TankSpec, get_props, simulate  # noqa: E402
from h2fill import hytransfer as hy  # noqa: E402
from h2fill.mixing import V_CRITICAL, V_ONSET_RANGE, inlet_speed, largest_mixed_injector  # noqa: E402
from h2fill.precool import C0, required_fuel_temp  # noqa: E402

TANK = TankSpec(0.125, 2.0)
MARGINS_K = (0.0, 3.0, 5.0, 10.0)
TYPICAL_MM = (3.0, 4.0)  # PRHYDE Deliverable D2.4 (2020), Table 4: "typical range on the market" for on-tank valves
# Bourgeois et al. 2017, Fig. 11(b), read by eye: injector mm, plot time s, speed m/s. The fill starts 8 s later than in Fig. 8(a).
FIG11B = ((3, 100, 37.0), (3, 150, 21.0), (3, 170, 18.0), (10, 100, 3.0), (10, 150, 1.9), (10, 165, 1.6))


def scenario(amb, p0, ft, T_fuel_C=None, limit_C=85.0):
    kw = {} if T_fuel_C is None else dict(T_fuel=T_fuel_C + C0)
    return FillScenario(T_amb=amb + C0, P0=p0 * 1e6, fill_time_s=ft, soc_stop=1.0, T_limit=limit_C + C0, **kw)


def injector_job(a):
    amb, p0, ft, Tf, h = a
    props, out = get_props(), {}
    r = simulate(TANK, scenario(amb, p0, ft, Tf), props=props, h_scale=h)
    t, s = inlet_speed(r, Tf + C0, 0.003, props)
    out["t_slowest_share"] = float(t[1:][np.argmin(s[1:])] / t[-1])
    out["t_hottest_share"] = r.t_at_max / r.t_fill_end
    for v in (V_CRITICAL, *V_ONSET_RANGE, 10.0):
        out[f"d_max_{v:g}mps_mm"] = 1e3 * largest_mixed_injector(r, Tf + C0, props, v)
    cold = min(-40.0, Tf)
    r = simulate(TANK, scenario(amb, p0, ft, cold), props=props, h_scale=h)
    out["d_max_5mps_40C_fuel_mm"] = 1e3 * largest_mixed_injector(r, cold + C0, props)
    return out


def tank_count_job(a):
    """Largest mixed injector for ``n`` equal tanks sharing 125 L (conditions of the geometry study: 20 C, 2 MPa, -40 C fuel)."""
    n, ft, h = a
    props = get_props()
    r = simulate(TankSpec(0.125 / n, 2.0), scenario(20, 2, ft, -40.0), props=props, h_scale=h)
    return dict(n_tanks=n, tank_volume_L=125.0 / n, fill_s=ft, **{f"d_max_{v:g}mps_mm": 1e3 * largest_mixed_injector(r, -40 + C0, props, v)
                                                                 for v in (V_CRITICAL, *V_ONSET_RANGE)})


def margin_job(a):
    amb, p0, ft, m, h, guess = a
    r = required_fuel_temp(TANK, scenario(amb, p0, ft, limit_C=85.0 - m), get_props(), h_scale=h, guess_C=guess)
    return dict(amb_C=amb, P0_MPa=p0, fill_s=ft, margin_K=m, T_fuel_max_C=r["T_fuel_max_C"], status=r["status"], T_gas_max_C=r["T_gas_max_C"])


def checks(h):
    props = get_props()
    r = simulate(hy.tank(), hy.scenario_fig8a(), props=props, h_scale=h)
    rows = []
    for d, t, v in FIG11B:
        x, s = inlet_speed(r, -20.0 + C0, d / 1e3, props)
        rows.append(dict(check=f"Bourgeois Fig. 11(b), {d} mm at {t} s (m/s)", published=v, model=float(np.interp(t - 8.0, x, s))))
    # HyTransfer webinar 2016, slide 72: Q / d^2 >= 314 kg/s/m2 with Q the mass over 3 min; its 36 L example has Q = 8.5 g/s
    sc = FillScenario(T_amb=288.15, T_fuel=-20 + C0, P0=0.5e6, fill_time_s=180.0)
    e = simulate(hy.tank(), sc, props=props, h_scale=h)
    rows.append(dict(check="HyTransfer rule, 36 L, 3 min fill: largest injector (mm)", published=1e3 * np.sqrt(8.5e-3 / 314),
                     model=1e3 * largest_mixed_injector(e, -20 + C0, props)))
    # the six single-hole JRC fills of the 36 L tank: speed near the end against the measured hot spot
    six = []
    d = pd.read_csv(hy.DATA / "jrc_end_of_fill.csv")
    for f in (2, 8):
        q = simulate(hy.tank(), hy.scenario_jrc(f), props=props, h_scale=h)
        for x in d[(d.flow_gps == f) & ~d.injector.str.startswith("4x")].itertuples():
            t, s = inlet_speed(q, -20 + C0, float(x.injector.split()[0]) / 1e3, props)
            six.append(dict(injector=x.injector, flow_gps=f, speed_at_95pct_mps=float(np.interp(0.95 * t[-1], t, s)),
                            share_of_fill_below_5mps=float((s[1:] < V_CRITICAL).mean()), hot_spot_K=x.T_gas_max_C - x.T_gas_mean_C))
    return pd.DataFrame(rows), pd.DataFrame(six)


def main():
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    m = pd.read_csv(ROOT / "results" / "precooling_map.csv")
    ck, six = checks(h)
    six.to_csv(ROOT / "results" / "hot_spot_36L_fills.csv", index=False)
    ck.to_csv(ROOT / "results" / "hot_spot_checks.csv", index=False)
    pts = [(r.amb_C, r.P0_MPa, r.fill_s) for r in m.itertuples()]
    guess = [r.T_fuel_max_C if r.status == "ok" else None for r in m.itertuples()]
    with ProcessPoolExecutor(max_workers=max(1, min(7, (os.cpu_count() or 2) - 1))) as ex:
        inj = list(ex.map(injector_job, [(*p, r.T_fuel_max_C, h) for p, r in zip(pts, m.itertuples())], chunksize=4))
        nt = pd.DataFrame(ex.map(tank_count_job, [(n, f, h) for f in (180, 600) for n in (1, 2, 3, 4, 6, 8)]))
        mar = list(ex.map(margin_job, [(*p, k, h, None if g is None else g - 1.4 * k) for k in MARGINS_K for p, g in zip(pts, guess)], chunksize=4))
    im = pd.concat([m[["amb_C", "P0_MPa", "fill_s", "T_fuel_max_C", "status"]], pd.DataFrame(inj)], axis=1)
    im.to_csv(ROOT / "results" / "hot_spot_injector_map.csv", index=False)
    mc = pd.DataFrame(mar)
    assert (mc[mc.status == "ok"].T_gas_max_C - 85 + mc[mc.status == "ok"].margin_K).abs().max() < 0.05
    mc.to_csv(ROOT / "results" / "hot_spot_margin_cost.csv", index=False)

    pd.set_option("display.width", 200)
    nt.to_csv(ROOT / "results" / "hot_spot_tank_count.csv", index=False)
    print(ck.round(2).to_string(index=False))
    print(six.round(2).to_string(index=False))
    print(nt.round(2).to_string(index=False))
    print("Slowest moment (share of the fill): earliest", round(im.t_slowest_share.min(), 3), "| hottest moment: earliest",
          round(im.t_hottest_share.min(), 3), "| hottest at the end at", int((im.t_hottest_share > 0.99).sum()), "points")
    cols = [c for c in im if c.startswith("d_max")]
    print("Largest mixed injector (mm), minimum over all points:", im[cols].min().round(2).to_dict())
    print(im.groupby("fill_s")[cols].agg(["min", "max"]).round(1).to_string())
    for d in (3, 4, 5.4, 6, 10):
        print(f"{d} mm: points below the limit speed:", {c: int((im[c] < d).sum()) for c in cols})
    p = mc.pivot(index=["amb_C", "P0_MPa", "fill_s"], columns="margin_K", values="T_fuel_max_C")
    s = mc.pivot(index=["amb_C", "P0_MPa", "fill_s"], columns="margin_K", values="status")
    for k in MARGINS_K[1:]:
        both = (s[0.0] == "ok") & (s[k] == "ok")
        d = (p[k] - p[0.0])[both]
        print(f"margin {k:g} K: need pre-cooling {int((s[k] == 'ok').sum())} (was {int((s[0.0] == 'ok').sum())}), infeasible {int((s[k] == 'infeasible').sum())}; "
              f"fuel colder by mean {-d.mean():.1f}, {-d.max():.1f} to {-d.min():.1f} K; per K {-d.mean() / k:.2f}; coldest {p[k].min():.1f} C; below -40 C: {int((p[k] < -40).sum() - ((s[k] == 'none_needed') & (p[k] < -40)).sum())}")
    print(p.loc[(20, 2, 180)].round(1).to_dict())
    plot(im, mc)


def plot(im, mc):
    INK, INK2, GRID, SURF, BLUE, ORANGE, AQUA = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834", "#1baf7a"
    plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID,
                         "grid.color": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "font.size": 9.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "legend.frameon": False})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    ax = axes[0]
    ax.axhspan(*TYPICAL_MM, color=AQUA, alpha=0.25, lw=0, label="Typical injectors on the market (3-4 mm)")
    for p0, col in ((2, BLUE), (20, ORANGE)):
        g = im[im.P0_MPa == p0].groupby("fill_s")
        x = np.array(sorted(im.fill_s.unique())) / 60
        ax.fill_between(x, g["d_max_7mps_mm"].min(), g["d_max_4mps_mm"].max(), color=col, alpha=0.15, lw=0)
        ax.plot(x, g["d_max_5mps_mm"].median(), "o-", color=col, lw=2, label=f"Largest mixed injector, {p0} MPa start (band: onset at 4 to 7 m/s)")
    ax.set(xlabel="Fill time (min)", ylabel="Injector inner diameter (mm)", ylim=(0, None))
    ax.set_title("Which injectors keep the gas mixed", loc="left", fontweight="bold", color=INK)
    ax.legend(loc="upper right")
    ax = axes[1]
    for k, col in zip(MARGINS_K, (INK, BLUE, AQUA, ORANGE)):
        g = mc[(mc.P0_MPa == 2) & (mc.fill_s == 180) & (mc.margin_K == k)].sort_values("amb_C")
        ax.plot(g.amb_C, g.T_fuel_max_C, "o-", color=col, lw=2, label=f"{k:g} K margin" if k else "No margin (as in the map)")
    ax.plot([-40, 10], [-40, 10], ":", color=INK2, lw=1.2, label="Fuel at ambient temperature")
    ax.set(xlabel="Ambient temperature (C)", ylabel="Warmest allowed fuel temperature (C)")
    ax.set_title("What a hot-spot margin costs (3 min fill from 2 MPa)", loc="left", fontweight="bold", color=INK)
    ax.legend(loc="lower center")
    fig.savefig(ROOT / "figures" / "fig15_hot_spots.png", dpi=200)


if __name__ == "__main__":
    main()
