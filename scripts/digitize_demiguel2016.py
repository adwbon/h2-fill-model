"""Digitize two time-resolved JRC fills of the 29 L Type IV tank (experiments: de Miguel et al. 2016).

The measured curves are taken from two later papers that replot them (the original, doi:10.1016/j.ijhydene.2016.03.158, is
open access under CC BY-NC-ND and is used here only for its tables):

  Fill A  Xie et al. 2023, Hydrogen 4, 1001-1021, doi:10.3390/hydrogen4040058 (CC BY 4.0)
          gas temperature: Fig. 4 (experiment visible along its whole length); Figs. 3 and 5 plot the same curve and are
          traced separately as a check from 65 s on. Pressure: Fig. 10.
  Fill B  Molkov et al. 2019, Int. J. Hydrogen Energy 44, 4374-4384, doi:10.1016/j.ijhydene.2018.12.115
          gas temperature: diamond markers in Fig. 4(c). Pressure is a straight 2-77 MPa ramp over 250 s (Fig. 4a).

These figures are raster images, so curves are traced pixel by pixel; axes are calibrated on the gridlines. The PDFs are
not redistributed; get both from Ulster University's repository (pure.ulster.ac.uk) and pass their paths:

    pip install pymupdf        # only needed for this script
    python scripts/digitize_demiguel2016.py xie2023.pdf molkov2019.pdf [--overlay]   # overlay: check images in cwd

Writes data/jrc_type4_29L/fillA_temperature.csv, fillA_pressure.csv, fillB_temperature.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "jrc_type4_29L"

# figure -> page index, clip (pt), zoom, approximate pixel of the first and last gridline used and their data values
FIGS = {
    "xie3": dict(page=10, clip=(155, 490, 545, 842), z=3, x=((174, 0), (1079, 180), 7), y=((62, 100), (620, 30), 8)),
    "xie4": dict(page=11, clip=(155, 55, 545, 340), z=4, x=((227, 0), (1429, 180), 7), y=((190, 100), (938, 30), 8)),
    "xie5": dict(page=12, clip=(160, 120, 550, 390), z=4, x=((199, 0), (1425, 180), 7), y=((69, 100), (815, 30), 8)),
    "xie10": dict(page=14, clip=(165, 540, 540, 790), z=4, x=((192, 0), (1345, 180), 7), y=((59, 80), (767, 0), 5)),
    "molkov4c": dict(page=14, clip=(18, 300, 332, 515), z=5, x=((168, 0), (1520, 250), 11), y=((51, 135), (868, 0), 10)),
}


CHECK_FROM_S = 65
MERGE_S = (9, 17)  # s, Xie Fig. 10
DIAMOND_R = 9  # px at zoom 5; the markers are about 12 px in half-diagonal


def load(pdf, f):
    pix = pdf[f["page"]].get_pixmap(matrix=pymupdf.Matrix(f["z"], f["z"]), clip=pymupdf.Rect(f["clip"]))
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].astype(float)


def calibrate(im, f):
    """Locate each gridline to sub-pixel precision near its expected place and fit a straight axis. Returns functions
    pixel -> value for x and y, and the largest gridline residual in data units."""
    dark = 255.0 - im.mean(axis=2)
    out, resid = [], []
    y_lo, y_hi = int(f["y"][0][0]), int(f["y"][1][0])
    x_lo, x_hi = int(f["x"][0][0]), int(f["x"][1][0])
    # median over the plot area: gridlines persist along it, curves and text do not
    prof_x = np.median(dark[y_lo + 5:y_hi - 5, :], axis=0)
    prof_y = np.median(dark[:, x_lo + 5:x_hi - 5], axis=1)
    for prof, ((p0, v0), (p1, v1), n) in ((prof_x, f["x"]), (prof_y, f["y"])):
        px, val = [], []
        for p, v in zip(np.linspace(p0, p1, n), np.linspace(v0, v1, n)):
            i = np.arange(int(round(p)) - 5, int(round(p)) + 6)
            i = i[(i >= 0) & (i < prof.size)]
            w = np.clip(prof[i] - prof[i].min(), 0, None)
            if w.max() > 15:
                px.append(float((i * w).sum() / w.sum()))
                val.append(v)
        c = np.polyfit(px, val, 1)
        out.append(lambda q, c=c: np.polyval(c, q))
        resid.append((len(px), float(np.abs(np.polyval(c, px) - val).max())))
    return out[0], out[1], resid


def runs(mask):
    """(start, end) of each run of True in a 1-D mask, end inclusive."""
    d = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def trace_experiment(im, f, fx, fy, legend):
    """Solid black experiment line. It is the lowest curve in every figure. On the steep early rise take the right-most
    black run in each row. On the shallow part start at the right-hand end, where the line stands clear of the
    simulations, and follow it leftwards, never jumping by more than its slope allows (so a dash of another curve
    cannot capture the trace; columns where the line is hidden are skipped)."""
    black = im.max(axis=2) < 80
    x0, x1 = int(f["x"][0][0]) + 5, im.shape[1] - 1
    y100, y30 = int(f["y"][0][0]), int(f["y"][1][0])
    pts = []
    for y in range(y30 - 6, y100, -1):  # steep part, row by row
        T = fy(y)
        if not 34 <= T <= 63:
            continue
        x_max = int(np.interp(14.0, fx(np.arange(im.shape[1])), np.arange(im.shape[1])))
        r = [q for q in runs(black[y, x0:x_max]) if q[1] - q[0] >= 2]
        if r:
            pts.append((fx(x0 + 0.5 * sum(r[-1])), T))
    prev = None
    px_per_C = abs(1.0 / (fy(1.0) - fy(0.0)))
    for x in range(x1, x0, -1):  # shallow part, column by column
        t = fx(x)
        if t < 11 or t > 186.5:  # the experiment ends near 187 s; the simulations run on, so do not start on them
            continue
        r = [y100 + 0.5 * sum(q) for q in runs(black[y100:(legend[1] if x >= legend[0] else y30 - 6), x]) if 2 <= q[1] - q[0] <= 14]
        if prev is None:
            if not r:
                continue
            y = r[-1]
        else:
            allowed = px_per_C * (0.25 + 0.35 * min(prev[0] - t, 6.0))  # C: trace noise + slope over the gap
            # pixel rows grow downwards; going back in time the gas can only be cooler, bar 0.25 C of noise
            r = [q for q in r if -0.25 * px_per_C <= q - prev[1] <= allowed]
            if not r:
                continue
            y = max(r)
        prev = (t, y)
        pts.append((t, fy(y)))
    a = np.array(sorted(pts))
    return a


def binned(a, grid, half):
    out = []
    for g in grid:
        s = a[np.abs(a[:, 0] - g) <= half]
        out.append(np.median(s[:, 1]) if len(s) else np.nan)
    return np.array(out)


def main():
    if len([a for a in sys.argv if a != "--overlay"]) != 3:
        sys.exit(__doc__)
    xie, mol = pymupdf.open(sys.argv[1]), pymupdf.open(sys.argv[2])

    # ---- Fill A temperature, three independent tracings
    grid = np.concatenate([[1, 2, 3, 4, 5, 6, 8, 10, 12, 15], np.arange(20, 186, 5), [186]]).astype(float)
    legend = {"xie3": (269, 354), "xie4": (443, 535), "xie5": (563, 380)}  # legend box: left, top (px)
    cols = {}
    for k in ("xie4", "xie3", "xie5"):
        f = FIGS[k]
        im = load(xie, f)
        fx, fy, res = calibrate(im, f)
        a = trace_experiment(im, f, fx, fy, legend[k])
        if "--overlay" in sys.argv:  # visual check: trace in magenta on the original figure
            xs, ys = np.arange(im.shape[1]), np.arange(im.shape[0])
            o = im.astype(np.uint8).copy()
            for t, T in a:
                i, j = int(np.argmin(np.abs(fy(ys) - T))), int(np.argmin(np.abs(fx(xs) - t)))
                o[max(i - 1, 0):i + 1, j] = (255, 0, 255)
            pymupdf.Pixmap(pymupdf.csRGB, o.shape[1], o.shape[0], o.tobytes(), False).save(f"overlay_{k}.png")
        half = np.where(grid < 12, 0.35, 1.0)
        cols[k] = np.array([binned(a, [g], h)[0] for g, h in zip(grid, half)])
        print(f"{k}: {len(a)} points; gridlines found and worst residual: x {res[0][0]}, {res[0][1]:.2f} s; "
              f"y {res[1][0]}, {res[1][1]:.2f} C")
    d = pd.DataFrame({"t_s": grid, "T_gas_C": cols["xie4"], "T_fig3_C": cols["xie3"], "T_fig5_C": cols["xie5"]})
    # In Figs. 3 and 5 other curves hide the experiment before about 65 s (see --overlay), so they check Fig. 4 only
    # after that; earlier values would be simulation curves and are blanked.
    late = d.t_s >= CHECK_FROM_S
    d.loc[~late, ["T_fig3_C", "T_fig5_C"]] = np.nan
    for c in ("T_fig3_C", "T_fig5_C"):
        e = (d[c] - d.T_gas_C)[late].dropna()
        print(f"  check {c} vs Fig. 4 for t >= {CHECK_FROM_S} s: n {len(e)}, mean {e.mean():+.2f} C, max |diff| {e.abs().max():.2f} C")
    d.round(2).to_csv(OUT / "fillA_temperature.csv", index=False)

    # ---- Fill A pressure: all plotted curves coincide after about 15 s; before that take the lower (in-tank) branch,
    # because the measured line there is the inlet-line pressure, which jumps by about 5 MPa at the start.
    f = FIGS["xie10"]
    im = load(xie, f)
    fx, fy, res = calibrate(im, f)
    ink = (im.min(axis=2) < 110)
    rows = []
    for t in np.arange(1, 189, 1.0):
        x = int(np.argmin(np.abs(fx(np.arange(im.shape[1])) - t)))
        r = [q for q in runs(ink[int(f["y"][0][0]):int(f["y"][1][0]) - 3, x]) if 4 <= q[1] - q[0] <= 22]
        if r:
            rows.append((t, fy(int(f["y"][0][0]) + 0.5 * sum(r[-1]))))
    pr = pd.DataFrame(rows, columns=["t_s", "P_MPa"])
    # where the two branches merge the traced band covers both lines; drop it and let the pressure interpolation bridge it
    pr = pr[(pr.t_s < MERGE_S[0]) | (pr.t_s > MERGE_S[1])]
    print(f"xie10: {len(pr)} points; worst residual x {res[0][1]:.2f} s, y {res[1][1]:.2f} MPa; "
          f"P(30/90/150/188) = {[round(float(np.interp(q, pr.t_s, pr.P_MPa)), 1) for q in (30, 90, 150, 188)]}")
    pr.round(2).to_csv(OUT / "fillA_pressure.csv", index=False)

    # ---- Fill B: solid diamond markers survive an erosion by a slightly smaller diamond; lines and dashes do not
    f = FIGS["molkov4c"]
    im = load(mol, f)
    fx, fy, res = calibrate(im, f)
    black = im.max(axis=2) < 110
    yy, xx = np.mgrid[-10:11, -10:11]
    lab, n = ndimage.label(ndimage.binary_erosion(black, np.abs(xx) + np.abs(yy) <= DIAMOND_R))
    c = ndimage.center_of_mass(np.ones_like(lab), lab, range(1, n + 1))
    m = sorted((float(fx(x)), float(fy(y))) for y, x in c if fy(y) < 104 and fx(x) > -2)
    b = pd.DataFrame(m, columns=["t_s", "T_gas_C"])
    print(f"molkov4c: worst residual x {res[0][1]:.2f} s, y {res[1][1]:.2f} C; {len(b)} markers\n{b.round(1).to_string(index=False)}")
    b.round(2).to_csv(OUT / "fillB_temperature.csv", index=False)
    print(d.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
