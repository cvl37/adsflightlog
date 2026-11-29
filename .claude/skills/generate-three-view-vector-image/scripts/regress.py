#!/usr/bin/env python3
"""Prove only the intended types changed: hash every type's SVG (side/top/front/below, parametric
and traced style) in the working tree and in a git worktree of BASE, and list the types that differ.

    regress.py [--base main] [--keep DIR] [--expect CODE,CODE,...]

--keep leaves the BASE worktree at DIR (for sheet.py --old DIR); remove it afterwards with
`git worktree remove --force DIR`. Exits 1 if a type outside --expect changed or a view fails.
"""
import argparse
import hashlib
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from _common import REPO, VIEWS, art


def hashes(tree):
    draw, models = art(tree)
    out, errs = {}, []
    fn = {"side": draw.side, "top": draw.top, "front": draw.front, "below": draw.below}
    for code, s in models.SPECS.items():
        for style, sp in (("param", replace(s, traced="")), ("traced", s)):
            for v in VIEWS:
                try:
                    out[f"{code}/{style}/{v}"] = hashlib.md5(fn[v](sp).encode()).hexdigest()
                except Exception as e:  # noqa: BLE001 - report every failing view
                    errs.append(f"{code}/{style}/{v}: {e!r}")
    return out, errs


ap = argparse.ArgumentParser()
ap.add_argument("--base", default="main")
ap.add_argument("--keep")
ap.add_argument("--expect", default="")
a = ap.parse_args()
wt = Path(a.keep) if a.keep else Path(tempfile.mkdtemp(prefix="artbase-")) / "tree"
if not wt.exists():
    subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-q", "--detach", str(wt), a.base], check=True)
try:
    old, _ = hashes(wt)
    new, errs = hashes(REPO)
finally:
    if not a.keep:
        subprocess.run(["git", "-C", str(REPO), "worktree", "remove", "--force", str(wt)], check=False)
added = sorted({k.split("/")[0] for k in set(new) - set(old)})
removed = sorted({k.split("/")[0] for k in set(old) - set(new)})
changed = sorted({k.split("/")[0] for k in old if k in new and old[k] != new[k]})
expect = {c for c in a.expect.split(",") if c}
print(f"{len(new)} drawings checked against {a.base}")
print("changed:", ", ".join(changed) or "none")
print("added:  ", ", ".join(added) or "none")
print("removed:", ", ".join(removed) or "none")
for e in errs:
    print("ERROR", e)
stray = [c for c in changed + added + removed if expect and c not in expect]
if stray:
    print("UNEXPECTED:", ", ".join(stray))
sys.exit(1 if stray or errs else 0)
