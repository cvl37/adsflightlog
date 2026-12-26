"""Aircraft specs by ICAO type code.

Dimensions are in metres, taken from manufacturers' airport planning
documents and three-view drawings where available, rounded to what is visible
at card size. Variants are built from their family base with ``replace``, so
the differences between them are explicit here.
"""

from __future__ import annotations

from dataclasses import replace

from .draw import Engine, Spec, Tip

SPECS: dict[str, Spec] = {}

# Types whose parametric shapes were measured off planning manuals or 3-view drawings with the
# generate-three-view-vector-image method; the source comment above each family block has the details.
# ``refine-family`` reads this to tell what is done, so add a type here when (and only when) it has been
# measured. Field values can't tell: the true side view and floor doors are defaults for every type.
MEASURED: dict[str, tuple[str, ...]] = {
    "737": ("B733", "B734", "B735", "B736", "B737", "B738", "B739", "P8", "B37M", "B38M", "B39M", "B3XM"),
    "A320": ("A318", "A319", "A320", "A321", "A19N", "A20N", "A21N"),
    "E-Jet": ("E170", "E75S", "E75L", "E190", "E195", "E290", "E295"),
    "A220": ("BCS1", "BCS3"),
    "757": ("B752", "B753"),
    "767": ("B762", "B763", "B764"),
    "777": ("B772", "B77L", "B773", "B77W", "B779"),
    "787": ("B788", "B789", "B78X"),
    "747": ("B742", "B743", "B744", "B748"),
    "A330/A340": ("A332", "A333", "A338", "A339", "MRTT", "A342", "A343", "A345", "A346"),
    "A350": ("A359", "A35K"),
    "A380": ("A388",),
    "light aircraft and business jets": (
        "C172", "P28A", "SR20", "DA40", "DA42", "TBM9", "PC12", "PC24", "C510", "C25A", "C56X", "C68A", "PRM1", "H25B",
        "E55P", "E135", "CL35", "CL60", "GL7T", "GLF4", "GA6C", "FA7X"),
}
# Official dimensions only: the scanned A300 / A310 3-views were too inconsistent to measure, so their
# shapes are still the earlier fit. Not measured.
DIMENSIONS_ONLY = ("A306", "A30B", "A310")


# Types drawn from their measured shapes in the traced style too, because those are at least as accurate
# as the outline traced earlier. Each family adds itself next to its block; the trace assignments and
# traced/*.json stay, so removing that line brings the outline back.
PARAMETRIC: set[str] = set()


def is_measured(code: str) -> bool:
    return any(code in codes for codes in MEASURED.values())


def add(code: str, spec: Spec) -> Spec:
    SPECS[code] = spec
    return spec


def fan(z, dia, length, fwd=0.65, drop=0.2, chevrons=False):
    return Engine("wing", z=z, dia=dia, length=length, fwd=fwd, drop=drop, chevrons=chevrons)


def wing_abs(L, W, span, root, kink, tip, z_kink, *, crank=True):
    """Wing fields from a measured planform in absolute metres (x from the nose tip, z from the
    centreline): root = (LE, TE) at the side of the body (z = W/2), kink = (LE, TE) at z_kink (where
    the unswept inboard trailing edge ends and, with crank, the more swept inboard leading edge
    meets the outboard one), tip = (LE, TE) at z = span/2 with the LE extended to the tip."""
    import math
    semi = span / 2 - W / 2
    zk = z_kink - W / 2
    sw = math.degrees(math.atan((tip[0] - kink[0]) / (span / 2 - z_kink)))
    sw_in = math.degrees(math.atan((kink[0] - root[0]) / zk))
    out = dict(span=span, wing_x=root[0] / L, root=round(root[1] - root[0], 3), kink=round(zk / semi, 4),
               kink_chord=round(kink[1] - kink[0], 3), tip=round(tip[1] - tip[0], 3))
    if crank:
        out.update(sweep=round(sw, 2), sweep_in=round(sw_in, 2))
    else:
        out.update(sweep=round(math.degrees(math.atan((tip[0] - root[0]) / semi)), 2))
    return out


def fan_abs(w, L, W, z, inlet, cowl_end, dia, gc, *, core_end=None, **kw):
    """Wing-mounted fan placed in metres: nacelle centre z from the centreline, inlet lip and fan-cowl
    end x from the nose; w = the wing fields from wing_abs (length = fan cowl / 0.8, as Engine expects)."""
    import math
    semi = w["span"] / 2 - W / 2
    zz = z - W / 2
    zb = w["kink"] * semi
    tin = math.tan(math.radians(w.get("sweep_in", w["sweep"])))
    le = w["wing_x"] * L + min(zz, zb) * tin + max(0.0, zz - zb) * math.tan(math.radians(w["sweep"]))
    length = (cowl_end - inlet) / 0.8
    core = (core_end - cowl_end) / length if core_end else 0.12
    return Engine("wing", z=round(zz / semi, 4), dia=dia, length=round(length, 3), fwd=round((le - inlet) / length, 3),
                  gc=gc, core=round(core, 3), **kw)


# ------------------------------------------------------------ Boeing 737
# Sources: Boeing "737 Airplane Characteristics for Airport Planning" D6-58325-7 Rev C (Oct 2025,
# 737-600/-700/-800/-900, incl. winglet versions) and D6-58325-6 Rev E (Nov 2023, 737-300/-400/-500): their
# 3-views are vector drawings in the PDF, so outlines were cut numerically (nose, tail cone, fin, stabiliser,
# planform, doors, exits, nacelle, head-on dihedral); 737 MAX D6-38A004 Rev K (Jul 2025, raster 3-views:
# windows, tail cone, LEAP-1B nacelle, split winglet, keel 1.27-1.55 m). Plugs from the labelled fuselage
# lengths, wheelbases and inlet positions. L is the FUSELAGE length (38.02 m on the -800); the 39.47 m
# overall length runs to the stabiliser tips. Fin, stabiliser and wing differ per generation (the
# Classic has a 6.2 m fin and a 28.9 m wing). Both wings have a more swept inboard leading edge out to
# the engine. Positions are metres from the nose tip of the -800 / -300 / MAX 8 and move with the plugs
# ahead of (fwd) and behind (aft) the wing.
_NG_NOSE = dict(
    nose_top=((0.0, 0.367), (0.05, 0.428), (0.1, 0.448), (0.25, 0.487), (0.5, 0.527), (0.75, 0.560), (1.0, 0.596),
              (1.25, 0.637), (1.5, 0.690), (1.75, 0.739), (2.0, 0.777), (2.5, 0.836), (3.0, 0.876), (3.5, 0.902),
              (4.0, 0.918), (4.5, 0.937), (5.0, 0.952), (5.5, 0.963), (6.0, 0.973), (7.0, 0.994), (8.0, 1.0)),
    nose_bot=((0.0, 0.367), (0.05, 0.307), (0.1, 0.283), (0.25, 0.245), (0.5, 0.209), (0.75, 0.177), (1.0, 0.146),
              (1.25, 0.117), (1.5, 0.094), (1.75, 0.074), (2.0, 0.057), (2.5, 0.023), (3.0, 0.007), (3.5, 0.0)),
    ck=(1.5, 2.95, 0.58, 0.65, 0.65, 0.53), belly_line=0.30,
)
# 737NG blended winglet (-800W page): 2.85 m above the tip chord, top chord 0.56 m starting 1.84 m aft
# of the tip LE, ~14 deg cant, adds 0.74 m a side (35.79 m)
NG_WINGLET = Tip(up=2.85, up_le=1.84, up_c=0.56, x0=0.0, x1=1.5, blend=1.0, cant=14, reach=0.74)
# MAX "AT" split winglet: the blades split at z = 16.65 m; upper blade 2.2 m up, leaning out 31 deg; lower
# blade 0.74 m down, leaning out 61 deg; 35.92 m over the blade tips
MAX_AT = Tip(up=2.2, up_le=1.7, up_c=0.35, x0=0.05, x1=1.6, down=0.74, down_le=1.15, down_c=0.3,
             cant=31, down_cant=61, reach=1.31)


def _b737(base, name, fwd, aft, doors, exits, main_gear, *, ref_L, ref_fin, ref_stab, ref_wing, win_from=None, win_to=None,
          ng=4.09, **kw):
    """737 variant: fwd / aft = fuselage plugs (m) ahead of and behind the wing vs the reference
    (ref_* in metres from the nose on the reference type); doors and exits as absolute front edges (m)."""
    L = ref_L + fwd + aft
    return replace(base, name=name, L=L, wing_x=(ref_wing + fwd) / L, fin_x=(ref_fin + fwd + aft) / L,
                   stab_x=(ref_stab + fwd + aft) / L, nose_gear=ng / L, main_gear=(main_gear / L,), doors=tuple(d / L for d in doors),
                   exits=tuple(e / L for e in exits), win_from=(win_from or doors[0] + 1.5) / L,
                   win_to=(win_to or doors[-1] - 1.35) / L, **kw)


# --- Next Generation (-600/-700/-800/-900): measured on the -800 (fuselage 38.02 m)
_NGW = wing_abs(38.02, 3.76, 34.32, root=(14.98, 21.45), kink=(17.62, 21.45), tip=(23.44, 24.95), z_kink=5.70)
B737NG = Spec(
    "Boeing 737-800", L=38.02, D=4.01, W=3.76, **_NG_NOSE,
    # tail cone: keel turns up 12.5 m from the end, APU cap 0.67-0.85 D
    tail_len=3.11, tail_top=0.853, tail_bot=0.672, tail_te=6.0, tail_be=1.73,
    # wing: LE 34.6 deg inboard, 26.9 deg outboard of the engine, unswept inboard TE to z = 5.70 m
    **_NGW, dihedral=6.0, wing_y=0.18, wingtip="plain", look_up=0.0, wing_t=0.04,
    flap_tracks=(0.145, 0.293, 0.468), track_len=0.9,
    # fin: LE 35.7 deg, 7.6 m above the crown (7.78 m on the NG drawing, 7.0 m on the MAX one), long dorsal fillet
    fin_root=5.23, fin_tip=1.18, fin_h=7.6, fin_sweep=35.7, dorsal=0.572, dorsal_h=0.204, fin_tip_r=0.6,
    # stabiliser: 14.35 m span, 36.4 deg LE, ~8 deg dihedral (head-on view)
    stab_span=14.35, stab_root=3.95, stab_tip=1.33, stab_sweep=36.4, stab_y=0.82, stab_dihedral=8, stab_body=0.95,
    win_y=0.616, win_pitch=0.508,
    # Type I doors 0.86 x 1.84 m, sill 1.41 m above the keel
    door_w=0.86, door_y=0.358, door_h=0.467, floor_doors=True,
    # CFM56-7B: inlet 13.52 m, fan cowl 3.24 m, flattened nacelle (1.85 m tall, ~2.3 m wide)
    engines=[fan_abs(_NGW, 38.02, 3.76, 4.83, 13.52, 16.76, 1.85, 0.50, core_end=17.60, wide=1.35)],
    gear_h=1.06, nose_gear=4.09 / 38.02, wheel_d=1.14, nose_wheel_d=0.69, track=5.72, belly_fairing=0.10,
)
_NG = dict(ref_L=38.02, ref_fin=31.84, ref_stab=33.54, ref_wing=14.98)
B737NG = _b737(B737NG, "Boeing 737-800", 0.0, 0.0, (4.325, 31.525), (16.57, 17.66), 19.69, **_NG)
add("B738", replace(B737NG, tipdev=NG_WINGLET, wingtip="winglet", winglet_h=2.85))
add("B737", _b737(SPECS["B738"], "Boeing 737-700", -3.00, -2.84, (4.325, 25.69), (14.67,), 16.69, **_NG))
add("B736", _b737(B737NG, "Boeing 737-600", -4.37, -3.86, (4.34, 23.54), (13.23,), 15.32, **_NG))
add("B739", _b737(SPECS["B738"], "Boeing 737-900", 1.57, 1.08, (4.32, 34.21), (17.86, 18.94), 21.26, **_NG))
add("P8", replace(_b737(B737NG, "Boeing P-8 Poseidon", 0.0, 0.0, (4.325,), (), 19.69, **_NG),
                  span=37.64, wingtip="raked", windows=False))

# --- MAX: MAX 8 = -800 fuselage with a 1.1 m longer, pointed tail cone (39.12 m), LEAP-1B, AT winglet,
# taller nose gear (keel 1.28 m above the ground)
_MXW = wing_abs(39.12, 3.76, 33.30, root=(14.98, 21.45), kink=(17.62, 21.45), tip=(23.18, 24.79), z_kink=5.70)
B737MAX = replace(
    B737NG, name="Boeing 737 MAX 8", L=39.12, **_MXW, tipdev=MAX_AT, wingtip="at", winglet_h=2.2,
    tail_len=2.90, tail_top=0.87, tail_bot=0.74, tail_te=6.0, tail_be=1.55,
    # LEAP-1B: inlet 13.07 m, fan cowl to 16.85 m, 2.38 m tall, nearly round head-on, chevrons
    engines=[fan_abs(_MXW, 39.12, 3.76, 4.82, 13.07, 16.85, 2.38, 0.43, core_end=17.5, wide=1.04, chevrons=True)],
    gear_h=1.28,
)
_MX = dict(ref_L=39.12, ref_fin=31.84, ref_stab=33.54, ref_wing=14.98)
add("B38M", _b737(B737MAX, "Boeing 737 MAX 8", 0.0, 0.0, (4.63, 31.56), (16.65, 17.65), 19.69, win_to=29.95 + 0.25, **_MX))
add("B37M", _b737(B737MAX, "Boeing 737 MAX 7", -2.23, -1.69, (4.63, 27.65), (14.42, 15.42), 17.45, **_MX))
# MAX 9 / MAX 10: a mid-cabin exit door behind the wing
add("B39M", _b737(B737MAX, "Boeing 737 MAX 9", 1.58, 1.06, (4.63, 26.49, 34.20), (18.23, 19.23), 21.26,
                  win_past_doors=True, **_MX))
add("B3XM", _b737(B737MAX, "Boeing 737 MAX 10", 2.60, 1.71, (4.63, 27.52, 35.89), (19.25, 20.25), 22.43,
                  win_past_doors=True, gear_h=1.35, **_MX))

# ------------------------------------------------------------ Airbus A320 family
# Sources: Airbus A321 "Aircraft Characteristics - Airport and Maintenance Planning" (Mar 2022:
# nose gear 5.07 m, wheelbase 16.90 m, door centres 5.02 / 13.84 / 24.79 / 36.58 m, engine inlet
# 15.46 m (CFM56) / 15.40 m (LEAP), tip chord 1.50 m, fence 1.82 m long, ground clearances); published
# wheelbases A318 10.25 / A319 11.04 / A320 12.64 m; wing, tail and tail-cone shapes measured off
# Julien.scavini's A318-A321 "v1.0" 3-views (Wikimedia Commons, CC BY-SA 3.0); sharklet from the
# doc8643 A20N 3-view and the A321neo clearances (top 2.6 m above the tip).
#
# Wing and tail are common to the family. A variant adds or removes fuselage ahead of the wing
# (moving wing, engines, main gear and overwing exits) and behind it (moving the tail), so
# positions are kept in metres for the A320 and converted per variant.
A320_FENCE = Tip(up=0.52, up_le=1.82, down=0.45, down_le=1.50, x0=0.85, x1=1.55)
A320_SHARKLET = Tip(up=2.6, up_le=2.38, up_c=0.40, x0=0.0, x1=1.5, blend=0.85, cant=4, reach=0.85)

_A320_M = dict(wing=12.68, fin=29.77, stab=32.07, nose_gear=5.07, main_gear=5.07 + 12.64)


def _a320(name, L, fwd, doors, exits, base=None, **kw):
    """A320-family variant. fwd: fuselage added ahead of the wing (m, vs the A320); doors: door
    centres from the nose (m); exits: overwing exit front edges, metres behind the wing root LE
    (A321neo-ACF: exit centres 18.70 / 19.54 m with the wing root LE at 16.95 m)."""
    aft = L - 37.57
    m = _A320_M
    wing = m["wing"] + fwd
    return replace(base or A320, name=name, L=L,
                   wing_x=wing / L, fin_x=(m["fin"] + aft) / L, stab_x=(m["stab"] + aft) / L,
                   nose_gear=m["nose_gear"] / L, main_gear=((m["main_gear"] + fwd) / L,),
                   doors=tuple((c - 0.405) / L for c in doors), exits=tuple((wing + e) / L for e in exits),
                   # cabin windows from behind door 1 to just ahead of the last door
                   win_from=(doors[0] + 0.95) / L, win_to=(doors[-1] - 0.75) / L, **kw)


A320 = Spec(
    "Airbus A320", L=37.57, D=4.14, W=3.95, span=34.1,
    nose_top=((0.0, 0.34), (0.1, 0.42), (0.25, 0.48), (0.5, 0.525), (0.75, 0.57), (1.0, 0.59), (1.25, 0.62),
              (1.5, 0.68), (1.75, 0.74), (2.0, 0.79), (2.5, 0.86), (3.0, 0.92), (3.5, 0.96), (4.0, 0.98), (4.5, 1.0)),
    nose_bot=((0.0, 0.30), (0.05, 0.25), (0.1, 0.233), (0.25, 0.183), (0.5, 0.142), (0.75, 0.108), (1.0, 0.083),
              (1.5, 0.05), (2.0, 0.031), (2.5, 0.016), (3.0, 0.006), (3.6, 0.0)),
    ck=(1.35, 3.45, 0.59, 0.75, 0.75, 0.59, 0.60), ck_frames=(0.38, 0.72), belly_line=0.32,
    tail_len=2.9, tail_top=0.866, tail_bot=0.725, tail_te=2.8, tail_be=1.5,
    # wing: root chord at the side of the body, unswept inboard trailing edge to the kink
    root=6.27, kink=0.305, kink_chord=3.79, tip=1.50, sweep=27.3, dihedral=5.9, wing_y=0.21,
    wingtip="fence", tipdev=A320_FENCE, flap_tracks=(0.20, 0.44, 0.69), track_len=0.8, look_up=0.0, wing_t=0.04,
    root_fairing=(2.23, 8.77, 0.41),
    fin_root=5.47, fin_tip=2.0, fin_h=5.9, fin_sweep=40.2, dorsal=0.27, dorsal_h=0.18, fin_tip_r=0.3, rudder=0.32,
    stab_span=12.45, stab_root=3.43, stab_tip=1.25, stab_sweep=33.3, stab_y=0.66,
    stab_dihedral=11, stab_body=1.0, stab_fairing=0.3, elevator=0.33,
    win_y=0.66, win_from=0.16, win_to=0.80, win_pitch=0.53,
    # Type C doors (0.81 x 1.85 m) with the sill on the cabin floor (Airbus: ~1.7 m above the belly)
    door_y=0.40, door_h=0.45, door_w=0.81, floor_doors=True,
    # CFM56-5: inlet at 11.19 m, fan cowl ends 3.45 m behind it, long core cowl; low point ~0.65 m
    engines=[Engine("wing", z=0.2504, dia=2.1, length=4.3, fwd=0.80, gc=0.65, core=0.44)],
    gear_h=1.85, wheel_d=1.17, track=7.59,
    belly_fairing=0.2,
)
# door and exit layouts: A320 door 1, two overwing exits, aft door; A318/A319 one overwing exit;
# A321ceo four doors and no overwing exits; A321neo Cabin Flex (ACF, standard since ~2020) deletes door 2,
# adds two overwing exits and moves door 3 aft (Airbus A321 AC, figure 2-7-0-991-047)
A320 = _a320("Airbus A320", 37.57, 0.0, (5.02, 29.64), (1.50, 2.34))
add("A320", A320)
add("A319", _a320("Airbus A319", 33.84, -1.60, (5.02, 25.91), (1.95,)))
add("A318", _a320("Airbus A318", 31.44, -2.39, (5.02, 23.51), (1.69,),
                  fin_h=6.7))  # taller fin: 12.56 m overall height vs 11.76 m
add("A321", _a320("Airbus A321", 44.51, 4.27, (5.02, 13.84, 24.79, 36.58), ()))

# neo: LEAP-1A / PW1100G nacelle, inlet 11.13 m, low point ~0.52 m; sharklets
A20N = replace(A320, name="Airbus A320neo", wingtip="sharklet", winglet_h=2.6, tipdev=A320_SHARKLET,
               engines=[Engine("wing", z=0.2504, dia=2.45, length=4.6, fwd=0.76, gc=0.52, core=0.30)])
add("A20N", A20N)
add("A19N", _a320("Airbus A319neo", 33.84, -1.60, (5.02, 25.91), (1.95,), base=A20N))
add("A21N", _a320("Airbus A321neo", 44.51, 4.27, (5.04, 26.82, 36.47), (1.50, 2.34), base=A20N))
PARAMETRIC.update(MEASURED["A320"])

# ------------------------------------------------------------ Embraer E-Jets
# E190 / E195 and E190-E2 / E195-E2. Sources: Embraer E190 Airport Planning Manual APM-1901 (Rev 24,
# Nov 2024: general dimensions, door drawings, ground clearances, cabin cross-section 3.35 x 3.01 m,
# nose gear 4.13 m, wheelbase 13.83 m) and E-Jets E2 APM-5824 (Rev 25: E190-E2 / E195-E2 general
# dimensions, wheelbases 12.77 / 15.71 m, aft door 27.60 / 32.87 m). Shapes measured off the APM
# 3-views (the E190 side and plan views are printed ~9 % squashed vertically; scaled by the
# cross-section and the span). Embraer publishes no E195 APM: its plugs (0.76 m ahead of the wing,
# 1.65 m behind it, total 2.41 m) are measured off the doc8643 E195 3-view.
E190_WINGLET = Tip(up=1.7, up_le=2.24, up_c=0.30, x0=0.0, x1=1.55, blend=0.9, cant=18, reach=0.51)


def _ejet(base, name, L, wing, fin, stab, nose_gear, main_gear, doors, exits, aft_win, **kw):
    """E-Jet variant placed in metres from the nose: wing root LE at the side of the body, fin and
    stabiliser root LEs, gear, door front edges, overwing exit front edges, last window centre."""
    return replace(base, name=name, L=L, wing_x=wing / L, fin_x=fin / L, stab_x=stab / L,
                   nose_gear=nose_gear / L, main_gear=(main_gear / L,),
                   doors=tuple(d / L for d in doors), exits=tuple(e / L for e in exits),
                   win_from=6.64 / L, win_to=(aft_win + 0.05) / L, **kw)


E190 = Spec(
    "Embraer E190", L=36.24, D=3.35, W=3.01, span=27.70,
    nose_top=((0.0, 0.24), (0.05, 0.285), (0.1, 0.308), (0.2, 0.338), (0.3, 0.372), (0.5, 0.422), (0.75, 0.476),
              (1.0, 0.53), (1.5, 0.614), (2.0, 0.71), (2.5, 0.815), (3.0, 0.895), (3.5, 0.943), (4.0, 0.973),
              (4.5, 0.991), (5.0, 0.998), (5.6, 1.0)),
    nose_bot=((0.0, 0.24), (0.05, 0.195), (0.1, 0.183), (0.2, 0.165), (0.3, 0.148), (0.5, 0.123), (0.75, 0.099),
              (1.0, 0.081), (1.5, 0.057), (2.0, 0.039), (2.5, 0.026), (3.0, 0.015), (3.5, 0.008), (4.0, 0.004), (4.6, 0.0)),
    ck=(1.72, 3.28, 0.618, 0.783, 0.783, 0.65, 0.65), ck_frames=(0.3,), belly_line=0.30,
    # cockpit glazing (same nose on every E-Jet): a raked two-pane windshield and a rounded side window;
    # from above the windshield is a curved band round the nose; head-on, flat-topped front panes and
    # steeply leaning side panes (E190 APM side and plan views, E175 APM head-on view)
    ck_side=((0.02, ((1.737, 0.649), (2.288, 0.639), (2.670, 0.783), (2.394, 0.785))),
             (0.08, ((2.462, 0.639), (2.777, 0.782), (3.281, 0.778), (3.277, 0.621)))),
    ck_top=((0.05, ((1.706, 0.06), (1.724, 0.30), (1.816, 0.545), (1.981, 0.768), (2.256, 0.949), (2.659, 0.715),
                    (2.494, 0.545), (2.402, 0.343), (2.366, 0.182), (2.355, 0.069))),
            (0.07, ((2.439, 0.99), (3.246, 1.281), (3.264, 1.03), (2.751, 0.788)))),
    ck_front=((0.03, ((0.072, 0.783), (0.703, 0.783), (0.943, 0.640), (0.072, 0.644))),
              (0.05, ((0.804, 0.780), (1.018, 0.783), (1.297, 0.617), (1.069, 0.633), (0.943, 0.666)))),
    # tail cone: keel turns up 12.2 m from the end, APU exhaust cap 0.70-0.84 D
    tail_len=3.654, tail_top=0.86, tail_bot=0.707, tail_te=2.0, tail_be=1.5,
    # wing: 26.6 deg LE, unswept inboard TE to the kink at 5.1 m from the centreline; span over the
    # wing tips 27.70 m, the canted winglets add 0.51 m a side (28.72 m)
    root=5.44, kink=0.290, kink_chord=3.64, tip=1.54, sweep=26.6, dihedral=3.5, wing_y=0.24,
    wingtip="winglet", winglet_h=1.7, tipdev=E190_WINGLET,
    flap_tracks=(0.19, 0.39, 0.65), track_len=0.75, look_up=0.0, wing_t=0.04,
    root_fairing=(2.8, 8.9, 0.40),
    # fin: 5.2 m tall, 40.6 deg LE with a long straight dorsal ramp; 6 deg stabiliser dihedral
    fin_root=4.61, fin_tip=1.44, fin_h=5.19, fin_sweep=40.6, dorsal=0.34, dorsal_h=0.20, fin_tip_r=0.4, rudder=0.35,
    stab_span=12.08, stab_root=3.0, stab_tip=0.91, stab_sweep=34.6, stab_y=0.743,
    stab_dihedral=6, stab_body=1.0, stab_fairing=0.3, elevator=0.30,
    win_y=0.675, win_pitch=0.806, win_w=0.30, win_h=0.36,
    # L1 0.85 x 1.89 m door, sill 1.20 m above the keel; one Type III exit a side
    door_y=0.358, door_h=0.56, door_w=0.88, floor_doors=True,
    # CF34-10E: inlet 12.08 m, fan cowl 2.75 m, short core cowl and plug; 0.50 m above the ground
    engines=[Engine("wing", z=0.2426, dia=1.80, length=3.44, fwd=0.936, gc=0.50, core=0.22, wide=1.18,
                    cowl=((0, 0.80), (0.03, 0.88), (0.08, 0.92), (0.2, 0.96), (0.35, 1.0), (0.55, 1.0), (0.68, 0.97),
                          (0.8, 0.92), (0.9, 0.86), (1.0, 0.80)))],
    gear_h=1.45, wheel_d=1.13, nose_wheel_d=0.61, track=5.94,
    belly_fairing=0.45,
)
E190 = _ejet(E190, "Embraer E190", 36.24, 13.80, 29.84, 31.64, 4.13, 17.96, (4.72, 27.62), (15.39,), 26.79)
add("E190", E190)
add("E195", _ejet(E190, "Embraer E195", 38.65, 14.56, 32.25, 34.05, 4.13, 18.72, (4.72, 30.03), (16.15,), 29.20))

# E2: new wing (28.6 deg LE, raked tip, root LE 1.4 m further forward), PW1900G nacelles (2.30 m),
# taller gear (nose 2.29 m above the ground vs 2.07-2.13), the E1 fin with a small curved fillet,
# smaller stabiliser (10.0 m). E195-E2: 2.93 m plug ahead of the wing, 2.34 m behind it, two exits a side.
E290 = replace(
    E190, span=33.72, root=5.78, kink=0.270, kink_chord=3.52, tip=1.35, sweep=28.6, dihedral=3.5, wing_y=0.30,
    wingtip="raked", winglet_h=0.0, tipdev=None, flap_tracks=(0.16, 0.38, 0.59),
    root_fairing=(3.1, 9.45, 0.40), belly_fairing=0.55,
    fin_root=4.64, fin_tip=1.45, fin_h=5.20, fin_sweep=40.5, dorsal=0.105, dorsal_h=0.10, rudder=0.32,
    stab_span=10.0, stab_root=2.96, stab_tip=0.98, stab_sweep=34.2,
    # PW1900G: a fat barrel from above, 2.5 m wide and 2.3 m tall, nearly constant to the nozzle
    engines=[Engine("wing", z=0.218, dia=2.30, length=4.38, fwd=0.83, gc=0.44, core=0.18, wide=1.09,
                    cowl=((0, 0.84), (0.04, 0.90), (0.08, 0.936), (0.12, 0.964), (0.2, 0.99), (0.3, 1.0), (0.55, 1.0),
                          (0.63, 0.98), (0.71, 0.964), (0.79, 0.936), (0.9, 0.88), (1.0, 0.82)))],
    gear_h=1.65, wheel_d=1.15, track=6.73, win_pitch=0.845,
)
E290 = _ejet(E290, "Embraer E190-E2", 36.33, 12.40, 29.90, 31.69, 4.55, 17.32, (4.72, 27.60), (13.82,), 26.88)
E295 = replace(E290, span=35.12, kink=0.259,
               engines=[replace(E290.engines[0], z=0.209)])
E295 = _ejet(E295, "Embraer E195-E2", 41.60, 15.33, 35.17, 36.96, 4.55, 20.26, (4.72, 32.87), (16.40, 17.43), 32.00)

# E170 / E175: Embraer E175 APM-2259 (Rev 22, Nov 2024): nose gear 4.13 m, wheelbase 11.40 m, inlet 10.58 m,
# winglet LE 17.46 m, aft door 23.04 m, track 5.20 m, ground clearances. Its 3-views are not to scale
# (labels and drawing disagree by up to 0.5 m), so positions come from the labels and only shapes from
# the drawings, scaled per axis. Same fuselage cross-section, nose, fin and aft fuselage as the E190 (aft
# door 8.6 m from the tail on both), the 10.0 m stabiliser later used on the E2, a smaller 27.7 deg wing,
# CF34-8E engines and no overwing exits (four door exits only). E75S: original 26.00 m winglet wing;
# E75L: "enhanced wingtip" (2014 on), a long winglet canted ~48 deg out, 28.65 m. E170 has no public APM:
# 0.80 m shorter ahead of the wing (wheelbase 10.60 m) and 0.98 m behind it (1.78 m in all).
E175_WINGLET = Tip(up=1.54, up_le=1.30, up_c=0.25, x0=0.0, x1=1.20, blend=0.6, cant=13, reach=0.50)
E175_ENHANCED = Tip(up=1.79, up_le=1.75, up_c=0.25, x0=0.0, x1=1.20, blend=0.4, cant=48, reach=1.82)
E175 = replace(
    E190, span=25.0, root=4.98, kink=0.280, kink_chord=3.36, tip=1.22, sweep=27.7, wing_y=0.28,
    tipdev=E175_WINGLET, winglet_h=1.54, flap_tracks=(0.21, 0.42, 0.66), track_len=0.65,
    root_fairing=(3.27, 7.77, 0.40), belly_fairing=0.35,
    stab_span=10.0, stab_root=2.96, stab_tip=0.98, stab_sweep=34.2,
    # CF34-8E: inlet 10.58 m, 1.63 m nacelle, long core cowl; 0.47 m above the ground
    engines=[Engine("wing", z=0.2315, dia=1.63, length=2.85, fwd=0.88, gc=0.47, core=0.30, wide=1.0,
                    cowl=((0, 0.85), (0.04, 0.93), (0.12, 0.98), (0.3, 1.0), (0.6, 1.0), (0.8, 0.95), (1.0, 0.86)))],
    gear_h=1.30, track=5.20, win_pitch=0.84,
)
E75S = _ejet(E175, "Embraer E175 (short wing)", 31.68, 11.76, 25.28, 27.04, 4.13, 15.53, (4.72, 23.04), (), 22.20)
E75L = replace(E75S, name="Embraer E175", tipdev=E175_ENHANCED, winglet_h=1.79)
E170 = _ejet(E175, "Embraer E170", 29.90, 10.96, 23.50, 25.26, 4.13, 14.73, (4.72, 21.26), (), 20.40)
add("E170", E170)
add("E75L", E75L)
add("E75S", E75S)
add("E290", E290)
add("E295", E295)

# --- Classic (-300/-400/-500): measured on the -300 (fuselage 32.18 m); 28.88 m wing, CFM56-3, shorter fin
_CLW = wing_abs(32.18, 3.76, 28.88, root=(12.19, 18.40), kink=(14.78, 18.40), tip=(19.36, 20.93), z_kink=5.55)
B733 = replace(
    B737NG, name="Boeing 737-300", L=32.18, **_CLW, wingtip="plain", tipdev=None, winglet_h=0.0,
    tail_len=3.04, tail_top=0.864, tail_bot=0.69, tail_te=6.0, tail_be=1.75,
    fin_root=5.20, fin_tip=1.50, fin_h=6.24, fin_sweep=40.7, dorsal=0.50, dorsal_h=0.23, fin_tip_r=0.5,
    stab_span=12.70, stab_root=3.89, stab_tip=1.9, stab_sweep=32.7, stab_y=0.80,
    win_pitch=0.525, win_w=0.215,
    # CFM56-3: inlet 10.45 m, fan cowl to 13.55 m, 1.87 m tall, flattened
    engines=[fan_abs(_CLW, 32.18, 3.76, 4.83, 10.45, 13.55, 1.87, 0.50, core_end=14.4, wide=1.3)],
    gear_h=1.05, nose_gear=4.06 / 32.18, flap_tracks=(0.15, 0.31, 0.50),
)
_CL = dict(ref_L=32.18, ref_fin=25.90, ref_stab=27.70, ref_wing=12.19, ng=4.06)
add("B733", _b737(B733, "Boeing 737-300", 0.0, 0.0, (4.37, 25.65), (14.47,), 16.51, **_CL))
add("B734", _b737(B733, "Boeing 737-400", 1.82, 1.23, (4.37, 28.70), (16.29, 17.26), 18.33, **_CL))
add("B735", _b737(B733, "Boeing 737-500", -1.38, -1.01, (4.37, 23.26), (13.09,), 15.13, **_CL))
PARAMETRIC.update(MEASURED["737"])

