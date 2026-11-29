#!/usr/bin/env python3
"""Render parametric views (traced outlines bypassed) to PNG for a look.

    render.py CODE [CODE ...] [--views side,top,front] [--out DIR] [--tree CHECKOUT] [--traced]
"""
import argparse
from pathlib import Path
from _common import art, svg, png

ap = argparse.ArgumentParser()
ap.add_argument("codes", nargs="+")
ap.add_argument("--views", default="side,top,front")
ap.add_argument("--out", default="prev")
ap.add_argument("--tree")
ap.add_argument("--traced", action="store_true", help="draw what the app shows in the traced style")
a = ap.parse_args()
draw, models = art(a.tree)
Path(a.out).mkdir(parents=True, exist_ok=True)
for c in a.codes:
    for v in a.views.split(","):
        print(png(svg(draw, models, c, v, a.traced), Path(a.out) / f"{c}_{v}"))
