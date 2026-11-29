#!/usr/bin/env python3
"""Pixel measuring on a reference drawing (PNG/JPG). Ink = gray below --thr (default 150).

Find the scale from the drawing's own dimension lines, then measure in metres.
Horizontal and vertical scales are separate (--sx, --sy): some manuals print a view squashed;
check D against the cross-section and the span against the plan view before trusting --sy.

  crop    IMG x0 y0 x1 y1 OUT [--zoom N]        cut out a view (and enlarge it) to look at
  lines   IMG --row R [--col C]                 ink runs along a row (or column): find the
                                                 nose/tail/gear extension lines and the scale
  profile IMG --x0 PX --sx PX/M --keel ROW --sy PX/M --rows A:B --at X,X,...
          side view: first and last ink row per station, as metres above the keel and as
          fractions of --D (fuselage height) when given
  plan    IMG --x0 PX --sx PX/M --cl ROW --sz PX/M --cols A:B --at Z,Z,...
          plan view (nose left): ink runs along x at spanwise stations z (m from the
          centreline, upper half of the image): leading edge first, trailing edge last
  runs    IMG --x0 PX --sx PX/M --rows A:B --cols A:B [--gap 3]
          centres of features in a row band (windows, doors, flap-track fairings), in metres
"""
import argparse
import numpy as np
from PIL import Image


def ink(path, thr):
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        im = bg
    return np.array(im.convert("L")) < thr


def group(idx, gap=2):
    if len(idx) == 0:
        return []
    runs, s, p = [], idx[0], idx[0]
    for v in idx[1:]:
        if v > p + gap:
            runs.append((s, p))
            s = v
        p = v
    runs.append((s, p))
    return runs


def rng(s):
    a, b = s.split(":")
    return int(a), int(b)


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("cmd", choices=["crop", "lines", "profile", "plan", "runs"])
ap.add_argument("img")
ap.add_argument("rest", nargs="*")
ap.add_argument("--thr", type=int, default=150)
ap.add_argument("--zoom", type=float, default=1)
ap.add_argument("--row", type=int)
ap.add_argument("--col", type=int)
ap.add_argument("--x0", type=float)
ap.add_argument("--sx", type=float)
ap.add_argument("--sy", type=float)
ap.add_argument("--sz", type=float)
ap.add_argument("--keel", type=float)
ap.add_argument("--cl", type=float)
ap.add_argument("--D", type=float)
ap.add_argument("--rows")
ap.add_argument("--cols")
ap.add_argument("--at")
ap.add_argument("--gap", type=int, default=3)
a = ap.parse_args()

if a.cmd == "crop":
    x0, y0, x1, y1 = map(int, a.rest[:4])
    im = Image.open(a.img).crop((x0, y0, x1, y1))
    if a.zoom != 1:
        im = im.resize((int(im.width * a.zoom), int(im.height * a.zoom)), Image.LANCZOS)
    im.save(a.rest[4])
    print(f"saved {a.rest[4]}: pixel (x, y) here = ({x0} + x/{a.zoom}, {y0} + y/{a.zoom}) in the source")
    raise SystemExit
im = ink(a.img, a.thr)
print(f"image {im.shape[1]} x {im.shape[0]} px")
if a.cmd == "lines":
    v = im[a.row] if a.col is None else im[:, a.col]
    for s, e in group(np.nonzero(v)[0], 1):
        print(f"  {s}-{e}  centre {(s + e) / 2:.1f}  width {e - s + 1}")
elif a.cmd == "profile":
    r0, r1 = rng(a.rows)
    for xm in map(float, a.at.split(",")):
        c = int(round(a.x0 + xm * a.sx))
        d = np.nonzero(im[r0:r1, c])[0] + r0
        if not len(d):
            print(f"  x {xm:6.2f}: no ink")
            continue
        top, bot = (a.keel - d[0]) / a.sy, (a.keel - d[-1]) / a.sy
        fr = f"   frac D {top / a.D:.3f} / {bot / a.D:.3f}" if a.D else ""
        runs = ", ".join(f"{(a.keel - (s + e) / 2) / a.sy:.2f}" for s, e in group(d))
        print(f"  x {xm:6.2f} col {c}: top {top:.2f} m  bottom {bot:.2f} m{fr}   all lines: {runs}")
elif a.cmd == "plan":
    c0, c1 = rng(a.cols)
    for z in map(float, a.at.split(",")):
        r = int(round(a.cl - z * a.sz))
        runs = group(np.nonzero(im[r, c0:c1])[0] + c0)
        print(f"  z {z:6.2f} row {r}: " + " ".join(f"{((s + e) / 2 - a.x0) / a.sx:.2f}" for s, e in runs))
elif a.cmd == "runs":
    r0, r1 = rng(a.rows)
    c0, c1 = rng(a.cols)
    runs = group(np.nonzero(im[r0:r1, c0:c1].any(0))[0] + c0, a.gap)
    xs = [((s + e) / 2 - a.x0) / a.sx for s, e in runs]
    print(f"  {len(xs)} features at: " + ", ".join(f"{x:.2f}" for x in xs))
    print("  spacing: " + ", ".join(f"{b - x:.2f}" for x, b in zip(xs, xs[1:])))