# ------------------------------------------------------------ Airbus A220
# Sources: Airbus "A220 Aircraft Characteristics Publication" (Nov 2026): table of general dimensions per
# variant (fuselage 34.98 / 38.69 m, wing root LE 10.91 / 13.04 m, inlet 10.03 / 12.17 m, engine 6.68 m out,
# nose gear 3.43 / 3.40 m, wheelbase 13.10 / 15.23 m, stabiliser 12.26 m, fuselage 3.72 m high); the
# figures are not to scale, so only shapes measured off the side figure scaled by the fuselage height
# (nose, tail cone, fin). Planform keeps the earlier fit to a high-resolution A220-300 3-view.
_A220N = dict(
    nose_top=((0.0, 0.28), (0.05, 0.325), (0.25, 0.387), (0.5, 0.444), (1.0, 0.538), (1.5, 0.626), (2.0, 0.718),
              (2.5, 0.798), (3.0, 0.855), (3.5, 0.90), (4.0, 0.935), (5.0, 0.978), (6.0, 0.997), (7.0, 1.0)),
    nose_bot=((0.0, 0.28), (0.05, 0.242), (0.25, 0.191), (0.5, 0.153), (1.0, 0.105), (1.5, 0.073), (2.0, 0.048),
              (2.5, 0.032), (3.0, 0.022), (3.5, 0.013), (4.0, 0.008), (5.0, 0.0)),
    ck=(1.3, 3.1, 0.58, 0.74, 0.74, 0.58, 0.62), ck_frames=(0.4, 0.75), belly_line=0.30,
)
BCS3 = Spec(
    "Airbus A220-300", L=38.69, D=3.72, W=3.51, span=35.1, **_A220N,
    # tail cone: keel turns up 11 m from the end, cap 0.66-0.86 D
    tail_len=2.95, tail_top=0.86, tail_bot=0.66, tail_te=3.0, tail_be=1.3,
    wing_x=13.04 / 38.69, root=5.58, kink=0.33, kink_chord=3.9, tip=2.09, sweep=24.75, dihedral=5,
    wingtip="canted", winglet_h=1.4, wing_y=0.20, look_up=0.0, wing_t=0.04,
    # fin: 41.7 deg LE, 5.95 m above the crown
    fin_x=30.90 / 38.69, fin_root=5.27, fin_tip=1.8, fin_h=5.95, fin_sweep=41.7, dorsal=0.30, dorsal_h=0.12, fin_tip_r=0.4,
    stab_x=0.855, stab_span=12.26, stab_root=3.05, stab_tip=1.58, stab_sweep=27.0, stab_y=0.80, stab_dihedral=6, stab_body=0.8,
    win_y=0.66, win_from=0.17, win_to=0.81, win_pitch=0.52, win_w=0.30, win_h=0.42,
    doors=(4.37 / 38.69, 32.1 / 38.69), exits=(16.6 / 38.69, 17.8 / 38.69), door_y=0.36, door_h=0.47, floor_doors=True,
    # PW1500G: inlet 12.17 m, 6.68 m out
    engines=[Engine("wing", z=(6.68 - 1.755) / (35.10 / 2 - 1.755), dia=2.3, length=4.3, fwd=0.70, gc=0.52, core=0.18)],
    gear_h=1.3, nose_gear=3.40 / 38.69, main_gear=(18.63 / 38.69,), wheel_d=1.15, track=6.73, belly_fairing=0.25,
)
add("BCS3", BCS3)
add("BCS1", replace(BCS3, name="Airbus A220-100", L=34.98, wing_x=10.91 / 34.98, fin_x=27.19 / 34.98,
                    stab_x=(0.855 * 38.69 - 3.71) / 34.98, nose_gear=3.43 / 34.98, main_gear=(16.53 / 34.98,),
                    doors=(4.37 / 34.98, 28.4 / 34.98), exits=(14.5 / 34.98,), win_to=0.79, win_from=0.19))

# ------------------------------------------------------------ Boeing 757
# Sources: Boeing "757 Airplane Characteristics for Airport Planning" D6-58327 Rev H (Dec 2024): vector 3-view of
# the 757-200 cut numerically (nose, tail cone, fin 43.8 deg / 7.7 m, planform with a straight 28.1 deg LE and an
# unswept inboard TE to z = 7.3 m, doors, windows); labels: fuselage 46.97 m, nose gear 5.89 m, wheelbase
# 18.29 m, inlet 16.61 m at 6.48 m out, span 38.05 m, stabiliser 15.21 m. 757-300: 3.38 m longer ahead of the
# wing and 3.73 m behind (54.47 m fuselage); its doors from the door table (section 2.7.1: doors 1, 2 and 4, exit door 3).
_B752W = wing_abs(46.97, 3.76, 38.05, root=(18.04, 26.29), kink=(20.91, 26.29), tip=(27.16, 29.08), z_kink=7.26, crank=False)
B752 = Spec(
    "Boeing 757-200", L=46.97, D=4.01, W=3.76,
    nose_top=((0.0, 0.27), (0.25, 0.362), (0.5, 0.414), (1.0, 0.511), (1.5, 0.625), (2.0, 0.737), (2.5, 0.820),
              (3.0, 0.876), (3.5, 0.915), (4.0, 0.939), (5.0, 0.973), (6.0, 0.993), (7.0, 1.0)),
    nose_bot=((0.0, 0.27), (0.25, 0.185), (0.5, 0.129), (1.0, 0.092), (1.5, 0.063), (2.0, 0.041), (2.5, 0.024),
              (3.0, 0.019), (3.5, 0.01), (4.0, 0.0)),
    ck=(1.25, 3.05, 0.58, 0.67, 0.68, 0.53, 0.54), ck_frames=(0.3, 0.62), belly_line=0.30,
    # tail cone: keel turns up 12 m from the end
    tail_len=2.91, tail_top=0.79, tail_bot=0.68, tail_te=3.0, tail_be=1.55,
    **_B752W, dihedral=6, wing_y=0.22, wingtip="plain", look_up=0.0, wing_t=0.04,
    fin_x=37.74 / 46.97, fin_root=6.61, fin_tip=2.2, fin_h=7.73, fin_sweep=43.8, dorsal=0.25, dorsal_h=0.1, fin_tip_r=0.4,
    stab_x=41.02 / 46.97, stab_span=15.21, stab_root=4.0, stab_tip=1.3, stab_sweep=33,
    win_y=0.63, win_pitch=0.51, win_w=0.30,
    door_w=0.84, door_y=0.39, door_h=0.47, floor_doors=True,
    # PW2040 / RB211-535: inlet 16.61 m, 6.48 m out
    engines=[fan_abs(_B752W, 46.97, 3.76, 6.48, 16.61, 20.2, 2.6, 0.66, core_end=21.8)],
    gear_h=2.0, axles=(2,), wheel_d=1.17, track=7.32, belly_fairing=0.3,
)


def _b757(base, name, fwd, aft, doors, exits, **kw):
    L = 46.97 + fwd + aft
    return replace(base, name=name, L=L, wing_x=(18.04 + fwd) / L, fin_x=(37.74 + fwd + aft) / L,
                   stab_x=(41.02 + fwd + aft) / L, nose_gear=5.89 / L, main_gear=((24.18 + fwd) / L,),
                   doors=tuple(d / L for d in doors), exits=tuple(e / L for e in exits),
                   win_from=(doors[0] + 1.4) / L, win_to=(doors[-1] - 0.6) / L, **kw)


add("B752", _b757(B752, "Boeing 757-200", 0.0, 0.0, (4.68, 13.58, 37.73), (23.26, 24.4)))
add("B753", _b757(B752, "Boeing 757-300", 3.38, 3.73, (4.63, 13.57, 35.69, 44.96), (26.64, 27.78)))
PARAMETRIC.update(MEASURED["757"])

# ------------------------------------------------------------ Boeing 767
# Sources: Boeing "767 Airplane Characteristics for Airport Planning" D6-58328 Rev K (Dec 2024): vector 3-view of
# the 767-300/-300ER cut numerically (nose, tail cone, fin 44 deg / 8.9 m, planform with a straight 34.6 deg LE
# and the unswept-ish inboard TE to z = 8.8 m, stabiliser, doors); labels: overall 54.94 m, nose gear 4.55 m,
# wheelbase 22.76 m, engine 7.82 m out, span 47.57 m, stabiliser 18.62 m. -200: 3.07 m shorter ahead of the
# wing and 3.36 m behind; overwing exits measured on the side views and -400ER doors from section 2.7.1; -400ER: 3.35 m longer ahead and 3.08 m behind, raked 51.92 m wing, taller gear.
_B763W = wing_abs(54.94, 5.03, 47.57, root=(18.77, 29.24), kink=(23.38, 30.08), tip=(33.38, 35.86), z_kink=8.76, crank=False)
B763 = Spec(
    "Boeing 767-300", L=54.94, D=5.41, W=5.03,
    nose_top=((0.0, 0.416), (0.05, 0.429), (0.25, 0.488), (0.5, 0.537), (1.0, 0.604), (1.5, 0.665), (2.0, 0.767),
              (2.5, 0.812), (3.0, 0.857), (3.5, 0.893), (4.0, 0.924), (5.0, 0.967), (6.0, 0.993), (7.0, 1.0)),
    nose_bot=((0.0, 0.416), (0.05, 0.401), (0.25, 0.345), (0.5, 0.304), (1.0, 0.260), (1.5, 0.217), (2.0, 0.183),
              (2.5, 0.154), (3.0, 0.121), (3.5, 0.096), (4.0, 0.074), (5.0, 0.043), (6.0, 0.016), (7.0, 0.0)),
    ck=(1.0, 3.05, 0.62, 0.80, 0.80, 0.62, 0.63), ck_frames=(0.45,), belly_line=0.30,
    # tail cone: keel turns up 15.4 m from the end, nearly straight
    tail_len=2.78, tail_top=0.83, tail_bot=0.58, tail_te=3.0, tail_be=1.1,
    **_B763W, dihedral=6, wing_y=0.25, wingtip="plain", look_up=0.0, wing_t=0.04,
    fin_x=44.07 / 54.94, fin_root=7.4, fin_tip=2.28, fin_h=8.87, fin_sweep=44.0, dorsal=0.21, dorsal_h=0.08, fin_tip_r=0.5,
    stab_x=46.13 / 54.94, stab_span=18.62, stab_root=5.97, stab_tip=1.7, stab_sweep=37.7, stab_y=0.75, stab_dihedral=7,
    stab_body=1.2,
    win_y=0.62, win_pitch=0.53,
    door_w=1.07, door_y=0.44, door_h=0.34, floor_doors=True,
    engines=[fan_abs(_B763W, 54.94, 5.03, 7.82, 18.3, 22.6, 2.95, 0.85, core_end=24.2)],
    gear_h=1.8, axles=(2,), wheel_d=1.17, track=9.3, belly_fairing=0.35,
)


def _b767(base, name, fwd, aft, doors, exits, **kw):
    L = 54.94 + fwd + aft
    return replace(base, name=name, L=L, wing_x=(18.77 + fwd) / L, fin_x=(44.07 + fwd + aft) / L,
                   stab_x=(46.13 + fwd + aft) / L, nose_gear=4.55 / L, main_gear=((27.31 + fwd) / L,),
                   doors=tuple(d / L for d in doors), exits=tuple(e / L for e in exits),
                   win_from=(doors[0] + 1.5) / L, win_to=(doors[-1] - 0.6) / L, **kw)


add("B763", _b767(B763, "Boeing 767-300", 0.0, 0.0, (5.14, 16.12, 42.09), (21.77, 22.60)))
add("B762", _b767(B763, "Boeing 767-200", -3.07, -3.36, (5.14, 35.66), (19.3,)))
_B764W = wing_abs(61.37, 5.03, 51.92, root=(22.12, 32.59), kink=(26.73, 33.43), tip=(38.18, 41.0), z_kink=8.76, crank=False)
add("B764", _b767(replace(B763, **_B764W, wingtip="raked", gear_h=2.25,
                          engines=[fan_abs(_B764W, 61.37, 5.03, 7.82, 21.65, 25.95, 2.95, 1.2, core_end=27.55)]),
                  "Boeing 767-400ER", 3.35, 3.08, (5.17, 18.81, 48.42), (25.8,)))
PARAMETRIC.update(MEASURED["767"])

# ------------------------------------------------------------ Boeing 777
# Sources: Boeing "777-200LR/-300ER/777F Airplane Characteristics for Airport Planning" D6-58329-2 Rev G and
# "777-200/-200ER/-300" D6-58329 Rev E (Dec 2024), vector 3-views cut numerically: nose, tail cone, fin,
# stabiliser, planform, doors, windows, GE90-115B nacelle, head-on dihedral; clearances (keel 2.42 m from
# the engine clearance). 777X D6-86073 Rev G (Sep 2025): only a filled silhouette, so the 777-9 takes its
# labelled positions (fuselage 75.21 m, wing root 26.24 m, 71.76 m span, GE9X inlet 25.96 m at 10.64 m out)
# on the measured 777 shapes. Straight 34.3 deg leading edge; the unswept inboard TE ends at z = 10.0 m.
# The -200/-200ER/-200LR share a fuselage 10.14 m shorter (5.31 m ahead of the wing); the -200/-300 have
# the original 60.93 m wing without raked tips.
_B777_NOSE = dict(
    nose_top=((0.0, 0.40), (0.05, 0.426), (0.25, 0.473), (0.5, 0.508), (1.0, 0.565), (1.5, 0.627), (2.0, 0.698),
              (2.5, 0.740), (3.0, 0.779), (3.5, 0.811), (4.0, 0.840), (5.0, 0.882), (6.0, 0.919), (7.0, 0.947),
              (8.0, 0.973), (9.0, 0.990), (10.0, 0.995), (11.0, 1.0)),
    nose_bot=((0.0, 0.40), (0.05, 0.377), (0.25, 0.324), (0.5, 0.294), (1.0, 0.244), (1.5, 0.210), (2.0, 0.184),
              (2.5, 0.157), (3.0, 0.132), (3.5, 0.110), (4.0, 0.095), (5.0, 0.055), (6.0, 0.029), (7.0, 0.016), (8.0, 0.0)),
    ck=(1.2, 2.9, 0.55, 0.66, 0.65, 0.55, 0.55), ck_frames=(0.45,), belly_line=0.30,
)


def _b777(base, name, fwd, aft, doors, *, ref=dict(L=73.08, fin=61.0, stab=63.85, wing=26.94, ng=5.89, mg=37.11), **kw):
    """777 variant: fuselage plugs (m) ahead of / behind the wing vs the -300ER; door front edges absolute (m)."""
    L = ref["L"] + fwd + aft
    return replace(base, name=name, L=L, wing_x=(ref["wing"] + fwd) / L, fin_x=(ref["fin"] + fwd + aft) / L,
                   stab_x=(ref["stab"] + fwd + aft) / L, nose_gear=ref["ng"] / L, main_gear=((ref["mg"] + fwd) / L,),
                   doors=tuple(d / L for d in doors), win_from=(doors[0] + 1.9) / L, win_to=(doors[-1] - 0.6) / L, **kw)


_77W = wing_abs(73.08, 6.20, 64.80, root=(26.94, 40.10), kink=(31.64, 40.27), tip=(46.90, 49.10), z_kink=10.0, crank=False)
B77W = Spec(
    "Boeing 777-300ER", L=73.08, D=6.20, W=6.20, **_B777_NOSE,
    # tail cone: keel turns up 16.6 m from the end, APU cap 0.69-0.86 D
    tail_len=2.67, tail_top=0.855, tail_bot=0.69, tail_te=1.6, tail_be=1.4,
    **_77W, dihedral=6.0, wing_y=0.34, wingtip="raked", look_up=0.0, wing_t=0.04,
    # fin: 45.2 deg LE, 9.65 m above the crown, curved dorsal from 56.8 m
    fin_root=8.33, fin_tip=2.36, fin_h=9.65, fin_sweep=45.2, dorsal=0.50, dorsal_h=0.135, fin_tip_r=0.8,
    stab_span=21.53, stab_root=6.45, stab_tip=2.37, stab_sweep=39.2, stab_y=0.72, stab_dihedral=7, stab_body=1.5,
    win_y=0.56, win_pitch=0.56, win_w=0.28, win_h=0.40,
    # Type A doors 1.07 x 1.88 m, sill 2.55 m above the keel
    door_w=1.07, door_y=0.41, door_h=0.30, floor_doors=True,
    # GE90-115B: inlet 25.6 m, fan cowl to 30.8 m, 3.87 m nacelle, 0.80 m above the ground
    engines=[fan_abs(_77W, 73.08, 6.20, 9.61, 25.6, 30.8, 3.87, 0.80, core_end=33.5)],
    gear_h=2.42, axles=(3,), wheel_d=1.32, nose_wheel_d=1.0, track=10.97, belly_fairing=0.35,
)
_77W_DOORS = (6.25, 16.59, 32.35, 45.79, 59.09)
B77W = _b777(B77W, "Boeing 777-300ER", 0.0, 0.0, _77W_DOORS)
add("B77W", B77W)
add("B77L", _b777(B77W, "Boeing 777-200LR / 777F", -5.31, -4.83, (6.25, 16.59, 35.15, 48.95)))
# original wing: 60.93 m, plain tips (tip LE 39.94 m on the -200); smaller engines (GE90-94B / PW4000 / Trent 800)
_772W = wing_abs(62.94, 6.20, 60.93, root=(21.63, 34.79), kink=(26.33, 34.96), tip=(39.99, 42.11), z_kink=10.0, crank=False)
add("B772", _b777(replace(B77W, **_772W, wingtip="plain",
                          engines=[fan_abs(_772W, 62.94, 6.20, 9.61, 20.4, 25.3, 3.6, 0.95, core_end=27.6)]),
                  "Boeing 777-200", -5.31, -4.83, (6.25, 16.59, 35.15, 48.95)))
_773W = wing_abs(73.08, 6.20, 60.93, root=(26.94, 40.10), kink=(31.64, 40.27), tip=(45.31, 47.45), z_kink=10.0, crank=False)
add("B773", _b777(replace(B77W, **_773W, wingtip="plain",
                          engines=[fan_abs(_773W, 73.08, 6.20, 9.61, 25.5, 30.4, 3.6, 0.95, core_end=32.7)]),
                  "Boeing 777-300", 0.0, 0.0, _77W_DOORS))
# 777-9: 75.21 m fuselage, new 71.76 m wing (folding raked tips) with its root LE at 26.24 m, GE9X, taller gear
_779W = wing_abs(75.21, 6.20, 71.76, root=(26.24, 40.44), kink=(31.39, 40.62), tip=(48.56, 51.38), z_kink=10.6, crank=False)
add("B779", _b777(replace(B77W, **_779W, fin_h=10.0, gear_h=2.6,
                          engines=[fan_abs(_779W, 75.21, 6.20, 10.64, 25.96, 31.8, 4.4, 0.85, core_end=34.6)]),
                  "Boeing 777-9", -0.70, 2.83, (6.25, 19.0, 37.3, 49.5, 62.0),
                  ref=dict(L=73.08, fin=61.0, stab=63.85, wing=26.94, ng=5.89, mg=38.92)))
PARAMETRIC.update(MEASURED["777"])

# ------------------------------------------------------------ Boeing 787
# Sources: Boeing "787 Airplane Characteristics for Airport Planning" D6-58333 Rev Q (Oct 2025): raster
# 3-views of the -8/-9/-10 measured in pixels on the 787-9 (16.40 px/m from the 60.12 m span and 62.00 m
# fuselage lines): nose, tail cone, fin, stabiliser, planform, doors, windows (0.61 m pitch), nacelle;
# keel 1.84 m above the ground. Labelled fuselage 55.91 / 62.00 / 67.48 m, wheelbase 22.78 / 25.83 / 28.88 m,
# inlet 17.76 / 20.80 / 23.85 m at 9.9 m out. Straight 34.6 deg LE, unswept inboard TE to z = 11.0 m, raked tips.
_B789W = wing_abs(62.00, 5.77, 60.12, root=(21.82, 34.0), kink=(27.42, 34.15), tip=(40.57, 43.36), z_kink=11.0, crank=False)
B789 = Spec(
    "Boeing 787-9 Dreamliner", L=62.00, D=5.94, W=5.77,
    nose_top=((0.0, 0.33), (0.1, 0.364), (0.25, 0.405), (0.5, 0.447), (1.0, 0.529), (1.5, 0.590), (2.0, 0.662),
              (2.5, 0.734), (3.0, 0.785), (3.5, 0.826), (4.0, 0.857), (5.0, 0.908), (6.0, 0.950), (7.0, 0.970),
              (8.0, 0.991), (9.0, 1.0)),
    nose_bot=((0.0, 0.33), (0.25, 0.2), (0.5, 0.18), (1.0, 0.14), (1.5, 0.11), (2.0, 0.09), (3.0, 0.06),
              (4.0, 0.04), (5.0, 0.02), (6.0, 0.01), (7.25, 0.0)),
    ck=(1.6, 3.2, 0.55, 0.66, 0.66, 0.56, 0.56), ck_frames=(0.45,), belly_line=0.30,
    # tail cone: keel turns up 15.5 m from the end
    tail_len=2.61, tail_top=0.78, tail_bot=0.58, tail_te=2.0, tail_be=1.3,
    **_B789W, dihedral=6.5, wing_y=0.30, wingtip="raked", look_up=0.0, wing_t=0.04,
    # fin: 44.9 deg LE, 8.66 m above the crown
    fin_root=7.66, fin_tip=2.46, fin_h=8.66, fin_sweep=44.9, dorsal=0.12, dorsal_h=0.08, fin_tip_r=0.6,
    stab_span=19.81, stab_root=5.76, stab_tip=1.79, stab_sweep=40.0, stab_y=0.70, stab_dihedral=7, stab_body=1.5,
    win_y=0.64, win_pitch=0.61, win_w=0.29, win_h=0.47,
    door_w=1.07, door_y=0.446, door_h=0.31, floor_doors=True,
    # GEnx-1B / Trent 1000: inlet 20.8 m, chevroned fan cowl to 26.5 m, 3.65 m, 0.84 m above the ground
    engines=[fan_abs(_B789W, 62.00, 5.77, 9.91, 20.8, 26.5, 3.65, 0.84, core_end=27.9, chevrons=True)],
    gear_h=1.84, axles=(2,), wheel_d=1.28, nose_wheel_d=1.0, track=9.80, belly_fairing=0.4,
)


def _b787(base, name, fwd, aft, doors, **kw):
    L = 62.00 + fwd + aft
    return replace(base, name=name, L=L, wing_x=(21.82 + fwd) / L, fin_x=(50.9 + fwd + aft) / L,
                   stab_x=(54.2 + fwd + aft) / L, nose_gear=5.41 / L, main_gear=((31.24 + fwd) / L,),
                   doors=tuple(d / L for d in doors), win_from=9.8 / L, win_to=(doors[-1] - 0.7) / L, **kw)


add("B789", _b787(B789, "Boeing 787-9 Dreamliner", 0.0, 0.0, (5.78, 17.98, 37.9, 49.15)))
add("B788", _b787(B789, "Boeing 787-8 Dreamliner", -3.04, -3.05, (5.78, 14.94, 34.86, 43.06)))
add("B78X", _b787(B789, "Boeing 787-10 Dreamliner", 3.05, 2.43, (5.78, 21.03, 40.95, 54.63)))
PARAMETRIC.update(MEASURED["787"])

# ------------------------------------------------------------ Boeing 747
# Sources: Boeing "747-400 Airplane Characteristics for Airport Planning" D6-58326-1 Rev F (Dec 2024): vector
# side view cut numerically (nose and upper-deck hump, keel 1.95 m above the ground, barrel 7.25 m high, tail
# cone, fin LE 50 deg); labelled positions: fuselage 68.63 m, nose gear 7.75 m, body / wing gear 33.35 /
# 30.28 m, inlets 23.01 / 32.19 m at 11.68 / 21.0 m out, wingtip LE 46.51 m, span 64.44 m. 747-8 D6-58326-3
# Rev E (Jan 2026, raster): fuselage 74.22 m (4.05 m ahead of the wing, 1.54 m behind), span 68.40 m raked,
# tip LE 51.94 m, inlets 27.25 / 35.86 m at 11.93 / 21.18 m out, gear 7.74 / 34.33 / 37.40 m. The 747-8
# is drawn as the passenger 747-8I; the 747-8F has the short upper deck. -200/-300: the -400 shapes with the
# 59.6 m wing and the shorter (-200) or stretched (-300) upper deck.
def hump(flat_to: float, end: float) -> tuple:
    """747 nose and upper-deck crown (fractions of the 7.25 m barrel; measured on the 747-400): rise to the
    flat upper-deck crown at 1.12 D, fairing back to the barrel between flat_to and end (m)."""
    rise = ((0.0, 0.46), (0.5, 0.55), (1.0, 0.61), (1.5, 0.66), (2.0, 0.70), (3.0, 0.77), (4.0, 0.84), (5.0, 0.94),
            (6.0, 1.03), (7.0, 1.065), (8.0, 1.084), (10.0, 1.11), (12.0, 1.12))
    fair = ((0.0, 1.121), (0.33, 1.083), (0.67, 1.04), (1.0, 1.0))
    return rise + tuple((round(flat_to + f * (end - flat_to), 2), y) for f, y in fair)


_B747_BOT = ((0.0, 0.46), (0.5, 0.36), (1.0, 0.31), (2.0, 0.243), (3.0, 0.19), (4.0, 0.145), (6.0, 0.08), (8.0, 0.043),
             (10.0, 0.017), (12.0, 0.003), (14.0, 0.0))
# 747-400 winglet: ~1.8 m tall, canted ~29 deg outward (head-on view), swept back
B744_WINGLET = Tip(up=1.8, up_le=1.9, up_c=0.9, x0=0.4, x1=3.4, cant=29, reach=0.6)
_B744W = wing_abs(68.63, 6.5, 63.2, root=(21.10, 35.82), kink=(30.30, 39.17), tip=(46.22, 49.88), z_kink=13.36)
_B748W = wing_abs(74.22, 6.5, 68.4, root=(25.15, 39.87), kink=(34.57, 43.3), tip=(51.0, 54.4), z_kink=13.6)
B744 = Spec(
    "Boeing 747-400", L=68.63, D=7.25, W=6.5,
    nose_top=hump(22.0, 30.0), nose_bot=_B747_BOT,
    ck=(5.0, 6.3, 0.97, 1.05, 1.05, 0.96, 0.97), ck_frames=(0.55,),
    # tail cone: keel turns up 25.6 m from the end, nearly straight, cap at 0.71-0.93 D
    tail_len=3.53, tail_top=0.96, tail_bot=0.80, tail_te=4.0, tail_be=1.2,
    # wing (vector plan): LE 42.3 deg inboard, 41.1 deg outboard of z = 13.36 m, TE kink there
    **_B744W, dihedral=5.5, wingtip="winglet", winglet_h=1.8, tipdev=B744_WINGLET, wing_y=0.25, look_up=0.0, wing_t=0.04,
    flap_tracks=(0.16, 0.36, 0.58, 0.81),
    fin_x=54.68 / 68.63, fin_root=12.94, fin_tip=4.03, fin_h=10.2, fin_sweep=50.0, dorsal=0.175,
    # stabiliser (vector plan): 43 deg LE, 8.7 m root chord at 1.6 m from the centreline
    stab_x=58.57 / 68.63, stab_span=22.17, stab_root=8.7, stab_tip=2.5, stab_sweep=43, stab_y=0.77, stab_body=1.6, stab_dihedral=7,
    win_y=0.50, win_from=0.017, win_to=0.84, win_pitch=0.53, win_w=0.27, win_h=0.40,
    upper_deck=0.44, upper_win_to=0.313, upper_h=0.18, upper_win_from=9.6, upper_win_y=0.88,
    doors=tuple(d / 68.63 for d in (8.98, 18.3, 30.0, 41.98, 54.64)), door_w=1.07, door_y=0.36, door_h=0.27,
    floor_doors=True,
    # CF6-80C2 / PW4056 / RB211-524: nacelles ahead of the wing, inlets 23.1 / 32.3 m
    engines=[fan_abs(_B744W, 68.63, 6.5, 11.68, 23.1, 27.4, 2.9, 1.2, core_end=29.4),
             fan_abs(_B744W, 68.63, 6.5, 21.0, 32.3, 36.5, 2.9, 2.0, core_end=38.4)],
    gear_h=1.95, nose_gear=7.75 / 68.63, main_gear=(30.28 / 68.63, 33.35 / 68.63), axles=(2, 2), wheel_d=1.25,
    belly_fairing=0.4, track=11.0,
)
add("B744", B744)
add("B743", replace(B744, name="Boeing 747-300", span=59.6, wingtip="plain", tipdev=None, nose_top=hump(24.0, 31.5), upper_win_to=0.34))
add("B742", replace(B744, name="Boeing 747-200", span=59.6, wingtip="plain", tipdev=None, nose_top=hump(16.5, 23.0),
                    upper_deck=0.30, upper_win_to=0.21))
add("B748", replace(B744, name="Boeing 747-8", L=74.22, **_B748W, wingtip="raked", tipdev=None, nose_top=hump(27.0, 35.5),
                    upper_win_to=0.34,
                    fin_x=(54.68 + 5.59) / 74.22, stab_x=(58.57 + 5.59) / 74.22,
                    doors=tuple(d / 74.22 for d in (8.98, 22.4, 34.1, 46.1, 60.4)),
                    nose_gear=7.74 / 74.22, main_gear=(34.33 / 74.22, 37.40 / 74.22),
                    engines=[fan_abs(_B748W, 74.22, 6.5, 11.93, 27.25, 31.9, 3.3, 1.0, core_end=33.8, chevrons=True),
                             fan_abs(_B748W, 74.22, 6.5, 21.18, 35.86, 40.5, 3.3, 1.8, core_end=42.4, chevrons=True)]))
PARAMETRIC.update(MEASURED["747"])

# ------------------------------------------------------------ Airbus widebodies
# A330 / A340. Sources: Airbus "A330 Aircraft Characteristics - Airport and Maintenance Planning" (Dec 2025),
# A340-200/-300 and A340-500/-600 AC (Dec 2025): vector 3-views (fuselage 5.64 m, -300 fuselage 63.67 m)
# cut numerically for the nose, tail cone, fin, stabiliser, planform, doors, windows and nacelle; the
# drawings sit ~0.4 deg nose-down, removed. Variants placed from their labelled lengths, inlets, gear and
# wing-tip positions on the measured -300 shapes; the A330neo and A340 nacelles and the neo sharklet are
# approximate (the neo drawings are raster pages without the detail).
_A330_NOSE = dict(
    nose_top=((0.0, 0.434), (0.05, 0.472), (0.25, 0.518), (0.5, 0.551), (1.0, 0.599), (1.5, 0.670), (2.0, 0.748),
              (2.5, 0.798), (3.0, 0.835), (3.5, 0.863), (4.0, 0.888), (5.0, 0.927), (6.0, 0.957), (7.0, 0.979),
              (8.0, 0.993), (9.0, 1.0)),
    nose_bot=((0.0, 0.434), (0.05, 0.397), (0.25, 0.349), (0.5, 0.312), (1.0, 0.262), (1.5, 0.223), (2.0, 0.191),
              (2.5, 0.163), (3.0, 0.137), (3.5, 0.113), (4.0, 0.094), (5.0, 0.062), (6.0, 0.035), (7.0, 0.018),
              (8.0, 0.005), (9.0, 0.0)),
    ck=(1.3, 3.45, 0.59, 0.70, 0.70, 0.59, 0.59), ck_frames=(0.38, 0.72), belly_line=0.30,
)
A330_WINGLET = Tip(up=1.45, up_le=1.0, up_c=0.7, x0=0.0, x1=2.0, blend=0.4, cant=10)
A330NEO_SHARKLET = Tip(up=3.0, up_le=1.7, up_c=0.5, x0=0.0, x1=2.0, blend=1.0, cant=15, reach=1.85)


def _a330(base, name, fwd, aft, doors, exits, main_gear, *, ref_L=63.67, **kw):
    """A330/A340 variant: plugs (m) ahead of / behind the wing vs the A330-300; doors/exits absolute (m)."""
    L = ref_L + fwd + aft
    return replace(base, name=name, L=L, wing_x=(22.80 + fwd) / L, fin_x=(51.47 + fwd + aft) / L,
                   stab_x=(56.06 + fwd + aft) / L, nose_gear=6.67 / L, main_gear=(main_gear / L,),
                   doors=tuple(d / L for d in doors), exits=tuple(e / L for e in exits),
                   win_from=(doors[0] + 1.94) / L, win_to=(doors[-1] - 0.6) / L, **kw)


_A333W = wing_abs(63.67, 5.64, 60.3, root=(22.80, 33.33), kink=(27.06, 34.08), tip=(39.84, 42.01), z_kink=9.64, crank=False)
A333 = Spec(
    "Airbus A330-300", L=63.67, D=5.64, W=5.64, **_A330_NOSE,
    # tail cone: keel turns up 19.7 m from the end and sweeps up to a small APU cap high on the cone
    tail_len=3.49, tail_top=0.95, tail_bot=0.86, tail_te=6.0, tail_be=1.45,
    # wing: straight 31.9 deg LE, unswept inboard TE to z = 9.64 m, small blended winglet
    **_A333W, dihedral=5.5, wing_y=0.25, wingtip="winglet", winglet_h=1.45, tipdev=A330_WINGLET,
    look_up=0.0, wing_t=0.04, flap_tracks=(0.17, 0.29, 0.42, 0.54, 0.68),
    # fin: 47 deg LE, 8.45 m above the crown; stabiliser 19.4 m, 34.2 deg
    fin_root=8.61, fin_tip=2.9, fin_h=8.45, fin_sweep=47.0, dorsal=0.23, dorsal_h=0.08, fin_tip_r=0.6,
    stab_span=19.4, stab_root=4.88, stab_tip=1.9, stab_sweep=34.2, stab_y=0.88, stab_dihedral=6, stab_body=1.4,
    win_y=0.65, win_pitch=0.535, win_w=0.27, win_h=0.40,
    # Type A doors 1.07 x 1.95 m, sill 2.59 m above the keel
    door_w=1.07, door_y=0.46, door_h=0.345, floor_doors=True,
    # Trent 700 / CF6-80E1 / PW4000 at 9.37 m out: inlet 21.2 m, long fan cowl to 28.4 m, 3.2 m, 0.82 m above the ground
    engines=[fan_abs(_A333W, 63.67, 5.64, 9.37, 21.2, 28.4, 3.2, 0.82, core_end=29.6)],
    gear_h=2.3, axles=(2,), wheel_d=1.27, nose_wheel_d=1.05, track=10.68, belly_fairing=0.4,
)
A333 = _a330(A333, "Airbus A330-300", 0.0, 0.0, (5.25, 17.04, 50.41), (35.40,), 32.05)
add("A333", A333)
A332 = _a330(replace(A333, fin_h=8.95), "Airbus A330-200", -3.20, -1.65, (5.25, 13.87, 45.5), (32.2,), 28.85)
add("A332", A332)
add("MRTT", replace(_a330(A332, "Airbus A330 MRTT", -3.20, -1.65, (5.25, 45.5), (), 28.85), windows=True))
_A339E = [fan_abs(_A333W, 63.67, 5.64, 9.37, 20.7, 28.0, 3.75, 0.75, core_end=29.4)]
add("A339", _a330(replace(A333, engines=_A339E, tipdev=A330NEO_SHARKLET, wingtip="sharklet", winglet_h=3.0),
                  "Airbus A330-900", 0.0, 0.0, (5.25, 17.04, 50.41), (35.40,), 32.05))
add("A338", _a330(replace(A332, engines=_A339E, tipdev=A330NEO_SHARKLET, wingtip="sharklet", winglet_h=3.0),
                  "Airbus A330-800", -3.20, -1.65, (5.25, 13.87, 45.5), (32.2,), 28.85))
# A340-200/-300: A330 airframe, four CFM56-5C (inlets 22.39 / 28.96 m on the -300), centre gear
_A343E = [fan_abs(_A333W, 63.67, 5.64, 9.37, 22.39, 26.0, 2.3, 1.2, core_end=27.4),
          fan_abs(_A333W, 63.67, 5.64, 19.0, 28.96, 32.4, 2.3, 2.0, core_end=33.8)]
A343 = _a330(replace(A333, engines=_A343E, axles=(2, 1)), "Airbus A340-300", 0.0, 0.0, (5.25, 17.04, 50.41), (35.40,), 32.05)
A343 = replace(A343, main_gear=(31.6 / 63.67, 33.04 / 63.67))
add("A343", A343)
add("A342", replace(_a330(replace(A333, engines=_A343E, axles=(2, 1)), "Airbus A340-200", -2.14, -2.13,
                          (5.25, 15.11, 46.14), (33.26,), 29.91), main_gear=(29.5 / 59.40, 30.91 / 59.40)))
