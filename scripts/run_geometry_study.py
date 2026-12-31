"""Phase 1 study: how tank surface-area-to-volume ratio affects fill temperature.

Fixed total on-board storage (default 125 L ~ 5 kg H2 at 70 MPa). Compare
  A) N identical tanks in parallel (same total volume), wall thickness scaled with diameter
  B) the same N sweep with wall thickness held fixed (isolates pure S/V from wall thermal mass)
  C) a single tank with varying length/diameter ratio

Every fill ends when the tank is full (h2fill.tank.complete_fill): 100 % state of charge, 85 C or 87.5 MPa, whichever comes first.

Outputs: results/geometry_study.csv and figures/*.png
Run:  python scripts/run_geometry_study.py [--backend auto|coolprop|abel-noble]
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import TankSpec, complete_fill, get_props, max_fuel_temp, simulate  # noqa: E402

C0 = 273.15
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

plt.rcParams.update(
    {
        "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
        "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.edgecolor": GRID, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "legend.frameon": False,
    }
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="auto")
    ap.add_argument("--total-volume-l", type=float, default=125.0)
    ap.add_argument("--lam", type=float, default=2.0, help="cylinder length / diameter for the N-tank sweep")
    ap.add_argument("--t-fuel-c", type=float, default=-40.0)
    ap.add_argument("--t-amb-c", type=float, default=20.0)
    ap.add_argument("--fill-time-s", type=float, default=180.0, help="time to reach 70 MPa; pressure then keeps rising until the tank is full")
    ap.add_argument("--h-scale", type=float, default=None, help="multiplier on the gas-wall convection correlation; default: value calibrated by scripts/validate_woodfield.py (results/validation_woodfield.csv), else 1.0 (UNCALIBRATED)")
    ap.add_argument("--tag", default="", help="suffix for output file names")
    args = ap.parse_args()

    props = get_props(args.backend)
    print("Property backend:", props.name)
    if args.h_scale is None:
        vf = ROOT / "results" / "validation_woodfield.csv"
        if vf.exists():
            args.h_scale = float(pd.read_csv(vf).h_scale.dropna().iloc[0])
            print(f"h_scale = {args.h_scale:.2f} (calibrated, from {vf.name})")
        else:
            args.h_scale = 1.0
            print("WARNING: h_scale = 1.0 is UNCALIBRATED; run scripts/validate_woodfield.py first")
    Vtot = args.total_volume_l / 1000.0
    sc = complete_fill(args.t_amb_c + C0, 2e6, args.fill_time_s, T_fuel=args.t_fuel_c + C0)

    ref_wall = TankSpec(Vtot, args.lam).comp_t  # thickness of the single-tank case
    rows, traces = [], {}

    def run(label, series, tank, n_tanks):
        r = simulate(tank, sc, props=props, h_scale=args.h_scale)
        tmax_fuel = max_fuel_temp(tank, sc, props=props, h_scale=args.h_scale)
        rows.append(
            dict(
                series=series, label=label, n_tanks=n_tanks, volume_l=tank.volume_m3 * 1e3, lam=tank.lam,
                D_m=tank.D, S_over_V=tank.s_over_v, comp_t_mm=tank.comp_t * 1e3,
                T_gas_max_C=r.T_gas_max - C0, SOC=r.soc, P_end_MPa=r.P[-1] / 1e6, t_end_s=r.t_fill_end, mdot_peak_total_gps=r.mdot_peak * n_tanks * 1e3,
                T_fuel_max_for_85C_C=tmax_fuel - C0,
            )
        )
        return r

    # A and B: N tanks in parallel
    for n in (1, 2, 3, 4, 6, 8):
        tA = TankSpec(Vtot / n, args.lam)
        rA = run(f"{n} tank(s)", "N tanks, wall thickness ~ D", tA, n)
        traces[n] = rA
        run(f"{n} tank(s)", f"N tanks, fixed {ref_wall*1e3:.0f} mm wall", TankSpec(Vtot / n, args.lam, comp_t_fixed=ref_wall), n)
    # C: L/D sweep for a single tank
    for lam in (0.5, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0):
        run(f"L/D {lam}", "1 tank, varying L/D", TankSpec(Vtot, lam), 1)

    df = pd.DataFrame(rows)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "figures").mkdir(exist_ok=True)
    df.to_csv(ROOT / "results" / f"geometry_study{args.tag}.csv", index=False)
    print(df.round(2).to_string(index=False))

    # Figure 1: gas temperature traces
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ramp = [BLUE, ORANGE, AQUA, "#e87ba4"]
    for (n, r), c in zip([(k, traces[k]) for k in (1, 2, 4, 8)], ramp):
        ax.plot(r.t, r.T_gas - C0, color=c, lw=2, label=f"{n} tank(s) x {Vtot/n*1e3:.0f} L")
    ax.axhline(85, color=INK2, lw=1, ls="--")
    ax.text(2, 86.5, "85 C limit (SAE J2601)", color=INK2, fontsize=9)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Bulk gas temperature (C)")
    ax.set_title(f"Same {args.total_volume_l:.0f} L of storage, split into more tanks, fills cooler")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"fig1_gas_temperature_traces{args.tag}.png", dpi=200)

    # Figure 2: peak T and max fuel T vs S/V
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    style = {
        "N tanks, wall thickness ~ D": (BLUE, "o"),
        f"N tanks, fixed {ref_wall*1e3:.0f} mm wall": (ORANGE, "s"),
        "1 tank, varying L/D": (AQUA, "^"),
    }
    for s, g in df.groupby("series"):
        g = g.sort_values("S_over_V")
        c, mk = style[s]
        axes[0].plot(g.S_over_V, g.T_gas_max_C, color=c, marker=mk, lw=2, ms=6, label=s)
        axes[1].plot(g.S_over_V, g.T_fuel_max_for_85C_C, color=c, marker=mk, lw=2, ms=6, label=s)
    axes[0].set_xlabel("Surface area / volume (1/m)")
    axes[1].set_xlabel("Surface area / volume (1/m)")
    axes[0].set_ylabel("Peak gas temperature (C)")
    axes[1].set_ylabel("Warmest fuel temperature meeting 85 C (C)")
    axes[0].set_title(f"Peak gas temperature, fuel at {args.t_fuel_c:.0f} C")
    axes[1].set_title("Pre-cooling needed to fill the tank completely")
    axes[0].legend(loc="upper right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"fig2_surface_to_volume_effect{args.tag}.png", dpi=200)
    print("Wrote figures and results to", ROOT)


if __name__ == "__main__":
    main()
