"""Read more fills of the 1544 L and 531 L tanks off published figures (raster images). Neither PDF is included.

* Marine Hydrogen Demonstration, final report to DOE, DE-EE0009251 (2025), Figs. 8.21-8.27: the ferry tank, tests 5-11;
  Fig. 8.20: the tank left closed after test 3.
  https://www.osti.gov/servlets/purl/3375699
* R. Gonin et al., ICHS 2023, paper 231, Fig. 6, right and lower left: the 531 L tank at about 8 g/s with a 3 mm injector.
  https://hysafe.info/uploads/papers/2023/231.pdf

Tests 6 and 10 are experiments 2 and 1 in digitize_large_tanks.py, read here from another copy of the figure as a check.

    pip install pymupdf ; python scripts/digitize_large_tanks_2.py marine.pdf 231.pdf
"""
import sys

import numpy as np
import pandas as pd
import pymupdf
from digitize_large_tanks import GREY, NAVY, ORANGE, OUT, follow, image

# image number in the PDF; pixel columns of 0 and x1 min; (T, row) of two gridlines; end of the fill (min); end pressure (bar g), starting gas and
# inlet temperature (C), to pick the lines up. Pressure rows are the same in all of them: 21 is 300 bar g, 261 is 0.
MARINE = {5: (506, (83, 426, 40), ((70, 344), (10, 563)), 42.5, (297, 20.5, 17)), 6: (513, (83, 426, 40), ((80, 318), (10, 552)), 34.6, (299, 11.4, 14.5)),
          7: (520, (83, 426, 40), ((80, 320), (20, 540)), 42.9, (300, 23.5, 21.5)), 8: (527, (72, 423, 40), ((80, 316), (20, 533)), 42.4, (299, 22.8, 21)),
          9: (534, (72, 423, 40), ((70, 319), (10, 529)), 41.5, (291, 4.7, 6.5)), 10: (541, (72, 423, 40), ((80, 322), (20, 534)), 42.8, (300, 24.5, 24)),
          11: (548, (74, 424, 80), ((50, 329), (0, 563)), 89.1, (275, 3.0, 3.7))}
P300, P0 = 21, 261
# image number; column of 0 s and pixels per second; rows of 40 and 0 (C or MPa); last time read (s)
HYT = {"A": (56, (88.5, 0.318), (180, 285.3), 1655), "B": (57, (88.0, 0.320), (178, 282.3), 1630)}
# All lines are red and some cross, so each is searched only near a rough path given by eye: (time s, value) and the half-width searched
PATH = {"A": dict(P=([(0, 2.6), (250, 8.8), (400, 13.3), (500, 16), (1000, 29.5), (1500, 43.2), (1655, 46.5)], 1.2),
                  Ti=([(0, 19.5), (35, 19), (60, 5), (80, -8), (125, -19), (165, -23), (250, -25.5), (500, -27), (700, -29), (1600, -29), (1655, -26)], 3),
                  Tg=([(0, 19.5), (25, 22), (50, 29), (80, 36), (125, 40.5), (200, 43.5), (300, 46), (400, 46), (500, 47), (750, 48.5), (1000, 50.5), (1250, 52), (1500, 53.5), (1655, 53.7)], 3.5)),
        "B": dict(P=([(0, 2.4), (80, 4), (160, 5.9), (500, 15.7), (1000, 29.6), (1630, 46.7)], 1.2),
                  Ti=([(0, 13), (45, 12.5), (80, -4), (110, -16), (160, -26), (200, -29), (245, -29.5), (500, -28.5), (1000, -28), (1450, -25.5), (1630, -26.5)], 3),
                  Tg=([(0, 13), (25, 15), (50, 23), (80, 30), (125, 34.5), (200, 37), (300, 39), (500, 41), (750, 43.5), (1000, 45.7), (1250, 47.8), (1630, 50.3)], 3.5))}


