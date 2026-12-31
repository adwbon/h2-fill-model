"""The model reads too cold on the largest tanks. Is that because they are large, or because they were filled slowly?

Nothing is tuned. The test is to change one and hold the other:

1. Same tank, different fill time. The 531 L tank in 28 and in 103 minutes; the 1544 L tank in 35, 43 and 89 minutes.
2. Could the sensors be at fault? After one fill the 1544 L tank was left closed for three hours. Its mass is fixed, so the density from the
   measured pressure and mean temperature must not change.
3. A smaller tank filled slowly: the 244 L tank in 6 to 27 minutes. Weaker, because the inlet history, the ambient temperature and the mean gas
   temperature are not published for these fills. The mean lies between the valve sensor and the hottest sensor.

4. How far apart the correlations are on the trailer vessels, as a guide to how large the error could be there.

Outputs: results/size_or_time.csv, size_or_time_hold.csv, size_or_time_244L.csv, size_or_time_trailers.csv, size_or_time_interface.csv,
         size_or_time_slow_fill.csv,
         figures/fig20_size_or_time.png
Run:  python scripts/size_or_time.py   (after large_tank_study.py and validate_tank_types.py; a few seconds)
"""
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import FillScenario, complete_fill_at_flow, get_props, large, simulate  # noqa: E402
from h2fill.interface import calibration  # noqa: E402

C0 = 273.15
H, _, _ = calibration()
USUAL, LARGE = "usual calibration", "large-tank correlation"


def collect():
    """Every fill of 244 L or more with a published history, from the two validation scripts."""
    a = pd.read_csv(ROOT / "results" / "large_tank_validation.csv").rename(columns={"convection": "case"})
    a["volume_L"], a["type"] = a.fill.str.extract(r"(\d+)")[0].astype(int), 4
    b = pd.read_csv(ROOT / "results" / "tank_type_validation.csv").query("tank != '350 L'").copy()
    b["volume_L"], b["fill_min"], b["fill"] = b.tank.str.extract(r"(\d+)")[0].astype(int), b.fill_s / 60.0, b.tank + ", fill " + b.fill.astype(str)
    cols = ["fill", "volume_L", "type", "fill_min", "case", "T_end_measured_C", "T_end_model_C", "err_end_K", "err_mean_K"]
    return pd.concat([b[cols], a[cols]]).sort_values(["case", "volume_L", "fill_min"], ignore_index=True)


def hold(p):
    d = pd.read_csv(large.DATA / "ferry_1544L_hold.csv").query("t_min >= 44").reset_index(drop=True)
    rho = np.array([p.rho_PT(P * 1e5 + 101325, T + C0) for P, T in zip(d.P_barg, d.T_gas_mean_C)])
    d["density_kg_m3"], d["relative_to_end"] = rho, rho / rho[-1]
    # how much too hot the sensors read, if the density at the end of the hold is right
    d["T_sensors_too_hot_K"] = d.T_gas_mean_C + C0 - np.array([_T(p, P * 1e5 + 101325, rho[-1]) for P in d.P_barg])
    return d


def _T(p, P, rho):
    from scipy.optimize import brentq
    return brentq(lambda T: p.P(T, rho) - P, 200, 450)


def tank_244(p):
    """Constant pressure rise, -40 C supply. The inlet cools as measured in fill 14, the fastest, then stays there; 5 C warmer or at -40 C
    throughout, and a start at 5 or 25 C instead of 15 C, bound the unknowns."""
    ti, Ti = large.zbt_fill("244L_type4", 14)[0].T_fuel
    history = np.append(ti, 1e5), np.append(Ti, Ti[-3:].mean())
    cases = {"nominal": (history, 15.0), "inlet 5 C warmer": ((history[0], history[1] + 5.0), 15.0), "inlet -40 C throughout": (233.15, 15.0), "start at 5 C": (history, 5.0),
             "start at 25 C": (history, 25.0)}
    rows = []
    for r in pd.read_csv(large.DATA / "zbt_244L_constant_ramp.csv").itertuples():
        for name, (Tf, T0) in cases.items():
            s = simulate(large.tank_244(), FillScenario(T_amb=T0 + C0, T_fuel=Tf, P0=2.1e6, P_final=r.P_end_MPa * 1e6, fill_time_s=r.fill_min * 60.0), props=p, h_scale=H)
            T = s.T_gas_max - C0
            rows.append(dict(test=r.test, fill_min=r.fill_min, case=name, T_valve_sensor_C=r.T_valve_sensor_C, T_hottest_sensor_C=r.T_hottest_sensor_C, T_model_C=T,
                             err_if_mean_is_hottest_K=T - r.T_hottest_sensor_C, err_if_mean_is_valve_K=T - r.T_valve_sensor_C))
    return pd.DataFrame(rows)


def interface(p):
    """Between liner and composite at the end of the fast 531 L fills, where too much heat transfer would show as too hot."""
    rows = []
    for fill, measured in pd.read_csv(large.DATA / "hytransfer_531L_interface.csv").itertuples(index=False):
        r = simulate(large.tank_531(), large.fast_fill_531(fill)[0], props=p, h_scale=H)
        rows.append(dict(fill="531 L, fill " + {"A": "2", "B": "3"}[fill], T_interface_measured_C=measured, T_interface_model_C=r.T_interface[-1] - C0, err_interface_K=r.T_interface[-1] - C0 - measured))
    return pd.DataFrame(rows)


