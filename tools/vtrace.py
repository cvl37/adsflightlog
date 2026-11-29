"""Development tool (needs opencv-python-headless; not used by the app).

Trace one view of a reference drawing into outline polygons (metres).

vtrace.py REF VIEW x0,y0,x1,y1 LEN [options] -> prints JSON for that view, writes check-<code>-<view>.png
  VIEW   side | top | front
  LEN    real extent along the view's long axis: side/top = overall length, front = span
Options:
  --rot 0|90|180|270   rotate the crop so that: side = nose left, top = nose left, front = upright
  --flip               mirror left-right after rotating
  --thr N              line threshold (gray < N is ink), default 170
  --fill               reference is a filled/shaded picture: silhouette = everything non-white
  --glass x,y;x,y      seed points (metres in output frame) of glazing regions
  --dark x,y;...       seed points of regions to paint dark (intakes, exhausts)
  --code C             output name
Output frame: x right from the nose tip (side/top) or from the centre (front); y up from the ground
line (side/front: lowest silhouette point) or from the centreline (top).
"""
import json
import sys

import cv2
import numpy as np


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


ref, view, box, LEN = sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3].split(",")], float(sys.argv[4])
code = arg("--code", "x")
thr = int(arg("--thr", 170))
img = cv2.imread(ref, cv2.IMREAD_UNCHANGED)
if img.ndim == 3 and img.shape[2] == 4:  # composite on white
    a = img[..., 3:4].astype(float) / 255
    img = (img[..., :3] * a + 255 * (1 - a)).astype(np.uint8)
if img.ndim == 2:
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
x0, y0, x1, y1 = box
img = img[y0:y1, x0:x1]
rot = int(arg("--rot", 0))
for _ in range(rot // 90):
    img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
if "--flip" in sys.argv:
    img = cv2.flip(img, 1)
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
if "--nored" in sys.argv:  # drop coloured overlays (stores drawn in red)
    img[(hsv[..., 1] > 90) & (hsv[..., 2] > 80)] = 255
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
H, W = gray.shape

if "--fill" in sys.argv:
    ink = ((gray < 235) | (hsv[..., 1] > 40)).astype(np.uint8)
    line_ink = (gray < thr).astype(np.uint8)   # darker drawn lines inside the shaded body
    if arg("--lightlines"):                   # dark filled shape with light drawn lines
        line_ink = ((gray > int(arg("--lightlines"))) & ink.astype(bool)).astype(np.uint8)
    if "--edges" in sys.argv:                 # shaded render: component edges from shading steps
        e = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), int(arg("--elo", 25)), int(arg("--ehi", 70)))
        line_ink = (line_ink | (e > 0)).astype(np.uint8)
else:
    ink = (gray < thr).astype(np.uint8)
    line_ink = ink

bridge_dbg = None
if arg("--bridge"):  # close small gaps by continuing lines along their direction (see vbridge.py)
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
    from vbridge import bridge
    bridge_dbg = img.copy()
    ink_b, nb = bridge(line_ink, float(arg("--bridge")), float(arg("--bridge-angle", 30)), debug=bridge_dbg)
    print(f"# bridged {nb} gaps", file=sys.stderr)
    if "--fill" in sys.argv:
        ink = (ink | ink_b).astype(np.uint8)
        line_ink = ink_b
    else:
        ink = line_ink = ink_b

# silhouette: close small gaps in the outline, flood the outside, keep the biggest blob
k = int(arg("--close", max(2, int(round(min(H, W) / 400)))))
sil_ink = ink
if arg("--thinout"):  # thin lines (propeller discs, dimension lines) don't bound the silhouette
    t = int(arg("--thinout"))
    sil_ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((2 * t + 1, 2 * t + 1), np.uint8))
