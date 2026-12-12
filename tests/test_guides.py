"""Offline checks for homeowner guides and the fictional vision fixtures."""

import json
import re
from io import BytesIO
from unittest import TestCase

from PIL import Image
from pypdf import PdfReader

from agent.language import _GUIDE_PROTECT, explain_forms
from agent.research_detroit import DIRECTORY
from agent.take_home import build_sheet
from scripts.generate_sample_bill import NOTICES, ROOT


class FormGuides(TestCase):
    def test_english_guides_keep_order_and_do_not_share_edits(self):
        numbers = ["2368", "5737", "5739"]
        guides = explain_forms(numbers)
        self.assertEqual([g["number"] for g in guides], numbers)
        for guide in guides:
            self.assertIn(guide["number"], guide["title"])
            phone = "(313) 224-3035" if guide["number"] == "2368" else "(313) 628-0722"
            self.assertIn(phone, guide["note"])
            self.assertTrue(guide["steps"] and guide["bring"])
        guides[0]["steps"][0]["section"] = "changed locally"
        self.assertNotEqual(guides, explain_forms(numbers))

    def test_current_application_and_retired_affirmation(self):
        current, retired = explain_forms(["5737", "5739"])
        self.assertIn("affirmation", current["title"])
        self.assertIn("November 6, 2026", current["note"])
        self.assertIn("closed", current["note"])
        self.assertIn("Retired", retired["title"])
        self.assertIn("Michigan retired", retired["who_files_it"])
        for guide in (current, retired):
            self.assertIn("checklist still lists Form 5739", guide["note"])
            self.assertIn("Part 3 of Form 5737", guide["note"])
        self.assertIn("5737", retired["what_it_is"])

    def test_all_guide_numbers_are_protected_before_translation(self):
        text = json.dumps(explain_forms(["5737", "5739", "2368"]))
        protected = _GUIDE_PROTECT.findall(text)
        for fact in ("MCL 211.7u", "5737", "5739", "2368", "(313) 224-3035"):
            self.assertIn(fact, protected)
        self.assertNotRegex(_GUIDE_PROTECT.sub("", text), r"\d")

    def test_unknown_forms_and_languages_are_rejected(self):
        with self.assertRaises(ValueError):
            explain_forms(["0000"])
        with self.assertRaises(ValueError):
            explain_forms(["5737"], "unsupported")

    def test_helpline_and_printout_do_not_guess_a_phone_menu(self):
        contact = DIRECTORY["contacts"]["hope"]
        report = json.loads((ROOT / "proof/sample_action_log.json").read_text())
        document = build_sheet(report["bill"], report["plan"])
        page = PdfReader(BytesIO(document)).pages[0].extract_text()
        self.assertIn(contact["phone"], page)
        self.assertIn("5739", page)
        self.assertNotRegex(
            page + contact["note"], r"(?i)\b(?:option|press|dial)\s+(?:\d|three)\b"
        )

    def test_walkthrough_and_written_guide_match(self):
        html = (ROOT / "demo/index.html").read_text()
        guide = (ROOT / "USE_CASES.md").read_text()
        titles = re.findall(r"^  title:'([^']+)'", html, re.MULTILINE)
        self.assertEqual(len(titles), 13)
        self.assertEqual(titles, re.findall(r"^## \d+\. (.+)$", guide, re.MULTILINE))
        self.assertEqual(set(re.findall(r"\bfile:(\d+)", html)), set("12345678"))
        self.assertEqual(
            len(set(re.findall(r"\(assets/sample_[^)]+\.png\)", guide))), 8
        )


class SyntheticNotices(TestCase):
    def test_distinct_cases_and_no_camera_metadata(self):
        self.assertGreaterEqual(len(NOTICES), 5)
        self.assertEqual(len({n.parcel_id for n in NOTICES.values()}), len(NOTICES))
        self.assertTrue(any(n.parcel_id is None for n in NOTICES.values()))
        for filename in NOTICES:
            with (
                self.subTest(filename=filename),
                Image.open(ROOT / "assets" / filename) as photo,
            ):
                self.assertEqual(photo.format, "PNG")
                self.assertFalse(photo.getexif())