# A340-500/-600: longer fuselage, bigger 63.45 m wing, Trent 500, 4-wheel centre bogie, taller fin
_A346W = wing_abs(74.77, 5.64, 63.45, root=(27.2, 39.3), kink=(31.9, 40.1), tip=(47.77, 50.16), z_kink=10.2, crank=False)
_A346E = [fan_abs(_A346W, 74.77, 5.64, 12.18, 27.32, 31.6, 3.0, 1.0, core_end=33.2),
          fan_abs(_A346W, 74.77, 5.64, 20.5, 33.95, 38.2, 3.0, 1.8, core_end=39.8)]
A346 = replace(A333, name="Airbus A340-600", L=74.77, **_A346W, engines=_A346E, fin_h=8.95,
               fin_x=(51.47 + 11.10) / 74.77, stab_x=(56.06 + 11.10) / 74.77, nose_gear=6.58 / 74.77,
               main_gear=(39.46 / 74.77, 40.21 / 74.77), axles=(2, 2), stab_span=22.59,
               doors=tuple(d / 74.77 for d in (5.25, 15.4, 33.8, 48.9, 64.4)), exits=(),
               win_from=7.19 / 74.77, win_to=63.8 / 74.77)
add("A346", A346)
add("A345", replace(A346, name="Airbus A340-500", L=67.33, wing_x=(27.2 - 5.30) / 67.33,
                    fin_x=(51.47 + 3.66) / 67.33, stab_x=(56.06 + 3.66) / 67.33, nose_gear=6.58 / 67.33,
                    main_gear=(34.16 / 67.33, 34.91 / 67.33),
                    doors=tuple(d / 67.33 for d in (5.25, 15.4, 44.0, 57.3)), win_to=56.7 / 67.33))
PARAMETRIC.update(MEASURED["A330/A340"])

# A350: Airbus "A350 Aircraft Characteristics - Airport and Maintenance Planning" (Jan 2026 issue): raster
# renderings of the side, head-on and plan views measured in pixels (side 23.75 px/m from the 66.80 m overall
# length, plan 25.69 px/m from the span), labelled fuselage 66.61 / 73.59 m, wheelbase 28.66 / 32.48 m.
# Leading edge 37.2 deg inboard, 35.0 deg outboard; the curved wingtip rises ~2.1 m and adds 1.37 m a side.
A350_TIP = Tip(up=2.2, up_le=3.4, up_c=0.4, x0=0.0, x1=1.6, blend=1.3, cant=30, reach=1.37)
_A359W = wing_abs(66.61, 5.96, 62.0, root=(22.42, 35.80), kink=(27.91, 36.0), tip=(42.45, 44.36), z_kink=10.2)
A359 = Spec(
    "Airbus A350-900", L=66.61, D=6.09, W=5.96,
    nose_top=((0.0, 0.26), (0.1, 0.305), (0.5, 0.389), (1.0, 0.46), (2.0, 0.593), (3.0, 0.754), (4.0, 0.846),
              (5.0, 0.902), (6.0, 0.944), (7.0, 0.972), (8.0, 0.986), (9.0, 1.0)),
    nose_bot=((0.0, 0.26), (0.1, 0.214), (0.5, 0.151), (1.0, 0.109), (2.0, 0.060), (3.0, 0.032), (4.0, 0.012),
              (5.0, 0.004), (6.0, 0.0)),
    ck=(2.05, 3.5, 0.48, 0.63, 0.61, 0.48, 0.52), ck_frames=(0.5,), belly_line=0.30,
    # tail cone: keel turns up 20.1 m from the end
    tail_len=3.35, tail_top=0.85, tail_bot=0.72, tail_te=2.0, tail_be=1.2,
    **_A359W, dihedral=5.0, wing_y=0.32, wingtip="canted", winglet_h=2.2, tipdev=A350_TIP, look_up=0.0, wing_t=0.04,
    # fin: 44 deg LE, 8.46 m above the crown; stabiliser 18.79 m, 37.2 deg
    fin_root=7.32, fin_tip=3.1, fin_h=8.46, fin_sweep=44.0, dorsal=0.10, dorsal_h=0.06, fin_tip_r=0.5,
    stab_span=18.79, stab_root=5.56, stab_tip=2.44, stab_sweep=37.2, stab_y=0.75, stab_dihedral=5, stab_body=1.5,
    win_y=0.53, win_pitch=0.56, win_w=0.28, win_h=0.44,
    door_w=1.07, door_y=0.35, door_h=0.32, floor_doors=True,
    # Trent XWB: inlet 21.6 m, fan cowl to 28.0 m, 3.8 m, 1.1 m above the ground
    engines=[fan_abs(_A359W, 66.61, 5.96, 10.60, 21.6, 28.0, 3.8, 1.1, core_end=30.0)],
    gear_h=2.84, axles=(2,), wheel_d=1.37, nose_wheel_d=1.1, track=10.6, belly_fairing=0.45,
)


def _a350(base, name, fwd, aft, doors, main_gear, **kw):
    L = 66.61 + fwd + aft
    return replace(base, name=name, L=L, wing_x=(22.42 + fwd) / L, fin_x=(55.31 + fwd + aft) / L,
                   stab_x=(58.3 + fwd + aft) / L, nose_gear=4.63 / L, main_gear=(main_gear / L,),
                   doors=tuple(d / L for d in doors), win_from=(doors[0] + 1.9) / L, win_to=(doors[-1] - 0.6) / L, **kw)


add("A359", _a350(A359, "Airbus A350-900", 0.0, 0.0, (6.31, 18.31, 37.1, 51.95), 33.29))
add("A35K", _a350(replace(A359, axles=(3,), engines=[fan_abs(_A359W, 66.61, 5.96, 10.73, 21.6, 28.1, 3.85, 1.1, core_end=30.1)]),
                  "Airbus A350-1000", 3.82, 3.16, (6.31, 20.6, 40.9, 59.0), 37.11))
PARAMETRIC.update(MEASURED["A350"])

# A380: Airbus "A380 Aircraft Characteristics - Airport and Maintenance Planning" (Dec 2025): vector side and
# plan views (5.07 pt/m from the 79.75 m span) cut numerically: nose, double-deck crown, tail cone, fin (44 deg
# LE, 13.3 m), planform (LE 39.7 deg inboard, 36.3 deg outboard of z = 14.7 m; TE kink at 12.1 m),
# stabiliser (30.37 m, 37.4 deg), Trent 900 / GP7200 inlets 22.5 / 30.3 m. Main-deck doors
# and last window measured on Julien.scavini's A380-800 v1.0 sheet (Wikimedia Commons, CC BY-SA 3.0).
_A388W = wing_abs(72.57, 7.14, 79.75, root=(19.24, 37.0), kink=(26.42, 39.35), tip=(47.0, 51.0), z_kink=12.06)
A388 = Spec(
    "Airbus A380-800", L=72.57, D=8.41, W=7.14,
    nose_top=((0.0, 0.30), (0.1, 0.349), (0.5, 0.423), (1.0, 0.483), (2.0, 0.567), (3.0, 0.673), (4.0, 0.758),
              (5.0, 0.821), (6.0, 0.869), (8.0, 0.927), (10.0, 0.965), (12.0, 0.99), (15.0, 1.0)),
    nose_bot=((0.0, 0.30), (0.1, 0.247), (0.5, 0.194), (1.0, 0.155), (2.0, 0.109), (3.0, 0.081), (4.0, 0.06),
              (5.0, 0.045), (6.0, 0.035), (8.0, 0.02), (10.0, 0.008), (12.0, 0.002), (15.0, 0.0)),
    ck=(1.8, 3.65, 0.51, 0.64, 0.64, 0.51, 0.52), ck_frames=(0.4, 0.75), belly_line=0.30,
    # tail cone: keel turns up 26.6 m from the end to a small cap at 0.76-0.80 D
    tail_len=3.09, tail_top=0.80, tail_bot=0.76, tail_te=4.0, tail_be=1.55,
    **_A388W, dihedral=5.6, wing_y=0.12, wingtip="fence", winglet_h=1.3, look_up=0.0, wing_t=0.04,
    fin_x=55.39 / 72.57, fin_root=11.44, fin_tip=4.67, fin_h=13.34, fin_sweep=44.0, dorsal=0.08, dorsal_h=0.06, fin_tip_r=0.6,
    stab_x=58.96 / 72.57, stab_span=30.37, stab_root=9.03, stab_tip=3.66, stab_sweep=37.4, stab_y=0.55,
    stab_dihedral=3, stab_body=2.0,
    win_y=0.44, win_from=0.107, win_to=0.73, win_pitch=0.53, win_w=0.30, win_h=0.44, double_deck=True,
    doors=tuple(d / 72.57 for d in (5.7, 15.9, 32.5, 44.8, 53.8)), door_y=0.29, door_h=0.28, door_w=1.07, floor_doors=True,
    engines=[fan_abs(_A388W, 72.57, 7.14, 15.3, 22.5, 27.6, 3.4, 1.35, core_end=29.4),
             fan_abs(_A388W, 72.57, 7.14, 25.7, 30.3, 35.4, 3.4, 2.4, core_end=37.2)],
    gear_h=2.2, nose_gear=5.26 / 72.57, main_gear=(33.58 / 72.57, 36.85 / 72.57), axles=(2, 3), wheel_d=1.4,
    belly_fairing=0.5, track=12.46,
)
add("A388", A388)
PARAMETRIC.update(MEASURED["A380"])

# A300-600 / A310: Airbus "Airplane Characteristics for Airport Planning" (Dec 2009 issue, 1983/1986 scanned
# 3-views): labelled fuselage 54.08 / 45.89 m, nose gear 6.67 m, wheelbase 18.60 / 15.21 m, span 44.84 / 43.90 m,
# stabiliser 16.26 m, engines 7.94 / 7.69 m out, track 9.60 m; shapes keep the doc8643 fit (the scans' scales
# are too inconsistent to measure them).
A306 = Spec(
    "Airbus A300-600", L=54.08, D=5.64, W=5.64, span=44.84,
    nose_top=((0.0, 0.42), (0.25, 0.49), (0.5, 0.51), (1.0, 0.56), (1.5, 0.62), (1.75, 0.67), (2.0, 0.71),
              (2.5, 0.76), (3.0, 0.8), (3.5, 0.83), (4.0, 0.86), (4.5, 0.89), (5.0, 0.91), (5.5, 0.93), (6.0, 0.95),
              (6.5, 0.96), (7.0, 0.97), (7.5, 0.99), (8.5, 1.0)),
    nose_bot=((0.0, 0.39), (0.25, 0.31), (0.5, 0.27), (1.0, 0.21), (1.5, 0.17), (2.0, 0.14), (2.5, 0.11),
              (3.0, 0.09), (3.5, 0.06), (4.0, 0.04), (4.5, 0.02), (5.25, 0.0)),
    ck=(1.4, 3.55, 0.57, 0.69, 0.69, 0.57, 0.58), ck_frames=(0.38, 0.72),
    tail_len=2.9, tail_top=0.80, tail_bot=0.64,
    wing_x=0.37, root=10.0, kink=0.3, kink_chord=6.0, tip=2.0, sweep=30, dihedral=5.5, wingtip="fence", winglet_h=1.0,
    fin_x=0.82, fin_root=8.6, fin_tip=3.0, fin_h=8.0, fin_sweep=42, dorsal=0.15,
    stab_x=0.88, stab_span=16.26, stab_root=5.0, stab_tip=1.8, stab_sweep=33,
    win_y=0.63, win_from=0.125, win_to=0.85, win_pitch=0.53,
    doors=(0.088, 0.22, 0.86), exits=(0.52,), door_w=1.07, door_y=0.39, door_h=0.41,
    engines=[Engine("wing", z=(7.94 - 2.82) / (22.42 - 2.82), dia=2.95, length=5.4, fwd=0.62, gc=0.9)],
    gear_h=2.4, nose_gear=6.67 / 54.08, main_gear=(25.27 / 54.08,), axles=(2,), wheel_d=1.24, belly_fairing=0.4, track=9.6,
)
add("A306", A306)
add("A30B", replace(A306, name="Airbus A300B4", wingtip="plain"))
add("A310", replace(A306, name="Airbus A310", L=45.89, span=43.9, doors=(0.102, 0.86), exits=(0.52,),
                    nose_gear=6.67 / 45.89, main_gear=(21.88 / 45.89,), win_from=0.145,
                    engines=[Engine("wing", z=(7.69 - 2.82) / (21.95 - 2.82), dia=2.95, length=5.4, fwd=0.62, gc=0.9)]))

# ------------------------------------------------------------ tail-engined jets
def tailjet(name, L, D, span, eng_dia, eng_len, eng_x, *, W=0.0, root=None, tip=None, sweep=15, dihedral=3,
            wingtip="plain", winglet_h=0.0, ttail=True, stab_on_fin=0.0, fin_h=None, fin_root=None, fin_tip=None,
            fin_sweep=40, stab_span=None, wing_x=0.43, gear_h=None, wheel_d=None, cockpit="bizjet", windows_oval=False,
            win_pitch=None, doors=(0.09,), exits=(), eng_y=0.62, nose_len=2.1, nose_tip=0.33, win_to=0.65, win_from=0.2,
            tail_len=3.0, **kw) -> Spec:
    root = root or span * 0.16
    tip = tip or root * 0.42
    fin_h = fin_h or D * 1.55
    fin_root = fin_root or fin_h * 1.15
    fin_tip = fin_tip or fin_root * 0.55
    stab_span = stab_span or span * 0.36
    gear_h = gear_h if gear_h is not None else D * 0.30
    wheel_d = wheel_d or max(0.45, D * 0.30)
    ww, wh = (0.42, 0.34) if windows_oval else (0.28, 0.36)
    ww, wh = kw.pop("win_w", ww), kw.pop("win_h", wh)
    return Spec(
        name, L=L, D=D, W=W or D * 0.95, span=span, nose_len=nose_len, nose_blen=1.2, nose_tip=nose_tip, nose_e=1.7,
        tail_len=tail_len, tail_top=0.78, tail_bot=0.62,
        wing_x=wing_x, root=root, tip=tip, sweep=sweep, dihedral=dihedral, wingtip=wingtip, winglet_h=winglet_h,
        fin_x=0.80 if ttail else 0.82, fin_root=fin_root, fin_tip=fin_tip, fin_h=fin_h, fin_sweep=fin_sweep, dorsal=0.2,
        ttail=ttail, stab_on_fin=stab_on_fin, stab_x=0.86, stab_span=stab_span, stab_root=fin_root * 0.5,
        stab_tip=fin_root * 0.22, stab_sweep=fin_sweep * 0.8, stab_y=0.62,
        win_y=0.58, win_from=win_from, win_to=win_to, win_pitch=win_pitch or (0.75 if windows_oval else 0.55),
        win_w=ww, win_h=wh, win_round=0.5, doors=doors, exits=exits, door_h=0.62, door_y=0.15, door_w=0.75,
        cockpit=cockpit,
        engines=[Engine("tail", x=eng_x, y=eng_y, dia=eng_dia, length=eng_len)],
        gear_h=gear_h, nose_gear=0.10, main_gear=(wing_x + 0.13,), wheel_d=wheel_d, **kw)

# Bombardier CRJ & Embraer ERJ
add("CRJ9", tailjet("Bombardier CRJ-900", 36.2, 2.69, 24.9, 1.45, 3.4, 0.70, root=4.6, tip=1.2, sweep=27, dihedral=4,
                    wingtip="winglet", winglet_h=1.2, fin_h=4.4, fin_root=4.4, fin_tip=3.0, fin_sweep=45, stab_span=8.5,
                    wing_x=0.43, gear_h=0.95, wheel_d=0.9, cockpit="airliner", doors=(0.09, 0.66), exits=(0.42, 0.45),
                    win_from=0.12, win_to=0.66, win_pitch=0.51, win_w=0.22, nose_len=1.9))
add("CRJX", replace(SPECS["CRJ9"], name="Bombardier CRJ-1000", L=39.1, span=26.2))
add("CRJ7", replace(SPECS["CRJ9"], name="Bombardier CRJ-700", L=32.5, span=23.2, doors=(0.10, 0.65), exits=(0.44,)))
add("CRJ2", replace(SPECS["CRJ9"], name="Bombardier CRJ-200", L=26.8, span=21.2, root=3.9, sweep=25,
                    engines=[Engine("tail", x=0.68, y=0.62, dia=1.3, length=3.2)], doors=(0.11, 0.66), exits=(0.45,)))
add("CRJ1", replace(SPECS["CRJ2"], name="Bombardier CRJ-100"))
add("E145", tailjet("Embraer ERJ-145", 29.87, 2.28, 20.04, 1.3, 3.0, 0.70, root=3.9, tip=1.0, sweep=22, wingtip="winglet",
                    winglet_h=0.8, fin_h=3.6, fin_root=3.8, fin_tip=2.6, fin_sweep=45, stab_span=7.55, gear_h=0.85,
                    wheel_d=0.75, cockpit="airliner", doors=(0.08,), exits=(0.45,), win_from=0.11, win_to=0.66,
                    win_pitch=0.48, win_w=0.22, nose_len=2.4, nose_tip=0.30))
add("E135", replace(SPECS["E145"], name="Embraer ERJ-135", L=26.33))
add("E35L", replace(SPECS["E145"], name="Embraer Legacy 600", L=26.33, wingtip="winglet", winglet_h=1.0, win_w=0.38, win_h=0.32,
                    win_pitch=0.85, win_from=0.16))
add("E45X", replace(SPECS["E145"], name="Embraer ERJ-145XR"))
add("F100", tailjet("Fokker 100", 35.5, 3.3, 28.1, 1.6, 4.4, 0.69, root=5.3, tip=1.4, sweep=19, fin_h=4.8, fin_root=5.2,
                    fin_tip=3.2, fin_sweep=42, stab_span=10.0, gear_h=1.0, wheel_d=1.0, cockpit="airliner",
                    doors=(0.08, 0.68), exits=(0.42,), win_from=0.11, win_to=0.66, win_pitch=0.51, win_w=0.24, nose_len=1.8))
add("F70", replace(SPECS["F100"], name="Fokker 70", L=30.9))

# Business jets
add("C56X", tailjet("Cessna Citation XLS", 15.79, 1.9, 17.17, 0.95, 2.6, 0.62, ttail=False, stab_on_fin=0.35, sweep=4,
                    root=2.4, tip=1.1, fin_h=2.9, fin_root=3.0, fin_tip=1.4, stab_span=6.5, wing_x=0.43, gear_h=0.45, win_from=0.25,
                    win_to=0.6, windows_oval=False, win_pitch=0.85, win_w=0.45, win_h=0.40))
add("C560", replace(SPECS["C56X"], name="Cessna Citation V", L=14.9, span=15.9))
add("C550", replace(SPECS["C56X"], name="Cessna Citation II", L=14.4, span=15.9, stab_on_fin=0.0))
add("C55B", replace(SPECS["C550"], name="Cessna Citation Bravo"))
add("C25A", tailjet("Cessna Citation CJ2", 14.53, 1.75, 15.1, 0.85, 2.3, 0.62, ttail=False, sweep=0, root=2.3, tip=1.0,
                    fin_h=2.6, fin_root=2.6, fin_tip=1.2, stab_span=6.3, wing_x=0.44, gear_h=0.42, win_from=0.26, win_to=0.6,
                    win_pitch=0.85, win_w=0.42, win_h=0.38, dihedral=4))
add("C25B", replace(SPECS["C25A"], name="Cessna Citation CJ3", L=15.59, span=16.26))
add("C25C", replace(SPECS["C25A"], name="Cessna Citation CJ4", L=16.26, span=15.49, sweep=12))
add("C525", replace(SPECS["C25A"], name="Cessna CitationJet", L=12.98, span=14.26))
add("C25M", replace(SPECS["C525"], name="Cessna Citation M2", span=14.4))
add("C510", replace(SPECS["C25A"], name="Cessna Citation Mustang", L=12.37, span=13.16, D=1.6, gear_h=0.4))
add("C68A", tailjet("Cessna Citation Latitude", 18.97, 2.1, 22.05, 1.1, 2.9, 0.64, sweep=14, root=3.0, tip=1.2, fin_h=3.4,
                    fin_root=3.4, fin_tip=1.9, stab_span=8.4, wing_x=0.44, gear_h=0.5, win_from=0.22, win_to=0.62,
                    win_pitch=0.9, win_w=0.42, win_h=0.45, wingtip="winglet", winglet_h=0.5))
add("C700", replace(SPECS["C68A"], name="Cessna Citation Longitude", L=22.3, span=20.6, sweep=27, wingtip="winglet", winglet_h=0.9))
add("C680", tailjet("Cessna Citation Sovereign", 19.35, 1.95, 22.04, 1.05, 2.9, 0.64, ttail=False, stab_on_fin=0.4, sweep=16,
                    root=3.1, tip=1.2, fin_h=3.3, fin_root=3.4, fin_tip=1.6, stab_span=8.2, wing_x=0.44, gear_h=0.48,
                    win_from=0.22, win_to=0.62, win_pitch=0.85, win_w=0.42, win_h=0.40))
add("C650", tailjet("Cessna Citation III", 16.9, 1.9, 16.3, 1.0, 2.8, 0.63, sweep=25, root=3.0, tip=1.1, fin_h=3.2,
                    fin_root=3.2, fin_tip=1.8, stab_span=6.6, gear_h=0.48, win_from=0.22, win_to=0.62, win_pitch=0.85,
                    win_w=0.42, win_h=0.40))
add("C750", replace(SPECS["C650"], name="Cessna Citation X", L=22.0, span=19.4, sweep=37))
add("E55P", tailjet("Embraer Phenom 300", 15.64, 1.8, 16.2, 0.9, 2.5, 0.63, sweep=11, root=2.6, tip=1.0, fin_h=2.9,
                    fin_root=3.0, fin_tip=1.7, fin_sweep=42, stab_span=6.2, wingtip="winglet", winglet_h=0.8, gear_h=0.48,
                    win_from=0.24, win_to=0.6, win_pitch=0.82, win_w=0.44, win_h=0.38))
add("E50P", replace(SPECS["E55P"], name="Embraer Phenom 100", L=12.82, span=12.3, wingtip="plain", D=1.65))
add("E550", tailjet("Embraer Praetor 600", 20.74, 2.1, 21.5, 1.15, 3.0, 0.65, sweep=20, root=3.2, tip=1.1, fin_h=3.4,
                    fin_root=3.5, fin_tip=2.0, fin_sweep=44, stab_span=7.9, wingtip="winglet", winglet_h=1.0, gear_h=0.5,
                    win_from=0.22, win_to=0.63, win_pitch=0.85, win_w=0.44, win_h=0.40))
add("E545", replace(SPECS["E550"], name="Embraer Praetor 500", L=19.68))
add("CL35", tailjet("Bombardier Challenger 350", 20.9, 2.1, 21.0, 1.2, 3.2, 0.64, sweep=27, root=3.3, tip=1.1, fin_h=3.5,
                    fin_root=3.6, fin_tip=2.1, fin_sweep=44, stab_span=7.8, wingtip="canted", winglet_h=1.1, gear_h=0.5,
                    win_from=0.22, win_to=0.64, win_pitch=0.9, win_w=0.42, win_h=0.42))
add("CL30", replace(SPECS["CL35"], name="Bombardier Challenger 300", span=19.46, wingtip="winglet", winglet_h=0.9))
add("CL60", tailjet("Bombardier Challenger 600/650", 20.85, 2.5, 19.61, 1.45, 3.4, 0.65, sweep=25, root=3.6, tip=1.2, fin_h=3.6,
                    fin_root=3.8, fin_tip=2.4, fin_sweep=45, stab_span=6.2, wingtip="winglet", winglet_h=1.0, gear_h=0.55,
                    win_from=0.22, win_to=0.63, win_pitch=0.9, win_w=0.42, win_h=0.45))
add("GLEX", tailjet("Bombardier Global 6000/6500", 30.3, 2.6, 28.65, 1.5, 4.0, 0.68, sweep=31, root=5.0, tip=1.3, fin_h=4.4,
                    fin_root=4.6, fin_tip=2.6, fin_sweep=45, stab_span=9.8, wingtip="winglet", winglet_h=1.3, gear_h=0.65,
                    win_from=0.2, win_to=0.66, win_pitch=0.95, win_w=0.42, win_h=0.48, nose_len=2.0))
add("GL5T", replace(SPECS["GLEX"], name="Bombardier Global 5000/5500", L=29.5))
add("GL7T", replace(SPECS["GLEX"], name="Bombardier Global 7500", L=33.8, span=31.7, wingtip="canted", winglet_h=1.5,
                    engines=[Engine("tail", x=0.69, y=0.62, dia=1.6, length=4.1)]))
add("GLF6", tailjet("Gulfstream G650", 30.4, 2.6, 30.4, 1.55, 4.2, 0.68, sweep=33, root=5.3, tip=1.3, fin_h=4.8,
                    fin_root=4.8, fin_tip=2.6, fin_sweep=45, stab_span=10.4, wingtip="winglet", winglet_h=1.4, gear_h=0.7,
                    windows_oval=True, win_from=0.17, win_to=0.65, win_pitch=1.05, nose_len=2.0))
add("GA7C", replace(SPECS["GLF6"], name="Gulfstream G700", L=33.5, span=31.4))
add("GA8C", replace(SPECS["GLF6"], name="Gulfstream G800", L=31.4, span=31.4))
add("GA6C", replace(SPECS["GLF6"], name="Gulfstream G600", L=29.4, span=28.9))
add("GA5C", replace(SPECS["GLF6"], name="Gulfstream G500", L=27.2, span=26.3))
add("GLF5", replace(SPECS["GLF6"], name="Gulfstream G550 / GV", L=29.4, span=28.5, sweep=28))
add("GLF4", replace(SPECS["GLF6"], name="Gulfstream IV / G450", L=26.9, span=23.7, sweep=27, winglet_h=1.1))
add("G280", tailjet("Gulfstream G280", 20.3, 2.1, 19.2, 1.2, 3.1, 0.64, sweep=29, root=3.3, tip=1.0, fin_h=3.6, fin_root=3.7,
                    fin_tip=2.0, fin_sweep=45, stab_span=7.8, wingtip="winglet", winglet_h=0.9, gear_h=0.5,
                    windows_oval=True, win_from=0.22, win_to=0.63, win_pitch=0.95))
add("GALX", replace(SPECS["G280"], name="Gulfstream G200", L=18.97, span=17.7, ttail=False, stab_on_fin=0.0, wingtip="winglet"))
add("ASTR", replace(SPECS["C650"], name="Gulfstream G100", L=16.9, span=16.6, ttail=False, stab_on_fin=0.0))
add("F2TH", tailjet("Dassault Falcon 2000", 20.2, 2.3, 19.3, 1.2, 3.1, 0.65, ttail=False, stab_on_fin=0.25, sweep=27, root=3.6,
                    tip=1.2, fin_h=3.8, fin_root=4.0, fin_tip=1.8, fin_sweep=48, stab_span=7.6, gear_h=0.5,
                    win_from=0.22, win_to=0.62, win_pitch=0.85, win_w=0.38, win_h=0.38, wingtip="winglet", winglet_h=1.2))
add("FA6X", replace(SPECS["F2TH"], name="Dassault Falcon 6X", L=25.7, span=25.9, D=2.5, wingtip="plain"))
FA7X = replace(SPECS["F2TH"], name="Dassault Falcon 7X", L=23.2, span=26.2, sweep=30, wingtip="winglet", winglet_h=1.1,
               engines=[Engine("tail", x=0.66, y=0.62, dia=1.05, length=3.0), Engine("center", x=0.72, dia=1.0, length=3.0)])
add("FA7X", FA7X)
add("FA8X", replace(FA7X, name="Dassault Falcon 8X", L=24.5, span=26.3))
add("F900", replace(FA7X, name="Dassault Falcon 900", L=20.2, span=19.3, sweep=27))
add("FA50", replace(FA7X, name="Dassault Falcon 50", L=18.5, span=18.9, sweep=27, wingtip="plain"))
add("LJ45", tailjet("Learjet 45", 17.7, 1.8, 14.6, 1.0, 2.6, 0.64, sweep=13, root=2.6, tip=1.0, fin_h=3.0, fin_root=3.1,
                    fin_tip=2.0, fin_sweep=48, stab_span=5.8, wingtip="winglet", winglet_h=0.7, gear_h=0.45,
                    win_from=0.24, win_to=0.6, win_pitch=0.8, win_w=0.40, win_h=0.36))
add("LJ40", replace(SPECS["LJ45"], name="Learjet 40", L=16.9))
add("LJ60", replace(SPECS["LJ45"], name="Learjet 60", L=17.9, span=13.3))
add("LJ35", replace(SPECS["LJ45"], name="Learjet 35", L=14.8, span=12.0, D=1.6, wingtip="tank", root=2.3,
                    engines=[Engine("tail", x=0.64, y=0.62, dia=0.85, length=2.5)]))
add("H25B", tailjet("Hawker 800", 15.6, 1.9, 15.66, 0.95, 2.6, 0.63, ttail=False, stab_on_fin=0.7, sweep=20, root=2.9,
                    tip=1.1, fin_h=3.1, fin_root=3.1, fin_tip=1.5, stab_span=6.1, gear_h=0.45, win_from=0.24, win_to=0.6,
                    win_pitch=0.8, win_w=0.42, win_h=0.42, wingtip="winglet", winglet_h=0.6))
add("H25C", replace(SPECS["H25B"], name="Hawker 1000", wingtip="plain"))
add("HA4T", replace(SPECS["C680"], name="Hawker 4000", L=21.1, span=18.8, sweep=28, stab_on_fin=0.0))
add("PRM1", replace(SPECS["E50P"], name="Beechcraft Premier I", L=14.0, span=13.6, sweep=20, wingtip="plain"))
add("BE40", replace(SPECS["LJ45"], name="Beechjet 400", L=14.75, span=13.25, wingtip="plain", sweep=20))
add("PC24", replace(SPECS["E55P"], name="Pilatus PC-24", L=16.85, span=17.0, wingtip="plain", sweep=8,
                    engines=[Engine("tail", x=0.63, y=0.74, dia=0.95, length=2.6)]))
add("HDJT", replace(SPECS["C25A"], name="HondaJet", L=12.99, span=12.12, wingtip="plain",
                    engines=[Engine("tail", x=0.50, y=1.05, dia=0.85, length=2.4)]))
add("EA50", replace(SPECS["C510"], name="Eclipse 550", L=10.1, span=11.4, D=1.4, wingtip="tank",
                    engines=[Engine("tail", x=0.60, y=0.65, dia=0.6, length=1.8)]))

# ------------------------------------------------------------ turboprops
def tprop(name, L, D, span, *, n=2, wing_pos="low", ttail=False, prop_d=2.5, blades=4, eng_z=0.3, nac_d=0.9,
          nac_len=3.0, root=None, tip=None, sweep=2, dihedral=5, fin_h=None, fin_root=None, fin_sweep=35,
          stab_span=None, wing_x=0.38, gear_h=None, wheel_d=None, doors=(0.75,), win_from=0.22, win_to=0.7,
          win_pitch=0.65, win_w=0.3, win_h=0.38, cockpit="bizjet", nose_len=1.8, nose_tip=0.33, **kw) -> Spec:
    root = root or span * 0.13
    tip = tip or root * 0.55
    fin_h = fin_h or D * 1.5
    fin_root = fin_root or fin_h * 1.1
    stab_span = stab_span or span * 0.38
    gear_h = gear_h if gear_h is not None else D * 0.35
    wheel_d = wheel_d or max(0.5, D * 0.3)
    if n == 1:
        engines = [Engine("nose", kind="prop", dia=D * 0.8, length=2.0, prop_d=prop_d, blades=blades)]
    else:
        engines = [Engine("wing", z=eng_z, kind="prop", dia=nac_d, length=nac_len, prop_d=prop_d, blades=blades,
                          over=(wing_pos == "high"))]
        if n == 4:
            engines.append(Engine("wing", z=eng_z + 0.32, kind="prop", dia=nac_d, length=nac_len, prop_d=prop_d,
                                  blades=blades, over=(wing_pos == "high")))
    return Spec(
        name, kind="prop", L=L, D=D, span=span, nose_len=nose_len, nose_blen=1.1, nose_tip=nose_tip, nose_e=1.8,
        tail_len=3.0, tail_top=0.82, tail_bot=0.62, wing_x=wing_x, wing_pos=wing_pos, root=root, tip=tip, sweep=sweep,
        dihedral=dihedral, fin_x=0.80, fin_root=fin_root, fin_tip=fin_root * 0.5, fin_h=fin_h, fin_sweep=fin_sweep,
        dorsal=0.35, ttail=ttail, stab_x=0.87, stab_span=stab_span, stab_root=fin_root * 0.45, stab_tip=fin_root * 0.25,
        stab_sweep=12, stab_y=0.62, win_y=0.58, win_from=win_from, win_to=win_to, win_pitch=win_pitch, win_w=win_w,
        win_h=win_h, doors=doors, door_h=0.6, door_y=0.15, door_w=0.75, cockpit=cockpit, engines=engines,
        gear_h=gear_h, nose_gear=0.10, main_gear=(wing_x + 0.1,), wheel_d=wheel_d, **kw)

AT76 = tprop("ATR 72-600", 27.17, 2.6, 27.05, wing_pos="high", ttail=True, prop_d=3.93, blades=6, eng_z=0.27, nac_d=1.1,
             nac_len=4.6, root=2.6, tip=1.4, sweep=3, dihedral=2.5, fin_h=4.6, fin_root=4.6, fin_sweep=36, stab_span=7.3,
             wing_x=0.41, gear_h=0.75, wheel_d=0.84, doors=(0.08, 0.83), win_from=0.12, win_to=0.78, win_pitch=0.53,
             win_w=0.24, win_h=0.36, cockpit="airliner", nose_len=1.7, belly_fairing=0.55)
add("AT76", AT76)
add("AT75", replace(AT76, name="ATR 72-500", engines=[replace(AT76.engines[0], blades=4)]))
add("AT72", replace(AT76, name="ATR 72", engines=[replace(AT76.engines[0], blades=4)]))
add("AT46", replace(AT76, name="ATR 42-600", L=22.67, span=24.57, doors=(0.09, 0.80), win_to=0.74))
add("AT45", replace(SPECS["AT46"], name="ATR 42-500", engines=[replace(AT76.engines[0], blades=6, prop_d=3.93)]))
add("AT43", replace(SPECS["AT46"], name="ATR 42-300", engines=[replace(AT76.engines[0], blades=4, prop_d=3.96)]))
DH8D = tprop("De Havilland Canada Dash 8-400", 32.8, 2.7, 28.4, wing_pos="high", ttail=True, prop_d=4.1, blades=6,
             eng_z=0.26, nac_d=1.25, nac_len=6.0, root=3.0, tip=1.4, sweep=3, dihedral=2.5, fin_h=5.3, fin_root=4.8,
             fin_sweep=36, stab_span=8.8, wing_x=0.43, gear_h=1.2, wheel_d=0.95, doors=(0.08, 0.84), win_from=0.12,
             win_to=0.80, win_pitch=0.53, win_w=0.24, win_h=0.38, cockpit="airliner", nose_len=1.9)
add("DH8D", DH8D)
add("DH8C", replace(DH8D, name="De Havilland Canada Dash 8-300", L=25.68, span=27.43,
                    engines=[replace(DH8D.engines[0], blades=4, prop_d=3.96, length=5.0)]))
add("DH8A", replace(SPECS["DH8C"], name="De Havilland Canada Dash 8-100", L=22.25, span=25.9))
add("DH8B", replace(SPECS["DH8A"], name="De Havilland Canada Dash 8-200"))
add("D328", tprop("Dornier 328", 21.28, 2.2, 20.98, wing_pos="high", ttail=True, prop_d=3.6, blades=6, eng_z=0.27,
                  nac_d=1.0, nac_len=4.2, root=2.3, tip=1.3, dihedral=2, wing_x=0.40, gear_h=0.7, doors=(0.1, 0.82),
                  win_from=0.14, win_to=0.75, win_pitch=0.6, cockpit="airliner", belly_fairing=0.4))
