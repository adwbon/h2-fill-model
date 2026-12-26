"""Extract the curves of Bourgeois et al. 2017, Fig. 8, from the paper's vector artwork: (a) Type 4, 37 L; (b) Type 3, 40 L.

T. Bourgeois et al., "Optimization of hydrogen vehicle refuelling requirements", Int. J. Hydrogen Energy 42 (2017)
13789-13809, doi:10.1016/j.ijhydene.2017.01.165. The PDF is not redistributed; supply your own copy.

Outputs: data/hytransfer_36L/bourgeois_fig8a.csv, data/hytransfer_40L_type3/bourgeois_fig8b.csv
Run:  python scripts/digitize_bourgeois2017.py <paper.pdf>     (needs pymupdf)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PAGE = 13  # 13802 in the journal
# (colour, dashed) of each curve, from the legend
CURVES_A = {"T_gas_C": ((0.05, 0.53, 0.71), True), "T_interface_C": ((0.96, 0.50, 0.12), True), "T_outer_C": ((0.48, 0.76, 0.39), True),
          "authors_T_gas_C": ((0.10, 0.59, 0.79), False), "authors_T_liner_C": ((0.0, 0.70, 0.76), False),
          "authors_T_interface_C": ((0.97, 0.55, 0.25), False)}

CURVES_B = {"T_gas_C": ((0.10, 0.59, 0.79), True), "T_interface_C": ((0.97, 0.58, 0.28), True), "T_outer_C": ((0.59, 0.78, 0.45), True),
            "authors_T_gas_C": ((0.05, 0.53, 0.71), False), "authors_T_interface_C": ((0.97, 0.55, 0.25), False)}
# panel: (box in points, temperature at the top gridline, last time s, curves, output)
PANELS = {"a": ((325, 60, 545, 255), 110, 208.0, CURVES_A, "hytransfer_36L/bourgeois_fig8a.csv"),
          "b": ((325, 262, 545, 440), 100, 235.0, CURVES_B, "hytransfer_40L_type3/bourgeois_fig8b.csv")}


def points(path):
    out = []
    for it in path["items"]:
        if it[0] == "l":
            out += [it[1], it[2]]
        elif it[0] == "c":
            out += [it[1], it[4]]
    return [(p.x, p.y) for p in out]


def extract(page, BOX, top, t_last, CURVES, output):
    paths = [d for d in page.get_drawings() if BOX[0] <= d["rect"].x0 and d["rect"].x1 <= BOX[2] and BOX[1] <= d["rect"].y0 and d["rect"].y1 <= BOX[3]]
    # axis calibration from the tick labels' gridlines: ten horizontal lines 10 C apart, six vertical ticks 0..250 s
    segs = [(a, b) for d in paths for it in d["items"] if it[0] == "l" for a, b in [(it[1], it[2])]]
    ys = sorted({round(a.y, 1) for a, b in segs if abs(a.y - b.y) < 0.05 and abs(a.x - b.x) > 150})
    xs = sorted({round(a.x, 1) for a, b in segs if abs(a.x - b.x) < 0.05 and 1 < abs(a.y - b.y) < 6 and max(a.y, b.y) > ys[-1]})
    print("gridlines y:", ys, "\nticks x:", xs)
    assert len(ys) == 10 and len(xs) == 6, "axis calibration failed"
    fy = np.polyfit(ys, np.arange(top, top - 100, -10), 1)
    fx = np.polyfit(xs, np.arange(0, 300, 50), 1)
    print("calibration residuals (C, s):", np.abs(np.polyval(fy, ys) - np.arange(top, top - 100, -10)).max(), np.abs(np.polyval(fx, xs) - np.arange(0, 300, 50)).max())
    t = np.arange(0.0, t_last, 2.0)
    out = pd.DataFrame({"t_s": t})
    for name, (col, dashed) in CURVES.items():
        pts = [p for d in paths if len(d["items"]) > 40 and d.get("color") and np.allclose(d["color"], col, atol=0.012)
               and (len((d.get("dashes") or "").split()) > 3) == dashed for p in points(d)]
        a = np.array(sorted(set(pts)))
        x, i = np.unique(np.polyval(fx, a[:, 0]), return_index=True)
        out[name] = np.interp(t, x, np.polyval(fy, a[i, 1]), left=np.nan, right=np.nan)
        print(name, len(a), "points", round(x[0], 1), "to", round(x[-1], 1), "s")
    out.round(2).to_csv(ROOT / "data" / output, index=False)
    print(out.iloc[::8].round(1).to_string())



def main(pdf):
    page = pymupdf.open(pdf)[PAGE]
    for p in PANELS.values():
        extract(page, *p)


if __name__ == "__main__":
    main(sys.argv[1])
