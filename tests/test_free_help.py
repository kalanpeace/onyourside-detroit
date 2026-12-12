"""Exercise the boundaries of the live directory without calling external services."""

import unittest

from agent.free_help import HELPLINE, PAGES, _candidates, _verified
from agent.help_distance import _miles, _positions, local_first
from agent.research_detroit import official_url


class HelpTests(unittest.TestCase):
    def test_public_sources_only(self):
        self.assertTrue(all(official_url(url) for url in PAGES))
        self.assertEqual(
            _candidates({"https://detroitmi.gov.example/": "Housing resources"}), []
        )

    def test_missing_phone_does_not_create_a_card(self):
        self.assertEqual(
            _candidates({HELPLINE: "Detroit Housing Resource HelpLine"}), []
        )

    def test_unsupported_office_and_category_rejected(self):
        row = {
            "name": "A",
            "phone": "1",
            "url": HELPLINE,
            "evidence": {"housing": HELPLINE},
        }
        picks = [
            {"record": n, "service": service}
            for n, service in ((0, "legal"), (-1, "housing"), (1, "housing"))
        ]
        self.assertEqual(_verified([row], picks), [])
        row["evidence"]["housing"] = "http://detroitmi.gov"
        self.assertEqual(_verified([row], [{"record": 0, "service": "housing"}]), [])

    def test_dedup_on_both_name_and_phone(self):
        row = {
            "name": "A",
            "phone": "1",
            "url": HELPLINE,
            "evidence": {"housing": HELPLINE},
        }
        choices = [row, {**row, "name": "B"}, {**row, "name": "A.", "phone": "2"}]
        result = _verified(
            choices, [{"record": i, "service": "housing"} for i in range(3)]
        )
        self.assertEqual(len(result), 1)

    def test_invalid_map_record_does_not_erase_valid_positions(self):
        good = {
            "attributes": {"zip_code": "48216"},
            "centroid": {"x": -83.1, "y": 42.3},
        }
        bad = {"attributes": {"zip_code": "48202"}, "centroid": {"x": None, "y": 42.3}}
        self.assertEqual(_positions([good, None, bad, {}]), {"48216": (42.3, -83.1)})

    def test_skip_non_detroit_or_unusable_points(self):
        outside = {"attributes": {"zip_code": "48216"}, "centroid": {"x": 0, "y": 0}}
        not_served = {
            "attributes": {"zip_code": "48201", "has_deliverable_bldg_detroit": False},
            "centroid": {"x": -83.1, "y": 42.3},
        }
        self.assertEqual(_positions([outside, not_served]), {})

    def test_straight_line_miles(self):
        self.assertAlmostEqual(_miles((0, 0), (0, 1)), 69.1, places=1)
        self.assertEqual(_miles((42, -83), (42, -83)), 0)

    def test_sort_preserves_original_and_phone_contacts(self):
        rows = [{"address": ""}, {"address": "A"}, {"address": "B"}]
        geo = {
            "areas": {"48216": (42, -83)},
            "offices": {"A": ("48216", (42.2, -83)), "B": ("48216", (42.01, -83))},
        }
        near = local_first(rows, "48216", geo)
        self.assertEqual([x["address"] for x in near], ["B", "A", ""])
        self.assertIsNone(near[-1]["distance"])
        self.assertTrue(near[0]["conflict"])
        for value in ("99999", ""):
            restored = local_first(rows, value, geo)
            self.assertEqual([x["address"] for x in restored], ["", "A", "B"])
            self.assertTrue(all(x["distance"] is None for x in restored))
        self.assertNotIn("distance", rows[0])

    def test_no_map_does_not_invent_distance(self):
        rows = [{"address": ""}, {"address": "48216"}]
        near = local_first(rows, "48216", {"areas": {}, "offices": {}})
        self.assertEqual(near[0]["address"], "48216")
        self.assertIsNone(near[0]["distance"])
