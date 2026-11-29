#!/usr/bin/env python3
"""Overlay a reference drawing (ink in red) on the parametric render of one view.

Give the reference's own frame in pixels, measured with measure.py:
  side   nose left: --x0 nose column, --sx px/m along x, --sy px/m up, --y0 keel row (fuselage
         bottom of the parallel section)
  top    nose left, as in planning manuals: --x0 nose column, --sx px/m along x, --sy px/m across,
         --y0 centreline row (rotated nose-up to match the app's plan view)
  front  --x0 centreline column, --sx px/m across, --sy px/m up, --y0 keel row
--flip mirrors a reference drawn nose-right (give --x0 in the mirrored image: width - 1 - column).

    overlay.py CODE VIEW REF --x0 .. --sx .. [--sy ..] --y0 .. --out prev/CODE_side_ovl [--crop x0,y0,x1,y1]
"""
import argparse
import base64
import io
import re
import subprocess
import numpy as np
from PIL import Image, ImageOps
from _common import art, svg

ap = argparse.ArgumentParser()
ap.add_argument("code")
ap.add_argument("view", choices=["side", "top", "front"])
ap.add_argument("ref")
ap.add_argument("--x0", type=float, required=True)
ap.add_argument("--sx", type=float, required=True)
ap.add_argument("--sy", type=float)
ap.add_argument("--y0", type=float, required=True)
ap.add_argument("--crop", help="x0,y0,x1,y1 of the view in REF (coordinates above are in the full image)")
ap.add_argument("--flip", action="store_true")
ap.add_argument("--thr", type=int, default=150)
ap.add_argument("--out", required=True)
ap.add_argument("--tree")
a = ap.parse_args()
sy = a.sy or a.sx
draw, models = art(a.tree)
body = svg(draw, models, a.code, a.view)
vb = list(map(float, re.search(r'viewBox="([^"]+)"', body).group(1).split()))
inner = re.sub(r"^<svg[^>]*>(<title>.*?</title>)?", "", body.strip()).replace("</svg>", "")

im = Image.open(a.ref).convert("RGBA")
bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
bg.alpha_composite(im)
im = bg.convert("L")
x0, y0 = a.x0, a.y0
if a.crop:
    cx0, cy0, cx1, cy1 = map(int, a.crop.split(","))
    im = im.crop((cx0, cy0, cx1, cy1))
    x0, y0 = x0 - cx0, y0 - cy0
if a.flip:
    im = ImageOps.mirror(im)
g = np.array(im) < a.thr
h, w = g.shape
rgba = np.zeros((h, w, 4), np.uint8)
rgba[g] = (220, 0, 0, 255)
ref = Image.fromarray(rgba)
if a.view == "top":   # nose left -> nose up (clockwise); svg x = spanwise, svg y = metres aft of the nose
    ref = ref.rotate(-90, expand=True)
    ix, iy, W_, H_ = -(h - 1 - y0) / sy, -x0 / a.sx, h / sy, w / a.sx
else:                 # svg x = metres, svg y = -height above the keel
    ix, iy, W_, H_ = -x0 / a.sx, -y0 / sy, w / a.sx, h / sy
buf = io.BytesIO()
ref.save(buf, "PNG")
b64 = base64.b64encode(buf.getvalue()).decode()
pad = 0.08 * max(vb[2], vb[3])
v = (vb[0] - pad, vb[1] - pad, vb[2] + 2 * pad, vb[3] + 2 * pad)
out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{v[0]} {v[1]} {v[2]} {v[3]}">'
       f'<rect x="{v[0]}" y="{v[1]}" width="{v[2]}" height="{v[3]}" fill="#fff"/><g opacity="0.85">{inner}</g>'
       f'<image href="data:image/png;base64,{b64}" x="{ix}" y="{iy}" width="{W_}" height="{H_}" '
       f'opacity="0.6" preserveAspectRatio="none"/></svg>')
open(a.out + ".svg", "w").write(out)
subprocess.run(["rsvg-convert", "-w", "2400", a.out + ".svg", "-o", a.out + ".png"], check=True)
print(a.out + ".png")
