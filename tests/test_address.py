"""Offline address checks. No parcel requests or homeowner data."""

from unittest import TestCase

from agent.address import FIELDS, _suggestion_parts, address_prefix, suggest_homes


class AddressTests(TestCase):
    def test_house_numbers_first_letters_and_units(self):
        for typed, normalized in (
            ("199", "199"),
            ("19922 ", "19922"),
            ("999999", "999999"),
            (" 2247   g", "2247 G"),
            ("2247 gl", "2247 GL"),
            ("2247 Or", "2247 OR"),
            ("2247 Gladstone St", "2247 GLADSTONE"),
            ("6533 E", "6533 E"),
            ("6533 East Jefferson Ave #100", "6533 E JEFFERSON 100"),
            ("2 Woodward Avenue", "2 WOODWARD"),
            ("123 W 7 Mile Rd", "123 W 7 MILE"),
            ("123 W Chicago", "123 W CHICAGO"),
        ):
            with self.subTest(typed=typed):
                self.assertEqual(address_prefix(typed), normalized)

    def test_zip_is_preserved_separately(self):
        self.assertEqual(
            _suggestion_parts("2247 Gladstone St., Detroit, MI 48206"),
            ("2247 GLADSTONE", "48206"),
        )
        for private in ("owner", "taxpayer", "email", "phone", "mailing"):
            self.assertNotIn(private, FIELDS)

    def test_no_query_for_unrelated_or_private_text(self):
        for text in (
            None,
            "",
            "1",
            "12",
            "1234567",
            "1" * 141,
            "I lost my property tax bill",
            "19922 I owe back taxes",
            "2026 HOPE deadline",
            "3 people in my home",
            "2247 G' OR 1=1 --",
            "2247 G%",
            "2247 G_",
            "2247 G UNION SELECT",
            "2247 G; DROP TABLE",
            "19922.00",
            "$19,922",
            "19922 USD",
            "19922 dollars",
            "313 555 0100",
            "2247 Gladstone 3135550100",
            "313-555-0100",
            "313.555.0100",
            "19922 me@example.org",
            "2247 Gladstone St, Toledo, OH",
            "2247 Gladstone St Flint MI",
            "2247 Gladstone, Detroit, MI 48101",
            "لم أجد فاتورتي",
            "19922 東京",
            "১৯৯২২",
            "19922 ¿Qué debo?",
        ):
            with self.subTest(text=text):
                self.assertIsNone(address_prefix(text))
                self.assertEqual(suggest_homes(text), [])
