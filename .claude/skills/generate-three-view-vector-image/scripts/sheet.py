#!/usr/bin/env python3
"""Review sheets for the user: before/after side views (needs a BASE worktree from regress.py --keep;
omit --old for a new type) and the new plan + head-on views.

    sheet.py CODE [CODE ...] --out prev/family [--old DIR]
writes  prev/family_side.png  and  prev/family_plan_front.png
"""
import argparse
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont
from _common import art, svg, png

ap = argparse.ArgumentParser()
ap.add_argument("codes", nargs="+")
ap.add_argument("--out", required=True)
ap.add_argument("--old")
a = ap.parse_args()
tmp = Path(a.out + "_parts")
tmp.mkdir(parents=True, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f = ImageFont.truetype(FONT, 26)


def trim(p):
    im = Image.open(p).convert("RGB")
    bb = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    return im.crop(bb) if bb else im


def render(tree, tag):
    draw, models = art(tree)
    got = {}
    for c in a.codes:
        if c not in models.SPECS:
            continue
        got[c] = {"name": models.SPECS[c].name}
        for v in ("side", "top", "front"):
            got[c][v] = trim(png(svg(draw, models, c, v), tmp / f"{tag}_{c}_{v}", 1100))
    return got


new = render(None, "new")
old = render(a.old, "old") if a.old else {}
cols = 2 if old else 1
W = cols * 1120 + 40
rows = [(new[c]["name"], old.get(c, {}).get("side"), new[c]["side"]) for c in a.codes if c in new]
H = 70 + sum(max(n.height, o.height if o else 0) + 60 for _, o, n in rows)
sh = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(sh)
if old:
    d.text((20, 15), "Before", fill="#666", font=f)
d.text((20 + 1140 * (cols - 1), 15), "After" if old else "New", fill="#1c64c8", font=f)
y = 70
for name, o, n in rows:
    d.text((20, y), name, fill="black", font=f)
    y += 40
    if o:
        sh.paste(o, (20, y))
    sh.paste(n, (20 + 1140 * (cols - 1), y))
    y += max(n.height, o.height if o else 0) + 20
sh.save(a.out + "_side.png")
g = [(new[c]["name"], new[c]["top"], new[c]["front"]) for c in a.codes if c in new]
H = 20 + sum(max(t.height, fr.height) + 60 for _, t, fr in g)
sh = Image.new("RGB", (2260, H), "white")
d = ImageDraw.Draw(sh)
y = 10
for name, t, fr in g:
    d.text((20, y), name, fill="black", font=f)
    y += 40
    sh.paste(t, (20, y))
    sh.paste(fr, (1140, y + max(0, (t.height - fr.height) // 2)))
    y += max(t.height, fr.height) + 20
sh.save(a.out + "_plan_front.png")
print(a.out + "_side.png", a.out + "_plan_front.png")