def slow_fill(p):
    """The 89-minute fill, and a usual 43-minute one, with the heat loss outside halved or raised by half. For the slow one also the ambient
    temperature given in the report's table (3.9 C) instead of the steady 7 C in its figure."""
    rows = []
    for n in (10, 7):
        for name, h, amb in (("nominal", 8.0, None), ("outside 4 W/m2K", 4.0, None), ("outside 12 W/m2K", 12.0, None), ("ambient 3.9 C", 8.0, 3.9)):
            if amb is None or n == 10:
                sc, d = large.ferry_fill(n, h)
                sc = sc if amb is None else replace(sc, T_amb=amb + C0)
                r = simulate(large.FERRY.tank(), sc, props=p, h_scale=H)
                rows.append(dict(fill=f"1544 L, fill {n}", fill_min=d.t_min.iloc[-1], case=name, err_end_K=float(np.interp(d.t_min.iloc[-1] * 60, r.t, r.T_gas)) - C0 - d.T_gas_mean_C.iloc[-1]))
    return pd.DataFrame(rows)


def trailers(p):
    """Peak gas temperature of a complete fill at constant flow, with no temperature limit, in open air."""
    conv = {"usual": dict(h_scale=H), "large_tank": dict(h_model="large_tank", d_inj=0.005), "no_injector": dict(h_model="large_tank", d_inj=1e3)}
    rows = []
    for v in large.TRAILER:
        for amb in (20.0, 40.0):
            for hours in (0.7, 4.0):
                m = v.volume_m3 * (p.rho_PT(v.p_nwp, 288.15) - p.rho_PT(2e6, amb + C0))
                sc = complete_fill_at_flow(amb + C0, 2e6, m / hours / 3600.0, T_limit=500.0, p_nwp=v.p_nwp, T_fuel=amb + C0)
                T = {k: simulate(v.tank(), sc, props=p, **kw).T_gas_max - C0 for k, kw in conv.items()}
                rows.append(dict(vessel=v.name, amb_C=amb, hours=hours, **{f"T_{k}_C": x for k, x in T.items()}, large_tank_minus_usual_K=T["large_tank"] - T["usual"],
                                 no_injector_minus_usual_K=T["no_injector"] - T["usual"]))
    return pd.DataFrame(rows)


INK, INK2, GRID, SURF, BLUE, ORANGE, AQUA = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": GRID, "grid.color": GRID, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left"})


def plot(d, s):
    u = d[d.case == USUAL]
    fig, ax = plt.subplots(figsize=(8.6, 4.8), layout="constrained")
    ax.axhline(0, color=INK2, lw=1)
    groups = (((244, 322), "244 and 322 L", ORANGE, "o"), ((531,), "531 L", BLUE, "s"), ((1544,), "1,544 L", AQUA, "D"))
    for vol, name, col, mk in groups:
        q = u[u.volume_L.isin(vol)]
        ax.plot(q.fill_min, q.err_end_K, mk, color=col, ms=9, mec=SURF, mew=1.5, label=name)
    for n in (10, 7):  # how far the unknown heat loss outside could move the result
        q = s[(s.fill == f"1544 L, fill {n}") & s.case.str.startswith("outside")]
        ax.plot(q.fill_min, q.err_end_K, color=AQUA, lw=1.5, alpha=0.6, zorder=1)
    ax.annotate("bars: heat loss outside\nhalved or raised by half", (89, -4.9), xytext=(0, -26), textcoords="offset points", ha="center", fontsize=9, color=INK2)
    q = u[u.volume_L == 531]
    ax.plot([q.fill_min.min(), q.fill_min.max()], [q[q.fill_min < 60].err_end_K.mean(), q[q.fill_min > 60].err_end_K.mean()], color=BLUE, lw=1.5, ls=":", zorder=1)
    ax.set(xscale="log", xlabel="Fill time (minutes, log scale)", ylabel="Model minus measured, end of fill (C)", ylim=(-8, 3), xlim=(2, 130),
           title="Slower fills of the same tank do not read colder. Both large tanks read cold.")
    for x, y, text in ((19.3, -4.9, "hot days,\nstopped early"), (37.8, -6.9, "gas started\ncolder than the air")):
        ax.annotate(text, (x, y), xytext=(-12, -4) if x < 20 else (0, -20), textcoords="offset points", ha="right" if x < 20 else "center", fontsize=9, color=INK2)
    ax.set_xticks([2.5, 5, 10, 20, 40, 100], ["2.5", "5", "10", "20", "40", "100"])
    ax.minorticks_off()
    ax.legend(loc="lower left", title="Tank size", alignment="left")
    fig.savefig(ROOT / "figures" / "fig20_size_or_time.png", dpi=200)
    plt.close(fig)


def main():
    p = get_props()
    d, h, z, v, f, s = collect(), hold(p), tank_244(p), trailers(p), interface(p), slow_fill(p)
    for n, x in (("size_or_time", d), ("size_or_time_hold", h), ("size_or_time_244L", z), ("size_or_time_trailers", v), ("size_or_time_interface", f), ("size_or_time_slow_fill", s)):
        x.to_csv(ROOT / "results" / f"{n}.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(d[d.case == USUAL].drop(columns="case").round(1).to_string(index=False))
    print(d[d.case == LARGE][["fill", "fill_min", "err_end_K"]].round(1).T.to_string())
    print(h.round(4).to_string(index=False))
    print(z.pivot_table(index="case", columns="fill_min", values=["err_if_mean_is_hottest_K", "err_if_mean_is_valve_K"], sort=False).round(1).to_string())
    print(v.round(1).to_string(index=False))
    print(f.round(1).to_string(index=False))
    print(s.round(1).to_string(index=False))
    plot(d, s)


if __name__ == "__main__":
    main()
