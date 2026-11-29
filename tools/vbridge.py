"""Close small gaps in line drawings by continuing lines along their own direction.

Used by vtrace.py (--bridge N). Pure numpy/opencv; development tool only.

A gap is closed when a loose line end
  * points at another loose end within N px, the two ends roughly face each other and the
    joining segment follows both directions (end-to-end), or
  * runs into another line within N px when continued straight ahead (end-to-line, e.g. a
    leading edge that stops just short of the fuselage).
Ends with nothing in line within N px are left open, so real openings stay open.
"""
import math

import cv2
import numpy as np


def thin(img):
    """Zhang-Suen thinning of a 0/1 image."""
    s = (img > 0).astype(np.uint8).copy()
    s = np.pad(s, 1)
    while True:
        changed = False
        for step in (0, 1):
            p2 = s[:-2, 1:-1]; p3 = s[:-2, 2:]; p4 = s[1:-1, 2:]; p5 = s[2:, 2:]
            p6 = s[2:, 1:-1]; p7 = s[2:, :-2]; p8 = s[1:-1, :-2]; p9 = s[:-2, :-2]
            c = s[1:-1, 1:-1]
            nb = [p2, p3, p4, p5, p6, p7, p8, p9]
            B = sum(n.astype(np.int16) for n in nb)
            seq = nb + [p2]
            A = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.int16) for i in range(8))
            if step == 0:
                m = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                m = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            rem = (c == 1) & (B >= 2) & (B <= 6) & (A == 1) & m
            if rem.any():
                c[rem] = 0
                changed = True
        if not changed:
            break
    return s[1:-1, 1:-1]


_NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _endpoints(sk):
    k = np.ones((3, 3), np.uint8)
    n = cv2.filter2D(sk, -1, k, borderType=cv2.BORDER_CONSTANT) - sk
    ys, xs = np.where((sk == 1) & (n == 1))
    return list(zip(ys, xs))


def _direction(sk, y, x, steps):
    """Walk back along the skeleton from an end; return unit vector pointing out of the end, and the walked pixels."""
    H, W = sk.shape
    path = [(y, x)]
    seen = {(y, x)}
    cy, cx = y, x
    for _ in range(steps):
        nxt = None
        for dy, dx in _NB:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H and 0 <= nx < W and sk[ny, nx] and (ny, nx) not in seen:
                nxt = (ny, nx)
                break
        if nxt is None:
            break
        seen.add(nxt)
        path.append(nxt)
        cy, cx = nxt
    if len(path) < 4:
        return None, path
    by, bx = np.mean(path[len(path) // 2:], axis=0)
    vy, vx = y - by, x - bx
    L = math.hypot(vy, vx)
    if L < 1e-6:
        return None, path
    return (vy / L, vx / L), path


def bridge(ink, maxgap, max_angle=30, width=None, debug=None):
    """Return a copy of the 0/1 ink image with small gaps closed, and the number of bridges drawn."""
    ink = (ink > 0).astype(np.uint8)
    sk = thin(ink)
    H, W = ink.shape
    if width is None:
        dt = cv2.distanceTransform(ink, cv2.DIST_L2, 3)
        width = max(1, int(round(2 * float(np.median(dt[sk > 0]))))) if sk.any() else 1
    steps = max(8, int(maxgap * 0.8))
    ends = []
    for y, x in _endpoints(sk):
        d, path = _direction(sk, y, x, steps)
        if d is not None:
            ends.append((y, x, d, set(path)))
    short = [len(e[3]) < max(4, steps // 3) for e in ends]   # dashes: only short end-to-end joins
    cos_a = math.cos(math.radians(max_angle))
    cands = []
    # end-to-end
    for i in range(len(ends)):
        yi, xi, di, _ = ends[i]
        for j in range(i + 1, len(ends)):
            yj, xj, dj, _ = ends[j]
            vy, vx = yj - yi, xj - xi
            dist = math.hypot(vy, vx)
            if dist < 1.5 or dist > maxgap:
                continue
            if (short[i] or short[j]) and dist > max(6.0, 0.25 * maxgap):
                continue
            uy, ux = vy / dist, vx / dist
            a = di[0] * uy + di[1] * ux          # end i points towards j
            b = -(dj[0] * uy + dj[1] * ux)       # end j points towards i
            if a > cos_a and b > cos_a:
                # the other end must lie (almost) on each line's continuation, not just roughly ahead
                off_i = abs(di[0] * vx - di[1] * vy)   # lateral offset of j from i's extension
                off_j = abs(dj[0] * vx - dj[1] * vy)
                tol = max(2.5, 0.12 * dist)
                if off_i <= tol and off_j <= tol:
                    cands.append((dist * (1 + (off_i + off_j) / tol), "ee", i, j, (yj, xj)))
    # end-to-line: continue straight ahead until another stroke is hit
    for i, (y, x, d, own) in enumerate(ends):
        if short[i]:
            continue
        gap_seen = 0
        for t in range(1, int(maxgap) + 1):
            py, px = int(round(y + d[0] * t)), int(round(x + d[1] * t))
            if not (0 <= py < H and 0 <= px < W):
                break
            if ink[py, px]:
                if gap_seen >= 2 and (py, px) not in own:
                    cands.append((t * 1.3, "el", i, None, (py, px)))
                    break
                if gap_seen >= 2:
                    break
            else:
                gap_seen += 1
    cands.sort(key=lambda c: c[0])
    used = set()
    out = ink.copy()
    n = 0
    for score, kind, i, j, tgt in cands:
        if i in used or (j is not None and j in used):
            continue
        y, x = ends[i][0], ends[i][1]
        cv2.line(out, (int(x), int(y)), (int(tgt[1]), int(tgt[0])), 1, width)
        used.add(i)
        if j is not None:
            used.add(j)
        n += 1
        if debug is not None:
            cv2.line(debug, (int(x), int(y)), (int(tgt[1]), int(tgt[0])), (0, 0, 255), max(2, width))
    return out, n
