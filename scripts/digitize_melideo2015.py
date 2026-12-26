"""Trace the two fills of the HyTransfer 40 L Type III tank from Melideo et al. 2015 (ICHS 2015, paper 137).

D. Melideo, D. Baraldi, B. Acosta-Iborra, R. Ortiz Cebolla, P. Moretto, "CFD investigation of filling and emptying of hydrogen
tanks", https://hysafe.info/ichs2015/images/papers/137.pdf. The PDF is not redistributed; supply your own copy.

Fig. 2 (measured inlet pressure and temperature) is traced by colour, leaving out the dashed nominal lines and the legend.
Fig. 4 (measured temperatures) shows crosses every 10 s in the same colour as the simulated curves, so the crosses are found
by shape: a cross-shaped template is matched at each known time.

Outputs: data/hytransfer_40L_type3/{inlet,temperatures}.csv, and overlay images in the folder given as second argument.
Run:  python scripts/digitize_melideo2015.py <137.pdf> [overlay_folder]     (needs pymupdf)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "hytransfer_40L_type3"
FILLS = {"EXP01": (191.0, 0), "EXP02": (197.0, 2)}  # end time s, colour channel (red, blue)
# published end values, Table 3: gas TT3, liner/composite TC7, outer EWT2
TABLE3 = {"EXP01": (60.38, 55.42, 21.49), "EXP02": (62.56, 58.20, 23.90)}


def image(doc, page, k):
    px = pymupdf.Pixmap(doc, doc[page - 1].get_images(full=True)[k][0])
    if px.n > 3:
        px = pymupdf.Pixmap(pymupdf.csRGB, px)
    return np.frombuffer(px.samples, np.uint8).reshape(px.height, px.width, 3).astype(int)


def mask(im, ch):
    """Pure red (ch 0) or pure blue (ch 2) pixels."""
    other = [c for c in (0, 1, 2) if c != ch]
    return (im[..., ch] > 180) & (im[..., other[0]] < 110) & (im[..., other[1]] < 110)


# Pixel box of each set of axes (left, right, top, bottom), measured from the frames; the interior gridlines agree within 1 px.
BOX2 = (90, 627, 39.2, 461.2)
BOX4 = {"T_gas_TT3_C": (61, 433, 39.0, 463.0), "T_interface_TC7_C": (551, 923, 39.0, 463.0), "T_outer_EWT2_C": (1040, 1413, 39.0, 463.0)}


def trace(im, box, ch, t_end, ylim, legend):
    """Centre of the thick curve in each pixel column; runs under 3 px high are the thin dashed lines."""
    L, R, T, B = box
    m = mask(im, ch)
    m[legend[1]:legend[3], legend[0]:legend[2]] = False
    out, prev = [], None
    for x in range(L + 1, R):
        t = (x - L) / (R - L) * 200.0
        if t > t_end:
            break
        ys = np.where(m[int(T) + 2:int(B), x])[0] + int(T) + 2
        runs = [r for r in np.split(ys, np.where(np.diff(ys) > 1)[0] + 1) if len(r) >= 3]
        if not runs:
            continue
        r = runs[0] if prev is None else min(runs, key=lambda q: abs(q.mean() - prev))
        prev = r.mean()
        out.append((t, ylim[1] - (prev - T) / (B - T) * (ylim[1] - ylim[0]), x, prev))
    return np.array(out)


def crosses(im, box, ch, ylim, legend):
    """Best match of a cross at every 10 s. Score = share of cross pixels present minus share of the gaps filled."""
    L, R, T, B = box
    m = np.pad(mask(im, ch), 12).astype(float)
    m[legend[1] + 12:legend[3] + 12, legend[0] + 12:legend[2] + 12] = 0
    n = np.arange(-4, 5)
    yy, xx = np.meshgrid(n, n, indexing="ij")
    arm = np.abs(np.abs(xx) - np.abs(yy)) <= 0
    gap = (np.abs(np.abs(xx) - np.abs(yy)) >= 3)
    rows = []
    for t in range(0, 200, 10):
        x = L + t / 200.0 * (R - L)
        best = max(((m[y + 8:y + 17, c + 8:c + 17][arm].mean() - m[y + 8:y + 17, c + 8:c + 17][gap].mean(), y, c)
                    for y in range(int(T) - 2, int(B) + 3) for c in range(int(round(x)) - 1, int(round(x)) + 2)), key=lambda q: q[0])
        rows.append((t, ylim[1] - (best[1] - T) / (B - T) * (ylim[1] - ylim[0]), best[2], best[1], best[0]))
    return np.array(rows)


def main(pdf, overlay=None):
    doc = pymupdf.open(pdf)
    imP, imT, im4 = image(doc, 3, 1), image(doc, 3, 2), image(doc, 4, 0)
    bP = bT = BOX2  # the pressure axis runs from 0 to 850 bar
    marks, inlet = {"P": [], "T": [], "4": []}, []
    for f, (t_end, ch) in FILLS.items():
        p = trace(imP, bP, ch, t_end, (0, 850), (494, 405, 624, 460))
        q = trace(imT, bT, ch, t_end, (-50, 30), (494, 42, 624, 96))
        marks["P"] += [(a, b) for a, b in p[:, 2:4]]
        marks["T"] += [(a, b) for a, b in q[:, 2:4]]
        t = np.arange(0.0, t_end + 0.1, 1.0)
        inlet.append(pd.DataFrame(dict(fill=f, t_s=t, P_inlet_bar=np.interp(t, p[:, 0], p[:, 1]).round(1),
                                       T_inlet_C=np.interp(t, q[:, 0], q[:, 1]).round(2))))
    pd.concat(inlet).to_csv(OUT / "inlet.csv", index=False)
    panels = {"T_gas_TT3_C": ((20, 70), (238, 340, 432, 458)), "T_interface_TC7_C": ((20, 70), (728, 340, 922, 458)),
              "T_outer_EWT2_C": ((20, 25), (1046, 44, 1240, 162))}
    rows = []
    for f, (t_end, ch) in FILLS.items():
        d = {}
        for name, (yl, leg) in panels.items():
            box = BOX4[name]
            c = crosses(im4, box, ch, yl, leg)
            d["t_s"], d[name] = c[:, 0], c[:, 1].round(2)
            marks["4"] += [(a, b) for a, b in c[:, 2:4]]
            if c[:, 4].min() < 0.6:
                print(f"  low match {f} {name}:", [(int(r[0]), round(r[4], 2)) for r in c if r[4] < 0.6])
        rows.append(pd.DataFrame(d).assign(fill=f))
    df = pd.concat(rows)[["fill", "t_s", *panels]]
    df.to_csv(OUT / "temperatures.csv", index=False)
    print(df.to_string(index=False))
    for f in FILLS:
        print(f, "last cross (190 s):", df[(df.fill == f)].iloc[-1, 2:].tolist(), " Table 3 (end):", TABLE3[f])
    if overlay:
        for k, im in (("P", imP), ("T", imT), ("4", im4)):
            o = im.copy()
            for x, y in marks[k]:
                x, y = int(round(x)), int(round(y))
                if k == "4":
                    o[y, x - 6:x + 7] = (0, 160, 0)
                    o[y - 6:y + 7, x] = (0, 160, 0)
                else:
                    o[y, x] = (0, 0, 0)
            o = np.kron(o, np.ones((2, 2, 1))).astype(np.uint8)
            pymupdf.Pixmap(pymupdf.csRGB, o.shape[1], o.shape[0], o.tobytes(), False).save(str(Path(overlay) / f"overlay_{k}.png"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
