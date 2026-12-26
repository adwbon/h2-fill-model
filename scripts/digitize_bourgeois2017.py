"""Extract the Type 4 (36/37 L) curves of Bourgeois et al. 2017, Fig. 8(a), from the paper's vector artwork.

T. Bourgeois et al., "Optimization of hydrogen vehicle refuelling requirements", Int. J. Hydrogen Energy 42 (2017)
13789-13809, doi:10.1016/j.ijhydene.2017.01.165. The PDF is not redistributed; supply your own copy.

Output: data/hytransfer_36L/bourgeois_fig8a.csv
Run:  python scripts/digitize_bourgeois2017.py <paper.pdf>     (needs pymupdf)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PAGE = 13  # 13802 in the journal
BOX = (325, 60, 545, 255)  # Fig. 8(a), points
# (colour, dashed) of each curve, from the legend
CURVES = {"T_gas_C": ((0.05, 0.53, 0.71), True), "T_interface_C": ((0.96, 0.50, 0.12), True), "T_outer_C": ((0.48, 0.76, 0.39), True),
          "authors_T_gas_C": ((0.10, 0.59, 0.79), False), "authors_T_liner_C": ((0.0, 0.70, 0.76), False),
          "authors_T_interface_C": ((0.97, 0.55, 0.25), False)}


def points(path):
    out = []
    for it in path["items"]:
        if it[0] == "l":
            out += [it[1], it[2]]
        elif it[0] == "c":
            out += [it[1], it[4]]
    return [(p.x, p.y) for p in out]


def main(pdf):
    page = pymupdf.open(pdf)[PAGE]
    paths = [d for d in page.get_drawings() if BOX[0] <= d["rect"].x0 and d["rect"].x1 <= BOX[2] and BOX[1] <= d["rect"].y0 and d["rect"].y1 <= BOX[3]]
    # axis calibration from the tick labels' gridlines: ten horizontal lines 20..110 C, six vertical ticks 0..250 s
    segs = [(a, b) for d in paths for it in d["items"] if it[0] == "l" for a, b in [(it[1], it[2])]]
    ys = sorted({round(a.y, 1) for a, b in segs if abs(a.y - b.y) < 0.05 and abs(a.x - b.x) > 150})
    xs = sorted({round(a.x, 1) for a, b in segs if abs(a.x - b.x) < 0.05 and 1 < abs(a.y - b.y) < 6 and max(a.y, b.y) > ys[-1]})
    print("gridlines y:", ys, "\nticks x:", xs)
    assert len(ys) == 10 and len(xs) == 6, "axis calibration failed"
    fy = np.polyfit(ys, np.arange(110, 10, -10), 1)
    fx = np.polyfit(xs, np.arange(0, 300, 50), 1)
    print("calibration residuals (C, s):", np.abs(np.polyval(fy, ys) - np.arange(110, 10, -10)).max(), np.abs(np.polyval(fx, xs) - np.arange(0, 300, 50)).max())
    t = np.arange(0.0, 208.0, 2.0)
    out = pd.DataFrame({"t_s": t})
    for name, (col, dashed) in CURVES.items():
        pts = [p for d in paths if len(d["items"]) > 100 and d.get("color") and np.allclose(d["color"], col, atol=0.012)
               and (len((d.get("dashes") or "").split()) > 3) == dashed for p in points(d)]
        a = np.array(sorted(set(pts)))
        x, i = np.unique(np.polyval(fx, a[:, 0]), return_index=True)
        out[name] = np.interp(t, x, np.polyval(fy, a[i, 1]), left=np.nan, right=np.nan)
        print(name, len(a), "points", round(x[0], 1), "to", round(x[-1], 1), "s")
    out.round(2).to_csv(ROOT / "data" / "hytransfer_36L" / "bourgeois_fig8a.csv", index=False)
    print(out.iloc[::8].round(1).to_string())


if __name__ == "__main__":
    main(sys.argv[1])
