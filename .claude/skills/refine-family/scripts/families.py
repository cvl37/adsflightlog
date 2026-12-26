#!/usr/bin/env python3
"""Families in adsflightlog/art/models.py with their refinement status and how many cards the
user has of each type, to choose what to refine next.

    families.py [--all] [--family TEXT] [--json] [--db PATH]

A type counts as refined when it is recorded in models.MEASURED. Add it there once it has been
measured; spec fields can't tell, as the measured-drawing fields are defaults for every type.
Traced types show which outline the default style draws. Cards are airframes in the
collection (data/adsflightlog.db, read-only; counts per type only).
"""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
from adsflightlog.art import models  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--all", action="store_true", help="also list fully refined families")
ap.add_argument("--family", help="only families whose title contains this text")
ap.add_argument("--json", action="store_true")
ap.add_argument("--db", type=Path, default=REPO / "data/adsflightlog.db",
                help="collection to count cards in (a git worktree has no data/ of its own)")
a = ap.parse_args()

src = (REPO / "adsflightlog/art/models.py").read_text().splitlines()
section, fam, order = "(top)", {}, []
for line in src:
    m = re.match(r"^# -{6,}\s*(.+?)\s*$", line)
    if m:
        section = m.group(1)
        continue
    for code in re.findall(r'(?:\badd|\btraced)\(\s*"([A-Z0-9]{2,5})"', line):
        if code in models.SPECS and code not in fam:
            fam[code] = section
            if section not in order:
                order.append(section)
for code in models.SPECS:
    if code not in fam:
        fam[code] = "(added in loops or patches)"
        if fam[code] not in order:
            order.append(fam[code])


def words(t):
    return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in ("family", "and", "the")]


# types added after a block without their own header (737 Classic after the E-Jets): move them to
# the section whose title words all appear in their name, else to "<maker> (other)"
for code, sec in list(fam.items()):
    name = words(models.SPECS[code].name)
    if not name or all(w in name for w in words(sec)):
        continue
    best = [s for s in order if words(s) and all(w in name for w in words(s))]
    if best:
        fam[code] = max(best, key=lambda s: len(words(s)))
    elif words(sec) and words(sec)[0] != name[0]:
        fam[code] = f"{models.SPECS[code].name.split()[0]} (other)"
        if fam[code] not in order:
            order.append(fam[code])

cards = Counter()
if a.db.exists():
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    for t, n in con.execute("SELECT type, COUNT(*) FROM airframes WHERE type IS NOT NULL GROUP BY type"):
        cards[t.upper()] += n


rows = []
for sec in order:
    codes = [c for c, f in fam.items() if f == sec]
    if a.family and a.family.lower() not in sec.lower():
        continue
    info = [{"code": c, "name": models.SPECS[c].name, "kind": models.SPECS[c].kind,
             "refined": models.is_measured(c), "traced": models.SPECS[c].traced or "",
             "cards": cards.get(c, 0)} for c in codes]
    done = sum(i["refined"] for i in info)
    if done == len(info) and not a.all and not a.family:
        continue
    rows.append({"family": sec, "refined": done, "types": len(info), "cards": sum(i["cards"] for i in info),
                 "members": info})
rows.sort(key=lambda r: (-(r["refined"] < r["types"]), -r["cards"]))
if a.json:
    print(json.dumps(rows, indent=1))
    raise SystemExit
for r in rows:
    print(f"{r['family']}  —  {r['refined']}/{r['types']} refined, {r['cards']} cards")
    for i in sorted(r["members"], key=lambda i: -i["cards"]):
        flag = "refined" if i["refined"] else "-"
        tr = f"  traced:{i['traced']}" if i["traced"] else ""
        print(f"    {i['code']:5} {i['cards']:5}  {flag:8} {i['name']}{tr}")
