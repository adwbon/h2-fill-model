"""Digitize vector figures from Woodfield, Monde & Takano (2008), J. Therm. Sci. Technol. 3(2), 241-253.

The figures in that PDF are vector graphics, so marker and line coordinates can be read directly and
mapped to data units through each panel's tick marks (no pixel tracing). The PDF itself is NOT
redistributed here; download it from J-STAGE and pass its path:

    python scripts/digitize_woodfield2008.py path/to/paper.pdf

Writes data/woodfield2008/<case>.csv with columns: series, t_s, value
  series: P_MPa, T_TD_C, T_TA_C, T_TB_C, T_TE_C, calc_gas_C (the authors' own model), inlet_C (Fig. 3)
"""
import re
import sys
from pathlib import Path

import numpy as np
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "woodfield2008"

# case -> (pdf page index, frame x0, x1, top, bottom)  (frames located from the PDF's own geometry)
PANELS = {
    "A_5min": (5, 223.1, 355.4, 95.5, 213.0),    # Fig. 5(a) vessel A, 205 L, 35 MPa
    "A_10min": (5, 403.9, 536.3, 95.6, 213.1),   # Fig. 5(b)
    "A_20min": (5, 223.1, 355.4, 253.1, 370.6),  # Fig. 5(c)
    "B_5min": (5, 393.8, 526.2, 253.1, 370.6),   # Fig. 5(d) vessel B, 39 L, 35 MPa
    "C_10min": (6, 233.0, 365.4, 95.5, 213.0),   # Fig. 6(a) vessel C, 130 L, 70 MPa
    "C_20min": (6, 404.0, 536.3, 95.5, 213.0),   # Fig. 6(b)
}

# marker identification: (stroke colour, fill colour) -> series
BLUE, GREEN, RED = (0.176, 0.176, 1.0), (0.0, 0.824, 0.0), (0.824, 0.0, 0.0)
WHITE, CYAN, VIOLET = (1.0, 1.0, 1.0), (0.0, 1.0, 1.0), (0.496, 0.0, 1.0)


def _rgb(c):
    """Normalise pdf colour values: None, grayscale scalar/1-tuple, RGB tuple -> RGB tuple or None."""
    if c is None:
        return None
    if isinstance(c, (int, float)):
        return (float(c),) * 3
    c = tuple(c)
    if len(c) == 1:
        return (float(c[0]),) * 3
    return c if len(c) == 3 else None


def close(a, b, tol=0.02):
    a, b = _rgb(a), _rgb(b)
    return a is not None and b is not None and all(abs(x - y) < tol for x, y in zip(a, b))


def classify(o):
    s, f = o.get("stroking_color"), o.get("non_stroking_color")
    if close(s, RED) and close(f, WHITE):
        return "T_TD_C"
    if close(s, GREEN) and close(f, WHITE):
        return "T_TA_C"
    if close(s, BLUE) and close(f, WHITE):
        return "T_TB_C"
    if close(s, BLUE) and close(f, CYAN):
        return "T_TE_C"
    return None


def calibrate(page, frame):
    """Linear pixel->data maps from major tick marks matched to numeric tick labels."""
    x0, x1, top, bot = frame
    words = [w for w in page.extract_words() if re.fullmatch(r"-?\d+", w["text"])]
    ticks_y, ticks_x = [], []
    for l in page.lines:
        w, h = l["x1"] - l["x0"], l["bottom"] - l["top"]
        if h < 0.3 and 2.6 <= w <= 3.8 and (abs(l["x0"] - x0) < 0.7 or abs(l["x1"] - x0) < 0.7) and top - 1 <= l["top"] <= bot + 1:
            ticks_y.append(l["top"])
        if w < 0.3 and 2.6 <= h <= 3.8 and (abs(l["bottom"] - bot) < 0.7 or abs(l["top"] - bot) < 0.7) and x0 - 1 <= l["x0"] <= x1 + 1:
            ticks_x.append(l["x0"])

    def match(ticks, labels, key):
        pairs = []
        for t in sorted(set(round(v, 2) for v in ticks)):
            best = min(labels, key=lambda w: abs(key(w) - t), default=None)
            if best is not None and abs(key(best) - t) < 4.5:
                pairs.append((t, float(best["text"])))
        return sorted(set(pairs))

    ylabels = [w for w in words if w["x1"] <= x0 + 1 and x0 - 30 < w["x0"] and top - 6 < (w["top"] + w["bottom"]) / 2 < bot + 6]
    xlabels = [w for w in words if bot - 1 < w["top"] < bot + 14 and x0 - 12 < (w["x0"] + w["x1"]) / 2 < x1 + 12]
    py = match(ticks_y, ylabels, lambda w: (w["top"] + w["bottom"]) / 2)
    px = match(ticks_x, xlabels, lambda w: (w["x0"] + w["x1"]) / 2)
    # tick labels are centred on glyph boxes, so tick positions anchor the fit; solve slope/intercept by LSQ
    ay = np.polyfit([p[0] for p in py], [p[1] for p in py], 1)
    ax = np.polyfit([p[0] for p in px], [p[1] for p in px], 1)
    res_y = max(abs(np.polyval(ay, p[0]) - p[1]) for p in py)
    res_x = max(abs(np.polyval(ax, p[0]) - p[1]) for p in px)
    return ax, ay, (len(px), len(py), res_x, res_y)


