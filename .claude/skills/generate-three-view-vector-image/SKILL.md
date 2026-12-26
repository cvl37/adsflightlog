---
name: generate-three-view-vector-image
description: Build or refine the parametric three-view card art (side, plan, head-on, belly) for an aircraft type or family in the ADS-B Card Collector, from official airport-planning data and measured 3-view drawings. Use for "draw the 737 family", "add a drawing for type X", "the wing/tail/doors of Y look wrong", or when a type falls back to a generic drawing.
argument-hint: ICAO type code(s) or a family name, e.g. "B737 family" or "AT76"
---

# Generate a three-view vector image

The app draws every aircraft from a `Spec` (dimensions in metres) in
`adsflightlog/art/models.py`. `adsflightlog/art/draw.py` turns a spec into SVG side, top
(plan), front (head-on) and below views. This skill builds that spec from scratch for a new
type, or refines an existing one, so the drawing matches the real aircraft.

The method is proven on the A320 family and the E190/E195 family:
1. Use official data.
2. Measure in metres.
3. Overlay the reference on the render.
4. Prove that no other type changed.
5. Let the user judge the sheets before anything is committed.

Work one family at a time, and do every view.

Scripts are in `scripts/` next to this file. Run them with `python3`; they find the repo
themselves. Put downloads, page renders and previews in the session scratchpad, never in
the repo.

| script | what it does |
|---|---|
| `pdf_index.py MANUAL.pdf [--grep W]` | figure and table titles per page, to find the 3-view, door and clearance pages |
| `measure.py crop\|lines\|profile\|plan\|runs` | pixel measuring on a reference drawing (run `-h` for the options) |
| `render.py CODE... [--views side,top,front]` | render the parametric views to PNG |
| `overlay.py CODE side\|top\|front REF --x0 --sx --sy --y0 --out` | reference ink in red over the render |
| `regress.py --expect CODES [--keep DIR]` | hash every drawing against `main` and list the types that changed |
| `sheet.py CODES --out P [--old DIR]` | before/after side-view sheet and a plan + head-on sheet for the user |

## 0. Scope the work

- **Which codes?** Take the ICAO type designators, for example `B38M` or `E295`. Check
  whether each code is already in `models.SPECS`:

  ```
  python3 -c "from adsflightlog.art import models; print(sorted(models.SPECS))"
  ```

  A code that isn't there falls back to `art.GENERIC`, chosen by the ICAO description
  (L2J, H1T, …). That makes it a from-scratch job.
- **Is it traced?** If the code is traced (`traced=`, `_JS_OWN`, `traced(...)` in
  models.py), the traced outline wins in the default style. Parametric work then shows only
  in the "parametric" style. Compare both, and if the measured drawing is at least as accurate,
  add the codes to `PARAMETRIC` next to the family block (the outline file stays).
- **Parametric or traced?** Parametric suits tube-and-wing aircraft: airliners, regional
  jets, bizjets, turboprops, GA and helicopters. Unconventional shapes suit `traced` better
  (`tools/vtrace.py`, outlines in `art/traced/<CODE>.json`); examples are fighters, blended
  bodies, the A400M or the Osprey.
- **Family members.** List the family's variants. Variants share the wing and tail, and
  differ by fuselage plugs, engines and wingtips. Siblings outside this pass keep their
  current drawing: give them a copy of the old base spec, as `_E1_OLD` does for the
  E170/E175.

## 1. Collect references (official first)

1. **Airport planning manual** of the manufacturer. It gives general dimensions, door
   positions and sizes, gear positions, wheelbase and track, ground clearances (nacelle,
   wingtip, door sills, nose, fin top), the cabin cross-section and scaled 3-views.
   - Airbus "Aircraft Characteristics – Airport and Maintenance Planning". Airbus blocks
     automated downloads; airport-hosted copies exist, for example a hawaii.gov copy of the
     A321.
   - Boeing ACAPS: `boeing.com/resources/boeingdotcom/commercial/airports/acaps/*.pdf`.
   - Embraer APMs: `embraer.com/media/...`; plain curl works.
   - ATR, De Havilland, Bombardier, Saab and others publish similar documents.

   Find pages with `pdf_index.py`, read text with `pdftotext -layout`, and render the
   drawings with `pdftoppm -r 400`.
