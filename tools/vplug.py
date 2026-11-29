"""Derive a stretched (or shrunk) variant from a traced outline set by inserting fuselage plugs.

vplug.py SRC DST "x1:len1,x2:len2" [note]
    SRC, DST   traced codes (adsflightlog/art/traced/<code>.json)
    xN:lenN    plug station on SRC (metres from the nose) and plug length (negative = remove)

Side and plan views are cut at each station and the parts behind it moved aft; cabin windows are
repeated into each plug at the existing pitch. The head-on view is kept as is.
"""
import copy
import json
import pathlib
import sys

DIR = pathlib.Path(__file__).resolve().parent.parent / "adsflightlog" / "art" / "traced"


def plug(d, plugs):
    plugs = sorted(plugs)

    def s(x):
        return x + sum(n for at, n in plugs if x > at)

    out = {"front": d["front"]} if "front" in d else {}
    for k in ("param_front",):
        if k in d:
            out[k] = d[k]
    for v in ("side", "top"):
        if v not in d:
            continue
        vv = copy.deepcopy(d[v])
        vv["outline"] = [[[s(x), y] for x, y in o] for o in vv["outline"]]
        if "holes" in vv:
            vv["holes"] = [[[s(x), y] for x, y in o] for o in vv["holes"]]
        regs = []
        for r in d[v]["regions"]:
            xs = [p[0] for p in r["pts"]]
            regs.append(dict(r, pts=[[s(x), y] for x, y in r["pts"]]))
            if r["kind"] == "window":
                for at, n in plugs:
                    if n > 0 and at - n <= min(xs) and max(xs) <= at:   # fill the plug with the windows just ahead of it
                        shift = s(at) - at                               # where 'at' ends up, incl. earlier plugs
                        regs.append(dict(r, pts=[[x + shift, y] for x, y in r["pts"]]))
        if any(n < 0 for _, n in plugs):   # removed sections: drop regions that now overlap the cut
            regs = [r for r in regs if not any(at + n < min(p[0] for p in r["pts"]) - 0 < at and r["kind"] == "window"
                                              for at, n in plugs if n < 0)]
        vv["regions"] = regs
        vv["extent"] = [round(vv["extent"][0] + sum(n for _, n in plugs), 2), vv["extent"][1]]
        out[v] = vv
    return out


if __name__ == "__main__":
    src, dst, spec = sys.argv[1:4]
    note = sys.argv[4] if len(sys.argv) > 4 else ""
    d = json.loads((DIR / f"{src}.json").read_text())
    plugs = [(float(a), float(b)) for a, b in (p.split(":") for p in spec.split(","))]
    out = plug(d, plugs)
    total = sum(n for _, n in plugs)
    out = {"source": {"file": f"derived from the {src} trace with fuselage plugs ({spec}; {total:+.2f} m)" + (f", {note}" if note else ""),
                      "license": d["source"].get("license", "")}, **out}
    (DIR / f"{dst}.json").write_text(json.dumps(out, separators=(",", ":")))
    print(dst, "length", out.get("side", out.get("top"))["extent"][0])
