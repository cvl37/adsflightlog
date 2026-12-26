import json
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from adsflightlog import art
from adsflightlog.art import models


class ArtTest(unittest.TestCase):
    def test_every_drawing_renders_valid_svg(self):
        for item in art.catalogue():
            for view in art.VIEWS:
                body = art.svg(item["key"], view)
                self.assertIsNotNone(body, (item["key"], view))
                root = ET.fromstring(body)
                self.assertTrue(root.tag.endswith("svg"))
                self.assertNotIn("nan", root.get("viewBox"), (item["key"], view))

    def test_known_type_uses_its_own_drawing(self):
        self.assertEqual(art.key_for("B738", "L2J", "M"), "B738")
        self.assertEqual(art.key_for("a20n", "L2J", "M"), "A20N")

    def test_unknown_types_fall_back_by_description(self):
        self.assertEqual(art.key_for("ZZZZ", "L1P", "L"), "P28A")
        self.assertEqual(art.key_for("ZZZZ", "H2T", "L"), "A139")
        self.assertEqual(art.key_for("ZZZZ", "L2J", "H"), "_WIDE")
        self.assertEqual(art.key_for(None, None, None), "_JET")

    def test_cargo_airline_gets_freighter(self):
        self.assertEqual(art.key_for("B77L", "L2J", "H", "MPH"), "B77L-F")
        self.assertEqual(art.key_for("B77L", "L2J", "H", "KLM"), "B77L")
        self.assertEqual(art.key_for("C172", "L1P", "L", "MPH"), "C172")  # no freighter of a Cessna
        self.assertEqual(art.key_for("B748", "L4J", "H", "CPA"), "B748-F")  # Cathay's 747-8s are all freighters
        self.assertEqual(art.key_for("B748", "L4J", "H", "DLH"), "B748")
        self.assertEqual(art.spec("B748-F").name, "Boeing 747-8F")
        self.assertTrue(art.spec("B748-F").freighter)

    def test_special_angles_only_for_epic_and_up(self):
        self.assertEqual(art.view_for("484abc", "rare"), "side")
        self.assertEqual(art.view_for("484abc", "epic"), "front")
        self.assertEqual(art.view_for("484abc", "legendary"), "front")

    def test_classic_style_turns_art_off(self):
        d = art.annotate({"type": "B738", "hex": "484abc", "rarity": "common"}, "classic")
        self.assertIsNone(d["art_img"])
        d = art.annotate({"type": "B738", "hex": "484abc", "rarity": "common"}, "vector")
        self.assertTrue(d["art_img"].startswith("/art/B738/side.svg"))

    def test_variants_differ_where_the_aircraft_do(self):
        self.assertNotEqual(models.SPECS["B738"].wingtip, models.SPECS["B38M"].wingtip)
        self.assertGreater(models.SPECS["A20N"].engines[0].dia, models.SPECS["A320"].engines[0].dia)
        self.assertGreater(models.SPECS["B78X"].L, models.SPECS["B789"].L)

    def test_measured_types_are_recorded_explicitly(self):
        codes = [c for family in models.MEASURED.values() for c in family]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertLessEqual(set(codes) | set(models.DIMENSIONS_ONLY), set(models.SPECS))
        self.assertFalse(set(codes) & set(models.DIMENSIONS_ONLY))
        # Class defaults make every spec look measured; the record must not follow them.
        self.assertTrue(models.SPECS["GLID"].floor_doors)
        self.assertFalse(models.is_measured("GLID"))

    def test_parametric_types_look_the_same_in_the_traced_style(self):
        self.assertLessEqual(models.PARAMETRIC, {c for family in models.MEASURED.values() for c in family})
        for code in models.PARAMETRIC:
            self.assertEqual(models.SPECS[code].note, "")   # no "drawn from the ..." left
            for view in art.VIEWS:
                self.assertEqual(art.svg(code, view, "traced"), art.svg(code, view, "parametric"), (code, view))

    def test_families_script_uses_the_record(self):
        script = Path(__file__).parents[1] / ".claude/skills/refine-family/scripts/families.py"
        out = subprocess.run([sys.executable, str(script), "--all", "--json", "--db", "/nonexistent"],
                             check=True, capture_output=True, text=True).stdout
        refined = {m["code"] for fam in json.loads(out) for m in fam["members"] if m["refined"]}
        self.assertEqual(refined, {c for family in models.MEASURED.values() for c in family})


if __name__ == "__main__":
    unittest.main()
