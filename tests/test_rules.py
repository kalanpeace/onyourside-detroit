"""Offline unit tests. Run with python -m unittest discover -s tests."""

import base64
from io import BytesIO
from pathlib import Path
from unittest import TestCase

from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError
from pypdf import PdfReader

from agent.address import FIELDS, _where
from agent.extract_bill import Bill, image_block, parse_json
from agent.pipeline import FORMS, parcel_bill, prepare_documents, prepare_form
from agent.strategize import Fields, screen

# Detroit's 2026 annual income limits, two rows only. The city prints one
# increment with a comma before the cents. Keep that regression case.
# https://detroitmi.gov/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope
LIMITS = """2026 HOMEOWNERS PROPERTY EXEMPTION
| 2 | $26,015.00 | $27,707.00 | $29,187.00 | $32,148.00 | $50,729.00 |
| 8 | $54,150.00 | $55,775.00 | $57,399.00 | $60,648.00 | $105,593.00 |
Above eight: $5,500.00 $5,665.00 $5,830.00 $6,160,00 $10,725.00"""
BILL = {"annual_tax_estimate": 2450, "solid_waste_fee": 250}


class Screening(TestCase):
    def test_current_hope_form_includes_the_affirmation(self):
        path = Path(__file__).resolve().parents[1] / "assets/form_5737_blank.pdf"
        first = PdfReader(path).pages[0].extract_text()
        self.assertIn("PART 3: AFFIRMATION OF OWNERSHIP, OCCUPANCY", first)
        self.assertIn("5737", FORMS)
        self.assertNotIn("5739", FORMS)
        with self.assertRaises(ValueError):
            prepare_form("5739", {})

    def test_skipping_financial_answers_never_assumes_zero_income(self):
        bill = {**BILL, "principal_residence_percent": 0, "delinquent_balance": 640}
        for owner, goal, route in (
            (False, "pre", "review"),
            (False, "pays", "review"),
            (False, "auto", "review"),
            (True, "auto", "pre"),
            (True, "pre", "pre"),
            (True, "pays", "pays"),
            (True, "review", "review"),
        ):
            for size, income in ((None, None), (2, None), (None, 0)):
                with self.subTest(owner=owner, goal=goal, size=size, income=income):
                    facts = screen(bill, size, income, owner, "", goal)
                    self.assertEqual(facts["route"], route)
                    self.assertFalse(facts["income_screened"])
                    self.assertEqual(facts["hope_exemption_tier"], "0%")
                    for key in (
                        "income_limit",
                        "tax_reduction",
                        "fee_reduction",
                        "estimated_annual_savings_dollars",
                    ):
                        self.assertIsNone(facts[key])
                    if route != "pre":
                        self.assertEqual(prepare_documents(facts), [])

    def test_zero_income_is_a_real_answer(self):
        facts = screen(BILL, 2, 0, True, LIMITS)
        self.assertTrue(facts["income_screened"])
        self.assertEqual(facts["hope_exemption_tier"], "100%")
        self.assertEqual(facts["estimated_annual_savings_dollars"], 2575)
        self.assertEqual(screen(BILL, None, None, True, "", "hope")["route"], "review")

    def test_optional_form_inputs_are_nullable_and_typed(self):
        values = {
            "owner_name": None,
            "property_address": None,
            "parcel_id": None,
            "household_size": None,
            "annual_income": None,
        }
        self.assertEqual(Fields.model_validate(values).model_dump(), values)
        with self.assertRaises(ValidationError):
            Fields.model_validate({**values, "annual_income": "unknown"})

    def test_each_limit_inclusive_then_one_cent_over(self):
        for cap, tier, above in (
            (26015, "100%", "75%"),
            (27707, "75%", "50%"),
            (29187, "50%", "25%"),
            (32148, "25%", "10%"),
            (50729, "10%", "0%"),
        ):
            with self.subTest(cap=cap):
                at = screen(BILL, 2, cap, True, LIMITS)
                over = screen(BILL, 2, cap + 0.01, True, LIMITS)
                self.assertEqual(at["hope_exemption_tier"], tier)
                self.assertEqual(at["income_limit"], cap)
                self.assertEqual(over["hope_exemption_tier"], above)
                self.assertEqual(at["special_condition"], tier == "10%")
                self.assertEqual(at["asset_limit"], 12000)

    def test_large_household_adds_each_person(self):
        self.assertEqual(screen(BILL, 9, 66808, True, LIMITS)["income_limit"], 66808)
        self.assertEqual(screen(BILL, 10, 65150, True, LIMITS)["income_limit"], 65150)

    def test_prior_debt_never_increases_annual_savings(self):
        for debt in (0, 640):
            facts = screen({**BILL, "delinquent_balance": debt}, 2, 24000, True, LIMITS)
            self.assertEqual(facts["estimated_annual_savings_dollars"], 2575)
            self.assertEqual(facts["fee_reduction"], 125)
            self.assertEqual(facts["prior_debt"], bool(debt))

    def test_no_annual_tax_estimate_from_a_winter_bill(self):
        facts = screen(
            {"winter_tax_due": 1180, "solid_waste_fee": 250}, 2, 24000, True, LIMITS
        )
        self.assertIsNone(facts["estimated_annual_savings_dollars"])

    def test_no_ownership_no_exemption(self):
        for owner in (None, False):
            facts = screen(BILL, 2, 24000, owner, LIMITS)
            self.assertEqual(facts["route"], "review")
            self.assertEqual(facts["estimated_annual_savings_dollars"], 0)
            self.assertEqual(facts["hope_exemption_tier"], "0%")

    def test_ambiguous_rules_stop_the_estimate(self):
        for text in (
            "",
            LIMITS.replace("2026", "2025"),
            LIMITS.replace("$29,187.00", ""),
        ):
            with self.assertRaises(ValueError):
                screen(BILL, 2, 24000, True, text)