add("J328", replace(SPECS["D328"], name="Dornier 328JET", kind="jet",
                    engines=[Engine("wing", z=0.27, dia=1.2, length=3.2, fwd=0.7, drop=0.3)]))
add("SW4", tprop("Swearingen Metro", 18.09, 1.8, 17.37, prop_d=2.69, blades=4, eng_z=0.25, nac_d=0.8, nac_len=3.2,
                 fin_h=2.9, stab_span=4.9, wing_x=0.45, gear_h=0.55, doors=(0.08, 0.72), win_from=0.18, win_to=0.65,
                 win_pitch=0.65, nose_len=3.0, nose_tip=0.30))
add("B190", tprop("Beechcraft 1900", 17.63, 1.9, 17.67, ttail=True, prop_d=2.78, blades=4, eng_z=0.22, nac_d=0.8,
                  nac_len=3.0, fin_h=3.0, stab_span=5.6, wing_x=0.42, gear_h=0.6, doors=(0.09, 0.80), win_from=0.2,
                  win_to=0.72, win_pitch=0.68, nose_len=2.0))
add("BE20", tprop("Beechcraft King Air 200", 13.36, 1.7, 16.61, ttail=True, prop_d=2.5, blades=4, eng_z=0.22, nac_d=0.75,
                  nac_len=2.8, fin_h=2.6, stab_span=5.6, wing_x=0.38, gear_h=0.55, doors=(0.68,), win_from=0.30,
                  win_to=0.62, win_pitch=0.72, nose_len=2.0, nose_tip=0.30))
add("B350", replace(SPECS["BE20"], name="Beechcraft King Air 350", L=14.22, span=17.65, wingtip="winglet", winglet_h=0.6))
add("BE30", replace(SPECS["BE20"], name="Beechcraft King Air 300"))
add("BE9L", tprop("Beechcraft King Air 90", 10.82, 1.65, 15.32, prop_d=2.4, blades=4, eng_z=0.22, nac_d=0.72, nac_len=2.6,
                  fin_h=2.5, stab_span=5.2, wing_x=0.36, gear_h=0.55, doors=(0.66,), win_from=0.32, win_to=0.6,
                  win_pitch=0.7, nose_len=1.9, nose_tip=0.30))
add("C425", replace(SPECS["BE9L"], name="Cessna 425 Corsair", L=10.93, span=13.45))
add("C441", replace(SPECS["BE9L"], name="Cessna 441 Conquest II", L=11.89, span=15.04))
add("P180", tprop("Piaggio P.180 Avanti", 14.41, 1.9, 14.03, wing_pos="mid", ttail=True, prop_d=2.16, blades=5, eng_z=0.25,
                  nac_d=0.7, nac_len=3.5, fin_h=3.0, stab_span=4.3, wing_x=0.55, gear_h=0.45, doors=(0.12,),
                  win_from=0.22, win_to=0.55, win_pitch=0.7, nose_len=2.4))
add("PC12", tprop("Pilatus PC-12", 14.4, 1.75, 16.28, n=1, ttail=True, prop_d=2.67, blades=4, root=2.4, tip=1.2,
                  fin_h=2.9, stab_span=5.2, wing_x=0.38, gear_h=0.55, doors=(0.72,), win_from=0.34, win_to=0.65,
                  win_pitch=0.7, wingtip="winglet", winglet_h=0.6, nose_len=2.2, nose_tip=0.45))
add("TBM9", tprop("Daher TBM 900", 10.74, 1.5, 12.83, n=1, prop_d=2.31, blades=5, root=2.2, tip=1.1, fin_h=2.2,
                  stab_span=4.4, wing_x=0.37, gear_h=0.55, doors=(0.62,), win_from=0.4, win_to=0.62, win_pitch=0.6,
                  wingtip="winglet", winglet_h=0.35, nose_len=2.6, nose_tip=0.45))
add("TBM7", replace(SPECS["TBM9"], name="Socata TBM 700", engines=[replace(SPECS["TBM9"].engines[0], blades=4)], wingtip="plain"))
add("TBM8", replace(SPECS["TBM7"], name="Socata TBM 850"))
add("M600", tprop("Piper M600", 9.0, 1.4, 13.1, n=1, prop_d=2.08, blades=4, fin_h=2.0, stab_span=4.4, wing_x=0.38,
                  gear_h=0.5, doors=(0.6,), win_from=0.4, win_to=0.62, win_pitch=0.55, nose_len=2.6, nose_tip=0.45))
add("M700", replace(SPECS["M600"], name="Piper M700 Fury"))
add("P46T", replace(SPECS["M600"], name="Piper Malibu Meridian"))
add("C208", tprop("Cessna 208 Caravan", 11.46, 1.7, 15.88, n=1, wing_pos="high", prop_d=2.69, blades=3, fin_h=2.6,
                  stab_span=6.2, wing_x=0.33, gear_h=0.7, doors=(0.6,), win_from=0.35, win_to=0.65, win_pitch=0.65,
                  strut=True, nose_len=2.4, nose_tip=0.45, cockpit="ga", cockpit_x=0.24))
add("C30J", tprop("Lockheed Martin C-130J Hercules", 29.8, 4.3, 40.4, n=4, wing_pos="high", prop_d=4.11, blades=6,
                  eng_z=0.22, nac_d=1.2, nac_len=5.2, root=4.9, tip=2.7, dihedral=2, fin_h=7.5, fin_root=6.6,
                  stab_span=16.0, wing_x=0.40, gear_h=0.45, wheel_d=1.1, doors=(0.12,), windows=False,
                  cockpit="airliner", nose_len=1.4, nose_tip=0.42, belly_fairing=0.9))
add("C130", replace(SPECS["C30J"], name="Lockheed C-130 Hercules",
                    engines=[replace(e, blades=4, prop_d=4.11) for e in SPECS["C30J"].engines]))
add("A400", tprop("Airbus A400M Atlas", 45.1, 5.6, 42.4, n=4, traced="A400", wing_pos="high", ttail=True, prop_d=5.33, blades=8,
                  eng_z=0.2, nac_d=1.5, nac_len=6.0, root=6.5, tip=2.6, sweep=15, dihedral=-1, fin_h=9.0, fin_root=8.0,
                  stab_span=19.6, wing_x=0.40, gear_h=0.6, wheel_d=1.3, doors=(0.12,), windows=False,
                  cockpit="airliner", nose_len=1.3, nose_tip=0.42, belly_fairing=1.0, axles=(3,)))

# ------------------------------------------------------------ light aircraft
def ga(name, L, span, *, wing_pos="low", ttail=False, twin=False, prop_d=1.9, blades=2, D=1.35, W=1.15, root=1.5,
       tip=None, fin_h=1.35, fin_root=1.4, stab_span=3.4, wing_x=0.32, gear_h=0.35, wheel_d=0.42, strut=False,
       dihedral=6, cockpit_x=0.30, sweep=1, wingtip="plain", winglet_h=0.0, retract=False, **kw) -> Spec:
    tip = tip or root * 0.8
    if twin:
        engines = [Engine("wing", z=0.32, kind="prop", dia=0.55, length=1.9, prop_d=prop_d, blades=blades)]
    else:
        engines = [Engine("nose", kind="prop", dia=D * 0.7, length=1.5, prop_d=prop_d, blades=blades)]
    return Spec(
        name, kind="prop", L=L, D=D, W=W, span=span, nose_len=1.6 if not twin else 1.9, nose_blen=1.1,
        nose_tip=0.48, nose_e=2.4, nose_be=1.8, tail_len=0.55 * L / D, tail_top=0.60, tail_bot=0.36, tail_te=1.15, tail_be=0.9,
        wing_x=wing_x, wing_pos=wing_pos, root=root, tip=tip, sweep=sweep, dihedral=dihedral, wingtip=wingtip,
        winglet_h=winglet_h, strut=strut, fin_x=0.80, fin_root=fin_root, fin_tip=fin_root * 0.55, fin_h=fin_h,
        fin_sweep=35, dorsal=0.3, ttail=ttail, stab_x=0.84, stab_span=stab_span, stab_root=fin_root * 0.65,
        stab_tip=fin_root * 0.5, stab_sweep=4, stab_y=0.45, windows=False, cockpit="ga", cockpit_x=cockpit_x,
        engines=engines, gear_h=gear_h, nose_gear=0.10, main_gear=(wing_x + 0.10,), wheel_d=wheel_d, **kw)

add("C172", ga("Cessna 172 Skyhawk", 8.28, 11.0, wing_pos="high", strut=True, root=1.63, tip=1.13, fin_h=1.45, fin_root=1.6,
               stab_span=3.4, wing_x=0.30, gear_h=0.45, dihedral=1.7, cockpit_x=0.28))
add("C152", replace(SPECS["C172"], name="Cessna 152", L=7.34, span=10.17))
add("C150", replace(SPECS["C152"], name="Cessna 150"))
add("C182", replace(SPECS["C172"], name="Cessna 182 Skylane", L=8.84, engines=[Engine("nose", kind="prop", dia=0.95, length=1.5, prop_d=2.08, blades=3)]))
add("C82R", replace(SPECS["C182"], name="Cessna 182RG"))
add("C206", replace(SPECS["C182"], name="Cessna 206 Stationair", L=8.61))
add("C210", replace(SPECS["C182"], name="Cessna 210 Centurion", strut=False))
add("P28A", ga("Piper PA-28 Cherokee", 7.25, 10.67, root=1.6, tip=1.1, fin_h=1.3, stab_span=3.8, wing_x=0.31, gear_h=0.38))
add("P28B", replace(SPECS["P28A"], name="Piper PA-28-201T Dakota"))
add("P28R", replace(SPECS["P28A"], name="Piper PA-28R Arrow"))
add("P28T", replace(SPECS["P28A"], name="Piper PA-28RT Arrow IV", ttail=True))
add("P32R", replace(SPECS["P28A"], name="Piper PA-32R Saratoga", L=8.44, span=11.02))
add("PA46", replace(SPECS["P28A"], name="Piper PA-46 Malibu", L=8.72, span=13.11))
add("PA44", ga("Piper PA-44 Seminole", 8.41, 11.77, twin=True, ttail=True, root=1.6, fin_h=1.7, stab_span=3.9, wing_x=0.33))
add("PA34", ga("Piper PA-34 Seneca", 8.72, 11.86, twin=True, root=1.6, fin_h=1.6, stab_span=4.1, wing_x=0.33, D=1.4))
add("PA31", ga("Piper PA-31 Navajo", 9.94, 12.4, twin=True, root=1.9, fin_h=1.9, stab_span=5.5, wing_x=0.34, D=1.5))
add("BE58", ga("Beechcraft Baron 58", 9.09, 11.53, twin=True, root=1.9, fin_h=1.8, stab_span=4.9, wing_x=0.33, D=1.4))
add("BE36", ga("Beechcraft Bonanza A36", 8.38, 10.21, root=2.1, fin_h=1.6, stab_span=4.0, wing_x=0.31, blades=3, prop_d=2.03))
add("DA40", ga("Diamond DA40", 8.06, 11.94, ttail=True, root=1.4, tip=0.9, fin_h=1.55, fin_root=1.35, stab_span=3.2,
               wing_x=0.35, gear_h=0.35, blades=3, prop_d=1.88, D=1.25, W=1.15, cockpit_x=0.26))
add("DA50", replace(SPECS["DA40"], name="Diamond DA50", L=9.07, span=13.42, D=1.35))
add("DV20", replace(SPECS["DA40"], name="Diamond DV20 Katana", L=7.17, span=10.87))
add("DA42", ga("Diamond DA42 Twin Star", 8.56, 13.55, twin=True, ttail=True, root=1.4, tip=0.9, fin_h=1.7, fin_root=1.4,
               stab_span=3.6, wing_x=0.36, blades=3, prop_d=1.9, D=1.3, cockpit_x=0.26))
add("DA62", replace(SPECS["DA42"], name="Diamond DA62", L=9.19, span=14.55, D=1.4))
add("SR22", ga("Cirrus SR22", 7.92, 11.68, root=1.6, tip=0.8, fin_h=1.6, stab_span=3.9, wing_x=0.34, blades=3, prop_d=1.98,
               D=1.35, W=1.27, cockpit_x=0.27))
add("S22T", replace(SPECS["SR22"], name="Cirrus SR22T"))
add("SR20", replace(SPECS["SR22"], name="Cirrus SR20"))
add("SF50", replace(SPECS["SR22"], name="Cirrus SF50 Vision Jet", L=9.42, span=11.79, kind="jet",
                    engines=[Engine("tail", x=0.55, y=1.15, dia=0.65, length=2.0)]))
add("SIRA", ga("Tecnam P2002 Sierra", 6.61, 8.6, root=1.2, tip=1.2, fin_h=1.2, fin_root=1.2, stab_span=2.9, wing_x=0.33,
               gear_h=0.35, D=1.15, W=1.1, cockpit_x=0.28))
add("P208", replace(SPECS["SIRA"], name="Tecnam P2008", wing_pos="high", strut=False, L=6.93))
add("TFUN", ga("Valentin Taifun 17E", 7.8, 17.0, ttail=True, root=1.1, tip=0.5, fin_h=1.35, fin_root=1.2, stab_span=2.8,
               wing_x=0.33, gear_h=0.35, D=1.1, W=1.1, cockpit_x=0.27))
add("RV7", ga("Van's RV-7", 6.2, 7.7, root=1.25, tip=1.25, fin_h=1.2, stab_span=3.0, wing_x=0.33, gear_h=0.35, D=1.1, W=1.05,
              cockpit_x=0.34))
add("RV8", replace(SPECS["RV7"], name="Van's RV-8"))
add("RV10", replace(SPECS["RV7"], name="Van's RV-10", L=7.4, span=9.6, D=1.3, W=1.2))
add("PC21", ga("Pilatus PC-21", 11.23, 9.11, root=1.9, tip=1.0, fin_h=2.0, fin_root=1.8, stab_span=4.0, wing_x=0.40,
               gear_h=0.55, blades=5, prop_d=2.39, D=1.4, W=1.0, cockpit_x=0.3))
add("PC7", replace(SPECS["PC21"], name="Pilatus PC-7", L=9.78, span=10.4, engines=[Engine("nose", kind="prop", dia=0.9, length=1.5, prop_d=2.36, blades=3)]))
add("J3", ga("Piper J-3 Cub", 6.83, 10.74, wing_pos="high", strut=True, tailwheel=True, root=1.6, tip=1.6, fin_h=1.2,
             stab_span=3.0, wing_x=0.27, gear_h=0.65, wheel_d=0.55, cockpit_x=0.26))
add("PA18", replace(SPECS["J3"], name="Piper PA-18 Super Cub"))
add("C170", replace(SPECS["J3"], name="Cessna 170", L=7.6, span=10.97))
add("CH7A", replace(SPECS["J3"], name="Champion Citabria", L=6.9, span=10.2, strut=True))

# gliders
add("GLID", Spec("Glider", kind="prop", L=6.7, D=0.95, W=0.65, span=18.0, nose_len=2.4, nose_tip=0.45, nose_e=2.2,
                 tail_len=4.6, tail_top=0.42, tail_bot=0.30, tail_te=0.9, tail_be=0.8, wing_x=0.40, wing_pos="mid",
                 root=1.0, tip=0.38, sweep=0, dihedral=3, wingtip="winglet", winglet_h=0.35, fin_x=0.86, fin_root=1.0,
                 fin_tip=0.6, fin_h=1.2, fin_sweep=20, ttail=True, stab_span=2.8, stab_root=0.6, stab_tip=0.35,
                 stab_sweep=3, windows=False, cockpit="ga", cockpit_x=0.10, engines=[], gear_h=0.08, nose_gear=0.12,
                 main_gear=(0.34,), wheel_d=0.38, tailwheel=True))

# ------------------------------------------------------------ helicopters
def heli(name, L, rotor, cab, *, D=1.6, W=1.5, tail_rotor=1.8, fenestron=False, wheels=False, blades=4, fin_h=1.1,
         gear_h=0.55, **kw) -> Spec:
    return Spec(name, kind="heli", L=L, D=D, W=W, span=rotor, root=cab, stab_span=tail_rotor, fin_h=fin_h,
                wingtip="fenestron" if fenestron else "rotor", tailwheel=wheels, axles=(blades,), gear_h=gear_h, **kw)

add("EC35", heli("Airbus H135", 10.2, 10.2, 4.6, fenestron=True, blades=4, doors=(1,)))
add("EC45", heli("Airbus H145", 11.6, 11.0, 5.2, D=1.7, fenestron=True, blades=4, doors=(1,)))
add("H145", replace(SPECS["EC45"], name="Airbus H145 D3", axles=(5,)))
add("EC30", heli("Airbus H130", 10.7, 10.69, 4.2, D=1.6, W=1.7, fenestron=True, blades=3))
add("EC20", heli("Airbus H120 Colibri", 9.6, 10.0, 3.7, D=1.45, W=1.3, fenestron=True, blades=3))
add("AS50", heli("Airbus AS350 Écureuil", 10.9, 10.69, 4.1, D=1.55, W=1.5, tail_rotor=1.86, blades=3))
add("AS55", replace(SPECS["AS50"], name="Airbus AS355 Écureuil 2"))
add("AS65", heli("Airbus AS365 Dauphin", 12.1, 11.94, 5.5, D=1.8, W=1.9, fenestron=True, wheels=True, blades=4, gear_h=0.6))
add("EC55", replace(SPECS["AS65"], name="Airbus EC155"))
add("H160", heli("Airbus H160", 12.6, 13.4, 5.6, D=1.8, W=2.0, fenestron=True, wheels=True, blades=5, gear_h=0.65))
add("EC75", heli("Airbus H175", 15.6, 14.8, 7.0, D=2.1, W=2.3, tail_rotor=3.2, wheels=True, blades=5, gear_h=0.7))
add("EC25", heli("Airbus H225 Super Puma", 16.8, 16.2, 7.8, D=2.3, W=2.4, tail_rotor=3.2, wheels=True, blades=5, gear_h=0.7, fin_h=1.6))
add("NH90", heli("NHIndustries NH90", 16.1, 16.3, 7.6, D=2.3, W=2.3, tail_rotor=3.2, wheels=True, blades=4, gear_h=0.75, fin_h=1.6))
add("R44", heli("Robinson R44", 9.07, 10.06, 3.0, D=1.4, W=1.3, tail_rotor=1.47, blades=2, gear_h=0.45, fin_h=0.9))
add("R22", replace(SPECS["R44"], name="Robinson R22", L=8.76, span=7.67, root=2.5, D=1.25, W=1.1))
add("R66", replace(SPECS["R44"], name="Robinson R66", L=9.07, span=10.06, root=3.3))
add("B06", heli("Bell 206 JetRanger", 9.5, 10.16, 3.4, D=1.45, W=1.3, tail_rotor=1.65, blades=2))
add("B407", replace(SPECS["B06"], name="Bell 407", axles=(4,), span=10.67, root=3.8))
add("B429", heli("Bell 429", 11.0, 10.98, 4.8, D=1.7, W=1.8, tail_rotor=1.9, blades=4))
add("A109", heli("Leonardo AW109", 11.4, 11.0, 4.9, D=1.6, W=1.6, tail_rotor=2.0, wheels=True, blades=4, gear_h=0.6))
add("A119", replace(SPECS["A109"], name="Leonardo AW119 Koala", tailwheel=False))
add("A169", heli("Leonardo AW169", 12.4, 12.12, 5.6, D=1.75, W=1.9, tail_rotor=2.2, wheels=True, blades=5, gear_h=0.65))
add("A139", heli("Leonardo AW139", 13.77, 13.8, 6.2, D=1.9, W=2.1, tail_rotor=2.7, wheels=True, blades=5, gear_h=0.7, doors=(1,)))
add("A189", heli("Leonardo AW189", 14.6, 14.6, 6.8, D=2.0, W=2.2, tail_rotor=2.9, wheels=True, blades=5, gear_h=0.7, doors=(1,)))
add("S92", heli("Sikorsky S-92", 17.1, 17.17, 8.0, D=2.4, W=2.5, tail_rotor=3.35, wheels=True, blades=4, gear_h=0.75, fin_h=1.6))
add("S76", heli("Sikorsky S-76", 13.2, 13.4, 6.0, D=1.8, W=1.9, tail_rotor=2.4, wheels=True, blades=4, gear_h=0.6))
add("H60", heli("Sikorsky UH-60 Black Hawk", 15.3, 16.36, 7.0, D=2.0, W=2.4, tail_rotor=3.35, wheels=True, blades=4, gear_h=0.6))
add("H64", heli("Boeing AH-64 Apache", 15.0, 14.63, 6.0, D=1.8, W=1.3, tail_rotor=2.79, wheels=True, blades=4, gear_h=0.8))

# ------------------------------------------------------------ balloons
add("BALL", Spec("Hot-air balloon", kind="balloon", L=22.0, D=1.0, span=17.0))
add("BE33", replace(SPECS["BE36"], name="Beechcraft Debonair / Bonanza 33", L=7.75))
add("BE35", replace(SPECS["BE36"], name="Beechcraft Bonanza V35", L=8.05))
add("G2CA", heli("Guimbal Cabri G2", 6.31, 7.2, 2.6, D=1.3, W=1.24, fenestron=True, blades=3, gear_h=0.4, fin_h=0.8))
add("GY80", replace(SPECS["P28A"], name="Gardan Horizon", L=6.64, span=9.7))
add("F8L", replace(SPECS["RV7"], name="Sequoia Falco F8L", L=6.5, span=8.0))


# ------------------------------------------------------------ measured noses (traced from drawings)
def patch(codes, **kw):
    """Apply the same measured nose/cockpit to every variant of a family."""
    for c in codes:
        SPECS[c] = replace(SPECS[c], **kw)


ERJ_NOSE = dict(
    nose_top=((0.0, 0.09), (0.5, 0.25), (1.0, 0.33), (1.5, 0.40), (2.0, 0.49), (2.5, 0.60), (3.0, 0.79),
              (3.5, 0.93), (4.0, 0.97), (5.0, 0.99), (6.0, 1.0)),
    nose_bot=((0.0, 0.09), (0.25, 0.03), (0.6, 0.0)),
    ck=(2.5, 3.8, 0.55, 0.78, 0.80, 0.60, 0.60), ck_frames=(0.5,),
    win_y=0.64, door_y=0.17, door_h=0.76, door_w=0.7, gear_h=1.2, nose_gear=0.075,
)
patch(["E145", "E45X"], **ERJ_NOSE, doors=(0.15,), win_from=0.195)
patch(["E135", "E35L"], **{**ERJ_NOSE, "nose_gear": 0.085}, doors=(0.17,), win_from=0.22)

ATR_NOSE = dict(
    nose_top=((0.0, 0.36), (0.25, 0.45), (0.5, 0.52), (0.75, 0.57), (1.0, 0.62), (1.25, 0.68), (1.5, 0.79),
              (1.75, 0.88), (2.0, 0.91), (2.25, 0.95), (2.5, 0.98), (3.0, 1.0)),
    nose_bot=((0.0, 0.27), (0.25, 0.18), (0.5, 0.12), (0.75, 0.09), (1.0, 0.07), (1.25, 0.04), (1.5, 0.02), (2.0, 0.0)),
    ck=(1.25, 2.85, 0.63, 0.80, 0.80, 0.64, 0.65), ck_frames=(0.5,),
    win_y=0.59, door_y=0.13, door_h=0.70, door_w=1.2, gear_h=0.67,
)
patch(["AT76", "AT75", "AT72"], **ATR_NOSE, doors=(0.135, 0.83), win_from=0.215, nose_gear=0.064)
patch(["AT46", "AT45", "AT43"], **ATR_NOSE, doors=(0.16, 0.80), win_from=0.255, nose_gear=0.077)

DASH8_NOSE = dict(
    nose_top=((0.0, 0.19), (0.5, 0.35), (1.0, 0.46), (1.5, 0.54), (2.0, 0.65), (2.5, 0.76), (3.0, 0.85),
              (3.5, 0.91), (4.0, 0.95), (5.0, 0.98), (6.0, 1.0)),
    nose_bot=((0.0, 0.19), (0.5, 0.08), (1.0, 0.04), (2.0, 0.01), (3.0, 0.0)),
    ck=(2.1, 4.65, 0.65, 0.815, 0.815, 0.65, 0.65), ck_frames=(0.45,),
    win_y=0.60, door_y=0.18, door_h=0.70, door_w=0.9,
)
for code in ("DH8D", "DH8C", "DH8A", "DH8B"):
    L_ = SPECS[code].L
    patch([code], **DASH8_NOSE, doors=(round(5.95 / L_, 3), SPECS[code].doors[-1]),
          nose_gear=round(2.3 / L_, 3), win_from=round(7.3 / L_, 3))

GULF_NOSE = dict(
    nose_top=((0.0, 0.23), (0.5, 0.39), (1.0, 0.48), (1.5, 0.56), (2.0, 0.62), (2.5, 0.73), (3.0, 0.86),
              (3.5, 0.93), (4.0, 0.96), (5.0, 0.99), (6.0, 1.0)),
    nose_bot=((0.0, 0.23), (0.5, 0.12), (1.0, 0.08), (2.0, 0.025), (3.0, 0.01), (3.5, 0.0)),
    ck=(2.0, 3.9, 0.615, 0.80, 0.80, 0.615, 0.615), ck_frames=(0.5,),
    win_y=0.575, door_y=0.08, door_h=0.80, door_w=0.9, cockpit="bizjet",
)
for code in ("GLF6", "GA7C", "GA8C", "GA6C", "GA5C", "GLF5", "GLF4"):
    L_ = SPECS[code].L
    patch([code], **GULF_NOSE, doors=(round(4.85 / L_, 3),), nose_gear=round(2.65 / L_, 3),
          win_from=round(7.0 / L_, 3), win_w=0.62, win_h=0.48)


# ------------------------------------------------------------ light aircraft glazing (from photos)
def ga_patch(codes, ref_L, top, bot, ws=(), side=(), canopy=()):
    """Measured on the reference type; scaled along the length for the other variants."""
    for c in codes:
        k = SPECS[c].L / ref_L
        sc = lambda pts: tuple((round(x * k, 2), y) for x, y in pts)
        SPECS[c] = replace(
            SPECS[c], nose_top=sc(top), nose_bot=sc(bot),
            ga_ws=(ws[0] * k, ws[1] * k, ws[2]) if ws else (),
            ga_side=tuple((a * k, b_ * k, y0, y1) for a, b_, y0, y1 in side),
            ga_canopy=(canopy[0] * k, canopy[1] * k, canopy[2]) if canopy else ())


ga_patch(["C172", "C152", "C150", "C182", "C82R", "C206", "C210"], 8.28,
         top=((0, 0.45), (0.3, 0.56), (0.8, 0.66), (1.4, 0.71), (1.85, 0.73), (2.2, 0.85), (2.55, 0.96), (2.8, 1.0)),
         bot=((0, 0.45), (0.2, 0.3), (0.5, 0.18), (1.0, 0.08), (1.6, 0.0)),
         ws=(1.85, 2.8, 0.73), side=((2.9, 3.75, 0.58, 0.97), (3.85, 4.5, 0.6, 0.95)))
ga_patch(["J3", "PA18", "C170", "CH7A"], 6.83,
         top=((0, 0.5), (0.3, 0.6), (0.8, 0.68), (1.55, 0.74), (1.9, 0.88), (2.2, 1.0)),
         bot=((0, 0.5), (0.2, 0.32), (0.6, 0.15), (1.2, 0.0)),
         ws=(1.55, 2.2, 0.74), side=((2.25, 3.2, 0.55, 0.97),))
ga_patch(["P28A", "P28B", "P28R", "P28T", "P32R", "PA46", "BE36", "BE33", "BE35", "GY80"], 7.25,
         top=((0, 0.48), (0.4, 0.6), (1.0, 0.68), (1.75, 0.72), (2.0, 0.76), (2.4, 0.93), (2.7, 1.0)),
         bot=((0, 0.48), (0.2, 0.32), (0.6, 0.15), (1.2, 0.04), (1.6, 0.0)),
         ws=(1.95, 2.7, 0.74), side=((2.75, 3.6, 0.58, 0.95), (3.7, 4.15, 0.6, 0.9)))
ga_patch(["SR22", "S22T", "SR20"], 7.92,
         top=((0, 0.45), (0.4, 0.58), (1.0, 0.66), (1.6, 0.70), (1.8, 0.73), (2.3, 0.92), (2.7, 1.0)),
         bot=((0, 0.45), (0.2, 0.3), (0.6, 0.15), (1.2, 0.04), (1.6, 0.0)),
         ws=(1.8, 2.6, 0.72), side=((2.65, 3.7, 0.55, 0.96), (3.8, 4.3, 0.58, 0.88)))
ga_patch(["PA44", "PA34", "PA31", "BE58"], 8.41,
         top=((0, 0.45), (0.5, 0.6), (1.2, 0.68), (2.0, 0.72), (2.5, 0.9), (2.85, 1.0)),
         bot=((0, 0.45), (0.3, 0.25), (0.8, 0.1), (1.5, 0.0)),
         ws=(2.0, 2.8, 0.72), side=((2.85, 3.75, 0.58, 0.95), (3.85, 4.35, 0.6, 0.9)))
ga_patch(["DA40", "DA50", "DV20"], 8.06,
         top=((0, 0.42), (0.4, 0.55), (1.0, 0.64), (1.7, 0.70), (2.1, 0.82), (2.6, 0.96), (3.0, 1.0)),
         bot=((0, 0.42), (0.3, 0.25), (0.8, 0.1), (1.5, 0.0)),
         canopy=(1.75, 4.1, 0.66))
ga_patch(["DA42", "DA62"], 8.56,
         top=((0, 0.42), (0.5, 0.58), (1.2, 0.66), (2.0, 0.71), (2.4, 0.83), (2.9, 0.97), (3.3, 1.0)),
         bot=((0, 0.42), (0.3, 0.25), (0.8, 0.1), (1.5, 0.0)),
         canopy=(2.0, 4.4, 0.67))
ga_patch(["SIRA", "P208", "RV7", "RV8", "RV10", "F8L"], 6.61,
         top=((0, 0.45), (0.4, 0.57), (1.0, 0.65), (1.6, 0.70), (2.0, 0.85), (2.4, 0.97), (2.8, 1.0)),
         bot=((0, 0.45), (0.25, 0.28), (0.7, 0.12), (1.3, 0.0)),
         canopy=(1.65, 3.4, 0.66))
ga_patch(["TFUN"], 7.8,
         top=((0, 0.45), (0.4, 0.56), (1.0, 0.63), (1.8, 0.68), (2.2, 0.85), (2.7, 0.98), (3.0, 1.0)),
         bot=((0, 0.45), (0.3, 0.26), (0.8, 0.1), (1.4, 0.0)),
         canopy=(1.85, 3.5, 0.64))
ga_patch(["GLID"], 6.7,
         top=((0, 0.35), (0.3, 0.5), (0.7, 0.62), (1.2, 0.8), (1.8, 0.95), (2.4, 1.0)),
         bot=((0, 0.35), (0.3, 0.18), (0.8, 0.06), (1.4, 0.0)),
         canopy=(0.45, 2.45, 0.56))
ga_patch(["PC21", "PC7"], 11.23,
         top=((0, 0.5), (0.5, 0.6), (1.5, 0.66), (2.4, 0.72), (2.9, 0.92), (3.4, 1.0)),
         bot=((0, 0.5), (0.4, 0.3), (1.0, 0.12), (1.8, 0.0)),
         canopy=(2.45, 5.4, 0.72))


# ------------------------------------------------------------ business jets (from photos)
def scaled_nose(codes, ref_D, top, bot, ck, door_x, win_x, ngear_x, **kw):
    """A measured bizjet nose, scaled by fuselage height to related types."""
    for c in codes:
        s0 = SPECS[c]
        k = s0.D / ref_D
        sc = lambda pts: tuple((round(x * k, 2), y) for x, y in pts)
        SPECS[c] = replace(
            s0, nose_top=sc(top), nose_bot=sc(bot), ck=(ck[0] * k, ck[1] * k) + tuple(ck[2:]),
            doors=(round(door_x * k / s0.L, 3),) + tuple(s0.doors[1:]),
            win_from=round(win_x * k / s0.L, 3), nose_gear=round(ngear_x * k / s0.L, 3), **kw)


CITATION = dict(
    top=((0, 0.20), (0.5, 0.42), (1.0, 0.49), (1.5, 0.58), (2.0, 0.66), (2.5, 0.81), (3.0, 0.91), (3.5, 0.95),
         (4.0, 0.98), (4.6, 1.0)),
    bot=((0, 0.20), (0.3, 0.08), (1.0, 0.03), (2.0, 0.01), (3.0, 0.0)),
    ck=(2.0, 3.9, 0.60, 0.84, 0.84, 0.61, 0.62), door_x=4.0, win_x=5.0, ngear_x=1.6,
)
scaled_nose(["C56X", "C560", "C550", "C55B", "C25A", "C25B", "C25C", "C525", "C25M", "C510", "C68A", "C700", "C680",
             "C650", "C750", "E55P", "E50P", "E550", "E545", "LJ45", "LJ40", "LJ60", "LJ35", "H25B", "H25C", "HA4T",
             "PRM1", "BE40", "PC24", "HDJT", "EA50", "G280", "GALX", "ASTR", "F2TH", "FA6X", "FA7X", "FA8X", "F900",
             "FA50"], 1.9, **CITATION, ck_frames=(0.5, 0.82), win_y=0.70, door_y=0.12, door_h=0.75)
scaled_nose(["GLEX", "GL5T", "GL7T", "CL35", "CL30", "CL60"], 2.6,
            top=GULF_NOSE["nose_top"], bot=GULF_NOSE["nose_bot"], ck=GULF_NOSE["ck"], door_x=4.85, win_x=6.4,
            ngear_x=2.65, ck_frames=(0.5,), win_y=0.6, door_y=0.08, door_h=0.80)

# single turboprops: measured on the PC-12, scaled along the length
for code in ("PC12", "TBM9", "TBM7", "TBM8", "M600", "M700", "P46T"):
    s0 = SPECS[code]
    k = s0.L / 14.4
    sc = lambda pts: tuple((round(x * k, 2), y) for x, y in pts)
    SPECS[code] = replace(
        s0, nose_top=sc(((0, 0.51), (0.7, 0.65), (1.0, 0.70), (2.0, 0.71), (2.9, 0.73), (3.3, 0.86), (3.75, 0.97), (4.5, 1.0))),
        nose_bot=sc(((0, 0.51), (0.7, 0.26), (1.2, 0.2), (2.0, 0.13), (3.0, 0.05), (3.8, 0.0))),
        ck=(3.05 * k, 4.45 * k, 0.66, 0.93, 0.95, 0.70, 0.72), ck_frames=(0.42,),
        win_y=0.66, win_from=round(5.2 / 14.4, 3), nose_gear=round(2.5 / 14.4, 3))

