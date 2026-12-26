# ADS Flight Log

Collect the aircraft that fly over your ADS-B receiver as trading cards.

A collector polls `readsb`'s `aircraft.json`. Every aircraft that comes within
**your configured radius** becomes a card in your binder. A small web UI then
shows the collection with rarity tiers, foil cards, badges, a type dex, an
airline list and a live "in range now" view.

Only the Python standard library is used. It needs Python 3.11 or newer, plus
readsb (or dump1090-fa) for live data and tar1090 for the offline aircraft
database.

## Setup

```bash
cp config.example.toml config.toml   # then edit location + radius
./install.sh                         # installs and starts both systemd services
```

`install.sh` creates `config.toml` for you if it doesn't exist. It fills in the
receiver location from `/run/readsb/receiver.json`. `config.toml` is git-ignored,
so your location stays out of the repo.

To run without systemd:

```bash
python3 -m adsflightlog.collector config.toml
python3 -m adsflightlog.web config.toml      # http://<pi>:8642/
```

## What counts as a catch

All of these settings live in `config.toml`. You define one or more **catch zones**. An aircraft counts as a catch if it is inside *any* zone. If it is inside several zones at once, it still counts once, and all zones count equally.

```toml
# Everything within 25 km, any altitude
[[collect.zone]]
name = "overhead"
max_distance_km = 25.0

# A "pizza slice": 40 km, from south-east (135°) clockwise to south-west (225°), below 10,000 ft
[[collect.zone]]
name = "southern approach"
max_distance_km = 40.0
bearing_from = 135
bearing_to = 225
max_altitude_ft = 10000
```

| Setting | Meaning |
|---|---|
| `receiver.lat` / `receiver.lon` | Where distances and bearings are measured from. If left out, it is read from readsb's `receiver.json`. |
| `zone.max_distance_km` | Radius of the zone. |
| `zone.bearing_from` / `bearing_to` | Optional sector, in true degrees, measured clockwise from `bearing_from` to `bearing_to`. For example, `330` → `30` is a slice across north. |
| `zone.max_altitude_ft` | Optional ceiling. An aircraft counts only if it is strictly below this altitude. If its altitude is unknown, it doesn't count in this zone. |
| `collect.max_position_age_s` | Stale positions are ignored. |
| `collect.sighting_gap_min` | A gap this long starts a new "sighting" of a known airframe. |

Changes to the zones apply from then on. Cards you already collected stay in your binder.

Run the zone geometry tests with `python3 -m unittest discover -s tests -t .`.

## Operators

A card's operator normally comes from the callsign's ICAO airline prefix (`KLM1234` → KLM). Military and state aircraft often fly under mission callsigns instead (for example `OSY` for Open Skies Treaty flights), so for aircraft flagged military:

1. The country is looked up from the aircraft's 24-bit address block, using tar1090's ICAO allocation table.
2. A callsign operator is only accepted if it is that same country's military, so a German Army callsign on a German airframe stays "German Army".
3. Otherwise the country's main air arm is used (`DEFAULT_MIL` in `adsflightlog/operators.py`). If none is known, the card shows "\<country\> military".

Mission callsigns (`MISSION_CALLSIGNS`) are never used as an operator, for any aircraft.

### Home airline: one airline per airframe

Aircraft often fly another airline's flight numbers: KLM Cityhopper jets as `KLM…`, or wet-leases such as HOP's F-HBLJ on KLM flights. A civil airframe's card and fleet page use the airline it **belongs to**, not the callsign (`adsflightlog/home.py`), decided in this order:

