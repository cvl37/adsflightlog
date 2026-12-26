"""Corrections to the aircraft database, and a check for entries that look wrong.

The community database behind ref_aircraft lags when an ICAO address or a registration is reused: an
easyJet A320 can still be listed as the light helicopter that had the address before. Two remedies:

* ``ref_fixes`` holds corrections (registration, type, model). They are applied after every import, so the
  weekly refresh doesn't undo them, and the card follows.
* ``suspects`` compares the listed type of every card with what the aircraft itself showed: the size
  category it transmits, the altitude it held, and a callsign that is another registration. It only
  reports; the review and lock commands in editions.py show the list.

    python3 -m adsflightlog.corrections list
    python3 -m adsflightlog.corrections set HEX [--reg X] [--type T] [--model M] [--note N]
    python3 -m adsflightlog.corrections remove HEX      # back to the database entry at the next import
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS ref_fixes (
    hex   TEXT PRIMARY KEY,
    reg   TEXT,               -- NULL = as in the database
    type  TEXT,
    model TEXT,
    note  TEXT,
    added REAL NOT NULL
) WITHOUT ROWID;
"""

# Held altitude (ft) no aircraft of the class reaches: helicopters, piston aircraft.
MAX_ALT_HELI, MAX_ALT_PISTON = 16_000, 27_000
# Countries whose aircraft use the bare registration as callsign (PH-CQA -> PHCQA): prefix, letters after it.
REG_CALLSIGN = re.compile(r"^(?:(?:PH|OO|OE|LX|HB|OY|SE|LN|OH|SP|OK|OM|YR|LZ|EI|EC|CS|ES|LY|YL|HA|SX|TC)[A-Z]{3}|[DFGI][A-Z]{4})$")


def apply(conn: sqlite3.Connection) -> int:
    """Put the corrections over the freshly imported reference data."""
    conn.executescript(SCHEMA)
    n = 0
    with conn:
        for hx, reg, typ, model in conn.execute("SELECT hex, reg, type, model FROM ref_fixes").fetchall():
            conn.execute("INSERT OR IGNORE INTO ref_aircraft (hex, flags) VALUES (?, '')", (hx,))
            n += conn.execute(
                """UPDATE ref_aircraft SET reg = COALESCE(?, reg), type = COALESCE(?, type),
                       model = COALESCE(?, model) WHERE hex = ?""", (reg, typ, model, hx)).rowcount
    return n


def sync_cards(conn: sqlite3.Connection) -> list[str]:
    """Let cards follow the reference data: fill blanks and take over changed registrations and types."""
    changed = []
    with conn:
        for hx, *old, reg, typ, model in conn.execute(
            """SELECT a.hex, a.reg, a.type, a.model, COALESCE(r.reg, a.reg), COALESCE(r.type, a.type),
                      CASE WHEN COALESCE(r.type, a.type) IS NOT a.type THEN COALESCE(r.model, a.model)
                           ELSE COALESCE(a.model, r.model) END
               FROM airframes a JOIN ref_aircraft r ON r.hex = a.hex""").fetchall():
            if old != [reg, typ, model]:
                conn.execute("UPDATE airframes SET reg=?, type=?, model=? WHERE hex=?", (reg, typ, model, hx))
                changed.append(f"{hx}: {old[0]} {old[1]} -> {reg} {typ}")
        conn.execute(
            """UPDATE airframes SET military = MAX(military, substr(r.flags,1,1)='1'),
                   interesting = MAX(interesting, substr(r.flags,2,1)='1')
               FROM ref_aircraft r WHERE r.hex = airframes.hex AND r.flags IS NOT NULL
                 AND (military < (substr(r.flags,1,1)='1') OR interesting < (substr(r.flags,2,1)='1'))""")
    return changed


def set_fix(conn: sqlite3.Connection, hx: str, reg: str | None = None, typ: str | None = None,
            model: str | None = None, note: str | None = None) -> list[str]:
    """Store a correction and apply it to the reference data and the card right away."""
    conn.executescript(SCHEMA)
    hx, typ = hx.lower(), typ.upper() if typ else None
    if typ and not model:
        row = conn.execute("SELECT name FROM ref_types WHERE type=?", (typ,)).fetchone()
        if not row:
            raise ValueError(f"unknown ICAO type code {typ}")
        model = row[0]
    with conn:
        conn.execute("INSERT OR REPLACE INTO ref_fixes VALUES (?,?,?,?,?,?)", (hx, reg, typ, model, note, time.time()))
    apply(conn)
    return sync_cards(conn)


def suspects(conn: sqlite3.Connection) -> dict[str, str]:
    """Cards whose listed aircraft doesn't match what was received: {hex: why}. Corrected ones are left out."""
    conn.executescript(SCHEMA)
    out = {}
    for hx, reg, typ, cat, cs, mil, desc, wtc, held in conn.execute(
        """SELECT a.hex, a.reg, a.type, a.category, a.last_callsign, a.military, t.desc, t.wtc,
                  (SELECT MAX(min_alt_ft) FROM sightings s WHERE s.hex = a.hex)
           FROM airframes a LEFT JOIN ref_types t ON t.type = a.type
           WHERE a.hex NOT IN (SELECT hex FROM ref_fixes)"""):
        desc, wtc, held = desc or "", wtc or "", held or 0
        if (wtc == "L" and cat in ("A3", "A4", "A5")) or (wtc == "M" and cat == "A5"):
            out[hx] = f"transmits size category {cat}, too large for a {typ}"
        elif cat == "A7" and desc and desc[0] not in "HGT":
            out[hx] = f"transmits as a helicopter, listed as {typ}"
        elif desc[:1] == "H" and held > MAX_ALT_HELI:
            out[hx] = f"flew at {held:,} ft, too high for a {typ}"
        elif desc[2:3] == "P" and held > MAX_ALT_PISTON:
            out[hx] = f"flew at {held:,} ft, too high for a {typ}"
        elif not mil and reg and cs and REG_CALLSIGN.match(cs) and cs != reg.replace("-", ""):
            out[hx] = f"callsign {cs} is another registration than {reg}"
    return out


def main() -> None:
    from . import config as cfgmod
    from .db import connect
    ap = argparse.ArgumentParser(description="Correct the aircraft database, and list entries that look wrong.")
    ap.add_argument("--config")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("set")
    p.add_argument("hex")
    for k in ("reg", "type", "model", "note"):
        p.add_argument(f"--{k}")
    sub.add_parser("remove").add_argument("hex")
    a = ap.parse_args()
    conn = connect(cfgmod.load(a.config).database)
    conn.executescript(SCHEMA)
    if a.cmd == "set":
        if not (a.reg or a.type or a.model):
            ap.error("give at least one of --reg, --type, --model")
        try:
            print("\n".join(set_fix(conn, a.hex, a.reg, a.type, a.model, a.note)) or "stored; no card changed")
        except ValueError as e:
            ap.error(str(e))
    elif a.cmd == "remove":
        with conn:
            n = conn.execute("DELETE FROM ref_fixes WHERE hex=?", (a.hex.lower(),)).rowcount
        print("removed; the database entry returns with: python3 -m adsflightlog.refdb --force" if n else "no such correction")
    else:
        for hx, reg, typ, note in conn.execute("SELECT hex, reg, type, note FROM ref_fixes ORDER BY added"):
            print(f"corrected  {hx} {reg or '-':8} {typ or '-':5} {note or ''}")
        for hx, why in suspects(conn).items():
            print(f"doubtful   {hx} {why}")


if __name__ == "__main__":
    main()
