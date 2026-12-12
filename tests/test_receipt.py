"""Generate real local drafts, verify each receipt, and reject unexpected answers."""

import hashlib
import io
import json
import unittest
from datetime import datetime

from pypdf import PdfReader, PdfWriter

from agent.pipeline import ROOT, _verified_keys, prepare_form

DANA = {
    "owner_name": "Dana Ellis",
    "property_address": "100 Example Ave, Detroit, MI 48214",
    "parcel_id": "01000000-01",
}
EXPECTED = {
    "5737": {
        "Petitioner's Name",
        "Property Address of Principal Residence",
        "Principal Residence City",
        "Principal Residence State",
        "Principle Residence ZIP Code",
        "Property Parcel Identification Number",
    },
    "2368": {
        "Name",
        "Street Address",
        "Local Unit",
        "County",
        "Check Box2",
        "Property ID Number",
    },
}


class ReceiptTests(unittest.TestCase):
    def draft(self, number, fields=None):
        doc = prepare_form(number, DANA if fields is None else fields)
        path = ROOT / "outputs" / doc["filename"]
        self.addCleanup(path.unlink, missing_ok=True)
        self.assertEqual(path.read_bytes(), doc["data"])
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        return doc

    def test_both_forms_and_unique_receipts(self):
        for number, expected in EXPECTED.items():
            with self.subTest(number=number):
                doc = self.draft(number)
                receipt = doc["receipt"]
                self.assertNotEqual(
                    doc["filename"], self.draft(int(number))["filename"]
                )
                self.assertEqual(receipt["form"], number)
                self.assertEqual(receipt["filename"], doc["filename"])
                self.assertEqual(receipt["filled_count"], 6)
                self.assertEqual(set(receipt["filled_keys"]), expected)
                self.assertFalse(receipt["submitted"])
                self.assertIsNotNone(
                    datetime.fromisoformat(receipt["created_at"]).tzinfo
                )
                self.assertEqual(
                    receipt["sha256"], hashlib.sha256(doc["data"]).hexdigest()
                )
                self.assertTrue(doc["preview"].startswith(b"\x89PNG"))
                for value in DANA.values():
                    self.assertNotIn(value, json.dumps(receipt))

    def test_no_invented_owner(self):
        doc = self.draft("2368", {**DANA, "owner_name": None})
        self.assertEqual(doc["receipt"]["filled_count"], 5)
        self.assertNotIn("Name", doc["receipt"]["filled_keys"])

    def test_private_field_or_wrong_owner_rejected(self):
        for number, key in (
            ("5737", "Printed Name for certification"),
            ("2368", "SSN"),
        ):
            with self.subTest(number=number):
                data = self.draft(number)["data"]
                with self.assertRaises(ValueError):
                    _verified_keys(number, {**DANA, "owner_name": "Another Name"}, data)
                writer = PdfWriter(clone_from=PdfReader(io.BytesIO(data)))
                writer.update_page_form_field_values(
                    None, {key: "DRAFT"}, auto_regenerate=False
                )
                altered = io.BytesIO()
                writer.write(altered)
                with self.assertRaises(ValueError):
                    _verified_keys(number, DANA, altered.getvalue())

    def test_changed_page_rejected(self):
        data = self.draft("5737")["data"]
        writer = PdfWriter(clone_from=PdfReader(io.BytesIO(data)))
        writer.pages[-1].merge_page(writer.pages[0])
        altered = io.BytesIO()
        writer.write(altered)
        with self.assertRaisesRegex(ValueError, "signature"):
            _verified_keys("5737", DANA, altered.getvalue())