# CRJ and Fokker: from photos (three-quarter views, so positions are estimated to about 0.2 m)
CRJ_NOSE = dict(
    nose_top=((0, 0.30), (0.5, 0.45), (1.0, 0.54), (1.5, 0.62), (2.0, 0.70), (2.5, 0.80), (3.0, 0.88), (3.5, 0.94),
              (4.0, 0.97), (5.0, 1.0)),
    nose_bot=((0, 0.30), (0.4, 0.15), (1.0, 0.06), (2.0, 0.02), (3.0, 0.0)),
    ck=(1.9, 3.5, 0.62, 0.86, 0.84, 0.64, 0.66), ck_frames=(0.45,), win_y=0.62, door_y=0.15, door_h=0.68,
)
for code in ("CRJ9", "CRJX", "CRJ7", "CRJ2", "CRJ1"):
    L_ = SPECS[code].L
    patch([code], **CRJ_NOSE, doors=(round(4.1 / L_, 3),) + tuple(SPECS[code].doors[1:]),
          nose_gear=round(2.0 / L_, 3), win_from=round(5.4 / L_, 3))
F100_NOSE = dict(
    nose_top=((0, 0.38), (0.5, 0.5), (1.0, 0.58), (1.5, 0.66), (2.0, 0.74), (2.5, 0.81), (3.0, 0.87), (3.5, 0.92),
              (4.0, 0.95), (5.0, 0.99), (6.0, 1.0)),
    nose_bot=((0, 0.38), (0.4, 0.24), (1.0, 0.13), (2.0, 0.05), (3.0, 0.01), (3.6, 0.0)),
    ck=(1.3, 3.0, 0.60, 0.76, 0.76, 0.60, 0.62), ck_frames=(0.45,), win_y=0.62, door_y=0.2, door_h=0.6,
)
for code in ("F100", "F70"):
    L_ = SPECS[code].L
    patch([code], **F100_NOSE, doors=(round(3.6 / L_, 3),) + tuple(SPECS[code].doors[1:]),
          nose_gear=round(2.6 / L_, 3), win_from=round(4.9 / L_, 3))

# helicopter cabins: longer pods, measured against an H145 side drawing (cabin ~55% of the length)
for code, sp in list(SPECS.items()):
    if sp.kind == "heli" and code not in ("R44", "R22", "R66", "G2CA"):
        SPECS[code] = replace(sp, root=round(min(sp.L * 0.55, sp.root * 1.25), 2))


# ------------------------------------------------------------ traced types (outlines from reference drawings)
def traced(code, name, L, span, D=2.0, kind="jet", **kw):
    add(code, Spec(name, L=L, D=D, span=span, kind=kind, traced=code, **kw))


traced("F16", "General Dynamics F-16 Fighting Falcon", 15.06, 9.96)
traced("F15", "McDonnell Douglas F-15 Eagle", 19.43, 13.05)
traced("RFAL", "Dassault Rafale", 15.27, 10.9)
traced("SB39", "Saab JAS 39 Gripen", 14.1, 8.4)
add("SGCD", replace(SPECS["SB39"], name="Saab JAS 39 Gripen C/D"))
add("SGEF", replace(SPECS["SB39"], name="Saab JAS 39 Gripen E/F", L=15.2, note="drawn from the C"))
traced("EUFI", "Eurofighter Typhoon", 15.96, 10.95)
traced("F35", "Lockheed Martin F-35 Lightning II", 15.67, 10.7)
traced("F18H", "Boeing F/A-18 Hornet", 17.07, 12.31)
traced("H64", "Boeing AH-64 Apache", 17.73, 14.63, kind="heli")
traced("C30J", "Lockheed Martin C-130J Super Hercules", 29.79, 40.41)
traced("C130", "Lockheed C-130H Hercules", 29.79, 40.41)
# KC-135: traced side and head-on; plan and belly views from a 707-style parametric airframe
add("K35R", Spec("Boeing KC-135R Stratotanker", L=41.53, D=3.9, W=3.76, span=39.88, traced="K35R",
                 wing_x=0.36, root=9.0, kink=0.3, kink_chord=5.5, tip=2.2, sweep=35, dihedral=7, wingtip="plain",
                 fin_x=0.82, fin_root=7.5, fin_tip=2.3, fin_h=8.0, fin_sweep=40, stab_span=13.4, stab_root=4.0,
                 stab_tip=1.3, stab_sweep=35, windows=False,
                 engines=[Engine("wing", z=0.30, dia=2.2, length=4.6, fwd=0.6, drop=0.4),
                          Engine("wing", z=0.62, dia=2.2, length=4.6, fwd=0.6, drop=0.4)],
                 gear_h=1.3, nose_gear=0.07, main_gear=(0.50,), axles=(2,), wheel_d=1.1, track=6.7))
SPECS["NH90"] = replace(SPECS["NH90"], traced="NH90")
add("H47", heli("Boeing CH-47 Chinook", 15.54, 18.29, 9.0, D=2.5, W=3.8, wheels=True, blades=3, gear_h=0.8))
SPECS["H47"] = replace(SPECS["H47"], traced="H47")
add("C17", Spec("Boeing C-17 Globemaster III", L=53.04, D=6.9, W=6.9, span=51.74, traced="C17", wing_pos="high",
                 wing_x=0.36, root=12.0, kink=0.3, kink_chord=7.5, tip=2.8, sweep=27, dihedral=-3,
                 wingtip="winglet", winglet_h=2.9, fin_x=0.80, fin_root=9.0, fin_tip=4.0, fin_h=9.0, fin_sweep=38,
                 ttail=True, stab_span=19.8, stab_root=5.5, stab_tip=2.6, stab_sweep=30, windows=False,
                 engines=[Engine("wing", z=0.22, dia=2.6, length=5.8, fwd=0.6, drop=0.3),
                          Engine("wing", z=0.48, dia=2.6, length=5.8, fwd=0.6, drop=0.3)],
                 gear_h=0.6, nose_gear=0.08, main_gear=(0.47, 0.53), axles=(3,), wheel_d=1.27, track=10.3))

for _c in ("CL35", "CL30"):
    SPECS[_c] = replace(SPECS[_c], traced="CL35")
SPECS["CL60"] = replace(SPECS["CL60"], traced="CL60")
SPECS["GL5T"] = replace(SPECS["GL5T"], traced="GL5T")
SPECS["GLEX"] = replace(SPECS["GLEX"], traced="GLEX")
SPECS["GL7T"] = replace(SPECS["GL7T"], traced="GL7T")