1. **hexdb.io** ([hexdb.io](https://hexdb.io), free, no key): its registered operator code (`OperatorFlagCode`), e.g. YR-ABA → Carpatair. The collector looks airframes up in the background, one every 2 s, caught cards first. Answers are cached in `ref_owner` and re-checked after 90 days. An answer is ignored once the aircraft has been re-registered.
2. **OpenSky** operator (`ref_fleet`, see below), if that airline was heard flying in the last 180 days (the export still lists defunct airlines).
3. Otherwise a guess from the callsigns it was heard under:
   - an airline from the country of registration (the 24-bit address block) wins;
   - when there are several, the smaller fleet wins (the regional flying for the mainline brand);
   - a foreign airframe flying for several airlines is a **wet-lease**: it counts for no fleet, and the card shows "Wet-lease for …".

Manual corrections win over all of this: `INSERT INTO home_overrides VALUES ('<hex>', '<ICAO>')`. Home airlines are recomputed at collector start, every 6 hours, as lookups come in, and after a history import. The card's detail view shows "Flies for" when the callsign airline differs.

## Airport history (OpenSky)

`python3 -m adsflightlog.history` imports every arrival and departure at an airport (default Schiphol, `EHAM`) for the last `history_days` (default 60), with aircraft address and callsign, from the [OpenSky Network](https://opensky-network.org).

- **What it's for:** "local regularity" in the rarity score uses it together with what your receiver hears. For airlines and types that use the airport, rarity reflects real traffic from day one, instead of after weeks of listening. Traffic that doesn't use it is judged on your receiver's days alone.
- **Setup:** it needs a free OpenSky account with an **API client**; put its credentials under `[opensky]` in `config.toml`.
- **Cost:** each one-day query costs 30 of the 4,000 daily API credits, so the initial 60 days fit in one run.
- **Resuming:** the import resumes where it left off. `--refresh 14` re-imports the last 14 days. A twice-monthly cron run of that keeps it reasonably current without spending many credits.
- **Storage:** data goes into `airport_days` (one row per aircraft per day), kept for 120 days.

## Binder pages: fleets, manufacturers and types

Besides the **All cards** view, the binder has pages per **airline/operator**, **manufacturer** and **aircraft type**. You only get pages you hold at least one card for. Each page shows your cards plus an **empty sleeve** for every airframe you could still catch, with a progress bar.

Where the empty sleeves come from:

- **Spotting log (your receiver).** Every aircraft the receiver hears is logged, at any distance and not just in your zones, along with every airline callsign it flies under (`spotted`, `spotted_ops`). Writes are batched every 5 minutes.
  - An airframe whose home airline is KLM (see [Home airline](#home-airline-one-airline-per-airframe)) and that was heard in the last 180 days is a **confirmed** member of KLM's fleet.
  - Manufacturer and type pages show airframes your receiver has heard but you haven't caught yet.
- **OpenSky seed list.** The OpenSky Network aircraft database (crowdsourced, "as is") lists an operator for about 50k airframes, but its last full export is older (currently August 2025). It is imported once and re-checked monthly (`ref_fleet`). Two kinds of entries are dropped:
  - airframes re-registered since the export;
  - airframes whose home airline was decided otherwise (hexdb.io, or heard flying).
  Of the rest, entries of a type the airline is known to fly show as "not yet heard". Others are **unconfirmed**: hidden by default, because they're often retired aircraft.
- **Hiding.** If a sleeve is wrong (e.g. an aircraft that has left the fleet), hide it with its × button.

Airfleets.net and Planespotters.net were considered, but they don't permit automated access, so they aren't used.

## Editions

Rarities are **provisional** until you lock them in. Until then they keep recalculating as traffic patterns are learned, and the binder shows a note saying so.

```
python3 -m adsflightlog.editions review   # rarity per card, with reasons
python3 -m adsflightlog.editions lock     # freeze every card as edition 1
python3 -m adsflightlog.editions status
```

After lock-in, the web server checks **once a week** (`check_days` under `[editions]`) and issues a **new edition** of a card when:
- a special livery is added, removed or changed. A change you make on a card applies right away; anything else applies at the next weekly check;
- the aircraft is re-registered (at the next check);
- its rarity tier changes and is still changed at the next check, at least `stable_days` (default 7) later. In practice that's two weekly checks in a row.

What happens to the editions:
- **The previous edition is retired.** It keeps its frozen rarity, reasons and special-livery flags, gets a RETIRED stamp, and stays in the collection with its points.
- **The new edition gets its own card number.** Both show the aircraft's live sighting statistics.
- **New catches after lock-in** get edition 1 immediately.
- **Built-in liveries you remove stay removed.** A special livery from `specials.json` that you remove (for example after a respray) is not re-added.

## Flight paths

Each sighting stores the aircraft's flight path as raw positions, not images. The path covers the time before it entered your catch zones, every position while inside them, and the time after it left. You set how much in `config.toml`:

```toml
[tracks]
before_min = 30     # or "all" for everything the receiver saw
after_min = 30
```

- **How it works:** the collector already reads every aircraft's position each poll. It keeps a short, thinned-out trail per aircraft in memory and saves it only when the aircraft is caught.
- **Resolution:**
  - Inside a zone, every poll is kept (5 s).
  - Outside a zone, a point is kept every 30 s, on a turn of 10° or more, or on an altitude change of 500 ft or more.
- **Storage:** one zlib-compressed blob per sighting (`sighting_tracks` table). An hour of flight is typically 2 to 4 KB.
- **On the card:** the back of each card shows the path on a map, with the in-zone part highlighted.
- **Raw data:**
  - `/api/sighting/<id>/track` returns JSON points `[epoch_s, lat, lon, alt_ft, in_zone]`.
  - `/api/sighting/<id>/track.geojson` returns a GeoJSON LineString, with per-vertex times, altitudes and in-zone flags in its properties.
- **Limits:** "all" means what *your* receiver heard: it begins when the aircraft first came into reception range, or when the collector last restarted. In-memory history is capped at 3 h before a catch and 6 h per track.

## Cards

- **One card per airframe** (ICAO hex), numbered in the order you caught them. Each card carries the series year of its first catch.
- **Rarity tiers**, from Common to Legendary, come from a **weighted score**. Each card lists the breakdown on its back. The rules are in `adsflightlog/rarity.py`. Three factors each score 0 (ordinary) to 4 (exceptional):

  | Factor | Default weight | Scores |
  |---|---|---|
  | Special livery | 45% | 4 one of a kind, 3 special but shared, 0 none |
  | Worldwide numbers | 35% | registered airframes of the type: thousands 0 … a handful 4. Retiring or out-of-production types (`SUNSET`) score +1. |
  | Local regularity | 20% | on what share of days this airline + type is seen: daily 0 … (almost) never 4. Your receiver and Schiphol (OpenSky history) are each measured over their own days with data, and the higher share counts. For a special livery it's that one aircraft. |

  - The weighted score maps to a tier: common below 0.6, uncommon below 1.25, rare below 1.9, epic below 2.6, legendary from 2.6 up.
  - Local regularity builds up over `learn_days` (default 28) of **receiver** data. Until then it's blended with an estimate: having heard several airframes of the type already counts as routine. Imported Schiphol days count towards those `learn_days` only for airline + type combinations (or special liveries) actually seen there.
  - Minimum tiers: military and unidentified aircraft are at least rare. Aircraft flagged "interesting", and types with only a handful built, are legendary.
  - Weights and learning period are set under `[rarity]` in `config.toml`.
- **Special liveries:**
  - seeded from `adsflightlog/specials.json` (e.g. PH-BVA *Orange Pride*);
  - add your own on the back of a card under "Mark as special livery". They're stored locally, in the `specials` table.
- **Badges**:
  - `first of type`: your first airframe of that type.
  - `new`: caught in the last 24 h.
  - `low pass`: under 2 km away and below 3,000 ft.
  - `squawk …`: an emergency was seen.
  - `military`.
  - `regular`: 10+ sightings.
  - `special livery`, `one of a kind`, `retiring`.
- **Points and collector level**: each card is worth points by rarity, and levels need progressively more points.
- **Card back** (click a card): full details and sighting history.

Card rules live in `adsflightlog/cards.py`.

## Backups

`python3 -m adsflightlog.backup` uploads a daily archive (`adsflightlog-YYYY-MM-DD.tar.gz`) to any [rclone](https://rclone.org) remote and keeps the last `keep_days`. The archive holds a consistent database snapshot, safe to take while the collector runs, plus your `config.toml`. Reference tables are left out because they re-import automatically. Configure it under `[backup]` in `config.toml`, and schedule it, e.g. with cron:

```
30 3 * * * cd ~/adsflightlog && python3 -m adsflightlog.backup > data/backup-last-run.log 2>&1
```

**To restore:**
1. Stop both services.
2. Extract the archive.
3. Put `adsflightlog.db` in `data/` and `config.toml` in the repo root.
4. Start the services again. Reference data downloads and imports itself.

## Data

The SQLite database is at `data/adsflightlog.db` (git-ignored). It has three kinds of tables:

- `airframes`: the cards.
- `sightings`: each visit inside the radius.
- `ref_*`: reference data. Registrations and types come from the latest
  [tar1090-db](https://github.com/wiedehopf/tar1090-db) (Mictronics) release.
  It is downloaded to `data/aircraft.csv.gz` and refreshed weekly, because
  tar1090's bundled copy goes stale. Type and airline names come from tar1090's
  local files. Whenever the data updates, cards caught as "unidentified" are
  filled in. To force a refresh, run `python3 -m adsflightlog.refdb --force`.

### Wrong or outdated aircraft data

The aircraft database is kept by volunteers and lags when a registration or ICAO address is reused: an easyJet A320 can still be listed as the helicopter that had the address before.

- **Cards follow the database.** When it changes an airframe's registration or type, the card changes too at the next refresh. After lock-in, a new registration gives a new edition.
- **Your corrections win**, and survive the weekly refresh:

  ```
  python3 -m adsflightlog.corrections set 4a0e61 --type BE9L --note "registration reused"
  python3 -m adsflightlog.corrections list
  python3 -m adsflightlog.corrections remove 4a0e61
  ```
- **Doubtful entries are flagged.** Each card's type is compared with what the aircraft showed: the size category it transmits, the altitude it held, and whether its callsign is another registration. Doubtful cards are listed by `corrections list` and `editions review`, and the card back says why. `editions lock` refuses while there are any (`--anyway` overrides). The check can't spot a wrong type of similar size.

## Card art

Every card shows a flat vector drawing of its exact type and variant, in an
all-white livery so it never clashes with the airline on the card. The
drawings are generated on demand from real dimensions in
`adsflightlog/art/models.py` by `adsflightlog/art/draw.py`; there is no build
step.

- Card face: side profile. Epic and legendary cards get the head-on view.
  The card back shows the plan view. (A belly view exists in the gallery but
  isn't used on cards.)
- Types without their own drawing fall back to a generic one by ICAO
  description (e.g. `L1P` single piston, `H2T` twin-turbine helicopter).
- Widebodies of cargo airlines are drawn as freighters (no cabin windows).
- `/art.html` is a gallery of every drawing in all four views.
- Traced types (fighters, military transports, some helicopters) and their
  reference drawings are credited in `adsflightlog/art/traced/CREDITS.md`.
- Three art styles, switched on the **Settings** tab (stored in the database;
  `art` under `[web]` in `config.toml` is only the default): *generic* (the
  original class silhouettes), *parametric* and *traced*. A detailed style falls
  back one level for any type or view it has no drawing for. Types measured from
  planning manuals (`MEASURED` in `models.py`) use the measured drawing in the
  *traced* style as well where it is at least as accurate (`PARAMETRIC`); their
  older outlines are kept in `art/traced/`.