2. **3-view drawings** for shapes, when the manual's views are too coarse or missing:
   - ICAO doc8643 3-views at `https://doc8643.com/static/img/aircraft/3D/<CODE>.jpg`
     (low-res, fine for positions);
   - Julien.scavini "v1.0" sheets on Wikimedia Commons (CC BY-SA).

   Don't use paid blueprints.
3. **Never get around bot protection** (spoofed headers and so on). Use another copy or
   another source, and say so in the source comment. Record a variant with no public data,
   and what was used instead. The E195 has no public APM, so its plugs came from the
   doc8643 view.

## 2. Measure

1. Crop each view (`measure.py crop`, `--zoom 2-3` to look at details) and look at it.
2. **Find the scale from the drawing's own dimension lines.** `measure.py lines --row R` on
   a row through the extension lines gives the nose, tail end and gear lines. Scale is
   px/m = pixel distance / labelled metres. Cross-check with a second dimension (wheelbase,
   nose gear).
3. **Check the vertical scale separately.** Measure D (crown to keel) and compare it with
   the cross-section; measure the plan-view span. The E190 APM side and plan views are
   printed about 9 % squashed vertically, so use separate `--sx` / `--sy`. The E2 APM is
   not squashed.
4. Measure everything in metres from the nose tip (x), above the keel of the parallel
   section (y), and from the centreline (z):
   - **side** (`profile`): nose top/bottom contour at 0–6 m (in fractions of D), tail-cone
     top and bottom; where the keel turns up gives `tail_len`; the end-cap heights give
     `tail_top`/`tail_bot`. Also windscreen corners, door edges and sills, exits, windows
     (`runs`), fin, stabiliser, nacelle (inlet, fan cowl end, core end, plug), gear, wing
     tip height, wingtip device, and the wing-body fairing (start, end, top, bulge below
     the keel).
   - **plan** (`plan`, nose left, `--cl` centreline row): leading and trailing edge at many
     spanwise stations. That gives sweep (LE slope), the inboard TE and the kink (where the
     outboard TE line meets it), root/kink/tip chords, the wingtip device, nacelle z and
     length, stabiliser LE/TE and elevator line, and the flap-track fairings that poke out
     behind the TE.
   - **head-on**: wing dihedral (upper-surface slope plus about 1° for the thinner tip),
     stabiliser dihedral, winglet cant, nacelle diameter, track.
5. Take ground clearances from the tables: nacelle `gc`, door sills, and nose height, from
   which you get the keel height `gear_h`. The app draws the aircraft level; tables are
   nose-down by about 1°, so use the keel height around the engines and main gear.

## 3. Write the spec

Put the family block in `models.py` next to related types:
- Start it with a **source comment**: documents and revisions, what was measured where, and
  any caveats such as squashed drawings or variants without data.
- Add every code you measured to `MEASURED` at the top of `models.py`. Leave out types that only got
  official dimensions, or that copy a sibling's shape without data of their own.
- Write positions in **metres** through a small variant helper: `_a320()` (plugs ahead of
  and behind the wing) or `_ejet()` (absolute metres). Convert to fractions of L only
  inside the helper.
- **From scratch:** use `Spec(...)` directly for airliners. The factories `tailjet()`,
  `tprop()`, `ga()` and `heli()` give sensible defaults for their classes; override with
  measured values. Register with `add("CODE", spec)`. Variants are
  `replace(base, name=..., ...)` or the helper.
- **Refining:** remove the type's stale entries from later override tables (`_FIT`,
  `patch(...)` loops such as `EJET_NOSE`, `scaled_nose`). They run after the family block
  and would overwrite the measured values.

Field meanings that are easy to get wrong:

