"""Weighted rarity model: python3 -m unittest discover -s tests -t ."""

import time
import unittest
from pathlib import Path

from adsflightlog import fleet, history
from adsflightlog.db import connect
from adsflightlog.rarity import RarityModel, SPECIALS_SCHEMA

NOW = time.mktime((2026, 6, 30, 23, 0, 0, 0, 0, -1))


def day(n):
    return time.strftime("%Y-%m-%d", time.localtime(NOW - n * 86400))


class Rarity(unittest.TestCase):
    def setUp(self):
        c = self.conn = connect(Path(":memory:"))
        c.executescript(fleet.SCHEMA)
        c.executescript(SPECIALS_SCHEMA)
        c.executescript(history.SCHEMA)
        refs = []
        refs += [(f"a{i:05x}", None, "A320", "00", None) for i in range(2000)]   # common worldwide
        refs += [(f"b{i:05x}", None, "B772", "00", None) for i in range(400)]    # uncommon worldwide
        refs += [(f"c{i:05x}", None, "A343", "00", None) for i in range(100)]    # rare + retiring
        refs += [(f"d{i:05x}", None, "E3XX", "00", None) for i in range(50)]     # few worldwide
        c.executemany("INSERT INTO ref_aircraft VALUES (?,?,?,?,?)", refs)

    def card(self, hx, typ, op=None, **kw):
        return {"hex": hx, "type": typ, "operator": op, "desc": "L2J", **kw}

    def heard(self, hx, op, days):
        self.conn.executemany("INSERT OR REPLACE INTO spotted_days VALUES (?,?,?)",
                              [(day(d), hx, op) for d in days])

    def at_airport(self, rows, days):
        self.conn.executemany("INSERT OR REPLACE INTO airport_days VALUES (?,?,?)",
                              [(day(d), hx, op) for hx, op in rows for d in days])
        self.conn.executemany("INSERT OR REPLACE INTO airport_days_done VALUES (?,'EHAM',1,1,0)",
                              [(day(d),) for d in days])

    def local(self, card, **kw):
        """The local factor's score and its reason."""
        r = next(r for r in self.model(**kw).assess(card)[1] if r.startswith("Local ("))
        return float(r.rsplit("→ ", 1)[1].split("/")[0]), r

    def background(self, n_days=30):
        """Other traffic so every day in the window has data."""
        self.heard("a00100", "BGX", range(n_days))

    def model(self, **kw):
        return RarityModel(self.conn, NOW, **kw)

    def test_no_local_data_uses_worldwide(self):
        m = self.model()
        self.assertEqual(m.assess(self.card("a00001", "A320", "KLM"))[0], "common")

    def test_common_worldwide_but_never_here_is_not_common(self):
        self.background()
        self.heard("a00007", "XYZ", [2])
        self.assertEqual(self.model().assess(self.card("a00007", "A320", "XYZ"))[0], "uncommon")

    def test_rare_worldwide_but_daily_here_is_more_than_common(self):
        self.background()
        for d in range(30):
            self.heard(f"d{d % 4:05x}", "HOM", [d])
        self.assertEqual(self.model().assess(self.card("d00000", "E3XX", "HOM"))[0], "uncommon")

    def test_daily_widebody_is_common(self):
        self.background()
        for d in range(30):
            self.heard(f"b{d % 3:05x}", "AAL", [d])
        tier, reasons, _ = self.model().assess(self.card("b00000", "B772", "AAL"))
        self.assertEqual(tier, "common")
        self.assertTrue(any(r.startswith("Local (20%)") for r in reasons))

    def test_special_livery_rarely_seen_is_legendary_daily_is_epic(self):
        self.conn.execute("INSERT INTO specials VALUES ('b00009','PH-XXX','Orange Pride','note',1,'seed',0)")
        self.background()
        self.heard("b00009", "KLM", [5])
        self.assertEqual(self.model().assess(self.card("b00009", "B772", "KLM", reg="PH-XXX"))[0], "legendary")
        self.heard("b00009", "KLM", range(30))
        self.assertEqual(self.model().assess(self.card("b00009", "B772", "KLM", reg="PH-XXX"))[0], "epic")

    def test_retiring_type_scores_higher_worldwide(self):
        tier, reasons, _ = self.model().assess(self.card("c00001", "A343", "DLH"))
        self.assertEqual(tier, "rare")
        self.assertTrue(any("A340" in r and "3/4" in r for r in reasons))

    def test_learning_period(self):
        self.background(7)
        self.heard("a00007", "XYZ", [2])
        reasons = self.model().assess(self.card("a00007", "A320", "XYZ"))[1]
        self.assertTrue(any("still learning" in r for r in reasons))
        reasons = self.model(learn_days=6).assess(self.card("a00007", "A320", "XYZ"))[1]
        self.assertFalse(any("still learning" in r for r in reasons))

    def test_weights_are_normalised(self):
        m = self.model(weights={"special": 45, "worldwide": 35, "local": 20})
        self.assertAlmostEqual(sum(m.weights.values()), 1.0)

    def test_airport_history_counts_as_local(self):
        # Only Schiphol history (no receiver data): a daily American 777 is common.
        self.at_airport([("a00100", "BGX")], range(1, 31))
        self.at_airport([("b00000", "AAL")], range(1, 31))
        tier, reasons, _ = self.model().assess(self.card("b00000", "B772", "AAL"))
        self.assertEqual(tier, "common")
        self.assertFalse(any("still learning" in r for r in reasons))

    def test_traffic_that_never_uses_the_airport_is_judged_on_receiver_days(self):
        # A helicopter heard on all 29 receiver days, with 59 days of Schiphol history: routine.
        self.conn.execute("INSERT INTO ref_aircraft VALUES ('e00001', NULL, 'EC35', '00', NULL)")
        self.heard("e00001", None, range(29))
        self.at_airport([("a00100", "BGX")], range(1, 60))
        score, reason = self.local(self.card("e00001", "EC35"))
        self.assertEqual(score, 0.0, reason)
        self.assertIn("heard on 29 of 29 receiver days, at Schiphol on 0 of 59 days", reason)
        self.assertNotIn("still learning", reason)

    def test_higher_share_of_the_two_sources_counts(self):
        self.background(29)
        self.at_airport([("a00100", "BGX"), ("b00001", "AAL")], range(1, 60))   # daily at Schiphol
        self.heard("b00001", "AAL", [3])                                         # heard once here
        self.assertEqual(self.local(self.card("b00001", "B772", "AAL"))[0], 0.0)

    def test_airport_history_does_not_complete_learning_for_other_traffic(self):
        self.background(5)
        self.at_airport([("b00001", "AAL")], range(1, 60))
        self.heard("a00007", "XYZ", [2])
        self.assertIn("still learning", self.local(self.card("a00007", "A320", "XYZ"))[1])
        self.assertNotIn("still learning", self.local(self.card("b00001", "B772", "AAL"))[1])
        # the same type for another airline was not seen there
        self.assertIn("still learning", self.local(self.card("b00002", "B772", "UAL"))[1])

    def test_only_imported_airport_days_count(self):
        self.background(29)
        self.at_airport([("b00001", "AAL")], range(1, 30))
        self.conn.execute("DELETE FROM airport_days_done WHERE day < ?", (day(10),))
        self.assertIn("at Schiphol on 10 of 10 days", self.local(self.card("b00001", "B772", "AAL"))[1])

    def test_special_livery_uses_the_same_sources(self):
        self.conn.execute("INSERT INTO specials VALUES ('b00009','PH-XXX','Orange Pride','note',1,'seed',0)")
        card = self.card("b00009", "B772", "KLM", reg="PH-XXX")
        self.background(29)
        self.at_airport([("a00100", "BGX")], range(1, 60))
        self.heard("b00009", "KLM", range(29))
        self.assertEqual(self.local(card)[0], 0.0)              # daily here, never at Schiphol
        self.conn.execute("DELETE FROM spotted_days")
        self.background(5)
        self.assertIn("still learning", self.local(card)[1])    # Schiphol never saw it: receiver days only
        self.at_airport([("b00009", "KLM")], range(1, 60))
        score, reason = self.local(card)                        # daily at Schiphol
        self.assertEqual(score, 0.0)
        self.assertNotIn("still learning", reason)

    def test_today_counts_for_the_part_that_has_passed(self):
        self.background(11)                                     # ten full days and today, 23:00
        m = self.model()
        self.assertAlmostEqual(m.receiver.days, 10 + 23 / 24, places=2)
        self.assertEqual(m.receiver.n_days, 11)
        self.at_airport([("a00100", "BGX")], range(1, 11))
        self.assertEqual(self.model().airport.days, 10)

    def test_airport_rows_in_the_spotting_log_are_not_receiver_days(self):
        # Older versions copied Schiphol movements into spotted_days when the collector started.
        self.background(5)
        t0 = NOW - 4 * 86400
        self.conn.executemany("INSERT INTO spotted VALUES (?,?,?,NULL)", [("a00100", t0, NOW), ("b00001", t0, NOW)])
        self.at_airport([("b00001", "AAL"), ("b00002", "AAL")], range(1, 40))
        self.heard("b00001", "AAL", [2, 20, 25])                # day 2 heard here, the others copied
        self.heard("b00002", "AAL", [3, 30])                    # never heard here
        m = self.model()
        self.assertEqual(m.receiver.n_days, 5)
        self.assertEqual(m.receiver.combos[("AAL", "B772")], {day(2)})

    def test_backfill_leaves_airport_traffic_out(self):
        self.at_airport([("b00001", "AAL")], [20])
        noon = time.mktime(time.strptime(day(20), "%Y-%m-%d")) + 43200
        self.conn.execute("INSERT INTO spotted_ops VALUES ('b00001','AAL',?,?)", (noon, noon))
        self.conn.execute("INSERT INTO spotted_ops VALUES ('b00002','AAL',?,?)", (noon, noon))
        fleet.backfill_days(self.conn)
        self.assertEqual([r[0] for r in self.conn.execute("SELECT hex FROM spotted_days")], ["b00002"])

    def test_military_and_unknown_floor(self):
        m = self.model()
        self.assertEqual(m.assess(self.card("a00003", "A320", "GAF", military=1))[0], "rare")
        self.assertEqual(m.assess(self.card("ffffff", None))[0], "rare")
        self.assertEqual(m.assess(self.card("a00004", "A320", interesting=1))[0], "legendary")


if __name__ == "__main__":
    unittest.main()
