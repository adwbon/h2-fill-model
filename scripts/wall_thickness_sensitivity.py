"""How much do liner and composite thickness matter? Compares the model's generic wall (4 mm liner, composite 0.1 D) with
published Type IV dimensions (data/type_iv_dimensions.csv), at the Phase 2 baseline and for one of the small tanks of
the geometry study.

Output: results/wall_thickness_sensitivity.csv
Run:  python scripts/wall_thickness_sensitivity.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import FillScenario, TankSpec, get_props  # noqa: E402
from h2fill.precool import required_fuel_temp  # noqa: E402


def main():
    props = get_props()
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    d = pd.read_csv(ROOT / "data" / "type_iv_dimensions.csv")
    d["composite_over_D"] = d.composite_mm / d.inner_diameter_mm
    print(d.drop(columns="source").round(3).to_string(index=False))
    lo, hi = d.composite_over_D.min(), d.composite_over_D.max()
    walls = [("generic (4 mm, 0.1 D)", 4.0, 0.10), ("DOE/Argonne reference", 5.0, 37.4 / 391),
             ("thinnest liner", d.liner_mm.min(), 0.10), ("thickest liner", d.liner_mm.max(), 0.10),
             ("thinnest composite", 4.0, lo), ("thickest composite", 4.0, hi)]
    rows = []
    for vol in (125.0, 15.625):
        for amb, ft in ((20, 120), (20, 180), (20, 600), (40, 180), (40, 600)):
            sc = FillScenario(T_amb=amb + 273.15, fill_time_s=float(ft))
            vals = {n: required_fuel_temp(TankSpec(vol / 1e3, 2.0, liner_t=lt / 1e3, comp_t_over_D=c), sc, props, h)
                    for n, lt, c in walls}
            base = vals[walls[0][0]]["T_fuel_max_C"]
            rows += [dict(volume_L=vol, amb_C=amb, fill_s=ft, wall=n, T_fuel_max_C=v["T_fuel_max_C"], status=v["status"],
                          change_K=v["T_fuel_max_C"] - base) for n, v in vals.items()]
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "wall_thickness_sensitivity.csv", index=False)
    print(df.pivot_table(index=["volume_L", "amb_C", "fill_s"], columns="wall", values="change_K", sort=False).round(2).to_string())


if __name__ == "__main__":
    main()
