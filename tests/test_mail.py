"""Offline checks of Detroit mail validation, fixtures and filing-channel evidence."""

from unittest import TestCase

from PIL import Image
from pypdf import PdfReader

from agent.mail import MailReading, check_reading, confirmed_fields
from agent.pipeline import FORMS
from agent.research_detroit import DIRECTORY, filing_checks, official_url
from scripts.generate_sample_bill import NOTICES, ROOT

DANA = NOTICES["sample_pre_bill.png"]


def reading(**changes):
    """Data printed on the fictional mailing slip, for the pure validation function."""
    item = MailReading(
        kind="2368",
        location="detroit",
        summary="Principal Residence Exemption (PRE) Affidavit",
        instructions=["Please review Michigan Form 2368."],
        action_date=None,
        owner_name=DANA.owner_name,
        property_address=DANA.property_address,
        parcel_id=DANA.parcel_id,
    )
    return {**item.model_dump(), **changes}


class MailValidation(TestCase):
    def test_fictional_mail_has_no_camera_metadata_and_uses_blank_current_form(self):
        with Image.open(ROOT / "assets/sample_mail.png") as photo:
            self.assertEqual(photo.format, "PNG")
            self.assertFalse(photo.getexif())
            photo.load()
        fields = PdfReader(ROOT / "assets/form_2368_blank.pdf").get_fields()
        for key in ("Name", "Property ID Number", "Date", "SSN", "SSN1"):
            self.assertFalse(fields[key].get("/V"))
        self.assertTrue({"5737", "2368"} <= FORMS.keys())
        self.assertNotIn("5739", FORMS)

    def test_blank_templates_cannot_supply_owner_details(self):
        for number in ("2368", "5737"):
            blank = check_reading(reading(kind=number, location="blank_michigan_form"))
            for field in ("owner_name", "property_address", "parcel_id"):
                self.assertIsNone(blank[field])

    def test_only_supported_locations_and_types(self):
        self.assertEqual(check_reading(reading())["parcel_id"], "01000000-01")
        for item in (
            reading(kind="unrelated"),
            reading(kind="unreadable"),
            reading(location="other"),
            reading(location="unclear"),
            reading(kind="bill", location="blank_michigan_form"),
        ):
            with self.assertRaises(ValueError):
                check_reading(item)

    def test_invalid_deadline_or_untrusted_contacts_cannot_be_repeated(self):
        self.assertIsNone(
            check_reading(reading(action_date="2026-02-30"))["action_date"]
        )
        for contact in (
            "demo@example.org",
            "https://example.org",
            "(313) 555-0100",
            "000-00-0000",
        ):
            for where in ({"summary": contact}, {"instructions": [contact]}):
                with self.assertRaises(ValueError):
                    check_reading(reading(**where))

    def test_confirmation_keeps_leading_zeroes_and_rejects_non_detroit_or_sensitive_values(
        self,
    ):
        draft = confirmed_fields(
            "  Dana  Ellis ", DANA.property_address, " 01000000-01 "
        )
        self.assertEqual(draft["owner_name"], DANA.owner_name)
        self.assertEqual(draft["parcel_id"], DANA.parcel_id)
        for field, bad in (
            ("owner_name", "demo@example.org"),
            ("property_address", "100 Example Ave, Flint, MI"),
            ("parcel_id", "000-00-0000"),
            ("parcel_id", ""),
            ("parcel_id", "ABCDEF"),
        ):
            values = {**draft, field: bad}
            with self.assertRaises(ValueError):
                confirmed_fields(
                    *[
                        values[k]
                        for k in ("owner_name", "property_address", "parcel_id")
                    ]
                )


class FilingChannels(TestCase):
    def test_official_page_and_contact_must_correspond_to_the_filing_method(self):
        routes = DIRECTORY["filing"]
        self.assertFalse(any(c["email"] for c in filing_checks({}).values()))
        evidence = {
            "pre": "Principal Residence Exemption electronically via email",
            "pays": "Apply for a payment plan",
            "hope": "An application can also be mailed to you",
        }
        for topic, wording in evidence.items():
            route = routes[topic]
            page, contact = route["url"], route["email_url"]
            self.assertTrue(official_url(page) and official_url(contact))
            # Minimal evidence fragments only. No network calls or simulated API clients.
            address = route["email"]
            self.assertFalse(
                filing_checks({page: address, contact: address})[topic]["email"]
            )
            self.assertFalse(
                filing_checks({page: wording, "https://example.org": address})[topic][
                    "email"
                ]
            )
            docs = {page: wording}
            docs[contact] = docs.get(contact, "") + " " + wording + " " + address
            self.assertTrue(filing_checks(docs)[topic]["email"])
            self.assertFalse(filing_checks(docs)["review"]["email"])


class PhotoPreview(TestCase):
    def test_bad_upload_is_a_recoverable_input_error(self):
        from agent.mail import photo_preview

        with self.assertRaisesRegex(ValueError, "picture"):
            photo_preview(b"not an image")

    def test_email_must_match_the_whole_address(self):
        route = DIRECTORY["filing"]["pre"]
        docs = {
            route["url"]: "Principal Residence Exemption electronically via email",
            route["email_url"]: "wrong" + route["email"],
        }
        self.assertFalse(filing_checks(docs)["pre"]["email"])
