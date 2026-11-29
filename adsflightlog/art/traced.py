"""Aircraft drawn from outlines traced off reference profile drawings.

Used for types whose shape the parametric engine can't capture (fighters,
military transports, unusual layouts). ``traced/<CODE>.json`` holds, per view
(side, top, front), the outer outline(s) and the enclosed component regions in
metres, as traced from the reference drawing named in ``source``. They are
drawn in the same flat all-white style and palette as the parametric types.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from . import draw as d

DIR = Path(__file__).with_name("traced")


@lru_cache(maxsize=None)
def load(code: str) -> dict:
    return json.loads((DIR / f"{code}.json").read_text())


def available(code: str) -> bool:
    return (DIR / f"{code}.json").exists()


def _area(pts):
    return abs(sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))) / 2


def _bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _span_at(polys, x):
    """Lowest and highest crossing of the outline with a vertical line at x."""
    ys = []
    for pts in polys:
        for i in range(len(pts)):
            (xa, ya), (xb, yb) = pts[i - 1], pts[i]
            if (xa - x) * (xb - x) <= 0 and xa != xb:
                ys.append(ya + (yb - ya) * (x - xa) / (xb - xa))
    return (min(ys), max(ys)) if ys else (None, None)


def _inside(pt, polys):
    x, y = pt
    hit = False
    for pts in polys:
        for i in range(len(pts)):
            (xa, ya), (xb, yb) = pts[i - 1], pts[i]
            if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya):
                hit = not hit
    return hit


def render(code: str, view: str, name: str = "") -> str:
    data = load(code)
    below = view == "below"
    if view == "front" and "front" not in data and "top" in data and not data.get("param_front"):   # no head-on trace: plan view instead
        view = "top"
    v = data.get("top" if below else view)
    if v is None:
        return ""   # not traced: the caller draws this view parametrically
    plan = view in ("top", "below")
    xf = (lambda x, y: (y, -x)) if plan else (lambda x, y: (x, y))
    if below:  # seen from underneath: mirror left/right
        xf = (lambda x, y: (-y, -x))
    outline = [[xf(*p) for p in pts] for pts in v["outline"]]
    holes = [[xf(*p) for p in pts] for pts in v.get("holes", [])]
    regions = [dict(r, pts=[xf(*p) for p in r["pts"]]) for r in v["regions"]]
    allpts = [p for o in outline for p in o]
    x0, y0, x1, y1 = _bbox(allpts)
    c = d.Canvas(max(x1 - x0, y1 - y0) / 330)
    sil_area = sum(_area(o) for o in outline)

    # body with the underside band in shade (side and head-on views)
    clip_id = f"sil-{code}-{view}"
    path = "".join("M" + "L".join(f"{d.f(x)} {d.f(-y)}" for x, y in o) + "Z" for o in outline + holes)
    c.items.append(f'<defs><clipPath id="{clip_id}"><path d="{path}" clip-rule="evenodd"/></clipPath></defs>')
    if holes:  # body with see-through holes (between skids and cabin)
        c._ext([p for o in outline for p in o])
        c.items.append(f'<path d="{path}" fill="{d.WHITE if not below else "#e9ecef"}" fill-rule="evenodd"/>')
    else:
        for o in outline:
            c.poly(o, fill=d.WHITE if not below else "#e9ecef")
    if not plan:
        # band: lower 36% of the fuselage depth, measured where the body is plain
        xs = [x0 + (x1 - x0) * t for t in (0.22, 0.3, 0.38)] if view == "side" else [0.0]
        cuts = [_span_at(outline, x) for x in xs]
        cuts = [(lo, hi) for lo, hi in cuts if lo is not None]
        if cuts:
            lo = min(lo for lo, _ in cuts)
            hi = max(hi for _, hi in cuts)
            split = lo + 0.36 * (hi - lo)
            deep = lo + 0.10 * (hi - lo)
            c.items.append(f'<g clip-path="url(#{clip_id})">'
                           f'<rect x="{d.f(x0 - 1)}" y="{d.f(-split)}" width="{d.f(x1 - x0 + 2)}" height="{d.f(split - y0 + 1)}" fill="{d.SHADE}"/>'
                           f'<rect x="{d.f(x0 - 1)}" y="{d.f(-deep)}" width="{d.f(x1 - x0 + 2)}" height="{d.f(deep - y0 + 1)}" fill="{d.SHADE2}" opacity="0.7"/>'
                           f'</g>')
    elif below:
        c.items.append(f'<g clip-path="url(#{clip_id})"><rect x="{d.f(x0 - 1)}" y="{d.f(-y1 - 1)}" width="{d.f(x1 - x0 + 2)}" '
                       f'height="{d.f(y1 - y0 + 2)}" fill="{d.SHADE2}" opacity="0.3"/></g>')

    # components: outlines for panels/parts, colour for glazing, openings and tyres
    ground = y0
    hgt = y1 - y0
    min_area = 0.004 * sil_area
    for r in regions:
        pts = r["pts"]
        a = _area(pts)
        kind = r["kind"]
        bx0, by0, bx1, by1 = _bbox(pts)
        w, h = bx1 - bx0, by1 - by0
        if not _inside(((bx0 + bx1) / 2, (by0 + by1) / 2), outline) and not _inside(pts[0], outline):
            continue
        if kind == "cell" and view == "side" and by0 - ground < 0.06 * hgt and 0.6 < (w / h if h else 0) < 1.6 and h < 0.15 * hgt:
            kind = "tyre"
        # solid black blobs on the ground line are tyres, never glazing
        if kind == "glass" and not plan and by0 - ground < 0.06 * hgt and h < 0.25 * hgt:
            kind = "tyre" if view == "side" and 0.6 < (w / h if h else 0) < 1.6 else "dark"
        if kind == "cell" and a < min_area:
            continue
        if kind == "glass" and below:
            kind = "cell"
        if kind == "glass":
            c.poly(pts, fill=d.GLASS, stroke=d.DARK, sw=0.7)
            # glare highlight
            cx = bx0 + 0.3 * w
            c.poly([(cx, by0 + 0.35 * h), (cx + 0.12 * w, by1 - 0.12 * h), (cx + 0.22 * w, by1 - 0.12 * h), (cx + 0.1 * w, by0 + 0.35 * h)],
                   fill=d.GLASS_HI, opacity=0.6)
        elif kind == "dark":
            c.poly(pts, fill=d.DARK, stroke=d.INK, sw=0.5)
        elif kind == "tyre":
            c.poly(pts, fill=d.INK)
            c.ellipse((bx0 + bx1) / 2, (by0 + by1) / 2, w * 0.24, h * 0.24, fill=d.HUB)
        elif kind == "window":
            c.poly(pts, fill=d.WINDOW)
        else:
            c.poly(pts, fill="none", stroke=d.LINE, sw=0.55)
    for o in outline + holes:
        c.poly(o, fill="none", stroke=d.LINE, sw=0.8)
    return c.svg(title=name)