def marine(path):
    doc, rows = pymupdf.open(path), []
    for test, (xref, (x0, x1, m1), ((Ta, ra), (Tb, rb)), end, (P_end, T0, Ti0)) in MARINE.items():
        im = image(doc, xref)
        row_T = lambda T: ra + (T - Ta) * (rb - ra) / (Tb - Ta)  # noqa: E731
        row_P = lambda P: P0 + P * (P300 - P0) / 300  # noqa: E731
        cols = np.arange(x0, x0 + end * (x1 - x0) / m1 + 0.5)
        t = (cols - x0) * m1 / (x1 - x0)
        P = follow(im, (NAVY, ORANGE, GREY), cols[::-1], row_P(P_end), (P300 - 8, P0 + 1))[::-1]
        Tg = follow(im, (NAVY,), cols, row_T(T0), (314, 562))
        Ti = follow(im, (ORANGE,), cols, row_T(Ti0), (int(row_T(Ti0 + 9)), 562))
        q = pd.DataFrame(dict(t=t, P=300 * (P - P0) / (P300 - P0), Tg=Ta + (Tg - ra) * (Tb - Ta) / (rb - ra), Ti=Ta + (Ti - ra) * (Tb - Ta) / (rb - ra)))
        print(f"test {test}: share of columns traced", q.notna().mean().round(2).to_dict())
        q = q.interpolate(limit_direction="both").rolling(3, center=True, min_periods=1).median()
        q.P = np.minimum.accumulate(q.P.values[::-1])[::-1]
        for m in np.unique(np.r_[np.arange(0, end, 1.0 if end < 60 else 2.0), end]):
            rows.append(dict(test=test, t_min=m, P_barg=np.interp(m, t, q.P), T_inlet_C=np.interp(m, t, q.Ti), T_gas_mean_C=np.interp(m, t, q.Tg)))
    return pd.DataFrame(rows)


def hold(path):
    """Fig. 8.20: the closed ferry tank for three hours after test 3 (experiment 5). The mass is fixed, which checks the mean temperature."""
    im = image(pymupdf.open(path), 499)
    t = np.array([42.0, 44, 50, 60, 80, 100, 125, 150, 175, 200, 225])
    cols = np.arange(86 + 42 * 1.2, 86 + 229 * 1.2)
    P = follow(im, (NAVY,), cols, 23, (13, 200))
    Tg = follow(im, (NAVY,), cols, 328, (314, 500))
    m = (cols - 86) / 1.2
    return pd.DataFrame(dict(t_min=t, P_barg=np.interp(t, m, 300 * (P - P0) / (P300 - P0)), T_gas_mean_C=np.interp(t, m, 80 - 100 * (Tg - 317) / (540 - 317))))


def hytransfer(path):
    """All lines are red. Gas: middle of the band of minimum, mean and maximum, which lie on top of each other in these two fills."""
    doc, rows = pymupdf.open(path), []
    for fill, (xref, (x0, per_s), (r40, r0), end) in HYT.items():
        im = image(doc, xref)
        val = lambda r: 40.0 * (r - r0) / (r40 - r0)  # noqa: E731
        red = (im[:, :, 0] > 190) & (im[:, :, 1] < 110) & (im[:, :, 2] < 110)

        cols = np.arange(int(np.ceil(x0)), int(x0 + end * per_s) + 1)
        t = (cols - x0) / per_s
        out = {}
        for k, (path_k, half) in PATH[fill].items():
            guide = np.interp(t, *zip(*path_k))
            out[k] = np.full(len(cols), np.nan)
            for i, c in enumerate(cols):
                v = val(np.where(red[:, c])[0])
                v = v[np.abs(v - guide[i]) <= half]
                if len(v):
                    out[k][i] = (v.min() + v.max()) / 2
        q = pd.DataFrame(dict(t=t, **out))
        print(f"531 L fill {fill}: share of columns traced", q.notna().mean().round(2).to_dict())
        q = q.interpolate(limit_direction="both").rolling(9, center=True, min_periods=1).median()
        q.P = np.maximum.accumulate(q.P)
        for s in np.unique(np.r_[0, 20, 40, 60, 80, 100, 125, 150, 200, 250, 300, np.arange(400, end, 100), end]).astype(float):
            rows.append(dict(fill=fill, t_s=s, P_MPa=np.interp(s, t, q.P), T_inlet_C=np.interp(s, t, q.Ti), T_gas_mean_C=np.interp(s, t, q.Tg)))
    return pd.DataFrame(rows)


def main():
    a, b, c = marine(sys.argv[1]), hytransfer(sys.argv[2]), hold(sys.argv[1])
    c.round(2).to_csv(OUT / "ferry_1544L_hold.csv", index=False)
    a.round(2).to_csv(OUT / "ferry_1544L_more_fills.csv", index=False)
    b.round(2).to_csv(OUT / "hytransfer_531L_fast_fills.csv", index=False)
    print(a[a.t_min.isin([0, 2, 4, 10, 20, 30, 40, 60, 80]) | (a.t_min % 1 > 0)].round(1).to_string(index=False))
    print(b.round(1).to_string(index=False))
    print(c.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