| field | meaning |
|---|---|
| `nose_top` / `nose_bot` | (m from the tip, fraction of D); the last top point at 1.0 sets where the nose ends |
| `belly_line` | keeps the belly shade level under the nose (about 0.3) |
| `wing_x` | root LE **at the side of the body** (z = W/2), fraction of L |
| `root` | chord there |
| `kink` | fraction of the semispan measured from the body side |
| `span` | the wing **without** a tip device; `Tip.reach` adds the device's span per side |
| `look_up=0.0` | true side view; `wing_y` is the root height (fraction of D), `wing_t` the visible root thickness (about 0.04) |
| `tipdev=Tip(...)` | measured fence, winglet, sharklet or split winglet: heights from the tip chord, x aft of the tip LE, `blend` for curved junctions, `cant` (head-on), `reach`; `wingtip="raked"` is a preset |
| `fin_x` | the fin's straight LE extended down to the crown; `fin_h` above the local crown; `fin_root` to the TE at the crown |
| `dorsal` / `dorsal_h` | fillet start ahead of `fin_x` (fraction of fin root) and the height where it meets the LE (fraction of fin_h) |
| `stab_x`, `stab_root` | at `z = stab_body` (half-width of the tail cone there, about 1 m on airliners) |
| `stab_dihedral` | real degrees (from head-on); `stab_y` the root height (fraction of D) |
| `doors` | **front edges**, with `door_w`, `door_y` (sill above the keel, fraction of D) and `door_h`; `floor_doors=True` puts sills on the floor and lets exits replace windows |
| `exits` | front edges of overwing exits; check the count per side against the manual |
| `win_from` / `win_to` | first window centre and just past the last one, with measured `win_pitch` (the E1 and E2 pitch differ) |
| `Engine("wing", z, dia, length, fwd, gc, core)` | `z` = fraction of the semispan from the body side; `length` = fan cowl / 0.8; `fwd` = share of the length ahead of the local LE; `core` = core cowl behind the fan nozzle (fraction of length) |
| `root_fairing` | (m ahead of `wing_x`, m behind, top fraction of D); `belly_fairing` = its bulge below the keel (m) |
| `gear_h` | keel above the ground; `nose_gear` / `main_gear` from the gear lines; `wheel_d` and `nose_wheel_d` from the tyre sizes; `track` |

If the aircraft has a feature the Spec can't express, add a field to `draw.py`. **Improvements
are for every type** (the user's choice). Give the field a default that is right for most aircraft,
by class where needed: jet/prop/light aircraft/helicopter, T-tail, high wing. See the resolvers next
to `Body`: `stab_dih`, `flap_tracks`, `root_fairing`, `belly_line` and `cowl_fn`. Measured values
then refine it per type. A type opts out only where the default is wrong for it. Wire the field
into every view it shows in. Such a change moves many types, so:
- check a sample of every class with before/after sheets
  (`sheet.py <codes> --old <base>`: airliners, regional jets, bizjets, turboprops, light aircraft);
- run `regress.py` without `--expect` and read the list of changed types;
- show the user before merging.

Keep a family pass (values only) separate from a defaults change (draw.py), so each can be judged
on its own.

## 4. Check against the references

- `render.py CODES` and look at all views.
- `overlay.py CODE side|top|front REF ...` for each view that has a reference. `--y0` is the
  keel row (side, head-on) or the centreline row (plan). On head-on views use the bottom of
  the fuselage circle, not the belly fairing. Iterate until outline, nose, windscreen, doors,
  exits, windows, fin, stabiliser, wingtip device, nacelle and gear line up.
- Compare the variants against each other: plugs, exit counts, wingtips and engines must
  differ where the aircraft do.

## 5. Prove nothing else moved

```
python3 scripts/regress.py --expect CODE1,CODE2,... --keep <scratch>/base
```

It must list only the family's codes as changed or added, and exit 0. If anything else
moved, a shared default or base spec changed: fix that, don't widen `--expect`. Then:
- run the tests: `python3 -m unittest discover -s tests -t .`;
- restart the web service: `sudo -n /usr/bin/systemctl restart adsflightlog-web`.

The art cache key follows the source, so no other step is needed.

## 6. Show the user, then wait

- Run `sheet.py CODES --out <scratch>/family --old <scratch>/base`; leave out `--old` for
  new types. Send the side sheet, one overlay and the plan/head-on sheet with SendUserFile.
- Summarise what was wrong or new, with numbers (exit counts, sweep, tail sizes and so on),
  the sources, and any caveats (variants without data, siblings left on their old spec).
- **Don't commit or merge until the user says so.** Work on a branch named after the family
  (`git checkout -b <family>-param-refine`). On approval:
  1. scan the diff for personal values (location, zones, Drive IDs, credentials);
  2. commit with a message that names the sources;
  3. fast-forward `main` and push;
  4. delete the branch and remove the base worktree.
- Update the memory note on the parametric refinement (families done, sources, gotchas).
