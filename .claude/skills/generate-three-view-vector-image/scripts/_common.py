"""Shared helpers: locate the repo and import its art package (parametric, traced bypassed)."""
import importlib
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
VIEWS = ("side", "top", "front", "below")


def art(tree=None):
    """Import adsflightlog.art from a checkout (default: this repo)."""
    root = str(Path(tree or REPO).resolve())
    for m in [m for m in sys.modules if m == "adsflightlog" or m.startswith("adsflightlog.")]:
        del sys.modules[m]
    sys.path.insert(0, root)
    try:
        draw = importlib.import_module("adsflightlog.art.draw")
        models = importlib.import_module("adsflightlog.art.models")
    finally:
        sys.path.remove(root)
    return draw, models


def svg(draw, models, code, view, traced=False):
    s = models.SPECS[code]
    if not traced:
        s = replace(s, traced="")
    return {"side": draw.side, "top": draw.top, "front": draw.front, "below": draw.below}[view](s)


def png(svg_text, out, width=1400):
    out = Path(out)
    out.with_suffix(".svg").write_text(svg_text.replace("<svg ", '<svg style="background:#fff" ', 1))
    subprocess.run(["rsvg-convert", "-w", str(width), "-b", "white", str(out.with_suffix(".svg")),
                    "-o", str(out.with_suffix(".png"))], check=True)
    return out.with_suffix(".png")
