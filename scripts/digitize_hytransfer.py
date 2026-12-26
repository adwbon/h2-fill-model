"""Trace the measured mean gas temperature of the Air Liquide 36 L fill from Xie et al. 2024, Int. J. Hydrogen Energy 70, 715,
Fig. 10 (top and middle panels plot the same experiment; raster image). The PDF is not included; it is in Ulster
University's repository.

    pip install pymupdf ; python scripts/digitize_hytransfer.py xie2024.pdf
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf

PANELS = {"T_gas_C": (28, 409), "T_check_C": (453, 834)}  # pixel rows of the 75 C and 30 C gridlines at zoom 3
X0, X600 = 115.0, 729.0  # pixel columns of 0 and 600 s
OUT = Path(__file__).resolve().parents[1] / "data" / "hytransfer_36L" / "airliquide_temperature.csv"


def main():
    page = pymupdf.open(sys.argv[1])[11]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=pymupdf.Rect(35, 50, 295, 505))
    im = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]
    black = im.max(axis=2) < 75
    out = {"t_s": np.r_[50, np.arange(100, 601, 50), 615].astype(float)}
    for name, (y75, y30) in PANELS.items():
        vals = []
        for t in out["t_s"]:
            x = int(round(X0 + t * (X600 - X0) / 600))
            ys = [np.median(q) for q in (np.where(black[y75 + 20:y75 + 182, c])[0] for c in range(x - 3, x + 4)) if len(q) >= 3]
            vals.append(75 - 45 * (np.median(ys) + 20) / (y30 - y75) if ys else np.nan)
        out[name] = np.round(vals, 2)
    df = pd.DataFrame(out)
    df.to_csv(OUT, index=False)
    print(df.to_string(index=False), "\nmax difference between panels:", (df.T_gas_C - df.T_check_C).abs().max())


if __name__ == "__main__":
    main()
