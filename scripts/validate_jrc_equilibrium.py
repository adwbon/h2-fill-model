"""Blind check against ten JRC fills of the 29 L Type IV tank that started from thermal equilibrium
(de Miguel et al. 2016, Table 3). Nothing is fitted; h_scale comes from scripts/validate_woodfield.py.

Output: results/validation_jrc_equilibrium.csv
Run:  python scripts/validate_jrc_equilibrium.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from h2fill import get_props, jrc  # noqa: E402


def main():
    props = get_props()
    h = float(pd.read_csv(ROOT / "results" / "validation_woodfield.csv").h_scale.dropna().iloc[0])
    b = pd.read_csv(ROOT / "results" / "h_scale_band.csv").iloc[0]
    runs = [(s, s, h, False) for s in jrc.PROPERTY_SETS] + [
        ("primary, Fill A pressure shape", jrc.PRIMARY_SET, h, True),
        ("primary, h_scale band low", jrc.PRIMARY_SET, float(b.h_lo), False),
        ("primary, h_scale band high", jrc.PRIMARY_SET, float(b.h_hi), False)]
    rows = []
    for name, pset, hs, shape in runs:
        for row in jrc.load_equilibrium().itertuples(index=False):
            m = jrc.predict(jrc.tank(pset), jrc.scenario_equilibrium(row, shape), props, hs)
            rows.append(dict(variant=name, **row._asdict(), model_T_final_C=m["T_final_C"],
                             err_T_final_K=m["T_final_C"] - row.T_final_C, err_SoC_pct=m["SoC_pct"] - row.SoC_pct))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "validation_jrc_equilibrium.csv", index=False)
    print(df.pivot_table(index=["fill_time_s", "T_delivery_C", "T_initial_C", "T_final_C"], columns="variant",
                         values="err_T_final_K", sort=False).round(1).to_string())
    print(df.groupby("variant", sort=False).err_T_final_K.agg(["mean", "min", "max"]).round(1).to_string())
    print("SoC error, primary:", df[df.variant == jrc.PRIMARY_SET].err_SoC_pct.agg(["min", "max"]).round(1).tolist())


if __name__ == "__main__":
    main()