class InputSafety(TestCase):
    def test_exact_address_and_civic_scope(self):
        self.assertEqual(
            _where("2 Woodward Avenue, Detroit, Michigan 48226"),
            _where("2 woodward ave. Detroit MI 48226"),
        )
        self.assertIn("'2 WOODWARD AVE'", _where("2 Woodward"))
        self.assertNotIn("taxpayer", FIELDS)
        for bad in (
            "2 Woodward, Windsor, ON",
            "2 WOODWARD%",
            "2 X' OR 1=1 --",
            "",
            None,
        ):
            self.assertIsNone(_where(bad))

    def test_assessed_value_is_never_a_bill(self):
        bill = parcel_bill(
            {
                "property_address": "2 Woodward Ave, Detroit, MI 48226",
                "parcel_id": "01004068-85",
                "assessed_value": 0,
                "taxable_value": 0,
            }
        )
        self.assertEqual(bill["parcel_id"], "01004068-85")
        for key in (
            "annual_tax_estimate",
            "due_date",
            "owner_name",
            "delinquent_balance",
        ):
            self.assertIsNone(bill[key])

    def test_strict_structured_document(self):
        empty = Bill(**dict.fromkeys(Bill.model_fields))
        payload = empty.model_dump_json()
        self.assertEqual(
            parse_json(f"```json\n{payload}\n```", Bill), empty.model_dump()
        )
        for bad in (
            "{",
            "{}",
            payload[:-1] + ',"unknown":1}',
            payload.replace("null", "NaN"),
        ):
            with self.assertRaises(ValidationError):
                parse_json(bad, Bill)

    def test_image_inputs(self):
        photo = Path(__file__).resolve().parents[1] / "assets/sample_detroit_bill.png"
        block = image_block(photo.read_bytes())["source"]
        self.assertEqual(block["media_type"], "image/jpeg")
        with Image.open(BytesIO(base64.b64decode(block["data"]))) as converted:
            self.assertEqual(converted.format, "JPEG")
            self.assertLessEqual(converted.width, 1850)
            self.assertLessEqual(converted.height, 2000)
        with self.assertRaises(UnidentifiedImageError):
            image_block(b"not an image")
