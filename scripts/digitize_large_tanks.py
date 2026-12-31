"""Read the measured histories of two large-tank experiments off the published figures (raster images). Neither PDF is included.

* Roy Chowdhury et al. 2026, 1544 L, 250 bar ferry tank: Figs. 16-20, accepted manuscript, https://www.osti.gov/servlets/purl/3365032
* Carrere et al. 2021 (ICHS), 531 L, 500 bar tank: Figs. 2-4, https://lbst.de/prhyde/ (conference paper of the PRHYDE project)

    pip install pymupdf ; python scripts/digitize_large_tanks.py ferry.pdf carrere.pdf
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf

OUT = Path(__file__).resolve().parents[1] / "data" / "large_tanks"
NAVY, ORANGE, GREY = (0, 0, 128), (255, 165, 0), (128, 128, 128)
# image number in the PDF; pixel columns of 0 and x1 min; pixel rows of 300 and 0 bar(g); (T, row) of two gridlines; end of the fill (min)
FERRY = {1: (104, (98, 689, 50), (24.5, 347), ((80, 429), (30, 666.5)), 42.7),
         2: (109, (83, 426, 40), (21, 261), ((80, 318), (10, 552)), 34.5),
         3: (114, (178, 860.5, 40), (40.5, 522.5), ((70, 722.5), (10, 1106)), 19.3),
         4: (119, (179, 861.5, 40), (35.5, 517.5), ((80, 653), (0, 1067)), 22.6),
         5: (124, (86, 426, 40), (21, 261), ((80, 316), (0, 538)), 43.0)}

# where each line is picked up: end pressure (bar g), starting gas and inlet temperature (C), all visible in the figure
START = {1: (300, 24.5, 23.5), 2: (299, 11.5, 14.5), 3: (147, 38.7, 34.3), 4: (192, 41, 36.5), 5: (299, 37, 27)}


def image(doc, xref):
    p = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(doc, xref))
    return np.frombuffer(p.samples, np.uint8).reshape(p.h, p.w, p.n)[:, :, :3].astype(int)


def trace(im, colour, col, rows, tol=60, half=1, pick=np.median):
    """Row of a coloured line at pixel column ``col``, or nan."""
    r0, r1 = rows
    c = int(round(col))
    near = np.abs(im[r0:r1, c - half:c + half + 1] - np.array(colour)).sum(axis=2) < tol
    ys = np.where(near.any(axis=1))[0]
    return np.nan if len(ys) == 0 else float(pick(ys)) + r0


def follow(im, colours, cols, start_row, rows):
    """Rows of one coloured line at pixel columns ``cols``, followed from ``start_row`` so that legends and other lines are ignored.
    Later colours are used only where the first is hidden."""
    reach = im.shape[0] / 130
    out, last, missed = [], float(start_row), 0
    for c in cols:
        for colour in colours:
            near = np.abs(im[rows[0]:rows[1], int(round(c))] - np.array(colour)).sum(axis=1) < 90
            ys = np.where(near)[0] + rows[0]
            groups = np.split(ys, np.where(np.diff(ys) > 1)[0] + 1) if len(ys) else []
            mid = [g.mean() for g in groups if np.abs(g - last).min() <= reach + min(missed, 2 * reach) and len(g) < 6 * reach]
            if mid:
                break
        if mid:
            last, missed = min(mid, key=lambda m: abs(m - last)), 0
            out.append(last)
        else:
            missed += 1
            out.append(np.nan)
    return np.array(out)


def ferry(path):
    doc, rows = pymupdf.open(path), []
    for exp, (xref, (x0, x1, m1), (p300, p0), ((Ta, ra), (Tb, rb)), end) in FERRY.items():
        im = image(doc, xref)
        row_T = lambda T: ra + (T - Ta) * (rb - ra) / (Tb - Ta)  # noqa: E731
        row_P = lambda P: p0 + P * (p300 - p0) / 300  # noqa: E731
        cols = np.arange(x0, x0 + end * (x1 - x0) / m1 + 0.5)
        t = (cols - x0) * m1 / (x1 - x0)
        P_end, T0, T_in0 = START[exp]
        P = follow(im, (NAVY, ORANGE, GREY), cols[::-1], row_P(P_end), (int(p300) - 8, int(p0) + 1))[::-1]
        Tg = follow(im, (NAVY,), cols, row_T(T0), (int(row_T(84)), int(row_T(5))))
        Ti = follow(im, (ORANGE,), cols, row_T(T_in0), (int(row_T(max(22, T_in0 + 4))), int(row_T(-6))))
        q = pd.DataFrame(dict(t=t, P=300 * (P - p0) / (p300 - p0), Tg=Ta + (Tg - ra) * (Tb - Ta) / (rb - ra), Ti=Ta + (Ti - ra) * (Tb - Ta) / (rb - ra)))
        print(f"experiment {exp}: share of columns traced", q.notna().mean().round(2).to_dict())
        q = q.interpolate(limit_direction="both").rolling(3, center=True, min_periods=1).median()
        q.P = np.minimum.accumulate(q.P.values[::-1])[::-1]  # pressure only rises; removes a start-up artefact of up to 4 bar
        for m in np.unique(np.r_[np.arange(0, end, 1.0), end]):
            rows.append(dict(experiment=exp, t_min=m, P_barg=np.interp(m, t, q.P), T_inlet_C=np.interp(m, t, q.Ti), T_gas_mean_C=np.interp(m, t, q.Tg)))
    return pd.DataFrame(rows)


def carrere(path):
    doc = pymupdf.open(path)
    im = image(doc, 15)  # Fig. 3: inlet temperature, right axis
    red = lambda x: trace(im, (255, 0, 0), x, (95, 598), tol=120)  # noqa: E731
    t = np.unique(np.r_[0, 50, 100, 150, 200, 300, 400, 500, 750, np.arange(1000, 6001, 250), 6150]).astype(float)
    inlet = [30 - 40 * (np.nanmean([red(131.5 + (q + s) * 0.18945) for s in (-60, -30, 0, 30, 60) if 0 <= q + s < 6190] if q > 600
                                   else [red(max(133.5, 131.5 + q * 0.18945))]) - 109) / (515 - 109) for q in t]
    im2 = image(doc, 14)  # Fig. 2: the five gas sensors (black band)
    gas = [60 - 40 * (trace(im2, (0, 0, 0), max(144.0, 141.5 + q * 0.19142), (88, 549), tol=90, pick=lambda y: (y[0] + y[-1]) / 2) - 85) / 466.5 for q in t]
    im3 = image(doc, 22)  # Fig. 4: mean of 30 sensors at the liner/composite interface, to 4000 s
    itf = [55 - 30 * (np.nan if q > 3990 else trace(im3, (0, 0, 0), max(113.0, 110 + q * 0.358), (260 if q > 60 else 660, 783), tol=150, pick=np.max) - 36.5) / 749.5 if q < 1650 else
           55 - 30 * ((np.nan if q > 3990 else trace(im3, (0, 0, 0), 110 + q * 0.358, (255, 470), tol=150)) - 36.5) / 749.5 for q in t]
    return pd.DataFrame(dict(t_s=t, T_inlet_C=inlet, T_gas_mean_C=gas, T_interface_mean_C=itf))


def main():
    a, b = ferry(sys.argv[1]), carrere(sys.argv[2])
    OUT.mkdir(exist_ok=True)
    a.round(2).to_csv(OUT / "ferry_1544L_fills.csv", index=False)
    b.round(2).to_csv(OUT / "carrere_531L_fill.csv", index=False)
    print(a[a.t_min.isin([0, 1, 2, 3, 5, 10, 15, 20, 30, 40]) | (a.t_min % 1 > 0) | (a.t_min == 43)].round(1).to_string(index=False))
    print(b.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