# helicopters, turboprops and GA types traced from Commons 3-view drawings (credits in traced/CREDITS.md)
for _c in ("EC35", "EC20", "B06", "B407", "AS65", "EC55", "H60", "C208", "A139", "A169", "A189", "P180"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
add("AS32", replace(SPECS["EC25"], name="Airbus AS332 Super Puma", L=16.29, span=15.6, traced="AS32"))
SPECS["EC25"] = replace(SPECS["EC25"], traced="EC25")
SPECS["BE9L"] = replace(SPECS["BE9L"], traced="BE9L", note="drawn from the U-21A, a military King Air 90")
for _c in ("BE20", "BE30"):   # same airframe
    SPECS[_c] = replace(SPECS[_c], traced="BE20")
for _c in ("D328", "J328"):   # side profile traced; plan and head-on stay parametric
    SPECS[_c] = replace(SPECS[_c], traced=_c)
SPECS["A109"] = replace(SPECS["A109"], traced="A109", note="drawn from the A109")
SPECS["S92"] = replace(SPECS["S92"], traced="S92", note="drawn from the CH-148 Cyclone")   # side and head-on; plan parametric
SPECS["R44"] = replace(SPECS["R44"], traced="R44")
SPECS["G2CA"] = replace(SPECS["G2CA"], traced="G2CA")
for _c in ("R22", "R66"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
for _c in ("EC30", "AS55"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
SPECS["AS50"] = replace(SPECS["AS50"], traced="AS55", note="drawn from the AS355")
for _c in ("B350", "B190", "C425", "SW4"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
for _c in ("EC45", "H145"):
    SPECS[_c] = replace(SPECS[_c], traced="EC45")
for _c in ("S76", "A119", "SF50", "C441"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
for _c in ("FA7X", "F2TH", "F900", "FA50", "FA6X"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
SPECS["FA8X"] = replace(SPECS["FA8X"], traced="FA7X", note="drawn from the 7X")

# airliners traced from Julien.scavini's 3-view sheets on Wikimedia Commons (CC BY-SA 3.0)
_JS_OWN = ("A318", "A319", "A320", "A321", "A332", "A333", "A342", "A343", "A345", "A346", "A310", "A388",
           "B733", "B734", "B735", "B736", "B737", "B738", "B739", "B788", "B752", "B753", "AT76", "AT46", "E135", "E145")
for _c in _JS_OWN:
    SPECS[_c] = replace(SPECS[_c], traced=_c)
_JS_FROM = {  # variant: (trace, note)
    "A19N": ("A319", "drawn from the A319ceo"), "A20N": ("A320", "drawn from the A320ceo"),
    "A21N": ("A321", "drawn from the A321ceo"), "A338": ("A332", "drawn from the A330-200"),
    "A339": ("A333", "drawn from the A330-300"), "MRTT": ("A332", "drawn from the A330-200"),
    "B37M": ("B737", "drawn from the 737-700"), "B38M": ("B738", "drawn from the 737-800"),
    "B39M": ("B739", "drawn from the 737-900"), "B3XM": ("B739", "drawn from the 737-900"),
    "B789": ("B788", "drawn from the 787-8"), "B78X": ("B788", "drawn from the 787-8"),
    "AT72": ("AT76", ""), "AT75": ("AT76", ""), "AT43": ("AT46", ""), "AT45": ("AT46", ""),
    "E35L": ("E135", "drawn from the ERJ-135"), "E45X": ("E145", "drawn from the ERJ-145"),
}
for _c, (_t, _n) in _JS_FROM.items():
    if _c in SPECS:
        SPECS[_c] = replace(SPECS[_c], traced=_t, **({"note": _n} if _n else {}))
for _c in ("B762", "B763", "B764", "B772", "B77W"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
for _c, (_t, _n) in {"B77L": ("B772", ""), "B773": ("B77W", "drawn from the 777-300ER"),
                     "B779": ("B77W", "drawn from the 777-300ER")}.items():
    if _c in SPECS:
        SPECS[_c] = replace(SPECS[_c], traced=_t, **({"note": _n} if _n else {}))
# the-blueprints.com 3-views (views that did not trace cleanly stay parametric)
for _c in ("B742", "CRJ7", "CRJ2", "DH8D", "F70"):
    SPECS[_c] = replace(SPECS[_c], traced=_c)
for _c, (_t, _n) in {"B743": ("B742", "drawn from the 747-200"), "CRJ9": ("CRJ7", "drawn from the CRJ700"),
                     "CRJX": ("CRJ7", "drawn from the CRJ700"), "CRJ1": ("CRJ2", "")}.items():
    if _c in SPECS:
        SPECS[_c] = replace(SPECS[_c], traced=_t, **({"note": _n} if _n else {}))
SPECS["B748"] = replace(SPECS["B748"], traced="B748")

# tail and wing shapes fitted against doc8643 3-views (tools: silhouette fit of side and plan view)
_FIT = {
}
for _c, _p in _FIT.items():
    if _c in SPECS:
        SPECS[_c] = replace(SPECS[_c], **_p)
SPECS["A359"] = replace(SPECS["A359"], traced="A359")

# binder GA and bizjet types: tail and wing shapes fitted against doc8643 3-views
_FIT2 = {
    'C172': {"wing_x": 0.23, "root": 1.907, "tip": 1.302, "stab_x": 0.81, "stab_span": 3.642, "stab_root": 1.157, "stab_tip": 0.88, "stab_sweep": 1.0, "fin_x": 0.815, "fin_root": 1.997, "fin_tip": 0.894, "fin_h": 1.207, "fin_sweep": 42.5, "dorsal": 0.375, "tail_len": 4.102, "tail_top": 0.46, "tail_bot": 0.133, "tail_te": 0.713, "tail_be": 2.737},
    'P28A': {"wing_x": 0.275, "root": 1.722, "tip": 1.331, "sweep": 1.75, "stab_x": 0.895, "stab_span": 3.895, "stab_root": 1.125, "stab_tip": 0.77, "fin_x": 0.84, "fin_root": 2.065, "fin_tip": 0.493, "fin_h": 1.053, "fin_sweep": 40.0, "tail_len": 2.887, "tail_top": 0.46, "tail_bot": 0.115, "tail_te": 0.8, "tail_be": 2.388},
    'DA40': {"wing_x": 0.275, "root": 1.461, "tip": 1.048, "stab_span": 3.696, "stab_root": 1.009, "stab_tip": 0.394, "stab_sweep": 14.0},
    'DA62': {"fin_x": 0.83, "fin_root": 1.979, "fin_tip": 1.053, "fin_h": 0.985, "fin_sweep": 26.25, "dorsal": 0.637, "tail_len": 4.941, "tail_top": 0.372, "tail_bot": 0.237, "tail_te": 1.413, "tail_be": 0.725},
    'DA50': {"fin_x": 0.825, "fin_root": 1.582, "fin_tip": 1.058, "fin_h": 0.921, "fin_sweep": 32.5, "dorsal": 0.487, "tail_len": 6.467, "tail_top": 0.338, "tail_bot": 0.255, "tail_te": 1.062, "tail_be": 1.25},
    'PC24': {"fin_root": 4.136, "fin_tip": 2.448, "fin_h": 2.349, "dorsal": 0.988, "tail_len": 2.167, "tail_top": 0.762},
    'C510': {"root": 1.903, "tip": 1.44, "sweep": 4.5, "stab_x": 0.87, "stab_root": 1.495, "stab_sweep": 28.0, "fin_x": 0.79, "fin_root": 4.277, "fin_tip": 2.509, "fin_h": 2.717, "dorsal": 0.988, "tail_len": 2.33, "tail_top": 0.762, "tail_bot": 0.725, "tail_te": 1.562, "tail_be": 1.7},
    'BE33': {"wing_x": 0.235, "root": 2.048, "tip": 1.226, "stab_x": 0.88, "stab_span": 3.6, "stab_root": 1.204, "stab_tip": 0.756, "stab_sweep": 8.0, "fin_x": 0.82, "fin_root": 1.982, "fin_tip": 0.813, "fin_h": 1.296, "fin_sweep": 33.75, "dorsal": 0.225, "tail_len": 3.12, "tail_top": 0.565, "tail_bot": 0.325, "tail_te": 0.8, "tail_be": 2.3},
    'SIRA': {"wing_x": 0.245, "root": 1.625, "tip": 1.141, "stab_x": 0.88, "stab_span": 3.03, "stab_root": 0.897, "stab_tip": 0.72, "stab_sweep": 8.0},
    'GY80': {"fin_x": 0.775, "fin_root": 1.694, "fin_h": 1.502, "fin_sweep": 33.75, "dorsal": 0.15, "tail_len": 2.702, "tail_top": 0.583, "tail_bot": 0.273, "tail_te": 1.062},
    'F8L': {"fin_x": 0.78, "fin_root": 1.505, "fin_tip": 0.444, "fin_h": 0.972, "fin_sweep": 40.0, "tail_len": 3.699, "tail_top": 0.53, "tail_bot": 0.343, "tail_te": 0.8, "tail_be": 2.3, "wing_x": 0.27, "root": 1.597, "tip": 0.864, "stab_span": 2.237, "stab_root": 0.54, "stab_tip": 0.448, "stab_sweep": 6.0},
}
for _c, _p in _FIT2.items():
    if _c in SPECS:
        SPECS[_c] = replace(SPECS[_c], **_p)
SPECS["SR20"] = replace(SPECS["SR20"], wing_x=0.29, root=1.4925, tip=0.768, stab_x=0.82, stab_root=0.7068, stab_tip=0.532)
for _c in ("SR22", "S22T"):
    SPECS[_c] = replace(SPECS[_c], wing_x=0.29, stab_x=0.82)

# other parametric types: tail and wing shapes fitted against doc8643 3-views
_FIT3 = {
    'A306': {"wing_x": 0.35, "root": 9.328, "tip": 3.056, "sweep": 29.25, "stab_x": 0.87, "stab_root": 5.199, "stab_tip": 2.592, "stab_sweep": 37.0},
    'A30B': {"wing_x": 0.35, "root": 9.856, "tip": 3.16, "stab_root": 5.254, "stab_tip": 2.495, "stab_sweep": 37.0},
    'ASTR': {"fin_root": 4.684, "fin_tip": 0.788, "fin_h": 2.592, "fin_sweep": 50.0, "dorsal": 0.463, "tail_len": 3.191, "tail_bot": 0.655, "tail_te": 1.65, "tail_be": 1.175},
    'BE35': {"wing_x": 0.225, "root": 2.108, "tip": 1.301, "stab_x": 0.86, "stab_span": 3.6, "stab_root": 1.046, "stab_tip": 0.882, "stab_sweep": 0.0, "fin_root": 1.61, "fin_tip": 0.303, "fin_h": 0.976, "fin_sweep": 47.5, "dorsal": 0.0, "tail_len": 2.902, "tail_top": 0.67, "tail_bot": 0.482, "tail_te": 0.975, "tail_be": 1.688},
    'BE36': {"wing_x": 0.245, "root": 2.046, "tip": 1.219, "stab_x": 0.81, "stab_span": 3.598, "stab_root": 1.126, "stab_tip": 0.849, "stab_sweep": 0.0, "fin_root": 1.42, "fin_tip": 0.751, "fin_h": 1.166, "fin_sweep": 42.5, "dorsal": 0.338, "tail_len": 4.146, "tail_top": 0.425, "tail_bot": 0.08, "tail_te": 0.8, "tail_be": 2.737},
    'BE58': {"wing_x": 0.305, "root": 2.045, "tip": 0.919, "stab_x": 0.81, "stab_span": 4.777, "stab_root": 1.084, "stab_tip": 0.926, "stab_sweep": 1.0, "fin_x": 0.82, "fin_root": 2.361, "fin_tip": 0.924, "fin_h": 1.62, "dorsal": 0.6, "tail_len": 3.035, "tail_top": 0.495, "tail_bot": 0.517, "tail_te": 1.85, "tail_be": 1.163},
    'C150': {"fin_x": 0.825, "fin_root": 1.438, "fin_tip": 0.704, "fin_h": 1.264, "fin_sweep": 40.0, "dorsal": 0.338, "tail_len": 4.711, "tail_top": 0.407, "tail_bot": 0.168, "tail_te": 0.8, "tail_be": 2.388},
    'C152': {"fin_x": 0.82, "fin_root": 1.243, "fin_tip": 0.71, "fin_h": 1.204, "fin_sweep": 45.0, "dorsal": 0.0, "tail_len": 4.102, "tail_top": 0.443, "tail_bot": 0.133, "tail_te": 0.713, "tail_be": 2.388},
    'C182': {"wing_x": 0.25, "root": 1.819, "tip": 1.367, "stab_x": 0.8, "stab_span": 3.829, "stab_root": 1.224, "stab_tip": 0.968, "stab_sweep": 0.0, "fin_x": 0.835, "fin_root": 2.189, "fin_tip": 0.95, "fin_h": 1.595, "fin_sweep": 41.25, "dorsal": 0.713, "tail_len": 4.327, "tail_bot": 0.482, "tail_be": 1.95},
    'C206': {"wing_x": 0.22, "root": 1.847, "tip": 1.313, "stab_x": 0.755, "stab_span": 4.299, "stab_root": 1.156, "stab_tip": 1.022, "stab_sweep": 0.0, "fin_x": 0.815, "fin_root": 2.335, "fin_tip": 0.953, "fin_h": 1.68, "fin_sweep": 40.0, "dorsal": 0.562, "tail_len": 4.102, "tail_top": 0.477, "tail_bot": 0.343, "tail_te": 0.8, "tail_be": 2.038},
    'C210': {"wing_x": 0.245, "root": 1.807, "tip": 1.253, "sweep": 0.25, "stab_x": 0.78, "stab_span": 4.396, "stab_root": 1.312, "stab_tip": 0.929, "stab_sweep": 0.0, "fin_x": 0.825, "fin_root": 1.679, "fin_tip": 0.813, "fin_h": 1.754, "fin_sweep": 38.75, "dorsal": 0.863, "tail_len": 3.086, "tail_top": 0.705, "tail_bot": 0.535, "tail_te": 0.8, "tail_be": 1.163},
    'C25C': {"fin_x": 0.84, "fin_root": 3.061, "fin_tip": 1.829, "fin_h": 2.581, "fin_sweep": 47.5, "dorsal": 0.425, "tail_len": 2.264, "tail_top": 0.57, "tail_bot": 0.603, "tail_te": 1.562, "tail_be": 1.525},
    'C25M': {"fin_root": 3.67, "fin_tip": 1.829, "fin_h": 2.47, "fin_sweep": 42.5, "dorsal": 0.988, "tail_len": 2.182, "tail_top": 0.552, "tail_bot": 0.603, "tail_te": 0.95},
    'C525': {"fin_x": 0.8, "fin_root": 2.824, "fin_tip": 1.97, "fin_h": 2.106, "fin_sweep": 46.25, "dorsal": 0.275, "tail_len": 2.167, "tail_top": 0.623, "tail_bot": 0.69, "tail_te": 1.3, "tail_be": 1.262},
    'C550': {"wing_x": 0.445, "root": 2.769, "tip": 1.386, "stab_x": 0.835, "stab_root": 2.132, "stab_tip": 0.832, "fin_x": 0.81, "fin_root": 3.848, "fin_tip": 0.896, "fin_h": 2.349, "fin_sweep": 45.0, "dorsal": 0.425, "tail_len": 3.321, "tail_top": 0.833, "tail_te": 1.387},
    'C560': {"fin_x": 0.8, "fin_root": 3.499, "fin_tip": 0.851, "fin_h": 2.349, "fin_sweep": 50.0, "dorsal": 0.463, "tail_len": 3.112, "tail_te": 2.35},
    'C650': {"fin_root": 3.071, "fin_tip": 2.216, "fin_h": 2.401, "fin_sweep": 45.0, "dorsal": 0.237, "tail_len": 2.505, "tail_top": 0.797, "tail_bot": 0.69, "tail_te": 1.65},
    'C680': {"wing_x": 0.455, "root": 3.991, "tip": 1.22, "stab_span": 9.02, "stab_root": 2.417, "stab_tip": 0.898, "fin_x": 0.8, "fin_root": 3.617, "fin_h": 2.807, "fin_sweep": 45.0, "dorsal": 0.087, "tail_len": 2.386, "tail_top": 0.657, "tail_te": 2.175, "tail_be": 1.262},
    'C82R': {"wing_x": 0.22, "root": 1.899, "tip": 1.378, "stab_x": 0.775, "stab_span": 3.74, "stab_root": 1.213, "stab_tip": 0.922, "stab_sweep": 0.0, "fin_x": 0.82, "fin_root": 1.744, "fin_tip": 0.903, "fin_h": 1.798, "fin_sweep": 37.5, "dorsal": 0.863, "tail_len": 3.5, "tail_top": 0.512, "tail_bot": 0.43, "tail_te": 0.8, "tail_be": 2.038},
    'CH7A': {"wing_x": 0.195, "root": 1.713, "tip": 1.549, "stab_x": 0.835, "stab_span": 3.3, "stab_root": 0.978, "stab_tip": 0.735},
    'DH8A': {"fin_x": 0.77, "fin_root": 8.17, "fin_tip": 3.024, "fin_h": 4.418, "dorsal": 1.137, "tail_bot": 0.69, "tail_te": 1.3},
    'DH8B': {"fin_x": 0.78, "fin_root": 6.796, "fin_tip": 2.88, "fin_h": 4.293, "dorsal": 1.137, "tail_len": 2.33, "tail_top": 0.715, "tail_bot": 0.585, "tail_te": 2.175},
    'DH8C': {"fin_x": 0.77, "fin_root": 9.762, "fin_tip": 3.168, "dorsal": 1.137, "tail_len": 2.775, "tail_top": 0.767, "tail_bot": 0.655, "tail_te": 1.475},
    'E50P': {"fin_x": 0.79, "fin_root": 3.516, "fin_tip": 2.203, "fin_h": 1.813, "fin_sweep": 37.0, "dorsal": 0.988, "tail_len": 2.947, "tail_top": 0.605, "tail_bot": 0.41, "tail_te": 0.775, "tail_be": 1.875},
    'E55P': {"fin_x": 0.78, "fin_root": 4.265, "fin_tip": 2.313, "fin_h": 2.232, "fin_sweep": 37.0, "dorsal": 0.988, "tail_len": 2.55, "tail_top": 0.885, "tail_bot": 0.55, "tail_te": 2.525, "tail_be": 1.525},
    'EA50': {"fin_x": 0.795, "fin_root": 3.438, "fin_tip": 1.44, "fin_h": 2.34, "fin_sweep": 45.0, "dorsal": 0.988, "tail_len": 3.709, "tail_top": 0.675, "tail_bot": 0.69, "tail_te": 2.35, "tail_be": 1.0},
    'F100': {"fin_x": 0.84, "fin_root": 6.401, "fin_tip": 3.84, "fin_h": 3.158, "fin_sweep": 47.0, "dorsal": 0.688, "tail_len": 2.55, "tail_top": 0.92, "tail_bot": 0.568, "tail_te": 1.825, "tail_be": 1.0},
    'GA5C': {"fin_x": 0.79, "fin_root": 5.52, "fin_tip": 3.557, "fin_h": 3.324, "fin_sweep": 50.0, "dorsal": 0.988, "tail_len": 3.042, "tail_top": 0.57, "tail_bot": 0.585, "tail_te": 1.125},
    'GA6C': {"fin_x": 0.805, "fin_root": 8.182, "fin_tip": 3.557, "fin_h": 3.601, "fin_sweep": 43.75, "dorsal": 0.988, "tail_len": 3.021, "tail_top": 0.675, "tail_te": 0.775},
    'GLF4': {"fin_x": 0.785, "fin_root": 5.712, "fin_tip": 4.043, "fin_h": 3.241, "fin_sweep": 40.0, "dorsal": 0.425, "tail_len": 3.119, "tail_top": 0.693, "tail_bot": 0.69, "tail_te": 1.475, "tail_be": 1.7},
    'GLF5': {"fin_x": 0.81, "fin_root": 5.496, "fin_tip": 3.37, "fin_h": 3.324, "dorsal": 0.988, "tail_len": 3.57, "tail_top": 0.693, "tail_bot": 0.655, "tail_te": 1.65, "tail_be": 2.225},
    'HDJT': {"root": 1.995, "tip": 0.96, "sweep": 6.0, "stab_span": 4.848, "stab_root": 1.848, "stab_tip": 0.604, "fin_root": 3.424, "fin_tip": 1.996, "fin_h": 2.106, "fin_sweep": 43.75, "dorsal": 0.988, "tail_len": 2.362, "tail_top": 0.552, "tail_bot": 0.672, "tail_te": 2.438, "tail_be": 1.7},
    'J3': {"wing_x": 0.19, "root": 1.621, "tip": 1.549, "stab_x": 0.82, "stab_span": 2.835, "stab_root": 1.046, "stab_tip": 0.84, "stab_sweep": 0.0},
    'LJ35': {"fin_x": 0.785, "fin_root": 3.337, "fin_tip": 2.859, "fin_h": 1.738, "fin_sweep": 26.75, "dorsal": 0.688, "tail_len": 3.6, "tail_top": 0.43, "tail_bot": 0.55, "tail_te": 0.775, "tail_be": 1.175},
    'LJ40': {"wing_x": 0.49, "root": 3.134, "tip": 1.108, "sweep": 19.0, "stab_span": 4.463, "stab_root": 1.102, "stab_tip": 0.436, "stab_sweep": 30.4},
    'LJ45': {"wing_x": 0.48, "root": 3.331, "tip": 1.231, "sweep": 19.0, "stab_span": 5.562, "stab_root": 1.24, "stab_tip": 0.349, "stab_sweep": 27.4},
    'P208': {"wing_x": 0.27, "root": 1.596, "tip": 1.296, "stab_x": 0.86, "stab_root": 0.749, "stab_tip": 0.684, "fin_x": 0.81, "fin_root": 1.439, "fin_tip": 0.726, "fin_h": 1.134, "fin_sweep": 40.0, "dorsal": 0.188, "tail_len": 4.201, "tail_top": 0.53, "tail_bot": 0.168, "tail_te": 0.8, "tail_be": 2.737},
    'P28B': {"fin_x": 0.805, "fin_root": 1.694, "fin_tip": 0.616, "fin_sweep": 40.0, "tail_len": 2.511, "tail_top": 0.547, "tail_bot": 0.325},
    'P28R': {"wing_x": 0.3, "root": 1.678, "tip": 1.331, "stab_x": 0.87, "stab_span": 4.075, "stab_root": 0.929, "stab_tip": 0.718, "stab_sweep": 6.0},
    'P28T': {"wing_x": 0.32, "root": 1.786, "tip": 1.452, "stab_span": 4.477, "stab_tip": 0.77, "stab_sweep": 3.0},
    'P32R': {"wing_x": 0.285, "root": 1.683, "tip": 1.27, "stab_x": 0.885, "stab_span": 4.049, "stab_root": 1.007, "stab_tip": 0.756, "stab_sweep": 8.0, "fin_x": 0.83, "fin_root": 1.91, "fin_tip": 0.616, "fin_h": 1.17, "fin_sweep": 40.0, "dorsal": 0.45, "tail_len": 3.064, "tail_top": 0.512, "tail_bot": 0.378, "tail_te": 0.8, "tail_be": 1.512},
    'PA18': {"wing_x": 0.21, "root": 1.621, "tip": 1.382, "stab_x": 0.8, "stab_root": 1.167, "stab_tip": 0.808, "stab_sweep": 6.0, "fin_x": 0.78, "fin_tip": 0.543, "fin_h": 0.948, "fin_sweep": 38.75, "dorsal": 0.075, "tail_len": 2.995, "tail_top": 0.547, "tail_bot": 0.343, "tail_te": 0.8, "tail_be": 0.988},
    'PA31': {"fin_x": 0.82, "fin_root": 2.065, "fin_tip": 0.702, "fin_sweep": 40.0, "dorsal": 0.75, "tail_len": 2.436, "tail_top": 0.512, "tail_bot": 0.675, "tail_te": 2.2},
    'PA34': {"wing_x": 0.3, "root": 1.594, "tip": 1.478, "stab_x": 0.86, "stab_span": 3.895, "stab_root": 0.876, "stab_tip": 0.77, "stab_sweep": 2.0, "fin_x": 0.825, "fin_root": 1.713, "fin_tip": 0.82, "fin_h": 1.52, "dorsal": 0.6, "tail_len": 2.912, "tail_top": 0.39, "tail_bot": 0.325, "tail_te": 0.8, "tail_be": 1.775},
    'PA44': {"wing_x": 0.29, "root": 1.956, "tip": 1.459, "sweep": 2.5, "stab_span": 3.414, "stab_root": 0.876, "stab_tip": 0.735, "fin_x": 0.805, "fin_root": 1.492, "fin_tip": 0.998, "fin_h": 1.09, "fin_sweep": 37.5, "dorsal": 0.263, "tail_len": 2.982, "tail_top": 0.32, "tail_bot": 0.29, "tail_te": 0.8, "tail_be": 0.812},
    'PA46': {"wing_x": 0.32, "root": 1.696, "tip": 1.056, "stab_x": 0.86, "stab_span": 4.499, "stab_root": 0.968, "stab_tip": 0.63, "stab_sweep": 6.0, "fin_x": 0.78, "fin_root": 1.347, "fin_tip": 0.878, "fin_h": 1.43, "fin_sweep": 40.0, "dorsal": 0.263, "tail_len": 2.134, "tail_top": 0.565, "tail_bot": 0.535, "tail_te": 1.85},
    'PC12': {"wing_x": 0.36, "root": 2.29, "stab_span": 5.38, "stab_root": 1.651, "stab_tip": 0.599, "stab_sweep": 0.0, "fin_x": 0.82, "fin_root": 3.608, "fin_tip": 1.378, "fin_h": 1.908, "fin_sweep": 45.0, "dorsal": 1.137, "tail_len": 2.505, "tail_top": 0.54, "tail_bot": 0.463, "tail_te": 0.775, "tail_be": 1.962},
    'PC21': {"fin_x": 0.78, "fin_root": 1.688, "fin_tip": 0.695, "fin_h": 1.71, "fin_sweep": 32.5, "dorsal": 1.012, "tail_len": 3.059, "tail_top": 0.583, "tail_bot": 0.5, "tail_te": 1.587, "tail_be": 1.075},
    'PC7': {"wing_x": 0.33, "root": 1.925, "tip": 1.21, "stab_x": 0.86, "stab_span": 3.402, "stab_root": 1.291, "stab_tip": 0.855, "stab_sweep": 8.0, "fin_x": 0.745, "fin_root": 1.804, "fin_tip": 0.764, "fin_h": 1.494, "fin_sweep": 26.25, "dorsal": 0.637, "tail_len": 4.333, "tail_top": 0.39, "tail_bot": 0.062, "tail_te": 0.8, "tail_be": 2.737},
    'PRM1': {"fin_x": 0.76, "fin_root": 4.614, "fin_tip": 2.448, "fin_h": 1.908, "fin_sweep": 39.5, "dorsal": 0.988, "tail_len": 2.713, "tail_top": 0.99, "tail_te": 1.3, "tail_be": 1.438},
    'RV10': {"wing_x": 0.255, "root": 1.506, "tip": 1.44, "stab_x": 0.82, "stab_span": 3.793, "stab_root": 0.876, "stab_tip": 0.878, "stab_sweep": 2.0, "fin_x": 0.795, "fin_root": 1.61, "fin_tip": 0.689, "fin_h": 1.072, "fin_sweep": 28.75, "dorsal": 0.0, "tail_len": 3.764, "tail_top": 0.425, "tail_bot": 0.115, "tail_te": 0.713, "tail_be": 2.65},
    'TBM7': {"wing_x": 0.35, "root": 1.499, "tip": 1.056, "stab_x": 0.89, "stab_span": 5.058, "stab_root": 1.252, "stab_tip": 0.765, "stab_sweep": 5.0},
    'TBM8': {"wing_x": 0.35, "root": 2.052, "tip": 1.162, "stab_x": 0.92, "stab_span": 4.598, "stab_root": 1.252, "stab_tip": 0.878, "stab_sweep": 2.0, "fin_x": 0.79, "fin_root": 2.96, "fin_tip": 1.034, "fin_h": 1.98, "fin_sweep": 43.75, "dorsal": 0.65, "tail_len": 2.08, "tail_top": 0.698, "tail_bot": 0.655, "tail_be": 1.875},
}
for _c, _p in _FIT3.items():
    if _c in SPECS and not SPECS[_c].traced:
        SPECS[_c] = replace(SPECS[_c], **_p)
SPECS["H25B"] = replace(SPECS["H25B"], traced="H25B")
SPECS["H25C"] = replace(SPECS["H25C"], traced="H25B", note="drawn from the Hawker 800XP")
for _c in ("SR20", "SR22", "S22T"):
    SPECS[_c] = replace(SPECS[_c], traced="SR22", **({"note": "drawn from the SR22"} if _c == "SR20" else {}))
SPECS["C68A"] = replace(SPECS["C68A"], traced="C68A")
SPECS["TBM9"] = replace(SPECS["TBM9"], traced="TBM9")

# Bristell B23 (seen in the binder; drawn from a doc8643 B23 3-view)
add("BR23", ga("BRM Aero Bristell B23", 6.585, 10.14, root=1.35, tip=1.0, fin_h=1.3, fin_root=1.3, stab_span=2.9, wing_x=0.30))
SPECS["BR23"] = replace(SPECS["BR23"], traced="BR23")
SPECS["TFUN"] = replace(SPECS["TFUN"], traced="TFUN")

# last binder types: tail and wing shapes fitted against doc8643 3-views
_FIT4 = {
    'C25A': {"root": 2.162, "stab_root": 1.848, "fin_root": 3.691, "fin_tip": 1.663, "fin_h": 2.717, "fin_sweep": 45.0, "dorsal": 0.463, "tail_len": 2.454, "tail_top": 0.71, "tail_bot": 0.69, "tail_te": 1.3, "tail_be": 2.4},
    'C56X': {"wing_x": 0.45, "root": 2.93, "tip": 1.069, "stab_root": 1.002, "stab_tip": 0.594, "fin_x": 0.795, "fin_root": 3.45, "fin_tip": 0.681, "fin_h": 2.408, "fin_sweep": 45.0, "dorsal": 0.912, "tail_len": 2.55, "tail_top": 0.64, "tail_bot": 0.795, "tail_te": 1.3, "tail_be": 1.613},
    'DA42': {"fin_x": 0.795, "fin_root": 1.587, "fin_tip": 1.053, "fin_h": 0.985, "dorsal": 0.0, "tail_len": 4.876, "tail_top": 0.233, "tail_bot": 0.168, "tail_te": 1.062, "tail_be": 0.725, "wing_x": 0.34, "root": 1.474, "tip": 1.08, "stab_span": 3.24, "stab_tip": 0.632, "stab_sweep": 6.0},
}
for _c, _p in _FIT4.items():
    SPECS[_c] = replace(SPECS[_c], **_p)
SPECS["A35K"] = replace(SPECS["A35K"], traced="A35K", note="stretched from the A350-900 drawing")

# stretched variants derived from a sibling's trace with fuselage plugs (tools/vplug.py)
for _c, _n in {"B789": "stretched from the 787-8 drawing", "B78X": "stretched from the 787-8 drawing",
               "B37M": "stretched from the 737-700 drawing", "B3XM": "stretched from the 737-900 drawing",
               "B779": "stretched from the 777-300ER drawing"}.items():
    SPECS[_c] = replace(SPECS[_c], traced=_c, note=_n)

# A300 and 747 traced from Commons sheets (see CREDITS.md)
SPECS["A306"] = replace(SPECS["A306"], traced="A306")
SPECS["A30B"] = replace(SPECS["A30B"], traced="A306", note="drawn from the A300-600")
SPECS["B744"] = replace(SPECS["B744"], traced="B744")

# A220: tail and wing shapes fitted to a high-resolution A220-300 3-view (drawingdatabase.com)
_FIT_A220 = {
}
for _c, _p in _FIT_A220.items():
    SPECS[_c] = replace(SPECS[_c], **_p)

# Types from here on: published length and span; shapes fitted numerically to the ICAO doc8643 3-views
# (https://doc8643.com/static/img/aircraft/3D/<CODE>.jpg: side, plan and head-on silhouettes) unless a section
# names a better source, then checked by overlay. They come after the older override tables on purpose.
def light(code: str, name: str, L: float, span: float, *, wing_pos="low", strut=False, twin=False, blades=2, prop_d=1.85,
          tailwheel=False, **kw) -> None:
    s = ga(name, L, span, wing_pos=wing_pos, strut=strut, twin=twin, blades=blades, prop_d=prop_d)
    add(code, replace(s, tailwheel=tailwheel, flap_tracks=(), stab_dihedral=0.0, stab_body=0.15, **kw))


# ------------------------------------------------------------ Robin and Jodel
# L is from the propeller plate to the tail; the spinner comes on top. Dimensions: Wikipedia type articles.
# cranked Jodel wing: flat to 2.6 m out, 14 deg beyond
light("DR40", "Robin DR400", 6.58, 8.72,
      D=1.508, W=1.315, nose_top=((0, 0.534), (0.26, 0.696), (0.66, 0.73), (1.12, 0.744), (1.45, 0.914), (1.84,
      1), (2.17, 1), (2.5, 1)), nose_bot=((0, 0.198), (0.2, 0.199), (0.53, 0.017), (1.05, 0.073), (1.58,
      0.071)), tail_len=2.925, tail_top=0.623, tail_bot=0.444, tail_te=1.374, tail_be=0.81, wing_x=0.234,
      root=1.645, kink_chord=1.683, tip=0.932, sweep=9.113, sweep_in=-2.938, fin_x=0.807, fin_root=1.704,
      fin_tip=0.679, fin_h=1.041, fin_sweep=32.49, dorsal=0.132, stab_x=0.831, stab_span=3.264, stab_root=1.116,
      stab_tip=0.873, stab_sweep=1.221, gear_h=0.6, nose_gear=0.085, main_gear=(0.32,), wheel_d=0.42, track=2.6,
      ga_canopy=(1.2, 3.8, 0.62), dihedral_in=0, dih_break=0.58, dihedral=14, kink=0.58, le_break=0.58)
# tailwheel Jodel with the same cranked wing
light("DR10", "Robin DR100 Ambassadeur", 6.2, 8.72, tailwheel=True,
      D=1.347, W=0.861, nose_top=((0, 0.559), (0.25, 0.756), (0.62, 0.772), (1.05, 0.825), (1.36, 0.991), (1.74,
      1), (2.05, 1), (2.36, 1)), nose_bot=((0, 0.235), (0.19, 0.199), (0.5, 0.163), (0.99, 0.159), (1.49, 0)),
      tail_len=2.809, tail_top=0.567, tail_bot=0.299, tail_te=0.921, tail_be=0.649, wing_x=0.209, root=1.455,
      kink_chord=1.732, tip=0.96, sweep=10.574, sweep_in=-6.153, fin_x=0.819, fin_root=1.072, fin_tip=0.576,
      fin_h=0.641, fin_sweep=33.56, dorsal=0, stab_x=0.789, stab_span=2.823, stab_root=1.024, stab_tip=1.012,
      stab_sweep=0.686, gear_h=0.682, main_gear=(0.4,), wheel_d=0.5, track=2.1, ga_canopy=(1.0, 2.95, 0.72),
      dihedral_in=0, dih_break=0.58, dihedral=14, kink=0.58, le_break=0.58, nose_gear=0.15)
MEASURED["Robin and Jodel"] = ("DR40", "DR10")

# ------------------------------------------------------------ Socata TB
# L is from the propeller plate to the tail; the spinner comes on top. Dimensions: Wikipedia type articles.
light("TOBA", "Socata TB-10 Tobago", 7.32, 9.76,
      D=1.362, W=1.383, nose_top=((0, 0.499), (0.29, 0.688), (0.73, 0.711), (1.24, 0.757), (1.61, 0.806), (2.05,
      0.968), (2.42, 1), (2.78, 1)), nose_bot=((0, 0.393), (0.22, 0.193), (0.59, 0.1), (1.17, 0), (1.76, 0)),
      tail_len=3.23, tail_top=0.669, tail_bot=0.501, tail_te=1.573, tail_be=0.793, wing_x=0.277, root=1.387,
      tip=1.375, sweep=-0.364, dihedral=4.5, fin_x=0.78, fin_root=0.867, fin_tip=0.828, fin_h=1.244,
      fin_sweep=30.579, dorsal=0.725, stab_x=0.86, stab_span=3.717, stab_root=1.019, stab_tip=0.784,
      stab_sweep=8, gear_h=0.62, nose_gear=0.12, main_gear=(0.41,), wheel_d=0.4, track=2.3, ga_ws=(1.5, 2.25,
      0.68), ga_side=((2.05, 3.0, 0.62, 0.95), (3.1, 3.9, 0.62, 0.92)))
light("TAMP", "Socata TB-9 Tampico", 7.32, 9.76,
      D=1.363, W=1.392, nose_top=((0, 0.527), (0.29, 0.697), (0.73, 0.744), (1.24, 0.781), (1.61, 0.857), (2.05,
      0.977), (2.42, 1), (2.78, 1)), nose_bot=((0, 0.393), (0.22, 0.263), (0.59, 0.142), (1.17, 0), (1.76, 0)),
      tail_len=3.256, tail_top=0.624, tail_bot=0.449, tail_te=1.544, tail_be=0.844, wing_x=0.292, root=1.125,
      tip=1.273, sweep=-1.684, dihedral=3.881, fin_x=0.78, fin_root=0.999, fin_tip=0.832, fin_h=1.188,
      fin_sweep=31.99, dorsal=0.531, stab_x=0.86, stab_span=3.6, stab_root=1.019, stab_tip=0.784, stab_sweep=8,
      gear_h=0.62, nose_gear=0.12, main_gear=(0.41,), wheel_d=0.4, track=2.3, ga_ws=(1.5, 2.25, 0.68),
      ga_side=((2.05, 3.0, 0.62, 0.95), (3.1, 3.9, 0.62, 0.92)))
# Trinidad: the Tobago airframe with retractable gear and a constant-speed propeller
add("TB20", replace(SPECS["TOBA"], name="Socata TB-20 Trinidad", span=9.77))
MEASURED["Socata TB"] = ("TOBA", "TAMP", "TB20")

# ------------------------------------------------------------ Light aircraft
# L is from the propeller plate to the tail; the spinner comes on top. Dimensions: Wikipedia type articles;
# MCR 4S and FA-200 from the proportions of the 3-view and their type data. The BT36 is not measured.
light("WT9", "Aerospool WT-9 Dynamic", 6.08, 9.0,
      D=0.971, W=0.893, nose_top=((0, 0.512), (0.24, 0.608), (0.61, 0.652), (1.03, 0.655), (1.34, 0.658), (1.7,
      0.772), (2.01, 0.913), (2.31, 1)), nose_bot=((0, 0.424), (0.18, 0.361), (0.49, 0.219), (0.97, 0.053),
      (1.46, 0.05)), tail_len=3.757, tail_top=0.47, tail_bot=0.399, tail_te=0.744, tail_be=0.659, wing_x=0.241,
      root=1.097, tip=1.042, sweep=-5.102, dihedral=5.175, fin_x=0.81, fin_root=1.56, fin_tip=0.449,
      fin_h=0.787, fin_sweep=38.239, dorsal=0.521, stab_x=0.82, stab_span=2.342, stab_root=0.662,
      stab_tip=0.669, stab_sweep=0, gear_h=0.45, nose_gear=0.14, main_gear=(0.35,), wheel_d=0.34, track=2.2,
      ga_canopy=(1.4, 2.95, 0.66))
light("A210", "Aquila A210", 6.93, 10.3,
      D=1.349, W=0.893, nose_top=((0, 0.601), (0.28, 0.687), (0.69, 0.743), (1.18, 0.765), (1.52, 0.907), (1.94,
      1), (2.29, 1), (2.63, 0.996)), nose_bot=((0, 0.503), (0.21, 0.304), (0.55, 0.153), (1.11, 0.028), (1.66,
      0)), tail_len=3.597, tail_top=0.392, tail_bot=0.418, tail_te=0.755, tail_be=0.43, wing_x=0.224,
      root=1.151, tip=1.127, sweep=-1.187, dihedral=3.028, fin_x=0.801, fin_root=1.174, fin_tip=0.66,
      fin_h=1.188, fin_sweep=31.421, dorsal=0.527, stab_x=0.82, stab_span=3.054, stab_root=0.85, stab_tip=0.54,
      stab_sweep=10.796, gear_h=0.62, nose_gear=0.115, main_gear=(0.33,), wheel_d=0.38, track=1.9,
      ga_canopy=(1.15, 3.35, 0.62))
light("TL30", "TL Ultralight TL-3000 Sirius", 6.37, 9.4, wing_pos="high", strut=True,
      D=1.246, W=1.211, nose_top=((0, 0.518), (0.25, 0.696), (0.64, 0.706), (1.08, 0.818), (1.4, 1.0), (1.78,
      1), (2.1, 1), (2.42, 1)), nose_bot=((0, 0.274), (0.19, 0.212), (0.51, 0.147), (1.02, 0.119), (1.53,
      0.083)), tail_len=4.033, tail_top=0.469, tail_bot=0.337, tail_te=0.796, tail_be=0.773, wing_x=0.256,
      root=1.1, tip=1.139, sweep=-2, dihedral=1.893, fin_x=0.757, fin_root=1.117, fin_tip=0.665, fin_h=1.004,
      fin_sweep=42.72, dorsal=0.893, stab_x=0.797, stab_span=2.917, stab_root=0.789, stab_tip=0.517,
      stab_sweep=6.543, gear_h=0.55, nose_gear=0.11, main_gear=(0.35,), wheel_d=0.4, track=1.9, ga_ws=(1.0, 1.7,
      0.66), ga_side=((1.65, 2.35, 0.6, 0.95), (2.42, 3.0, 0.6, 0.93)))
# turboprop trainer
light("G12T", "Grob G 120TP", 8.0, 10.3, blades=5, prop_d=2.0,
      D=1.558, W=1.265, nose_top=((0, 0.49), (0.32, 0.653), (0.8, 0.662), (1.36, 0.752), (1.76, 0.878), (2.24,
      0.988), (2.64, 1), (3.04, 1)), nose_bot=((0, 0.385), (0.24, 0.228), (0.64, 0.134), (1.28, 0.029), (1.92,
      0.027)), tail_len=3.73, tail_top=0.566, tail_bot=0.395, tail_te=0.93, tail_be=0.948, wing_x=0.249,
      root=1.587, tip=1.034, sweep=-1.096, dihedral=1.958, fin_x=0.799, fin_root=1.334, fin_tip=0.823,
      fin_h=1.188, fin_sweep=33.369, dorsal=0.454, stab_x=0.782, stab_span=3.769, stab_root=0.762,
      stab_tip=0.758, stab_sweep=-3.734, gear_h=0.6, nose_gear=0.1, main_gear=(0.35,), wheel_d=0.42, track=2.4,
      ga_canopy=(1.3, 4.0, 0.62))
light("HUSK", "Aviat A-1 Husky", 6.5, 10.82, wing_pos="high", strut=True, tailwheel=True,
      D=1.361, W=0.784, nose_top=((0, 0.412), (0.26, 0.598), (0.65, 0.588), (1.1, 0.844), (1.43, 0.99), (1.82,
      0.969), (2.15, 0.932), (2.47, 0.912)), nose_bot=((0, 0.179), (0.2, 0.097), (0.52, 0.031), (1.04, 0),
      (1.56, 0)), tail_len=3.155, tail_top=0.538, tail_bot=0.552, tail_te=0.56, tail_be=0.904, wing_x=0.2,
      root=1.519, tip=1.587, sweep=-0.72, fin_x=0.731, fin_root=1.235, fin_tip=0.614, fin_h=0.923,
      fin_sweep=21.282, dorsal=0.867, stab_x=0.799, stab_span=2.983, stab_root=1.158, stab_tip=0.892,
      stab_sweep=6.472, gear_h=0.57, wheel_d=0.6, main_gear=(0.19,), track=1.9, nose_gear=0.15, dihedral=1,
      ga_ws=(0.95, 1.5, 0.72), ga_side=((1.55, 2.2, 0.6, 0.96), (2.27, 2.9, 0.62, 0.92)))
light("KL07", "Bölkow Kl 107", 7.92, 10.88, tailwheel=True,
      D=1.406, W=1.45, nose_top=((0, 0.381), (0.32, 0.605), (0.79, 0.639), (1.35, 0.899), (1.74, 0.985), (2.22,
      0.95), (2.61, 0.932), (3.01, 0.924)), nose_bot=((0, 0.126), (0.24, 0), (0.63, 0.01), (1.27, 0), (1.9, 0)),
      tail_len=3.898, tail_top=0.618, tail_bot=0.562, tail_te=1.267, tail_be=1.133, wing_x=0.203, root=1.713,
      tip=1.005, sweep=0.176, dihedral=7.213, fin_x=0.827, fin_root=1.375, fin_tip=0.26, fin_h=1.153,
      fin_sweep=36.894, dorsal=0, stab_x=0.82, stab_span=3.165, stab_root=1.093, stab_tip=0.619,
      stab_sweep=7.086, gear_h=1.003, nose_gear=0.209, main_gear=(0.37,), wheel_d=0.5, track=2.1,
      ga_canopy=(1.1, 3.0, 0.7))
# length and span scaled off the drawing's own proportions
light("MCR4", "Dyn'Aéro MCR 4S", 6.37, 8.72,
      D=1.277, W=1.072, nose_top=((0, 0.54), (0.25, 0.678), (0.64, 0.699), (1.08, 0.739), (1.4, 0.861), (1.78,
      0.953), (2.1, 0.997), (2.42, 1)), nose_bot=((0, 0.291), (0.19, 0.206), (0.51, 0.152), (1.02, 0), (1.53,
      0)), tail_len=3.248, tail_top=0.603, tail_bot=0.426, tail_te=1.168, tail_be=0.597, wing_x=0.258,
      root=0.862, tip=1.222, sweep=-5.27, dihedral=3.028, fin_x=0.827, fin_root=0.854, fin_tip=0.564,
      fin_h=0.642, fin_sweep=37.852, dorsal=0.193, stab_x=0.887, stab_span=-0.126, stab_root=0.174,
      stab_tip=0.369, stab_sweep=0, gear_h=0.5, nose_gear=0.097, main_gear=(0.35,), wheel_d=0.36, track=1.8,
      ga_canopy=(1.15, 3.2, 0.62))
light("SUBA", "Fuji FA-200 Aero Subaru", 7.77, 9.42,
      D=1.438, W=1.125, nose_top=((0, 0.52), (0.31, 0.73), (0.78, 0.737), (1.32, 0.939), (1.71, 1), (2.18, 1),
      (2.56, 1), (2.95, 0.962)), nose_bot=((0, 0.21), (0.23, 0.13), (0.62, 0.079), (1.24, 0.069), (1.86,
      0.054)), tail_len=3.877, tail_top=0.54, tail_bot=0.324, tail_te=0.75, tail_be=0.887, wing_x=0.201,
      root=1.4, tip=1.746, sweep=-5.506, dihedral=6.092, fin_x=0.779, fin_root=1.397, fin_tip=0.789,
      fin_h=1.185, fin_sweep=38.334, dorsal=0.131, stab_x=0.787, stab_span=3.383, stab_root=0.925,
      stab_tip=1.024, stab_sweep=-4, gear_h=0.6, nose_gear=0.09, main_gear=(0.36,), wheel_d=0.4, track=2.6,
      ga_ws=(1.0, 1.6, 0.66), ga_side=((1.5, 2.35, 0.6, 0.95), (2.45, 3.15, 0.6, 0.9)))
# nacelles in the wing, tip tanks included in the span
light("PA30", "Piper PA-30 Twin Comanche", 7.67, 11.21, twin=True, prop_d=1.83,
      D=1.215, W=1.224, nose_top=((0, 0.312), (0.31, 0.474), (0.77, 0.595), (1.3, 0.672), (1.69, 0.735), (2.15,
      0.953), (2.53, 1), (2.91, 0.982)), nose_bot=((0, 0.219), (0.23, 0.116), (0.61, 0.036), (1.23, 0), (1.84,
      0)), tail_len=2.937, tail_top=0.605, tail_bot=0.376, tail_te=0.365, tail_be=2.274, wing_x=0.314,
      root=1.808, tip=1.068, sweep=-2.384, dihedral=3.95, fin_x=0.79, fin_root=1.281, fin_tip=0.68, fin_h=1.36,
      fin_sweep=35, dorsal=0.272, stab_x=0.859, stab_span=4.128, stab_root=1.012, stab_tip=0.654,
      stab_sweep=5.21, gear_h=0.55, nose_gear=0.12, main_gear=(0.36,), wheel_d=0.42, track=2.98, ga_ws=(1.65,
      2.35, 0.7), ga_side=((2.1, 2.9, 0.62, 0.95), (3.0, 3.6, 0.62, 0.93), (3.7, 4.2, 0.64, 0.9)))
# B36TC: the Bonanza 36 with the longer wing of the turbocharged model (11.53 m)
add("BT36", replace(SPECS["BE36"], name="Beechcraft Bonanza B36TC", span=11.53))
MEASURED["Light aircraft"] = ("WT9", "A210", "TL30", "G12T", "HUSK", "KL07", "MCR4", "SUBA", "PA30")

# ------------------------------------------------------------ Hughes 269 and Ka-26
# Traced from the doc8643 3-views: an open-frame and a twin-boom coaxial helicopter, neither of which fits heli().
traced("H269", "Hughes 269 / Schweizer 300", 9.4, 8.18, D=1.5, kind="heli")
traced("KA26", "Kamov Ka-26", 7.75, 13.0, D=1.8, kind="heli")

# ------------------------------------------------------------ Saab turboprops
# Published dimensions: Saab 2000 27.28 x 24.76 m, Saab 340 19.73 x 21.44 m; same 2.31 m fuselage.
add("SB20", Spec("Saab 2000",
    L=27.28, span=24.76, W=2.31, kind="prop", D=2.37, nose_top=((0, 0.306), (0.33, 0.615), (0.82, 0.708), (1.23,
    0.842), (1.64, 0.995), (2.18, 1), (3, 1), (4.09, 1)), nose_bot=((0, 0.306), (0.33, 0.212), (0.82, 0.101),
    (1.64, 0.043), (2.73, 0.043)), tail_len=3.348, tail_top=0.87, tail_bot=0.779, tail_te=2.4, tail_be=1.05,
    wing_x=0.404, root=3.465, tip=1.269, sweep=7.844, fin_x=0.84, fin_root=4.115, fin_tip=1.802, fin_h=3.696,
    fin_sweep=27.8, dorsal=5.079, stab_x=0.858, stab_y=0.62, stab_span=10.584, stab_root=1.976, stab_tip=1.188,
    stab_sweep=1.897, gear_h=1.037, ck=(1.4, 2.9, 0.8, 0.95, 0.95, 0.87, 0.87), ck_frames=(0.4, 0.7),
    win_from=6.1 / 27.28, win_to=19.4 / 27.28, win_pitch=0.76, win_y=0.62, win_w=0.26, doors=(4.0 / 27.28, 20.4
    / 27.28,), door_w=0.85, door_y=0.33, nose_gear=2.0 / 27.28, main_gear=(13.3 / 27.28,), axles=(1,),
    wheel_d=0.95, track=8.23, flap_tracks=(), stab_body=0.8, dihedral=7, stab_dihedral=15, wing_y=0.1,
    engines=[Engine("wing", z=0.258, dia=1.1, length=5.5, fwd=0.65, kind="prop", prop_d=3.81, blades=6)]))
add("SF34", Spec("Saab 340",
    L=19.73, span=21.44, W=2.31, kind="prop", D=2.661, nose_top=((0, 0.319), (0.24, 0.448), (0.59, 0.544),
    (0.89, 0.605), (1.18, 0.68), (1.58, 0.799), (2.17, 0.947), (2.96, 1)), nose_bot=((0, 0.319), (0.24, 0.205),
    (0.59, 0.063), (1.18, 0.049), (1.97, 0)), tail_len=3.718, tail_top=0.828, tail_bot=0.646, tail_te=1.765,
    tail_be=1.952, wing_x=0.388, root=2.276, tip=1.225, sweep=6.459, fin_x=0.793, fin_root=3.358, fin_tip=1.25,
    fin_h=3.627, fin_sweep=37.819, dorsal=1.939, stab_x=0.836, stab_y=0.62, stab_span=8.358, stab_root=1.974,
    stab_tip=1.041, stab_sweep=9.557, gear_h=1.019, ck=(1.2, 2.9, 0.796, 0.946, 0.946, 0.676, 0.676),
    ck_frames=(0.4, 0.7), win_from=5.1 / 19.73, win_to=13.0 / 19.73, win_pitch=0.76, win_y=0.62, win_w=0.26,
    doors=(3.9 / 19.73, 13.4 / 19.73,), door_w=0.85, door_y=0.33, nose_gear=2.0 / 19.73, main_gear=(8.9 /
    19.73,), axles=(1,), wheel_d=0.8, track=6.71, flap_tracks=(), stab_body=0.8, dihedral=7, stab_dihedral=15,
    wing_y=0.1, engines=[Engine("wing", z=0.213, dia=1, length=4.5, fwd=0.65, kind="prop", prop_d=3.35,
    blades=4)]))
MEASURED["Saab 340/2000"] = ("SB20", "SF34",)

# ------------------------------------------------------------ Antonov An-26
# Published dimensions 23.80 x 29.20 m. Cargo version of the An-24, so no window row.
add("AN26", Spec("Antonov An-26",
    L=23.8, span=29.2, W=2.9, kind="prop", wing_pos="high", D=2.883, nose_top=((0, 0.289), (0.29, 0.443), (0.71,
    0.525), (1.07, 0.576), (1.43, 0.632), (1.9, 0.739), (2.62, 0.885), (3.57, 0.944)), nose_bot=((0, 0.289),
    (0.29, 0.143), (0.71, 0.092), (1.43, 0.038), (2.38, 0.001)), tail_len=3.166, tail_top=1, tail_bot=0.66,
    tail_te=2.362, tail_be=1.305, wing_x=0.351, root=3.506, kink=0.26, kink_chord=3.12, tip=1.934, sweep=5.191,
    fin_x=0.777, fin_root=5.06, fin_tip=1.254, fin_h=4.946, fin_sweep=35.386, dorsal=0.966, stab_x=0.88,
    stab_y=0.531, stab_span=9.818, stab_root=2.518, stab_tip=1.083, stab_sweep=19.757, gear_h=0.861, ck=(2, 3.7,
    0.744, 0.894, 0.894, 0.749, 0.749), ck_frames=(0.4, 0.7), windows=False, doors=(4.4 / 23.8,), door_w=0.85,
    door_y=0.33, nose_gear=2.7 / 23.8, main_gear=(10.2 / 23.8,), axles=(1,), wheel_d=1.05, track=7.9,
    flap_tracks=(), stab_body=0.8, dihedral=-1, stab_dihedral=9, wing_y=0.97, engines=[Engine("wing", z=0.218,
    dia=1.2, length=6.5, fwd=0.65, kind="prop", prop_d=3.9, blades=4, over=True)]))
MEASURED["An-26"] = ("AN26",)

# ------------------------------------------------------------ Fokker 50
# Published dimensions 25.25 x 29.00 m, six-blade Dowty propellers.
add("F50", Spec("Fokker 50",
    L=25.25, span=29.0, W=2.7, kind="prop", wing_pos="high", D=2.685, nose_top=((0, 0.297), (0.3, 0.434), (0.76,
    0.509), (1.14, 0.55), (1.51, 0.577), (2.02, 0.641), (2.78, 0.921), (3.79, 0.993)), nose_bot=((0, 0.297),
    (0.3, 0.128), (0.76, 0.128), (1.51, 0), (2.53, 0)), tail_len=3.427, tail_top=0.855, tail_bot=0.738,
    tail_te=2.121, tail_be=1.382, wing_x=0.385, root=3.421, tip=1.514, sweep=4.197, fin_x=0.786, fin_root=5.161,
    fin_tip=1.925, fin_h=4.308, fin_sweep=26.364, dorsal=2.995, stab_x=0.849, stab_y=0.62, stab_span=9.667,
    stab_root=2.196, stab_tip=1.375, stab_sweep=4.127, gear_h=0.904, ck=(2.2, 3.7, 0.786, 0.936, 0.936, 0.697,
    0.697), ck_frames=(0.4, 0.7), win_from=6.6 / 25.25, win_to=17.2 / 25.25, win_pitch=0.8, win_y=0.62,
    win_w=0.26, doors=(5.0 / 25.25, 17.3 / 25.25,), door_w=0.85, door_y=0.33, nose_gear=1.9 / 25.25,
    main_gear=(11.6 / 25.25,), axles=(1,), wheel_d=1.0, track=7.2, flap_tracks=(), stab_body=0.8, dihedral=2.5,
    stab_dihedral=6, wing_y=0.97, engines=[Engine("wing", z=0.175, dia=1.2, length=6.5, fwd=0.65, kind="prop",
    prop_d=3.66, blades=6, over=True)]))
MEASURED["Fokker 50"] = ("F50",)

# ------------------------------------------------------------ BAe 146 and Avro RJ
add("B463", Spec("BAe 146-300",
    L=29.07, span=26.21, W=3.56, wing_pos="high", ttail=True, D=3.573, nose_top=((0, 0.305), (0.35, 0.37),
    (0.87, 0.438), (1.31, 0.503), (1.74, 0.566), (2.33, 0.681), (3.2, 0.883), (4.36, 0.985)), nose_bot=((0,
    0.305), (0.35, 0.08), (0.87, 0.073), (1.74, 0), (2.91, 0)), tail_len=2.944, tail_top=0.721, tail_bot=0.725,
    tail_te=1.933, tail_be=1.567, wing_x=0.378, root=4.395, tip=2.098, sweep=18.956, fin_x=0.822, fin_root=4.93,
    fin_tip=3.084, fin_h=4.879, fin_sweep=37.74, dorsal=3.892, stab_span=10.733, stab_root=1.445,
    stab_tip=1.472, stab_sweep=0.079, gear_h=1.056, ck=(1.7, 3.4, 0.701, 0.851, 0.851, 0.55, 0.55),
    ck_frames=(0.4, 0.7), win_from=6.1 / 29.07, win_to=22.0 / 29.07, win_pitch=0.53, win_y=0.62, win_w=0.26,
    doors=(4.6 / 29.07, 22.1 / 29.07,), door_w=0.85, door_y=0.33, nose_gear=2.4 / 29.07, main_gear=(14.9 /
    29.07,), axles=(1,), wheel_d=1.0, track=4.72, flap_tracks=(), stab_body=0.8, dihedral=-3, wing_y=0.97,
    belly_fairing=0.35, engines=[Engine("wing", z=0.208, dia=1.45, length=3.4, fwd=0.72, drop=0.15),
    Engine("wing", z=0.438, dia=1.45, length=3.4, fwd=0.72, drop=0.15)]))


def _bae146(name, fwd, aft, doors):
    """BAe 146 variant: fuselage added (m) ahead of and behind the wing vs the -300; door front edges absolute (m)."""
    s, L0 = SPECS["B463"], 29.07
    L = round(L0 + fwd + aft, 2)
    return replace(s, name=name, L=L, wing_x=(s.wing_x * L0 + fwd) / L, fin_x=(s.fin_x * L0 + fwd + aft) / L,
                   nose_gear=2.4 / L, main_gear=((14.9 + fwd) / L,), doors=tuple(d / L for d in doors),
                   win_from=6.1 / L, win_to=(doors[-1] - 0.1) / L)


add("B462", _bae146("BAe 146-200", -1.32, -1.08, (4.6, 19.7)))
add("B461", _bae146("BAe 146-100", -2.45, -2.35, (4.6, 17.3)))
add("RJ85", replace(SPECS["B462"], name="Avro RJ85"))
add("RJ1H", replace(SPECS["B463"], name="Avro RJ100"))
MEASURED["BAe 146 / Avro RJ"] = ("B461", "B462", "B463", "RJ85", "RJ1H",)

# ------------------------------------------------------------ MD-11 and DC-10
# Boeing "MD-11 Airplane Characteristics" Rev E and "DC-10" (general dimensions pages): MD-11 fuselage 58.6 m, span 51.97 m
# over the winglets, nose gear 8.5 m, wheelbase 24.6 m, inlets 23.1 m at 8.2 m out, stabiliser 18.0 m; DC-10-30 fuselage
# 51.97 m, span 50.39 m, wheelbase 22.07 m, engines 8.18 m out, stabiliser 21.69 m; both 6.02 m deep, track 10.67 m.
# The third engine runs through the fin base. Shapes fitted to the doc8643 3-views.
add("MD11", Spec("McDonnell Douglas MD-11",
    L=58.6, span=50.5, W=6.02, D=5.879, nose_top=((0, 0.395), (0.7, 0.601), (1.76, 0.792), (2.64, 0.851), (3.52,
    0.91), (4.69, 0.947), (6.45, 0.979), (8.79, 0.998)), nose_bot=((0, 0.395), (0.7, 0.228), (1.76, 0.121),
    (3.52, 0.057), (5.86, 0.005)), tail_len=2.507, tail_top=0.804, tail_bot=0.522, tail_te=1.94, tail_be=1.81,
    wing_x=0.43, root=11.927, kink=0.372, kink_chord=7.035, tip=3.053, sweep=38, dihedral=5.395, fin_x=0.84,
    fin_root=8.846, fin_tip=3.504, fin_h=9.6, fin_sweep=38.666, dorsal=0.35, stab_x=0.878, stab_y=0.62,
    stab_root=5.98, stab_tip=3.103, stab_sweep=35.691, gear_h=2.688, ck=(1.7, 3.7, 0.716, 0.866, 0.866, 0.771,
    0.771), ck_frames=(0.4, 0.7), win_from=6.3 / 58.6, win_to=45.8 / 58.6, win_pitch=0.53, win_y=0.62,
    win_w=0.26, doors=(4.5 / 58.6, 13.7 / 58.6, 27.6 / 58.6, 46.3 / 58.6,), door_w=1.07, door_y=0.33,
    nose_gear=8.5 / 58.6, main_gear=(33.1 / 58.6,), axles=(2,), wheel_d=1.3, track=10.67, flap_tracks=(),
    stab_body=0.8, stab_dihedral=8, wing_y=0.2, wingtip="winglet", winglet_h=2.1, belly_fairing=0.4,
    stab_span=18.0, engines=[Engine("wing", z=0.231, dia=2.9, length=7, fwd=0.66, drop=0.15), Engine("fin",
    x=0.805, y=1.22, dia=3.2, length=12)]))


def _dc10(m: Spec) -> Spec:
    """DC-10-30 from the MD-11: 2.53 m less fuselage ahead of the wing and 4.10 m behind it, no winglets, larger tailplane."""
    L0, L = 58.6, 51.97
    return replace(m, name="McDonnell Douglas DC-10", L=L, span=50.39, wingtip="plain", winglet_h=0.0, wing_x=(m.wing_x * L0 - 2.53) / L,
                   fin_x=(m.fin_x * L0 - 6.63) / L, stab_x=(m.stab_x * L0 - 6.63) / L, stab_span=21.69, stab_root=7.0,
                   nose_gear=8.5 / L, main_gear=(30.57 / L,), doors=tuple(d / L for d in (4.6, 12.6, 25.1, 40.3)),
                   win_from=6.3 / L, win_to=39.9 / L, engines=[m.engines[0], replace(m.engines[1], x=(m.engines[1].x * L0 - 6.63) / L)])


add("DC10", _dc10(SPECS["MD11"]))
MEASURED["MD-11 / DC-10"] = ("MD11", "DC10",)

# ------------------------------------------------------------ MD-80 and 717
# Boeing "MD-80 series Airplane Characteristics" and "717-200" D6-58330 Rev B (general dimensions pages): MD-81/82/83/88
# fuselage 41.58 m, span 32.85 m, nose gear 2.32 m, wheelbase 22.05 m, stabiliser 12.25 m, track 5.08 m; 717 fuselage 34.3 m,
# span 28.4 m, nose gear 2.3 m, wheelbase 17.6 m. Shapes fitted to the doc8643 MD-87 and 717 3-views; the long MD-80s
# are the MD-87 with 2.87 m more ahead of the wing and 2.41 m behind it.
add("MD87", Spec("McDonnell Douglas MD-87",
    L=36.3, span=32.85, W=3.35, ttail=True, D=3.837, nose_top=((0, 0.394), (0.44, 0.53), (1.09, 0.637), (1.63,
    0.637), (2.18, 0.74), (2.9, 0.902), (3.99, 0.984), (5.44, 1)), nose_bot=((0, 0.394), (0.44, 0.19), (1.09,
    0.152), (2.18, 0), (3.63, 0)), tail_len=2.527, tail_top=0.777, tail_bot=0.595, tail_te=3.352, tail_be=1.445,
    wing_x=0.464, root=6.201, kink=0.333, kink_chord=4.063, tip=1.172, sweep=28.684, fin_x=0.853,
    fin_root=4.919, fin_tip=3.999, fin_h=4.274, fin_sweep=42.127, dorsal=0.283, stab_root=2.838, stab_tip=1.137,
    stab_sweep=21.4, gear_h=1.383, ck=(1.7, 3.3, 0.732, 0.882, 0.882, 0.641, 0.641), ck_frames=(0.4, 0.7),
    win_from=5.6 / 36.3, win_to=24.6 / 36.3, win_pitch=0.53, win_y=0.62, win_w=0.26, doors=(4.0 / 36.3,),
    door_w=0.85, door_y=0.33, exits=(19.0 / 36.3, 20.0 / 36.3,), nose_gear=2.32 / 36.3, main_gear=(21.5 /
    36.3,), axles=(1,), wheel_d=1.1, track=5.08, flap_tracks=(), stab_body=0.8, dihedral=3, wing_y=0.1,
    belly_fairing=0.3, stab_span=12.25, engines=[Engine("tail", x=0.695, y=0.65, dia=2, length=7.016)]))
for _c, _n in (("MD82", "82"), ("MD83", "83"), ("MD88", "88")):
    _s = SPECS["MD87"]
    add(_c, replace(_s, name=f"McDonnell Douglas MD-{_n}", L=41.58, wing_x=(_s.wing_x * 36.3 + 2.87) / 41.58,
                    fin_x=(_s.fin_x * 36.3 + 5.28) / 41.58, nose_gear=2.32 / 41.58, main_gear=(24.37 / 41.58,),
                    doors=(4.0 / 41.58,), exits=(21.87 / 41.58, 22.87 / 41.58), win_from=5.6 / 41.58, win_to=29.9 / 41.58,
                    engines=[replace(_s.engines[0], x=(_s.engines[0].x * 36.3 + 5.28) / 41.58)]))
add("B712", Spec("Boeing 717-200",
    L=34.3, span=28.4, W=3.35, ttail=True, D=3.719, nose_top=((0, 0.36), (0.41, 0.491), (1.03, 0.596), (1.54,
    0.625), (2.06, 0.748), (2.74, 0.936), (3.77, 1), (5.14, 1)), nose_bot=((0, 0.36), (0.41, 0.133), (1.03,
    0.013), (2.06, 0), (3.43, 0)), tail_len=2.936, tail_top=0.772, tail_bot=0.678, tail_te=1.879, tail_be=1.4,
    wing_x=0.463, root=5.161, kink=0.366, kink_chord=3.718, tip=1.283, sweep=28.426, fin_x=0.84, fin_root=5.245,
    fin_tip=3.429, fin_h=5.069, fin_sweep=36.79, dorsal=2.254, stab_root=2.796, stab_tip=1.565,
    stab_sweep=27.782, gear_h=1.158, ck=(1.7, 3.3, 0.771, 0.921, 0.921, 0.653, 0.653), ck_frames=(0.4, 0.7),
    win_from=5.6 / 34.3, win_to=21.5 / 34.3, win_pitch=0.53, win_y=0.62, win_w=0.26, doors=(3.7 / 34.3,),
    door_w=0.85, door_y=0.33, exits=(16.2 / 34.3, 17.1 / 34.3,), nose_gear=2.3 / 34.3, main_gear=(19.9 / 34.3,),
    axles=(1,), wheel_d=1.1, track=4.9, flap_tracks=(), stab_body=0.8, dihedral=3, wing_y=0.1,
    belly_fairing=0.3, stab_span=11.2, engines=[Engine("tail", x=0.692, y=0.65, dia=2.2, length=6.089)]))
MEASURED["MD-80 / 717"] = ("MD82", "MD83", "MD87", "MD88", "B712",)

# ------------------------------------------------------------ Antonov heavies
# An-124: published 69.1 x 73.3 m; the An-225 is a different shape (six engines, twin fins) and is traced from the
# drawing by Cuculcan (Wikimedia Commons, public domain) without its shuttle payload.
add("A124", Spec("Antonov An-124 Ruslan",
    L=69.1, span=73.3, W=7.3, wing_pos="high", D=7.729, nose_top=((0, 0.372), (0.83, 0.568), (2.07, 0.664),
    (3.11, 0.733), (4.15, 0.757), (5.53, 0.89), (7.6, 1.0), (10.36, 1.0)), nose_bot=((0, 0.372), (0.83, 0.214),
    (2.07, 0.145), (4.15, 0.101), (6.91, 0.05)), tail_len=3.562, tail_top=0.877, tail_bot=0.826, tail_te=2.072,
    tail_be=1.874, wing_x=0.324, root=11.964, kink=0.257, kink_chord=9.524, tip=3.928, sweep=28.342,
    fin_x=0.794, fin_root=10.235, fin_tip=4.429, fin_h=11.958, fin_sweep=35.53, dorsal=2.094, stab_x=0.854,
    stab_y=0.801, stab_span=25.861, stab_root=6.808, stab_tip=3.75, stab_sweep=28, gear_h=2.052, ck=(5.8, 8.6,
    0.8, 0.95, 0.95, 0.87, 0.87), ck_frames=(0.4, 0.7), windows=False, nose_gear=9.7 / 69.1, main_gear=(29.6 /
    69.1, 32.4 / 69.1, 35.2 / 69.1,), axles=(1, 2, 2), wheel_d=1.27, track=8.0, flap_tracks=(), stab_body=0.8,
    dihedral=-4, wing_y=0.95, stab_dihedral=0, belly_fairing=0.6, engines=[Engine("wing", z=0.175, dia=3.3,
    length=7.6, fwd=0.75, drop=0.15), Engine("wing", z=0.441, dia=3.3, length=7.6, fwd=0.75, drop=0.15)]))
traced("A225", "Antonov An-225 Mriya", 84.0, 88.4, D=7.7)
MEASURED["An-124"] = ("A124",)

# ------------------------------------------------------------ Lockheed C-5
# Published 75.31 m overall (69.9 m fuselage, the tailplane overhangs), 67.89 m span; shapes from the doc8643 C-5 3-view.
# The C-5M is a re-engined C-5B, drawn with its larger CF6 nacelles.
add("C5M", Spec("Lockheed C-5M Super Galaxy",
    L=69.9, span=67.89, W=7.2, wing_pos="high", ttail=True, D=8.646, nose_top=((0, 0.417), (0.84, 0.661), (2.1,
    0.68), (3.15, 0.769), (4.19, 0.818), (5.59, 0.925), (7.69, 1), (10.49, 1)), nose_bot=((0, 0.417), (0.84,
    0.233), (2.1, 0.2), (4.19, 0.142), (6.99, 0.065)), tail_len=3.676, tail_top=0.85, tail_bot=0.954,
    tail_te=2.31, tail_be=1.712, wing_x=0.353, root=12.612, kink=0.365, kink_chord=8.971, tip=4.923,
    sweep=28.499, fin_x=0.839, fin_root=10.062, fin_tip=5.176, fin_h=13.645, fin_sweep=36.2, dorsal=0.794,
    gear_h=1.695, ck=(5.4, 7.4, 0.79, 0.94, 0.94, 0.86, 0.86), ck_frames=(0.4, 0.7), windows=False, doors=(10.4
    / 69.9,), door_w=0.85, door_y=0.33, nose_gear=11.2 / 69.9, main_gear=(29.4 / 69.9, 35.4 / 69.9,), axles=(2,
    2), wheel_d=1.25, track=9.5, flap_tracks=(), stab_body=0.8, dihedral=-5, wing_y=0.93, belly_fairing=0.7,
    stab_span=20.9, stab_root=6.0, stab_tip=2.9, stab_sweep=24, engines=[Engine("wing", z=0.28, dia=3.1,
    length=8, fwd=0.8, drop=0.15), Engine("wing", z=0.498, dia=3.1, length=8, fwd=0.8, drop=0.15)]))
MEASURED["C-5"] = ("C5M",)

# ------------------------------------------------------------ Ilyushin and Tupolev
# Published dimensions; fuselage lengths measured off the 3-views, as the tailplanes overhang: Il-62M 53.12 m overall, Il-76
# 46.59 m, Tu-154M 47.90 m. The Il-62 has two pods side by side on each side of the tail.
add("IL62", Spec("Ilyushin Il-62M",
    L=48.7, span=43.2, W=3.75, ttail=True, D=4.134, nose_top=((0, 0.497), (0.58, 0.678), (1.46, 0.826), (2.19,
    0.886), (2.92, 1), (3.9, 1), (5.36, 1), (7.3, 1)), nose_bot=((0, 0.497), (0.58, 0.315), (1.46, 0.268),
    (2.92, 0.181), (4.87, 0.174)), tail_len=5.271, tail_top=0.841, tail_bot=0.628, tail_te=2.224, tail_be=1.401,
    wing_x=0.435, root=10.285, kink=0.442, kink_chord=6.382, tip=3.761, sweep=36.182, fin_x=0.814,
    fin_root=8.798, fin_tip=4.78, fin_h=7.29, fin_sweep=44.33, dorsal=2.412, stab_span=13.664, stab_root=4.153,
    stab_tip=1.557, stab_sweep=26, gear_h=1.58, ck=(1.7, 3.7, 0.8, 0.95, 0.95, 0.835, 0.835), ck_frames=(0.4,
    0.7), win_from=7.2 / 48.7, win_to=33.5 / 48.7, win_pitch=0.53, win_y=0.62, win_w=0.26, doors=(4.2 / 48.7,
    16.9 / 48.7,), door_w=0.85, door_y=0.33, nose_gear=5.1 / 48.7, main_gear=(28.1 / 48.7,), axles=(2,),
    wheel_d=1.45, track=6.8, flap_tracks=(), stab_body=0.8, dihedral=2, wing_y=0.1, belly_fairing=0.3,
    engines=[Engine("tail", x=0.731, y=0.65, dia=1.5, length=8.654, out=1.6), Engine("tail", x=0.7, y=0.65,
    dia=1.5, length=5.5)]))
add("IL76", Spec("Ilyushin Il-76",
    L=43.0, span=50.5, W=4.8, wing_pos="high", ttail=True, D=5.022, nose_top=((0, 0.394), (0.52, 0.547), (1.29,
    0.663), (1.93, 0.704), (2.58, 0.812), (3.44, 0.882), (4.73, 0.93), (6.45, 0.938)), nose_bot=((0, 0.394),
    (0.52, 0.22), (1.29, 0.132), (2.58, 0.019), (4.3, 0.015)), tail_len=3.576, tail_top=0.789, tail_bot=0.853,
    tail_te=2.22, tail_be=1.526, wing_x=0.331, root=9.689, kink=0.336, kink_chord=6.585, tip=3.354,
    sweep=26.933, fin_x=0.782, fin_root=8.024, fin_tip=6.257, fin_h=8.87, fin_sweep=33.82, dorsal=1.034,
    stab_span=16.899, stab_root=2.101, stab_tip=1.202, stab_sweep=7.455, gear_h=1.388, ck=(2.3, 4.1, 0.707,
    0.857, 0.857, 0.756, 0.756), ck_frames=(0.4, 0.7), windows=False, doors=(7.6 / 43.0,), door_w=0.85,
    door_y=0.33, nose_gear=8.6 / 43.0, main_gear=(20.1 / 43.0, 22.5 / 43.0,), axles=(1, 1), wheel_d=1.3,
    track=8.2, flap_tracks=(), stab_body=0.8, dihedral=-3, wing_y=0.95, belly_fairing=0.6,
    engines=[Engine("wing", z=0.168, dia=2, length=6.2, fwd=0.8, drop=0.15), Engine("wing", z=0.357, dia=2,
    length=6.2, fwd=0.8, drop=0.15)]))
add("T154", Spec("Tupolev Tu-154M",
    L=43.4, span=37.55, W=3.8, ttail=True, D=3.858, nose_top=((0, 0.368), (0.52, 0.607), (1.3, 0.648), (1.95,
    0.762), (2.6, 0.891), (3.47, 0.987), (4.77, 1), (6.51, 1)), nose_bot=((0, 0.368), (0.52, 0.284), (1.3,
    0.14), (2.6, 0.108), (4.34, 0.069)), tail_len=3.044, tail_top=0.852, tail_bot=0.479, tail_te=1.6,
    tail_be=1.783, wing_x=0.431, root=8.72, kink=0.502, kink_chord=4.666, tip=2.132, sweep=38.684, fin_x=0.833,
    fin_root=6.998, fin_tip=5.494, fin_h=6.201, fin_sweep=31.392, dorsal=0.544, stab_span=11.439,
    stab_root=3.91, stab_tip=1.31, stab_sweep=43.197, gear_h=1.843, ck=(1.9, 3.5, 0.787, 0.937, 0.937, 0.743,
    0.743), ck_frames=(0.4, 0.7), win_from=8.2 / 43.4, win_to=30.5 / 43.4, win_pitch=0.53, win_y=0.62,
    win_w=0.26, doors=(6.0 / 43.4, 17.0 / 43.4,), door_w=0.85, door_y=0.33, nose_gear=7.3 / 43.4,
    main_gear=(26.7 / 43.4,), axles=(3,), wheel_d=0.93, track=11.5, flap_tracks=(), stab_body=0.8, dihedral=-1,
    wing_y=0.1, belly_fairing=0.3, engines=[Engine("tail", x=0.718, y=0.65, dia=1.9, length=7.405),
    Engine("center", x=0.76, y=0.6, dia=1.9, length=6)]))
MEASURED["Il-62, Il-76, Tu-154"] = ("IL62", "IL76", "T154",)

# ------------------------------------------------------------ 747 derivatives
# 747-100: outwardly the 747-200 with three upper-deck windows a side (Boeing 747-100/-200 manual D6-58326). The
# Dreamlifter's enlarged fuselage is traced from the doc8643 3-view; cockpit panes placed by hand.
add("B741", replace(SPECS["B742"], name="Boeing 747-100", traced="", upper_win_from=11.4, upper_win_to=12.8 / 68.63))
traced("BLCF", "Boeing 747-400 LCF Dreamlifter", 71.68, 64.4, D=8.4)

# ------------------------------------------------------------ Boeing RC-135
# Published KC-135 / RC-135 dimensions (41.53 m overall, 39.88 m span); the Rivet Joint's long nose and cheek fairings from the
# doc8643 3-view, whose drop shadow blurs the outlines a little. CFM56 engines, no cabin windows.
add("R135", Spec("Boeing RC-135 Rivet Joint",
    L=41.0, span=39.88, W=3.66, D=4.089, tail_len=2.843, tail_top=0.866, tail_bot=0.795, tail_te=1.993,
    tail_be=1.382, wing_x=0.342, root=7.896, kink=0.335, kink_chord=6.325, tip=3.461, sweep=35.37, fin_x=0.799,
    fin_root=3.683, fin_tip=1.52, fin_h=7.6, fin_sweep=34, dorsal=0.5, stab_x=0.877, stab_y=0.749,
    stab_span=13.547, stab_root=4.243, stab_tip=2.284, stab_sweep=29.853, gear_h=1.56, ck=(3.5, 5.2, 0.759,
    0.909, 0.909, 0.715, 0.715), ck_frames=(0.4, 0.7), windows=False, doors=(6.2 / 41.0,), door_w=0.85,
    door_y=0.33, nose_gear=5.6 / 41.0, main_gear=(20.0 / 41.0,), axles=(2,), wheel_d=1.1, track=6.73,
    flap_tracks=(), stab_body=0.8, nose_top=((0, 0.40), (0.15, 0.48), (0.5, 0.55), (1.2, 0.63), (2.0, 0.68),
    (3.2, 0.72), (4.4, 0.88), (5.3, 0.95), (7.0, 1.0)), nose_bot=((0, 0.40), (0.15, 0.32), (0.6, 0.24), (1.6,
    0.12), (3.2, 0.03), (4.5, 0)), dihedral=7, stab_dihedral=6, wing_y=0.12, belly_fairing=0.2,
    engines=[Engine("wing", z=0.27, dia=2.1, length=4.6, fwd=0.8, drop=0.15), Engine("wing", z=0.6, dia=2.1,
    length=4.6, fwd=0.8, drop=0.15)]))
MEASURED["RC-135"] = ("R135",)

# ------------------------------------------------------------ Boeing B-52
# Traced from the B-52H drawing by Brendan Matsuyama (Wikimedia Commons, CC0); landing gear up, panel lines left out.
traced("B52", "Boeing B-52H Stratofortress", 48.5, 56.4, D=3.2)

# ------------------------------------------------------------ Lockheed U-2
# Traced from the doc8643 3-view, which shows an early (U-2A/C) airframe; the U-2S is a third larger, same layout.
traced("U2", "Lockheed U-2", 15.11, 24.38, D=1.5)
SPECS["U2"] = replace(SPECS["U2"], note="drawn from an early U-2")

# ------------------------------------------------------------ Concorde
# Traced from the doc8643 3-view (plan view mirrored from its clean half).
traced("CONC", "Aérospatiale / BAC Concorde", 61.66, 25.6, D=3.3)

# ------------------------------------------------------------ Airbus Belugas
# Traced: the fuselage bulge does not fit the parametric body. A300-600ST from Julien.scavini's sheet (Wikimedia
# Commons), BelugaXL from the doc8643 3-view; cockpit panes placed by hand from the same drawings.
traced("A3ST", "Airbus A300-600ST Beluga", 56.15, 44.84, D=7.4)
traced("A337", "Airbus A330-700 BelugaXL", 63.1, 60.3, D=8.8)

# ------------------------------------------------------------ Global 5000 and 6000
# Global 6000 / 6500: published 30.30 m overall (26.3 m fuselage; the tailplane overhangs), 28.65 m span over the winglets,
# 2.70 m fuselage; shapes fitted to the doc8643 GLEX 3-view, ground line removed. Global 5000 / 5500: 0.81 m shorter ahead
# of the wing. The Global 7500 has its own wing and is not part of this. The traces from Bombardier's own CAD views stay: they
# are at least as accurate.
SPECS["GLEX"] = replace(SPECS["GLEX"],
    L=26.3, nose_top=((0, 0.259), (0.5, 0.44), (1, 0.53), (1.5, 0.678), (2, 0.728), (2.5, 0.872), (3, 1), (3.5,
    1), (4, 1), (5, 1), (6, 1)), nose_bot=((0, 0.259), (0.5, 0.12), (1, 0.062), (2, 0.01), (3, 0), (3.5, 0)),
    tail_len=3.357, tail_top=0.798, tail_bot=0.516, tail_te=1.78, tail_be=2.009, wing_x=0.409, root=5.635,
    kink=0.25, kink_chord=3.66, tip=1.552, sweep=34.016, fin_x=0.806, fin_root=4.85, fin_tip=2.859, fin_h=3.526,
    fin_sweep=46.21, dorsal=0.668, stab_span=10.264, stab_root=2.043, stab_tip=1.298, stab_sweep=31.622,
    ck=(1.7, 3.4, 0.78, 0.95, 0.95, 0.688, 0.688), D=2.7, W=2.7, gear_h=1.5, span=27.6, tipdev=Tip(up=1.35,
    up_le=1.35, up_c=0.4, x0=0.0, x1=1.3, blend=0.5, cant=20, reach=0.52), dihedral=2.5, wing_y=0.06,
    stab_dihedral=-3, belly_fairing=0.35, win_from=6.0 / 26.3, win_to=18.2 / 26.3, win_pitch=0.93, win_y=0.6,
    doors=(4.0 / 26.3,), nose_gear=2.35 / 26.3, main_gear=(15.4 / 26.3,), wheel_d=0.95, track=4.1,
    engines=[Engine("tail", x=0.684, y=0.72, dia=1.65, length=5.2)])
SPECS["GL5T"] = replace(SPECS["GLEX"], name="Bombardier Global 5000/5500", traced="GL5T", L=25.49, wing_x=(SPECS["GLEX"].wing_x * 26.3 - 0.81) / 25.49,
                        fin_x=(SPECS["GLEX"].fin_x * 26.3 - 0.81) / 25.49, win_from=6.0 / 25.49, win_to=17.4 / 25.49,
                        doors=(4.0 / 25.49,), nose_gear=2.35 / 25.49, main_gear=(14.6 / 25.49,),
                        engines=[replace(SPECS["GLEX"].engines[0], x=(SPECS["GLEX"].engines[0].x * 26.3 - 0.81) / 25.49)])
MEASURED["Global 5000/6000"] = ("GLEX", "GL5T")

# ------------------------------------------------------------ Tecnam P2002
# Tecnam P2002 Sierra: published 6.61 x 8.60 m; shapes fitted to the doc8643 3-view. The high-wing P2008 keeps its earlier
# fit; it is a different aircraft.
light("SIRA", "Tecnam P2002 Sierra", 6.27, 8.6,
      D=1.279, W=1.164, nose_top=((0, 0.455), (0.25, 0.708), (0.63, 0.736), (1.07, 0.877), (1.38, 0.995), (1.76,
      1), (2.07, 1), (2.38, 1)), nose_bot=((0, 0.455), (0.19, 0.21), (0.5, 0.053), (1, 0.052), (1.5, 0.03)),
      tail_len=4.035, tail_top=0.564, tail_bot=0.326, tail_te=1.029, tail_be=1.146, wing_x=0.227, root=1.47,
      tip=1.166, sweep=-0.751, dihedral=5.704, fin_x=0.759, fin_root=1.216, fin_tip=0.619, fin_h=0.937,
      fin_sweep=43.681, dorsal=0, stab_x=0.86, stab_span=3.005, stab_root=0.85, stab_tip=0.654,
      stab_sweep=7.579, gear_h=0.5, nose_gear=0.09, main_gear=(0.34,), wheel_d=0.36, track=1.85, ga_canopy=(1.2,
      3.3, 0.62))
MEASURED["Tecnam P2002"] = ("SIRA",)

# ------------------------------------------------------------ Falcon 2000 and 900
# Falcon 2000 and 900: published 20.23 / 20.21 m overall, 19.33 m span without winglets (21.38 m on the LX / S versions, drawn
# here), 2.50 m fuselage; shapes fitted to the doc8643 F2TH and F900 3-views. The 900 keeps
# its trace, which shows the S-duct of the centre engine better. The 2000 no longer uses its (broken) trace.
SPECS["F2TH"] = replace(SPECS["F2TH"],
    L=19.6, nose_top=((0, 0.209), (0.61, 0.368), (1.21, 0.468), (1.82, 0.543), (2.42, 0.692), (3.03, 0.868),
    (3.63, 0.945), (4.24, 0.985), (4.84, 1), (5.57, 1)), nose_bot=((0, 0.209), (0.36, 0.089), (1.21, 0.021),
    (2.42, 0), (3.63, 0)), tail_len=3.045, tail_top=0.836, tail_bot=0.672, tail_te=2.4, tail_be=2.009,
    wing_x=0.429, root=3.776, kink=0.3, kink_chord=2.848, tip=1.478, sweep=27.151, fin_x=0.775, fin_root=4.154,
    fin_tip=0.898, fin_h=3.8, fin_sweep=40.219, dorsal=0.418, stab_on_fin=0.223, stab_span=8.496,
    stab_root=1.96, stab_tip=0.799, stab_sweep=38.4, ck=(1.9, 3.6, 0.721, 0.891, 0.891, 0.553, 0.553), D=2.5,
    W=2.5, gear_h=1.2, span=20.2, tipdev=Tip(up=1.3, up_le=1.5, up_c=0.4, x0=0.0, x1=1.2, blend=0.5, cant=20,
    reach=0.59), dihedral=2.5, wing_y=0.06, stab_dihedral=-3, belly_fairing=0.3, win_from=5.6 / 19.6,
    win_to=10.9 / 19.6, win_pitch=0.56, win_y=0.62, doors=(4.1 / 19.6,), nose_gear=3.7 / 19.6, main_gear=(11.55
    / 19.6,), wheel_d=0.75, track=4.45, engines=[Engine("tail", x=0.682, y=0.72, dia=1.35, length=4.455)],
    traced="", note="")
SPECS["F900"] = replace(SPECS["F900"],
    L=20.0, nose_top=((0, 0.298), (0.61, 0.484), (1.21, 0.578), (1.82, 0.656), (2.42, 0.815), (3.03, 0.979),
    (3.63, 0.998), (4.24, 1), (4.84, 1), (5.57, 1)), nose_bot=((0, 0.298), (0.36, 0.176), (1.21, 0.101), (2.42,
    0.021), (3.63, 0)), tail_len=3.207, tail_top=0.733, tail_bot=0.738, tail_te=2.121, tail_be=1.868,
    wing_x=0.43, root=3.716, kink=0.25, kink_chord=2.88, tip=1.475, sweep=27, fin_x=0.747, fin_root=3.189,
    fin_tip=1.252, fin_h=3.8, fin_sweep=39.821, dorsal=2.2, stab_on_fin=0.262, stab_span=8.304, stab_root=2.5,
    stab_tip=0.904, stab_sweep=38.601, ck=(1.9, 3.6, 0.777, 0.947, 0.947, 0.667, 0.667), D=2.5, W=2.5,
    gear_h=1.2, span=20.2, tipdev=Tip(up=1.3, up_le=1.5, up_c=0.4, x0=0.0, x1=1.2, blend=0.5, cant=20,
    reach=0.59), dihedral=1.5, wing_y=0.06, stab_dihedral=-3, belly_fairing=0.3, win_from=6.0 / 20.0,
    win_to=12.0 / 20.0, win_pitch=0.55, win_y=0.62, doors=(4.1 / 20.0,), nose_gear=3.6 / 20.0, main_gear=(11.45
    / 20.0,), wheel_d=0.75, track=4.45, engines=[Engine("tail", x=0.651, y=0.72, dia=1.1, length=3.109),
    Engine("center", x=12.7 / 20.0, dia=1.5, length=5.0)])
MEASURED["Falcon 2000/900"] = ("F2TH", "F900")

# ------------------------------------------------------------ CRJ700 to CRJ1000
# CRJ700 / 900 / 1000: published overall 32.51 / 36.24 / 39.13 m (29.6 m fuselage on the -700; the tailplane overhangs), span
# 23.24 / 24.85 / 26.18 m, wheelbase 15.01 / 17.30 / 18.80 m, 2.69 m fuselage; shapes fitted to the doc8643 CRJ700 3-view. The
# nose keeps the contour measured from photos (CRJ_NOSE). The stretch ahead of the wing follows from the wheelbases, the rest of the extra length is behind it.
SPECS["CRJ7"] = replace(SPECS["CRJ7"],
    L=29.6, tail_len=3.405, tail_top=0.884, tail_bot=0.647, tail_te=2.277, tail_be=1.528, wing_x=0.455,
    root=5.0, kink=0.268, kink_chord=3.548, tip=1.618, sweep=29.202, fin_x=0.85, fin_root=4.196, fin_tip=2.223,
    fin_h=3.396, fin_sweep=47.5, dorsal=3.073, stab_span=7.926, stab_root=2.093, stab_tip=1.153,
    stab_sweep=22.192, D=2.69, W=2.69, span=21.9, tipdev=Tip(up=1.1, up_le=1.1, up_c=0.4, x0=0.0, x1=1.1,
    blend=0.3, cant=20, reach=0.67), dihedral=2.5, wing_y=0.08, stab_dihedral=-3, belly_fairing=0.3,
    win_from=5.5 / 29.6, win_to=20.9 / 29.6, win_pitch=0.8, win_y=0.64, doors=(4.0 / 29.6,), exits=(15.6 /
    29.6,), nose_gear=2.2 / 29.6, main_gear=(17.2 / 29.6,), wheel_d=0.95, track=4.1, gear_h=1.35,
    engines=[Engine("tail", x=0.734, y=0.78, dia=1.45, length=3.9)], traced="", note="")


def _crj(code: str, fwd: float, aft: float, span: float, exits: tuple) -> None:
    s, L0 = SPECS["CRJ7"], 29.6
    L = round(L0 + fwd + aft, 2)
    SPECS[code] = replace(s, name=SPECS[code].name, L=L, span=span, wing_x=(s.wing_x * L0 + fwd) / L, fin_x=(s.fin_x * L0 + fwd + aft) / L,
                          win_from=5.5 / L, win_to=(20.9 + fwd + aft) / L, doors=(4.0 / L,), exits=tuple(e / L for e in exits),
                          nose_gear=2.2 / L, main_gear=((17.2 + fwd) / L,),
                          engines=[replace(s.engines[0], x=(s.engines[0].x * L0 + fwd + aft) / L)])


_crj("CRJ9", 2.29, 1.44, 23.5, (17.4, 18.3))
_crj("CRJX", 3.79, 2.83, 24.85, (18.9, 19.8))
MEASURED["CRJ700/900/1000"] = ("CRJ7", "CRJ9", "CRJX")

# ------------------------------------------------------------ Gulfstream G650, G700, G800
# G650: published 30.41 m overall (28.0 m fuselage), 30.36 m span over the winglets, 2.59 m deep fuselage; side view fitted to and
# plan view measured on Gulfstream's G650 sheet at doc8643 (scan lines: LE 39 deg, tailplane LE 35 deg). G700 and G800 share the
# wing and tail; no 3-view of them is public, so they only differ by published length (33.48 / 30.41 m) and span (31.39 m).
_G650W = wing_abs(28.0, 2.62, 28.3, root=(9.4, 16.75), kink=(10.45, 16.85), tip=(19.85, 21.3), z_kink=2.5, crank=False)
SPECS["GLF6"] = replace(SPECS["GLF6"],
    L=28.0, nose_top=((0, 0.2), (0.5, 0.345), (1, 0.43), (1.5, 0.532), (2, 0.682), (2.5, 0.812), (3, 0.86),
    (3.5, 0.93), (4, 0.93), (5, 0.963), (6, 1)), nose_bot=((0, 0.2), (0.5, 0.08), (1, 0.047), (2, 0), (3, 0),
    (3.5, 0)), tail_len=3.429, tail_top=0.732, tail_bot=0.842, tail_te=1.963, tail_be=0.608, fin_x=0.78,
    fin_root=4.355, fin_tip=1.256, fin_h=5.376, fin_sweep=44.967, dorsal=2.2, ck=(1.9, 3.9, 0.71, 0.88, 0.88,
    0.642, 0.642), **_G650W, D=2.6, W=2.62, gear_h=1.5, wingtip="winglet", winglet_h=1.6, tipdev=Tip(up=1.6,
    up_le=1.6, up_c=0.4, x0=0.0, x1=1.4, blend=0.6, cant=25, reach=1.03), dihedral=3, wing_y=0.06,
    stab_span=11.0, stab_root=3.15, stab_tip=1.45, stab_sweep=35, belly_fairing=0.35, win_from=5.9 / 28.0,
    win_to=15.9 / 28.0, win_pitch=1.33, win_y=0.62, win_w=0.66, win_h=0.46, doors=(4.1 / 28.0,), nose_gear=2.35
    / 28.0, main_gear=(15.6 / 28.0,), wheel_d=0.95, track=4.3, engines=[Engine("tail", x=18.4 / 28.0, y=0.72,
    dia=1.75, length=5.3)], traced="", note="")
SPECS["GA8C"] = replace(SPECS["GLF6"], name=SPECS["GA8C"].name, span=29.3)
SPECS["GA7C"] = replace(SPECS["GLF6"], name=SPECS["GA7C"].name, L=31.07, span=29.3, wing_x=(9.4 + 1.6) / 31.07, fin_x=(SPECS["GLF6"].fin_x * 28.0 + 3.07) / 31.07,
                        win_from=5.9 / 31.07, win_to=19.0 / 31.07, doors=(4.1 / 31.07,), nose_gear=2.35 / 31.07, main_gear=(17.2 / 31.07,),
                        engines=[replace(SPECS["GLF6"].engines[0], x=(18.4 + 3.07) / 31.07)])
MEASURED["G650"] = ("GLF6",)

for _c in PARAMETRIC:
    SPECS[_c] = replace(SPECS[_c], traced="", note="")

# Dedicated freighter drawings (used for "<code>-F" keys instead of only dropping the windows): the 747-400F
# and 747-8F keep the short 747-200 upper deck (Boeing 747-8 ACAPS D6-58326-3, 747-8F 3-view) and have the
# nose cargo door. Drawn parametric in every style, as the traced outlines are the passenger versions.
FREIGHTER: dict[str, Spec] = {
    code: replace(SPECS[code], name=name, freighter=True, traced="", nose_top=hump(16.5, 23.0), upper_deck=0.30,
                  upper_win_to=0.0, note="")
    for code, name in (("B744", "Boeing 747-400F"), ("B748", "Boeing 747-8F"))
}


# ------------------------------------------------------------ seen light aircraft, bizjets and helicopters: measured
# Each block: official dimensions (manufacturer / type data via the type's spec table) and shapes measured off the
# ICAO doc8643 3-view (https://doc8643.com/static/img/aircraft/3D/<CODE>.jpg), scaled by the official span (plan,
# head-on) and length (side), side view levelled on its ground line. Positions in metres from the spinner / nose
# tip; heights in metres above the keel unless noted. Applied last, so they override the earlier fits.
def measured(code: str, **kw) -> None:
    s = SPECS[code]
    L = kw.get("L", s.L)
    for k in ("wing_x", "fin_x", "stab_x"):   # metres (a fraction <= 1 is left as it is, e.g. from wing_abs)
        if k in kw and kw[k] > 1.0:
            kw[k] = kw[k] / L
    if "nose_gear" in kw:                     # always metres
        kw["nose_gear"] = kw["nose_gear"] / L
    if "main_gear" in kw:
        kw["main_gear"] = tuple(m / L for m in kw["main_gear"])
    for k in ("doors", "exits"):
        if k in kw:
            kw[k] = tuple(d / L for d in kw[k])
    SPECS[code] = replace(s, **kw)


# Diamond DA40 NG: 8.10 m long, 11.94 m span, 1.98 m high. Canopy top 1.80 m and keel 0.52 m above the ground; the
# crown falls from the canopy into a slim tail boom. Low wing nearly unswept (1.3 deg), 1.42 / 0.85 m chords, 4.5 deg
# dihedral; T-tail with a 0.9 m fin and a 3.2 m, 13 deg stabiliser from 7.1 m.
measured("DA40", L=8.10, span=11.9, D=1.25, W=1.1,
         nose_top=((0.0, 0.54), (0.6, 0.66), (1.0, 0.70), (1.5, 0.85), (2.0, 0.98), (2.5, 1.0), (3.0, 1.0)),
         nose_bot=((0.0, 0.54), (0.3, 0.35), (0.6, 0.16), (1.0, 0.12), (1.5, 0.07), (2.0, 0.0)),
         ga_canopy=(1.3, 4.3, 0.55), ga_ws=(), ga_side=(),
         tail_len=4.08, tail_top=0.30, tail_bot=0.27, tail_te=0.7, tail_be=0.7,
         wing_x=2.09, root=1.42, tip=0.85, sweep=1.3, dihedral=4.5, wing_y=0.22,
         fin_x=6.85, fin_root=0.75, fin_tip=0.53, fin_h=0.9, fin_sweep=32, dorsal=0.4,
         stab_span=3.2, stab_root=0.74, stab_tip=0.42, stab_sweep=13, stab_le=7.12,
         gear_h=0.52, nose_gear=0.85, main_gear=(3.0,), wheel_d=0.38, track=2.2)

# Cessna 172S: 8.28 m long, 11.00 m span, 2.72 m high. Keel 0.60 m and wing top 2.15 m above the ground; constant-chord
# inner wing (1.67 m) to 2.5 m out, tapered outer panel to a 1.13 m tip, 1.9 deg dihedral; tail cone top ~1.6 m,
# swept fin with dorsal to 2.72 m; 3.4 m stabiliser from 6.5 m.
measured("C172", L=8.28, span=11.0, D=1.35, W=1.2,
         nose_top=((0.0, 0.59), (0.5, 0.69), (1.0, 0.74), (1.3, 0.76), (1.66, 0.88), (2.07, 1.0)),
         nose_bot=((0.0, 0.59), (0.3, 0.33), (0.66, 0.13), (1.0, 0.08), (1.66, 0.01), (2.0, 0.0)),
         tail_len=3.9, tail_top=0.50, tail_bot=0.40, tail_te=0.35, tail_be=1.3,
         wing_x=2.05, root=1.67, kink=0.39, kink_chord=1.67, tip=1.13, sweep=3.8, sweep_in=0.0, dihedral=1.9,
         fin_x=6.55, fin_root=1.5, fin_tip=0.7, fin_h=1.1, fin_sweep=45, dorsal=0.4,
         stab_x=6.5, stab_span=3.4, stab_root=1.17, stab_tip=0.66, stab_sweep=12, stab_y=0.4,
         gear_h=0.60, nose_gear=1.15, main_gear=(2.9,), wheel_d=0.40, track=2.5)

# Piper PA-28-161/181 (tapered wing): 7.25 m long, 10.67 m span, 2.23 m high. Keel 0.50 m, cabin top 1.84 m above the
# ground, flat-bottomed tail cone; constant-chord (1.47 m) inner wing to 2.4 m out, tapered outer panel (1.0 m tip),
# 6.7 deg dihedral; rectangular 0.81 m-chord stabilator, 3.8 m span; swept fin.
measured("P28A", L=7.25, span=10.67, D=1.34, W=1.05,
         nose_top=((0.0, 0.57), (0.29, 0.68), (0.58, 0.72), (1.0, 0.73), (1.45, 0.72), (1.81, 0.90), (2.17, 0.99), (2.54, 1.0)),
         nose_bot=((0.0, 0.57), (0.29, 0.46), (0.58, 0.19), (0.87, 0.14), (1.16, 0.10), (1.45, 0.07), (1.81, 0.04),
                   (2.17, 0.01), (2.5, 0.0)),
         tail_len=3.25, tail_top=0.50, tail_bot=0.22, tail_te=0.65, tail_be=4.0,
         wing_x=2.05, root=1.47, kink=0.39, kink_chord=1.47, tip=1.0, sweep=5.5, sweep_in=0.0, dihedral=6.7, wing_y=0.2,
         fin_x=5.75, fin_root=1.3, fin_tip=0.55, fin_h=0.85, fin_sweep=44, dorsal=0.3,
         stab_x=6.4, stab_span=3.8, stab_root=0.81, stab_tip=0.81, stab_sweep=0.0, stab_y=0.52,
         gear_h=0.50, nose_gear=0.87, main_gear=(2.72,), wheel_d=0.36, track=3.1)

# Cirrus SR20: 7.92 m long, 11.68 m span, 2.72 m high (shapes off the SR22 3-view, same airframe). Keel 0.60 m and
# cabin top 2.05 m above the ground; 1.5 m root chord at 2.3 m, 4.2 deg dihedral; long tapering tail cone; swept fin
# to 2.72 m; 3.8 m stabiliser from 6.5 m.
measured("SR20", L=7.92, span=11.68, D=1.45, W=1.27,
         nose_top=((0.0, 0.43), (0.3, 0.52), (0.7, 0.58), (1.27, 0.63), (1.58, 0.66), (1.98, 0.84), (2.38, 0.95), (2.77, 1.0)),
         nose_bot=((0.0, 0.43), (0.3, 0.20), (0.63, 0.10), (0.95, 0.06), (1.58, 0.04), (2.0, 0.0)),
         tail_len=3.05, tail_top=0.45, tail_bot=0.28, tail_te=0.72, tail_be=0.5,
         wing_x=2.3, root=1.5, tip=0.75, sweep=2.5, dihedral=4.2, wing_y=0.2,
         fin_x=6.2, fin_root=1.5, fin_tip=0.5, fin_h=1.08, fin_sweep=48, dorsal=0.3,
         stab_x=6.5, stab_span=3.8, stab_root=0.7, stab_tip=0.45, stab_sweep=6, stab_y=0.45,
         gear_h=0.60, nose_gear=0.63, main_gear=(3.05,), wheel_d=0.40, track=3.2)

# Dassault Falcon 7X: 23.19 m long, 26.21 m span, 7.83 m high. Fuselage 2.59 m deep, underside 1.14 m above the ground
# with a 0.33 m wing-body fairing; wing LE 38 deg inboard / 33 deg outboard of 4.5 m; cruciform tail: 4.5 m fin (43 deg)
# with the 7.1 m stabiliser a third of the way up; side engines 1.85 m out from 15.0 m, centre engine in the S-duct.
_7XW = wing_abs(23.19, 2.5, 26.21, root=(8.88, 13.9), kink=(11.42, 14.3), tip=(16.75, 17.85), z_kink=4.5)
measured("FA7X", L=23.19, D=2.59, W=2.5,
         nose_top=((0.0, 0.28), (0.23, 0.38), (0.93, 0.53), (1.86, 0.70), (2.78, 0.92), (3.71, 1.0)),
         nose_bot=((0.0, 0.28), (0.23, 0.17), (0.93, 0.10), (1.86, 0.04), (2.78, 0.02), (3.71, 0.0)),
         ck=(1.8, 3.0, 0.61, 0.79, 0.68, 0.55, 0.56),
         tail_len=3.36, tail_top=1.0, tail_bot=0.85, tail_te=2.0, tail_be=1.6,
         **_7XW, dihedral=3, wing_y=0.12,
         fin_x=16.75, fin_root=4.25, fin_tip=1.2, fin_h=4.5, fin_sweep=43, dorsal=0.15, ttail=False, stab_on_fin=0.34,
         stab_le=18.85, stab_span=7.1, stab_root=2.5, stab_tip=1.2, stab_sweep=35,
         win_from=6.7 / 23.19, win_to=16.4 / 23.19, win_pitch=0.85, win_y=0.54, doors=(3.4,), door_w=0.8,
         engines=[Engine("tail", x=14.6 / 23.19, y=1.05, dia=1.25, length=4.0), Engine("center", x=0.70, dia=1.0, length=3.0)],
         gear_h=1.14, nose_gear=3.1, main_gear=(13.0,), wheel_d=0.75, nose_wheel_d=0.5, belly_fairing=0.33, track=5.4)

# Embraer Phenom 300: 15.64 m long, 16.20 m span (winglets), 5.10 m high. Fuselage 1.69 m deep, underside 1.0 m above
# the ground, low drooped nose; wing LE 28.7 deg; engines 1.55 m out from 8.4 m, high on the tail cone; T-tail with a
# 30 deg fin rising from a long dorsal and a 6.2 m stabiliser from 13.3 m.
_E55W = wing_abs(15.64, 1.55, 15.2, root=(5.65, 9.0), kink=(6.85, 8.95), tip=(9.42, 10.15), z_kink=3.0, crank=False)
measured("E55P", L=15.64, D=1.69, W=1.55,
         nose_top=((0.0, 0.02), (0.63, 0.28), (1.25, 0.43), (1.88, 0.57), (2.5, 0.84), (3.13, 0.96), (3.91, 0.98), (4.69, 1.0)),
         nose_bot=((0.0, 0.02), (0.5, 0.0)),
         ck=(1.8, 3.0, 0.62, 0.90, 0.75, 0.55, 0.56),
         tail_len=3.34, tail_top=1.0, tail_bot=0.72, tail_te=2.0, tail_be=1.5,
         **_E55W, wingtip="winglet", winglet_h=0.8, tipdev=Tip(up=0.8, up_le=0.5, up_c=0.35, x0=0.0, x1=0.73, blend=0.3, cant=30, reach=0.5),
         dihedral=5, wing_y=0.15,
         fin_x=11.54, fin_root=2.7, fin_tip=1.7, fin_h=2.3, fin_sweep=30, dorsal=0.8, dorsal_h=0.15,
         stab_le=13.3, stab_span=6.2, stab_root=1.45, stab_tip=0.6, stab_sweep=31,
         win_from=4.6 / 15.64, win_to=8.2 / 15.64, win_pitch=1.0, win_y=0.57, doors=(3.4,),
         engines=[Engine("tail", x=8.4 / 15.64, y=0.89, dia=0.95, length=3.0)],
         gear_h=1.0, nose_gear=1.4, main_gear=(7.8,), belly_fairing=0.35, track=3.8)

# Daher TBM 900: 10.74 m long, 12.83 m span, 4.35 m high (shapes off the traced Daher technical drawing). Keel 0.62 m and
# cabin top 2.20 m above the ground; straight LE, forward-swept TE (1.84 / 1.13 m chords), ~4 deg dihedral; 45 deg fin
# 1.75 m above the crown; 5.9 m stabiliser from 9.35 m; 2.31 m five-blade propeller.
measured("TBM9", L=10.74, span=12.83, D=1.58, W=1.3,
         nose_top=((0.0, 0.46), (0.8, 0.55), (1.2, 0.58), (1.6, 0.61), (2.0, 0.62), (2.5, 0.65), (3.0, 0.68), (3.5, 0.86),
                   (4.0, 0.97), (4.5, 1.0)),
         nose_bot=((0.0, 0.46), (0.4, 0.29), (0.8, 0.21), (1.2, 0.03), (1.6, 0.01), (2.0, 0.0)),
         tail_len=3.13, tail_top=0.87, tail_bot=0.46, tail_te=1.5, tail_be=0.7,
         wing_x=3.56, root=1.84, tip=1.13, sweep=1.5, dihedral=4, wing_y=0.02,
         fin_x=7.9, fin_root=1.95, fin_tip=0.8, fin_h=1.75, fin_sweep=45, dorsal=0.3,
         stab_x=9.35, stab_span=5.9, stab_root=1.15, stab_tip=0.8, stab_sweep=3, stab_y=0.5,
         gear_h=0.62, nose_gear=0.8)

# Pilatus PC-12 NGX: 14.40 m long, 16.28 m span, 4.26 m high. Keel 0.97 m and crown 2.82 m above the ground; straight LE,
# forward-swept TE (2.16 / 0.85 m chords) with winglets; long dorsal into a T-tail; 5.3 m stabiliser from 12.36 m.
measured("PC12", L=14.40, span=16.28, D=1.85, W=1.6,
         nose_top=((0.0, 0.41), (0.58, 0.54), (1.15, 0.61), (1.73, 0.64), (2.3, 0.68), (2.88, 0.75), (3.6, 0.96), (4.32, 1.0)),
         nose_bot=((0.0, 0.41), (0.58, 0.29), (1.15, 0.08), (1.73, 0.03), (2.3, 0.01), (2.9, 0.0)),
         tail_len=3.14, tail_top=1.15, tail_bot=0.90, tail_te=1.5, tail_be=2.0,
         wing_x=4.84, root=2.16, tip=0.85, sweep=1.0, dihedral=5, wing_y=0.05, wingtip="winglet", winglet_h=1.0,
         fin_x=11.5, fin_root=1.8, fin_tip=1.2, fin_h=1.5, fin_sweep=40, dorsal=0.6, dorsal_h=0.1,
         stab_le=12.36, stab_span=5.3, stab_root=1.2, stab_tip=0.45, stab_sweep=24,
         gear_h=0.97, nose_gear=2.3, main_gear=(5.8,), wheel_d=0.5, track=4.4)

# Beechcraft Premier I: 14.02 m long, 13.56 m span, 4.67 m high. Fuselage 1.72 m deep, underside 1.0 m above the ground
# with a 0.37 m wing-body fairing; wing LE 22.4 deg; engines high on the rear fuselage 1.33 m out from 8.2 m; T-tail
# (40 deg fin, 1.9 m above the crown) with a 5.0 m, 27 deg stabiliser from 12.2 m.
_PRM1W = wing_abs(14.02, 1.7, 13.56, root=(5.45, 8.30), kink=(5.93, 8.0), tip=(7.98, 8.88), z_kink=2.0, crank=False)
measured("PRM1", L=14.02, D=1.72, W=1.7,
         nose_top=((0.0, 0.23), (0.56, 0.47), (1.12, 0.60), (1.68, 0.70), (2.24, 0.72), (2.8, 0.85), (3.5, 0.93), (4.21, 1.0)),
         nose_bot=((0.0, 0.23), (0.56, 0.16), (1.12, 0.12), (1.68, 0.09), (2.24, 0.06), (3.5, 0.03), (4.2, 0.0)),
         ck=(1.8, 3.9, 0.62, 0.85, 0.70, 0.55, 0.56),
         tail_len=3.27, tail_top=1.0, tail_bot=0.81, tail_te=2.0, tail_be=1.2,
         **_PRM1W, dihedral=4, wing_y=0.1,
         fin_x=10.3, fin_root=2.3, fin_tip=1.5, fin_h=1.9, fin_sweep=40, dorsal=0.2,
         stab_le=12.2, stab_span=5.0, stab_root=1.15, stab_tip=0.45, stab_sweep=27,
         win_from=5.27 / 14.02, win_to=7.1 / 14.02, win_pitch=0.74, win_y=0.68, doors=(4.06,),
         engines=[Engine("tail", x=8.2 / 14.02, y=0.76, dia=0.85, length=2.6)],
         gear_h=1.0, nose_gear=1.7, main_gear=(7.0,), belly_fairing=0.37)

# Cessna Citation Mustang: 12.37 m long, 13.16 m span, 4.09 m high. Fuselage 1.67 m deep, underside 0.74 m above the
# ground; wing LE 11 deg, straight TE (1.9 / 0.9 m chords); engines 1.25 m out from 8.5 m; tail cone sweeping up into
# a 51 deg T-tail fin, 6.2 m stabiliser from 10.3 m.
measured("C510", L=12.37, D=1.67, W=1.58,
         nose_top=((0.0, 0.23), (0.12, 0.32), (0.49, 0.44), (0.99, 0.54), (1.48, 0.62), (1.98, 0.69), (2.47, 0.84),
                   (3.09, 0.95), (3.71, 0.98), (4.33, 1.0)),
         nose_bot=((0.0, 0.23), (0.12, 0.14), (0.49, 0.06), (0.99, 0.04), (1.48, 0.01), (2.0, 0.0)),
         ck=(2.3, 3.65, 0.62, 0.84, 0.80, 0.62, 0.62),
         tail_len=2.98, tail_top=1.1, tail_bot=1.0, tail_te=2.0, tail_be=1.2,
         wing_x=5.03, root=1.9, tip=0.9, sweep=11.3, dihedral=4, wing_y=0.05,
         fin_x=8.15, fin_root=2.65, fin_tip=1.4, fin_h=1.95, fin_sweep=51, dorsal=0.2,
         stab_le=9.8, stab_span=6.2, stab_root=1.34, stab_tip=0.7, stab_sweep=22,
         win_from=4.86 / 12.37, win_to=6.7 / 12.37, win_pitch=0.70, win_y=0.72, doors=(3.8,),
         engines=[Engine("tail", x=8.5 / 12.37, y=0.78, dia=0.75, length=2.3)],
         gear_h=0.74, nose_gear=1.48, main_gear=(6.0,), belly_fairing=0.15)

# Cessna Citation CJ2+: 14.53 m long, 15.25 m span, 4.24 m high. Fuselage ~1.85 m deep, underside 0.68 m above the
# ground; wing LE 4 deg, forward-swept TE (2.0 / 0.74 m chords); engines 1.4 m out from 8.9 m; tail cone sweeping up
# into a 47 deg T-tail fin; 5.8 m stabiliser from 12.6 m.
measured("C25A", L=14.53, span=15.10, D=1.85, W=1.55,
         nose_top=((0.0, 0.20), (0.58, 0.35), (1.16, 0.49), (1.74, 0.56), (2.32, 0.71), (2.91, 0.93), (3.63, 0.99), (4.36, 1.0)),
         nose_bot=((0.0, 0.20), (0.58, 0.03), (1.16, 0.0)),
         tail_len=3.15, tail_top=1.1, tail_bot=1.0, tail_te=2.0, tail_be=1.0,
         wing_x=6.03, root=2.0, tip=0.74, sweep=4.3, dihedral=4, wing_y=0.05,
         fin_x=10.5, fin_root=2.1, fin_tip=1.3, fin_h=2.17, fin_sweep=47, dorsal=0.2,
         stab_le=12.6, stab_span=5.8, stab_root=1.3, stab_tip=0.5, stab_sweep=24,
         win_from=5.0 / 14.53, win_to=8.4 / 14.53, win_pitch=0.68, win_y=0.66, doors=(3.84,),
         engines=[Engine("tail", x=8.9 / 14.53, y=0.82, dia=0.85, length=2.5)],
         gear_h=0.68, nose_gear=1.74, main_gear=(7.3,))

# Cessna Citation XLS+: 16.00 m long, 17.17 m span, 5.23 m high. Fuselage 2.09 m deep, underside 0.78 m above the
# ground with a 0.18 m wing-body fairing; wing LE 18 deg inboard (glove) and 4 deg outboard; engines 1.6 m out from
# 10.9 m; 37 deg fin with the 6.6 m stabiliser at its base.
_C56XW = wing_abs(16.0, 2.0, 17.17, root=(6.45, 9.2), kink=(7.12, 9.3), tip=(7.55, 8.45), z_kink=2.6)
measured("C56X", L=16.0, D=2.09, W=2.0,
         nose_top=((0.0, 0.19), (0.16, 0.30), (0.64, 0.39), (1.28, 0.49), (1.92, 0.61), (2.56, 0.82), (3.2, 0.91),
                   (4.0, 0.95), (4.8, 0.97), (5.6, 1.0)),
         nose_bot=((0.0, 0.19), (0.16, 0.08), (0.64, 0.03), (1.28, 0.03), (1.92, 0.01), (2.6, 0.0)),
         ck=(1.9, 3.1, 0.58, 0.76, 0.70, 0.55, 0.56),
         tail_len=2.87, tail_top=1.05, tail_bot=1.0, tail_te=2.0, tail_be=1.7,
         **_C56XW, dihedral=4, wing_y=0.08,
         fin_x=13.0, fin_root=1.9, fin_tip=1.0, fin_h=2.5, fin_sweep=37, dorsal=0.3, ttail=False, stab_on_fin=0.0,
         stab_x=12.8, stab_span=6.6, stab_root=2.0, stab_tip=0.9, stab_sweep=25, stab_y=1.0,
         win_from=5.1 / 16.0, win_to=8.1 / 16.0, win_pitch=0.67, win_y=0.70, doors=(4.1,),
         engines=[Engine("tail", x=10.9 / 16.0, y=0.70, dia=1.05, length=2.8)],
         gear_h=0.78, nose_gear=1.28, main_gear=(8.0,), belly_fairing=0.18)

# Pilatus PC-24: 16.85 m long, 17.00 m span, 5.40 m high. Fuselage 1.85 m deep, underside 1.05 m above the ground with
# a 0.25 m wing-body fairing; wing LE 15 deg, straight TE (2.7 / 0.8 m chords); engines 1.42 m out from 10.6 m, high on
# the tail cone; 43 deg T-tail fin, 5.4 m stabiliser from 14.3 m.
measured("PC24", L=16.85, span=17.0, D=1.85, W=1.85,
         nose_top=((0.0, 0.30), (0.67, 0.51), (1.35, 0.68), (2.02, 0.81), (2.7, 0.93), (3.37, 0.97), (4.21, 1.0)),
         nose_bot=((0.0, 0.30), (0.67, 0.07), (1.35, 0.05), (2.02, 0.02), (2.7, 0.0)),
         ck=(2.0, 3.5, 0.70, 0.92, 0.80, 0.62, 0.63),
         tail_len=3.81, tail_top=1.1, tail_bot=1.1, tail_te=2.0, tail_be=0.95,
         wing_x=6.5, root=2.7, tip=0.8, sweep=15, dihedral=4, wing_y=0.05,
         fin_x=11.7, fin_root=3.0, fin_tip=1.8, fin_h=2.5, fin_sweep=43, dorsal=0.2,
         stab_le=14.3, stab_span=5.4, stab_root=1.5, stab_tip=0.85, stab_sweep=25,
         win_from=5.0 / 16.85, win_to=9.3 / 16.85, win_pitch=0.7, doors=(4.0,),
         engines=[Engine("tail", x=10.6 / 16.85, y=0.92, dia=1.1, length=2.8)],
         gear_h=1.05, nose_gear=1.35, main_gear=(8.43,), belly_fairing=0.25)

# Hawker 800XP: 15.60 m long, 15.66 m span, 5.36 m high (shapes off the traced outline). Fuselage ~2.25 m deep, keel
# low (0.33 m); wing LE 23 deg (3.5 / 1.1 m chords); engines 1.6 m out from 10.0 m; 51 deg fin with the 6.0 m
# stabiliser high on it (the traced drawing puts the fin top ~4.4 m up).
measured("H25B", L=15.60, D=2.25,
         nose_top=((0.0, 0.32), (0.16, 0.50), (0.62, 0.49), (1.25, 0.55), (1.87, 0.62), (2.5, 0.83), (3.12, 1.0)),
         nose_bot=((0.0, 0.32), (0.16, 0.13), (0.62, 0.09), (1.25, 0.03), (1.87, 0.0)),
         wing_x=5.85, root=3.5, tip=1.1, sweep=23, dihedral=4,
         fin_x=12.5, fin_root=2.6, fin_tip=1.3, fin_h=1.85, fin_sweep=51, ttail=False, stab_on_fin=0.8,
         stab_le=13.0, stab_span=6.6, stab_root=2.0, stab_tip=0.6, stab_sweep=28,
         win_from=5.8 / 15.6, win_to=8.7 / 15.6, win_pitch=0.65, win_y=0.72, doors=(3.3,),
         engines=[Engine("tail", x=10.0 / 15.6, y=0.68, dia=1.05, length=2.9)],
         gear_h=0.33)

# Bombardier Challenger 350: 20.92 m long, 21.00 m span (winglets), 6.10 m high (shapes off the traced outline).
# Fuselage 2.35 m deep, underside 1.06 m above the ground with a 0.45 m wing-body fairing; wing LE 30 deg; engines
# 1.7 m out from 13.9 m; T-tail (44 deg fin, 2.6 m above the crown), 7.2 m stabiliser from 17.8 m.
_CL35W = wing_abs(20.92, 2.3, 19.0, root=(7.62, 12.4), kink=(8.75, 12.0), tip=(13.0, 13.9), z_kink=3.1, crank=False)
measured("CL35", L=20.92, D=2.35, W=2.3,
         nose_top=((0.0, 0.23), (0.21, 0.32), (0.84, 0.49), (1.67, 0.69), (2.51, 0.90), (3.34, 0.98), (4.18, 1.0)),
         nose_bot=((0.0, 0.23), (0.21, 0.15), (0.84, 0.08), (1.67, 0.0)),
         ck=(1.6, 3.2, 0.62, 0.86, 0.72, 0.58, 0.59),
         tail_len=3.57, tail_top=0.95, tail_bot=1.0, tail_te=1.0, tail_be=1.8,
         **_CL35W, wingtip="winglet", winglet_h=1.0, dihedral=3, wing_y=0.05,
         fin_x=15.4, fin_root=3.2, fin_tip=1.8, fin_h=2.6, fin_sweep=44, dorsal=0.2,
         stab_le=17.8, stab_span=7.2, stab_root=2.1, stab_tip=1.0, stab_sweep=34,
         win_from=5.56 / 20.92, win_to=10.1 / 20.92, win_pitch=0.83, win_y=0.66, doors=(3.83,),
         engines=[Engine("tail", x=13.9 / 20.92, y=0.66, dia=1.25, length=3.2)],
         gear_h=1.06, nose_gear=2.5, main_gear=(9.4,), belly_fairing=0.45)

# Bombardier Challenger 650: 20.85 m long, 19.61 m span, 6.30 m high (shapes off the traced outline). Fuselage 2.77 m
# deep, underside 0.94 m above the ground; wing LE 36 deg inboard / 27.5 deg outboard of 3.5 m, winglets; engines from
# 12.4 m; T-tail (44 deg fin, 2.6 m above the crown), 6.6 m stabiliser from 18.2 m.
_CL60W = wing_abs(20.85, 2.69, 19.61, root=(6.88, 11.27), kink=(8.4, 11.1), tip=(11.74, 12.95), z_kink=3.5)
measured("CL60", L=20.85, D=2.77, W=2.69,
         nose_top=((0.0, 0.25), (0.21, 0.33), (0.83, 0.46), (1.67, 0.64), (2.5, 0.84), (3.34, 0.95), (4.17, 1.0)),
         nose_bot=((0.0, 0.25), (0.21, 0.17), (0.83, 0.09), (1.67, 0.04), (2.5, 0.01), (3.3, 0.0)),
         ck=(1.5, 3.0, 0.60, 0.88, 0.70, 0.57, 0.58),
         tail_len=3.0, tail_top=1.0, tail_bot=1.0, tail_te=1.0, tail_be=2.0,
         **_CL60W, wingtip="winglet", winglet_h=0.9, dihedral=3, wing_y=0.05,
         fin_x=15.5, fin_root=2.6, fin_tip=1.9, fin_h=2.6, fin_sweep=44, dorsal=0.2,
         stab_le=18.2, stab_span=6.6, stab_root=1.8, stab_tip=0.8, stab_sweep=35,
         win_from=5.9 / 20.85, win_to=10.9 / 20.85, win_pitch=0.78, win_y=0.60, doors=(4.32,),
         engines=[Engine("tail", x=12.4 / 20.85, y=0.65, dia=1.3, length=3.4)],
         gear_h=0.94, nose_gear=1.8, main_gear=(10.4,), belly_fairing=0.18)

# Cessna Citation Latitude: 18.97 m long, 22.05 m span, 6.38 m high (shapes off the traced outline). Fuselage 2.28 m
# deep, underside 1.12 m above the ground with a 0.32 m wing-body fairing; wing LE 16.7 deg, straight TE (3.7 / 0.8 m
# chords); engines from 12.5 m; T-tail (43 deg fin, 3.0 m above the crown), 7.4 m stabiliser from 16.0 m.
measured("C68A", L=18.97, span=22.05, D=2.28,
         nose_top=((0.0, 0.19), (0.19, 0.28), (0.76, 0.39), (1.52, 0.52), (2.28, 0.69), (3.04, 0.89), (3.79, 0.96), (4.74, 1.0)),
         nose_bot=((0.0, 0.19), (0.19, 0.08), (0.76, 0.04), (1.52, 0.02), (3.04, 0.01), (3.8, 0.0)),
         ck=(1.7, 3.1, 0.55, 0.85, 0.66, 0.50, 0.52),
         tail_len=3.14, tail_top=1.0, tail_bot=0.74, tail_te=1.0, tail_be=1.2,
         wing_x=7.9, root=3.7, tip=0.8, sweep=16.7, dihedral=3, wing_y=0.05,
         fin_x=14.3, fin_root=3.55, fin_tip=1.5, fin_h=3.0, fin_sweep=43, dorsal=0.2,
         stab_le=16.0, stab_span=7.4, stab_root=1.9, stab_tip=1.2, stab_sweep=23,
         win_from=5.87 / 18.97, win_to=9.0 / 18.97, win_pitch=0.63, win_y=0.55, doors=(4.37,),
         engines=[Engine("tail", x=12.5 / 18.97, y=0.6, dia=1.15, length=3.0)],
         gear_h=1.12, nose_gear=0.9, main_gear=(9.0,), belly_fairing=0.32)

# Bombardier Global 7500: 33.80 m long, 31.75 m span, 8.20 m high (shapes off the traced outline). Fuselage 2.71 m deep,
# underside 1.70 m above the ground with a deep (0.6 m) wing-body fairing; wing LE 38 deg, unswept inboard TE to 5.8 m;
# Passport engines from 22.1 m; T-tail (48 deg fin, 3.7 m above the crown), 10.5 m stabiliser from 29.2 m.
_GL7TW = wing_abs(33.80, 2.7, 31.47, root=(11.75, 19.05), kink=(15.2, 19.2), tip=(23.1, 23.95), z_kink=5.8, crank=False)
measured("GL7T", L=33.80, D=2.71, W=2.7,
         nose_top=((0.0, 0.26), (0.34, 0.37), (1.35, 0.59), (2.7, 0.87), (4.06, 1.0)),
         nose_bot=((0.0, 0.26), (0.34, 0.15), (1.35, 0.06), (2.7, 0.0)),
         ck=(2.3, 3.8, 0.66, 0.92, 0.80, 0.62, 0.63),
         tail_len=4.98, tail_top=1.05, tail_bot=1.0, tail_te=1.5, tail_be=1.7,
         **_GL7TW, wingtip="winglet", winglet_h=1.0, dihedral=3, wing_y=0.05,
         fin_x=24.7, fin_root=5.0, fin_tip=1.7, fin_h=3.7, fin_sweep=48, dorsal=0.2,
         stab_le=29.2, stab_span=10.5, stab_root=2.7, stab_tip=1.5, stab_sweep=35,
         win_from=6.27 / 33.8, win_to=19.5 / 33.8, win_pitch=0.915, win_y=0.62, doors=(4.31,),
         engines=[Engine("tail", x=22.1 / 33.8, y=0.63, dia=1.9, length=5.0)],
         gear_h=1.70, nose_gear=2.7, main_gear=(17.4,), belly_fairing=0.6)

# Gulfstream IV / G450: 26.92 m long, 23.72 m span (winglets), 7.45 m high. Fuselage 2.51 m deep, underside 1.51 m above
# the ground with a 0.57 m wing-body fairing; wing LE 32 deg, unswept inboard TE to 3.2 m; engines from 15.1 m; T-tail
# (42.5 deg fin, 3.1 m above the crown), 9.0 m stabiliser from 22.4 m; six oval windows.
_GLF4W = wing_abs(26.92, 2.5, 23.0, root=(9.47, 15.29), kink=(10.66, 15.35), tip=(15.8, 17.6), z_kink=3.2, crank=False)
measured("GLF4", L=26.92, D=2.51, W=2.5,
         nose_top=((0.0, 0.29), (0.27, 0.39), (1.08, 0.56), (2.15, 0.71), (3.23, 0.96), (4.31, 0.98), (5.38, 0.99), (6.73, 1.0)),
         nose_bot=((0.0, 0.29), (0.27, 0.19), (1.08, 0.09), (2.15, 0.05), (3.23, 0.0)),
         ck=(2.1, 3.45, 0.62, 0.88, 0.75, 0.58, 0.60),
         tail_len=5.15, tail_top=1.0, tail_bot=0.75, tail_te=1.5, tail_be=2.0,
         **_GLF4W, wingtip="winglet", winglet_h=1.4, dihedral=3, wing_y=0.05,
         fin_x=20.1, fin_root=2.9, fin_tip=2.0, fin_h=3.1, fin_sweep=42.5, dorsal=0.2,
         stab_le=22.4, stab_span=9.0, stab_root=2.4, stab_tip=1.0, stab_sweep=35,
         win_from=6.0 / 26.92, win_to=11.4 / 26.92, win_pitch=1.0, win_y=0.55, win_w=0.42, win_h=0.34, doors=(3.77,),
         engines=[Engine("tail", x=15.1 / 26.92, y=0.70, dia=1.4, length=4.4)],
         gear_h=1.51, nose_gear=2.15, main_gear=(14.0,), belly_fairing=0.57)

# Gulfstream G600: 29.41 m long, 30.36 m span, 7.87 m high (doc8643 sheet, 12.7 px/m). Fuselage 2.38 m deep, long tail
# cone and a 36 deg T-tail fin 3.4 m above the crown; wing LE 29 deg, unswept inboard TE to 5.0 m, winglets; 10.2 m
# stabiliser from 24.7 m; engines 2.2 m out from 21.5 m.
_GA6CW = wing_abs(29.41, 2.6, 30.36, root=(11.3, 17.8), kink=(13.4, 17.8), tip=(18.9, 20.0), z_kink=5.0, crank=False)
measured("GA6C", L=29.41, D=2.38, **_GA6CW, wingtip="winglet", winglet_h=1.3,
         stab_le=24.7, stab_span=10.2, stab_root=2.8, stab_tip=1.5, stab_sweep=32,
         engines=[Engine("tail", x=21.5 / 29.41, y=0.75, dia=1.5, length=4.6)],
         nose_top=((0.0, 0.25), (0.29, 0.34), (1.18, 0.54), (2.35, 0.82), (3.53, 1.0)),
         nose_bot=((0.0, 0.25), (0.29, 0.17), (1.18, 0.06), (2.35, 0.0)),
         tail_len=4.37, tail_top=1.0, tail_bot=1.0, tail_te=1.5, tail_be=1.8,
         fin_x=21.9, fin_root=3.2, fin_tip=2.0, fin_h=3.4, fin_sweep=36,
         gear_h=0.55, nose_gear=2.2, main_gear=(14.5,))

# Embraer ERJ-135: 26.33 m long, 20.04 m span, 6.76 m high (traced outline). Fuselage 2.28 m deep, underside 1.29 m above
# the ground, drooped nose; straight 25.5 deg wing LE, tip at 16.0 m; engines from 16.7 m; T-tail fin from 20.6 m,
# 25 deg stabiliser from 23.35 m.
_E135W = wing_abs(26.33, 2.28, 20.04, root=(11.72, 15.15), kink=(12.86, 15.41), tip=(16.01, 16.85), z_kink=3.5, crank=False)
measured("E135", L=26.33, D=2.28, W=2.28, **_E135W,
         nose_top=((0.0, 0.16), (0.26, 0.25), (1.05, 0.45), (2.11, 0.60), (3.16, 0.88), (4.21, 1.0)),
         nose_bot=((0.0, 0.16), (0.26, 0.07), (1.05, -0.07), (2.11, -0.08), (3.16, 0.0)),
         tail_len=6.8 / 2.28, tail_top=1.0, tail_bot=0.92, tail_te=1.0, tail_be=1.6,
         fin_x=20.6, fin_root=4.0, fin_tip=2.6, fin_h=2.95, fin_sweep=45,
         stab_le=23.35, stab_span=7.55, stab_root=2.7, stab_tip=1.2, stab_sweep=25,
         engines=[Engine("tail", x=16.7 / 26.33, y=0.82, dia=1.4, length=4.5)],
         gear_h=1.29, nose_gear=2.0, main_gear=(14.6,))

# Diamond DA42 Twin Star: 8.56 m long, 13.55 m span, 2.49 m high (doc8643 sheet). Canopy top 1.92 m and keel 0.72 m above
# the ground; long nose, slim tail boom. Wing LE nearly straight (1.5 deg) from 2.8 m, 1.35 / 0.9 m chords, 4 deg dihedral;
# nacelles 1.7 m out with the props at 1.67 m; T-tail fin from 7.05 m, 3.3 m stabiliser with end plates from 7.5 m.
measured("DA42", L=8.56, span=13.55, D=1.2, W=1.15,
         nose_top=((0.0, 0.28), (0.34, 0.42), (0.68, 0.50), (1.03, 0.57), (1.37, 0.63), (1.71, 0.67), (2.14, 0.83),
                   (2.57, 0.97), (3.0, 1.0)),
         nose_bot=((0.0, 0.28), (0.34, 0.18), (0.68, 0.14), (1.03, 0.0)),
         ga_canopy=(2.0, 4.6, 0.55), ga_ws=(), ga_side=(),
         tail_len=5.26 / 1.2, tail_top=0.49, tail_bot=0.27, tail_te=0.5, tail_be=0.7,
         wing_x=2.8, root=1.35, tip=0.9, sweep=1.5, dihedral=4.2, wing_y=0.25,
         fin_x=7.05, fin_root=1.45, fin_tip=0.75, fin_h=1.1, fin_sweep=30, dorsal=0.3,
         stab_span=3.3, stab_root=0.87, stab_tip=0.45, stab_sweep=15, stab_le=7.48,
         engines=[replace(SPECS["DA42"].engines[0], z=0.17, dia=0.62, length=2.4, fwd=0.5, drop=-0.45)],
         gear_h=0.72, nose_gear=1.74, main_gear=(3.1,), wheel_d=0.4, track=3.0)