def digitize_panel(page, frame):
    x0, x1, top, bot = frame
    ax, ay, info = calibrate(page, frame)
    X = lambda px: float(np.polyval(ax, px))
    Y = lambda py: float(np.polyval(ay, py))
    inside = lambda cx, cy: x0 - 0.5 <= cx <= x1 + 0.5 and top - 0.5 <= cy <= bot + 0.5

    # legend entries: marker sits just left of the label text
    legend = [
        w for w in page.extract_words()
        if re.match(r"^(TD|TA|TB|TE|Tsurface)", w["text"]) and inside((w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2)
    ]

    # some panels split the label text ('T' + subscript), so also exclude the marker column under an 'Experiment' header
    headers = [
        w for w in page.extract_words()
        if w["text"].startswith("Experiment") and inside((w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2)
    ]

    def in_legend(cx, cy):
        if any(w["x0"] - 14 < cx < w["x0"] + 1 and abs(cy - (w["top"] + w["bottom"]) / 2) < 3.5 for w in legend):
            return True
        return any(w["x0"] - 4 < cx < w["x0"] + 14 and w["top"] < cy < w["top"] + 40 for w in headers)

    rows = []
    for kind in ("curves", "rects"):
        for o in getattr(page, kind):
            ser = classify(o)
            if ser is None:
                continue
            w, h = o["x1"] - o["x0"], o["bottom"] - o["top"]
            if not (1.0 < w < 3.0 and 1.0 < h < 3.0):
                continue
            cx, cy = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
            if inside(cx, cy) and not in_legend(cx, cy):
                rows.append((ser, X(cx), Y(cy)))

    # pressure: violet dashes (lines and short curves)
    seen = set()
    # the legend row 'pressure' carries a short dashed swatch to the LEFT of its label; exclude it
    plabels = [
        w for w in page.extract_words()
        if w["text"].startswith("pressure") and inside((w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2)
    ]

    def in_pressure_swatch(cx, cy):
        return any(w["x0"] - 35 < cx < w["x0"] + 1 and abs(cy - (w["top"] + w["bottom"]) / 2) < 4 for w in plabels)

    for kind in ("lines", "curves"):
        for o in getattr(page, kind):
            cx, cy = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
            if close(o.get("stroking_color"), VIOLET) and inside(cx, cy):
                if (o["x1"] - o["x0"]) > 30 or in_pressure_swatch(cx, cy):  # legend swatch
                    continue
                for (px, py) in o["pts"]:
                    key = (round(px, 2), round(py, 2))
                    if key not in seen:
                        seen.add(key)
                        rows.append(("P_MPa", X(px), Y(py)))

    # the authors' own calculated gas temperature: long black solid polyline(s)
    for o in page.curves:
        s = o.get("stroking_color")
        if close(s, (0.0, 0.0, 0.0)) and (o.get("linewidth") or 0) > 0.5 and len(o["pts"]) > 20 and (o["x1"] - o["x0"]) > 5 and (o["x1"] - o["x0"]) < 150:
            if inside((o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2):
                for (px, py) in o["pts"]:
                    rows.append(("calc_gas_C", X(px), Y(py)))
    return rows, info


def main(pdf_path: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with pdfplumber.open(pdf_path) as pdf:
        for case, (pi, *frame) in PANELS.items():
            rows, info = digitize_panel(pdf.pages[pi], tuple(frame))
            rows.sort(key=lambda r: (r[0], r[1]))
            path = OUT / f"{case}.csv"
            with open(path, "w") as f:
                f.write("series,t_s,value\n")
                for s, t, v in rows:
                    f.write(f"{s},{t:.2f},{v:.3f}\n")
            counts = {s: sum(1 for r in rows if r[0] == s) for s in sorted({r[0] for r in rows})}
            print(f"{case}: ticks x={info[0]} y={info[1]} max-resid x={info[2]:.2f} y={info[3]:.2f}  {counts}")

        # Fig. 3: measured inlet temperature to vessel A (5 min fill), page index 3
        page = pdf.pages[3]
        frame = (298.9, 454.6, 91.4, 229.3)  # axes box of Fig. 3 (from the PDF's own rectangle)
        ax, ay, info = calibrate(page, frame)
        rows = []
        for o in page.curves:
            if close(o.get("stroking_color"), (0, 0, 0)) and len(o["pts"]) > 30:
                for (px, py) in o["pts"]:
                    rows.append(("inlet_C", float(np.polyval(ax, px)), float(np.polyval(ay, py))))
        rows.sort(key=lambda r: r[1])
        with open(OUT / "A_5min_inlet.csv", "w") as f:
            f.write("series,t_s,value\n")
            for s, t, v in rows:
                f.write(f"{s},{t:.2f},{v:.3f}\n")
        print(f"inlet (Fig.3): frame={tuple(round(v,1) for v in frame)} ticks x={info[0]} y={info[1]} resid x={info[2]:.2f} y={info[3]:.2f} n={len(rows)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