closed = cv2.morphologyEx(sil_ink, cv2.MORPH_CLOSE, np.ones((2 * k + 1, 2 * k + 1), np.uint8))
pad = cv2.copyMakeBorder(closed, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
mask = np.zeros((H + 4, W + 4), np.uint8)
flood = pad.copy()
cv2.floodFill(flood, mask, (0, 0), 2)
sil = (flood[1:-1, 1:-1] != 2).astype(np.uint8)
if arg("--holes"):  # enclosed see-through areas (between skids and cabin): x,y in source-image px
    for p in arg("--holes").split(";"):
        hx, hy = (int(float(v)) for v in p.split(","))
        hx, hy, hw, hh = hx - x0, hy - y0, x1 - x0, y1 - y0
        for _ in range(rot // 90):
            hx, hy, hw, hh = hh - 1 - hy, hx, hh, hw
        if "--flip" in sys.argv:
            hx = hw - 1 - hx
        free = (closed == 0).astype(np.uint8)
        m = np.zeros((H + 2, W + 2), np.uint8)
        if 0 <= hy < H and 0 <= hx < W and free[hy, hx]:
            cv2.floodFill(free, m, (hx, hy), 2)
            sil[free == 2] = 0
# drop thin stuff (dimension lines, ground line, antennas) and keep the main blob(s)
op = int(arg("--open", max(1, int(round(min(H, W) / 260)))))
if op > 0:
    sil = cv2.morphologyEx(sil, cv2.MORPH_OPEN, np.ones((2 * op + 1, 2 * op + 1), np.uint8))
n, lab, stats, _ = cv2.connectedComponentsWithStats(sil, 8)
if n > 1:
    big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    keep = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.04 * stats[big, cv2.CC_STAT_AREA]]
    if "--onlybig" in sys.argv:
        keep = [big]
    sil = np.isin(lab, keep).astype(np.uint8)

ys, xs = np.where(sil)
bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
s = (bx1 - bx0) / LEN  # px per metre along the long axis
if view == "top":
    cy = (by0 + by1) / 2
    to_m = lambda px, py: ((px - bx0) / s, (cy - py) / s)
elif view == "front":
    cx = (bx0 + bx1) / 2
    to_m = lambda px, py: ((px - cx) / s, (by1 - py) / s)
else:
    to_m = lambda px, py: ((px - bx0) / s, (by1 - py) / s)
to_px = lambda mx, my: (
    (int(mx * s + bx0), int(cy - my * s)) if view == "top" else
    (int(mx * s + cx), int(by1 - my * s)) if view == "front" else
    (int(mx * s + bx0), int(by1 - my * s)))
eps = max(0.6, 0.0018 * (bx1 - bx0))


def poly(cnt):
    ap = cv2.approxPolyDP(cnt, eps, True)
    return [[round(v, 3) for v in to_m(p[0][0], p[0][1])] for p in ap]


cs, _ = cv2.findContours(sil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
outlines = [poly(c) for c in sorted(cs, key=cv2.contourArea, reverse=True) if cv2.contourArea(c) > 0.04 * sil.sum()]
# see-through holes inside the outline (only those punched with --holes are big enough to matter)
hc, hier = cv2.findContours(sil, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
holes = [poly(c) for i, c in enumerate(hc) if hier is not None and hier[0][i][3] >= 0 and cv2.contourArea(c) > 0.003 * sil.sum()] if arg("--holes") else []

# regions: enclosed white cells inside the silhouette, and solid ink blobs (filled black areas)
inside = cv2.erode(sil, np.ones((3, 3), np.uint8))
lines = cv2.dilate(line_ink, np.ones((2, 2), np.uint8))
cells = ((lines == 0) & (inside == 1)).astype(np.uint8)
amin = float(arg("--amin", 0.0015)) * sil.sum()
regions = []
n, lab, stats, _ = cv2.connectedComponentsWithStats(cells, 4)
for i in range(1, n):
    if stats[i, cv2.CC_STAT_AREA] < amin or stats[i, cv2.CC_STAT_AREA] > 0.6 * sil.sum():
        continue
    m = (lab == i).astype(np.uint8)
    m = cv2.dilate(m, np.ones((3, 3), np.uint8))  # grow back over the line
    c, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    regions.append({"pts": poly(max(c, key=cv2.contourArea)), "kind": "cell", "lab": i})
_li = line_ink if ("--fill" in sys.argv) else ink
dt = cv2.distanceTransform(_li, cv2.DIST_L2, 3)
lw = max(2.0, 2 * float(np.percentile(dt[_li > 0], 50))) if _li.any() else 2.0
ks = int(2.2 * lw) | 1
solid = cv2.morphologyEx(line_ink & inside, cv2.MORPH_OPEN, np.ones((ks, ks), np.uint8))
n2, lab2, stats2, _ = cv2.connectedComponentsWithStats(solid, 8)
for i in range(1, n2):
    if stats2[i, cv2.CC_STAT_AREA] < amin:
        continue
    c, _ = cv2.findContours((lab2 == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    regions.append({"pts": poly(max(c, key=cv2.contourArea)), "kind": arg("--solidkind", "dark")})


if arg("--glasshue"):
    lo, hi = [int(v) for v in arg("--glasshue").split(",")]
    gm = ((hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & (hsv[..., 1] > 45) & (inside == 1)).astype(np.uint8)
    gm = cv2.morphologyEx(gm, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n3, lab3, st3, _ = cv2.connectedComponentsWithStats(gm, 8)
    for i in range(1, n3):
        if st3[i, cv2.CC_STAT_AREA] > amin:
            c, _ = cv2.findContours((lab3 == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            regions.append({"pts": poly(max(c, key=cv2.contourArea)), "kind": "glass"})


def chk_scale():
    """Scale of the check image written below relative to the (rotated) crop."""
    sc = min(1.0, 1600 / W)
    return sc * (900 / (W * sc) if W * sc < 900 else 1.0)


def seeds(name):
    v = arg(name)
    pts = [tuple(float(t) for t in p.split(",")) for p in v.split(";")] if v else []
    if "--pxseeds" in sys.argv:  # seeds given as pixel positions in the check image
        f = chk_scale()
        pts = [to_m(x / f, y / f) for x, y in pts]
    elif "--imgseeds" in sys.argv:  # seeds given as pixel positions in the source image
        out = []
        for x, y in pts:
            x, y, w, h = x - x0, y - y0, x1 - x0, y1 - y0
            for _ in range(rot // 90):  # follow cv2.ROTATE_90_CLOCKWISE
                x, y, w, h = h - 1 - y, x, h, w
            if "--flip" in sys.argv:
                x = w - 1 - x
            out.append(to_m(x, y))
        pts = out
    return pts


for kind, name in (("glass", "--glass"), ("dark", "--dark"), ("cell", "--cell"), ("window", "--window")):
    for sx, sy in seeds(name):
        px, py = to_px(sx, sy)
        hit = None
        # a seed on solid ink (black-filled window, intake): take that ink blob itself
        nb, lb, sb, _ = cv2.connectedComponentsWithStats((line_ink & inside).astype(np.uint8), 8)
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                yy, xx = py + dy, px + dx
                if hit is None and 0 <= yy < H and 0 <= xx < W and lb[yy, xx] > 0 and sb[lb[yy, xx], cv2.CC_STAT_AREA] < 0.03 * sil.sum():
                    c, _ = cv2.findContours((lb == lb[yy, xx]).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                    pts_ = poly(max(c, key=cv2.contourArea))
                    if len(pts_) >= 3:
                        hit = {"pts": pts_, "kind": kind}
                        regions.append(hit)
        for r in regions:
            if hit is None and r["kind"] == "cell" and lab[py, px] == r.get("lab"):
                hit = r
        if hit is None:  # smallest region containing the point (a window, not the fuselage around it)
            best = None
            for r in regions:
                cnt = np.array([to_px(*p) for p in r["pts"]], np.int32)
                if cv2.pointPolygonTest(cnt, (px, py), False) >= 0:
                    a_ = cv2.contourArea(cnt)
                    if best is None or a_ < best[0]:
                        best = (a_, r)
            hit = best[1] if best else None
        if hit is None:  # small cell below the size cut: make a region for it
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    yy, xx = py + dy, px + dx
                    if hit is None and 0 <= yy < H and 0 <= xx < W and lab[yy, xx] > 0:
                        m = cv2.dilate((lab == lab[yy, xx]).astype(np.uint8), np.ones((3, 3), np.uint8))
                        c, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                        if cv2.contourArea(max(c, key=cv2.contourArea)) < 0.2 * sil.sum():
                            hit = {"pts": poly(max(c, key=cv2.contourArea)), "kind": kind}
                            regions.append(hit)
        if hit and kind != "cell":
            cnt = np.array([to_px(*p) for p in hit["pts"]], np.int32)
            if cv2.contourArea(cnt) > float(arg("--bigregion", 0.08)) * sil.sum():   # never paint the body itself
                print(f"# seed {sx},{sy} landed on a large region; skipped", file=sys.stderr)
                hit = None
                continue
        if hit:
            hit["kind"] = kind
        else:
            print(f"# seed {sx},{sy} hit nothing", file=sys.stderr)

if "--autowin" in sys.argv and view in ("side", "front"):
    # small enclosed cells are windows: cabin windows in the upper half of the body, glass at the nose / centre
    known = {r.get("lab"): r for r in regions if r.get("lab")}
    sil_area = sil.sum()
    colspan = {}
    # typical window size: median of the small, window-shaped cells (doors and panels are much bigger)
    cand = [stats[i][4] for i in range(1, n) if 6 <= stats[i][4] <= 0.004 * sil_area and 0.4 < stats[i][2] / max(stats[i][3], 1) < 2.5]
    win_a = float(np.median(cand)) if cand else 0
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if i in known and (known[i]["kind"] != "cell" or a > 0.012 * sil_area):
            continue
        if (i not in known and a > 0.004 * sil_area) or a < 6 or not (0.25 < w / max(h, 1) < 4):
            continue
        if view == "side" and win_a and a > 3.0 * win_a:
            continue  # a door or panel, not a cabin window
        cx, cy = x + w / 2, y + h / 2
        col = int(cx)
        if col not in colspan:
            ys_ = np.where(sil[:, col])[0]
            colspan[col] = (ys_.min(), ys_.max()) if len(ys_) else (0, 0)
        top_, bot_ = colspan[col]
        if view == "side":
            if not (top_ < cy < top_ + 0.62 * (bot_ - top_)):
                continue
            kind = "glass" if (cx - bx0) < 0.13 * (bx1 - bx0) else "window"
        else:
            if abs(cx - (bx0 + bx1) / 2) > 0.08 * (bx1 - bx0) or not (by0 + 0.3 * (by1 - by0) < cy < by0 + 0.72 * (by1 - by0)):
                continue
            kind = "glass"
        if i in known:
            known[i]["kind"] = kind
            continue
        m = cv2.dilate((lab == i).astype(np.uint8), np.ones((3, 3), np.uint8))
        c, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cc = max(c, key=cv2.contourArea)
        pts_ = [[round(v, 3) for v in to_m(p[0][0], p[0][1])] for p in cv2.approxPolyDP(cc, 0.8, True)]
        if len(pts_) >= 3:
            regions.append({"pts": pts_, "kind": kind})
for r in regions:
    r.pop("lab", None)

out = {"outline": outlines, **({"holes": holes} if holes else {}), "regions": regions, "px_per_m": round(s, 3),
       "extent": [round((bx1 - bx0) / s, 2), round((by1 - by0) / s, 2)]}
print(json.dumps(out))

# check image with a metre grid for picking seeds
chk = img.copy()
for i in range(int(LEN) + 2):
    for f in (0.0, 0.5):
        X = int(bx0 + (i + f) * s) if view != "front" else int(cx + (i + f - LEN / 2) * s)
        cv2.line(chk, (X, 0), (X, H), (60, 60, 255) if f == 0 else (190, 190, 255), 1)
    cv2.putText(chk, str(i if view != "front" else round(i - LEN / 2)), (int(bx0 + i * s) if view != "front" else int(cx + (i - LEN / 2) * s), 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 200), 1)
for j in range(-12, 14):
    Y = int((cy if view == "top" else by1) - j * s)
    if 0 <= Y < H:
        cv2.line(chk, (0, Y), (W, Y), (255, 150, 60), 1)
        cv2.putText(chk, str(j), (2, Y - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (200, 90, 0), 1)
ov = chk.copy()
cv2.drawContours(ov, cs, -1, (0, 160, 0), 2)
for r in regions:
    cnt = np.array([to_px(*p) for p in r["pts"]], np.int32)
    col = {"glass": (200, 150, 60), "dark": (40, 40, 40), "cell": (0, 200, 255), "window": (90, 90, 90)}[r["kind"]]
    cv2.polylines(ov, [cnt], True, col, 1)
    if r["kind"] != "cell":
        cv2.fillPoly(ov, [cnt], col)
chk = cv2.addWeighted(ov, 0.6, chk, 0.4, 0)
scale = min(1.0, 1600 / W)
chk = cv2.resize(chk, (int(W * scale * 1.0), int(H * scale)), interpolation=cv2.INTER_AREA) if scale < 1 else chk
if chk.shape[1] < 900:
    f = 900 / chk.shape[1]
    chk = cv2.resize(chk, (900, int(chk.shape[0] * f)), interpolation=cv2.INTER_CUBIC)
cv2.imwrite(f"check-{code}-{view}.png", chk)
if bridge_dbg is not None:   # where gaps were bridged, in red on the source crop
    cv2.imwrite(f"bridge-{code}-{view}.png", bridge_dbg)
