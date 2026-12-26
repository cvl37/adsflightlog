import unittest
from pathlib import Path

from adsflightlog import corrections
from adsflightlog.db import connect


class Corrections(unittest.TestCase):
    def setUp(self):
        c = self.conn = connect(Path(":memory:"))
        c.executemany("INSERT INTO ref_types VALUES (?,?,?,?)", [
            ("KA26", "KAMOV Ka-26", "H2P", "L"), ("BE9L", "BEECH 90 King Air", "L2T", "L"), ("AS50", "Ecureuil", "H1T", "L"),
            ("A320", "AIRBUS A-320", "L2J", "M"), ("B763", "BOEING 767-300", "L2J", "H"), ("C150", "CESSNA 150", "L1P", "L"),
            ("C172", "CESSNA 172", "L1P", "L"), ("EC35", "H135", "H2T", "L")])
        self.n = 0

    def ref(self, hx, reg, typ, flags="00"):
        self.conn.execute("INSERT OR REPLACE INTO ref_aircraft VALUES (?,?,?,?,?)", (hx, reg, typ, flags, f"model {typ}"))

    def card(self, hx, reg, typ, cat=None, cs=None, alt=2000, mil=0, gs=100):
        self.n += 1
        self.conn.execute("""INSERT INTO airframes (hex, card_no, reg, type, model, military, category, last_callsign,
                             first_seen, last_seen, max_gs_kt) VALUES (?,?,?,?,?,?,?,?,0,0,?)""",
                          (hx, self.n, reg, typ, f"model {typ}", mil, cat, cs, gs))
        self.conn.execute("INSERT INTO sightings (hex, start, end, min_alt_ft, max_alt_ft) VALUES (?,0,1,?,?)", (hx, alt, alt))

    def get(self, hx):
        return tuple(self.conn.execute("SELECT reg, type, model FROM airframes WHERE hex=?", (hx,)).fetchone())

    def test_card_follows_a_changed_database_entry(self):
        self.card("a", "OE-XPE", "AS50")
        self.ref("a", "OE-INV", "A320")
        self.assertEqual(len(corrections.sync_cards(self.conn)), 1)
        self.assertEqual(self.get("a"), ("OE-INV", "A320", "model A320"))
        self.assertEqual(corrections.sync_cards(self.conn), [])

    def test_blank_reference_data_does_not_wipe_a_card(self):
        self.card("a", "PH-ABC", "C172")
        self.ref("a", None, None)
        self.assertEqual(corrections.sync_cards(self.conn), [])
        self.assertEqual(self.get("a")[:2], ("PH-ABC", "C172"))

    def test_correction_survives_the_next_import(self):
        self.card("a", "YR-CSA", "KA26")
        self.ref("a", "YR-CSA", "KA26")
        corrections.set_fix(self.conn, "A", typ="be9l")
        self.assertEqual(self.get("a"), ("YR-CSA", "BE9L", "BEECH 90 King Air"))
        self.conn.execute("DELETE FROM ref_aircraft")
        self.ref("a", "YR-CSA", "KA26")                       # weekly import brings the old entry back
        corrections.apply(self.conn)
        corrections.sync_cards(self.conn)
        self.assertEqual(self.get("a")[1], "BE9L")

    def test_correction_for_an_aircraft_the_database_lacks(self):
        self.card("a", None, None)
        corrections.set_fix(self.conn, "a", reg="PH-NEW", typ="C172")
        self.assertEqual(self.get("a")[:2], ("PH-NEW", "C172"))

    def test_unknown_type_code_is_refused(self):
        with self.assertRaises(ValueError):
            corrections.set_fix(self.conn, "a", typ="XXXX")

    def test_suspects(self):
        self.card("big", "OE-XPE", "AS50", cat="A3")
        self.card("high", "YR-CSA", "KA26", cat="A1", alt=24050)
        self.card("other", "G-BCVH", "C150", cs="PHCQA")
        self.card("heli", "PH-ABC", "C172", cat="A7")
        ok = [("k1", "PH-DEF", "C172", "A1", "PHDEF"), ("k2", "PH-HLP", "EC35", "A7", "LIFLN"), ("k3", "PH-AAA", "A320", "A3", "KLM12A"),
              ("k4", "PH-BBB", "B763", "A5", "MPH1"), ("k5", "PH-KFA", "C172", None, "KLM7923")]
        for hx, reg, typ, cat, cs in ok:
            self.card(hx, reg, typ, cat=cat, cs=cs, alt=2000, gs=1500)   # speeds from position glitches don't matter
        self.card("mil", "D-604", "C172", cs="DEPOT", mil=1)
        self.assertEqual(set(corrections.suspects(self.conn)), {"big", "high", "other", "heli"})
        corrections.set_fix(self.conn, "high", typ="BE9L")
        self.assertNotIn("high", corrections.suspects(self.conn))


if __name__ == "__main__":
    unittest.main()
