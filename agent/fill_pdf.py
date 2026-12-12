"""Draft editable Michigan Treasury forms with a detachable, local-only review guide."""

import hashlib
import re
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
# Treasury revisions, pinned against identical copies from multiple Michigan municipalities.
FORMS = {
    "5737": (
        "10-25",
        4,
        "642e3df7f442064242f212d041134828d10d5caefe3a1e8fa106e65b64603a3e",
        "https://www.michigan.gov/treasury/-/media/Project/Websites/taxes/Forms/Property-Tax/5737.pdf?hash=5A954E0F8DE1236D3D84EDDD9083C75A&rev=6e600fa7e82e476baa4726519614291d",
        "https://muskegontwpmi.gov/wp-content/uploads/2026/03/5737.pdf",
    ),
    "2368": (
        "07-22",
        2,
        "52676a16d8f513812a391e54e0f1fc21f6d43fbfda2512c3c420e91bfa17ec67",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/Local-Government/2368.pdf?hash=139B33ABC4BDA3B2F860480B7CFD95AA&rev=f16a22e781d6450899276d78b63e446f",
        "https://www.battlecreekmi.gov/DocumentCenter/View/418/Form-2368-Principal-Residence-Exemption-Affidavit",
    ),
}


def _blank(number):
    revision, pages, digest, *urls = FORMS[number]
    blank = ROOT / "assets" / f"form_{number}_blank.pdf"
    if not blank.exists():
        for url in urls:
            try:
                with urlopen(url, timeout=8) as response:
                    data = response.read()
            except OSError:
                continue
            if hashlib.sha256(data).hexdigest() == digest:
                blank.parent.mkdir(parents=True, exist_ok=True)
                blank.write_bytes(data)
                break
        else:
            raise RuntimeError(f"Restore assets/{blank.name} from the project.")
    reader = PdfReader(blank)
    if (
        len(reader.pages) != pages
        or f"{number} (Rev. {revision})" not in reader.pages[0].extract_text()
    ):
        raise ValueError(f"Check the new Form {number} layout before filling it.")
    return reader


def _clean(value):
    return " ".join(str(value or "").split())


def _fields(fields, number):
    """Only write information with a direct match on the state form."""
    address = _clean(fields.get("property_address"))
    match = re.fullmatch(
        r"(.+?)[,\s]+Detroit(?:[,\s]+(MI|Michigan))?(?:[,\s]+(\d{5}(?:-\d{4})?))?[, ]*",
        address,
        re.IGNORECASE,
    )
    phone = _clean(fields.get("daytime_phone"))
    if phone:
        if not re.fullmatch(r"[0-9() .+-]+", phone):
            raise ValueError("Check your daytime phone number.")
        digits = re.sub(r"\D", "", phone)
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if len(digits) != 10:
            raise ValueError("Enter a 10-digit phone number or leave it blank.")
        phone = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    if number == "2368":
        # PRE line 1 uses "Property ID Number". "Parcel Number" on line 17 refers
        # to another property and must remain empty.
        return {
            "Number": (phone, 444, 537, 122),
            "Co Owner": (_clean(fields.get("co_owner")), 50, 514, 195),
            "Mailing Address": (_clean(fields.get("mailing_address")), 54, 171, 510),
            "Property ID Number": (_clean(fields.get("parcel_id")), 50, 589, 247),
            "Local Unit": ("Detroit" if match else "", 358, 589, 96),
            "County": ("Wayne" if match else "", 473, 589, 96),
            "Street Address": (address, 50, 562, 520),
            "Name": (_clean(fields.get("owner_name")), 50, 537, 198),
        }
    # Widget names (including Treasury's spelling of "Principle") and printable cells.
    return {
        "Daytime Phone Number": (phone, 402, 548, 160),
        "Name of Mortgage Company": (
            _clean(fields.get("mortgage_company")),
            308,
            423,
            245,
        ),
        "length of time at this residence": (
            _clean(fields.get("residence_length")),
            402,
            400,
            160,
        ),
        "Petitioner's Name": (_clean(fields.get("owner_name")), 42, 548, 346),
        "Property Address of Principal Residence": (
            match[1] if match else address,
            42,
            499,
            249,
        ),
        "Principal Residence City": ("Detroit" if match else "", 307, 499, 140),
        "Principal Residence State": ("MI" if match and match[2] else "", 462, 499, 24),
        "Principle Residence ZIP Code": (match[3] or "" if match else "", 497, 499, 71),
        "Property Parcel Identification Number": (
            _clean(fields.get("parcel_id")),
            42,
            423,
            250,
        ),
    }


def _cover(fields, number):
    """Keep review notes separate from the official application."""
    pre = number == "2368"
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=letter)
    navy, teal, muted = "#122F42", "#00695E", "#425B68"

    def text(x, y, value, size=12, color=navy, bold=False):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, y, value)

    text(46, 737, "OnYourSide Detroit", 16, teal, True)
    text(393, 738, "PRIVATE  /  REVIEW COPY", 12, muted, True)
    pdf.setStrokeColor(HexColor(teal))
    pdf.setLineWidth(2)
    pdf.line(46, 717, 566, 717)
    text(
        46,
        663,
        "Principal residence exemption" if pre else "Your property tax application",
        31,
        navy,
        True,
    )
    text(
        46,
        631,
        f"Michigan Form {number} begins on the next page. This draft is incomplete.",
        14,
    )
    text(46, 610, "Nothing has been filed. Keep this guide for yourself.", 14)
    pdf.setFillColor(HexColor("#E8F4F0"))
    pdf.roundRect(46, 466, 520, 109, 10, fill=1, stroke=0)
    text(46, 420, "Before you file", 21, navy, True)
    if pre:
        text(64, 545, "Confirm your current exemption", 16, teal, True)
        text(
            64,
            515,
            "Ask the Detroit assessor whether a PRE is already on your tax roll.",
            13,
        )
        text(
            64,
            487,
            "If your bill looks wrong, ask which years need review before filing.",
            13,
        )
        steps = [
            (
                "Read the state instructions",
                "Check the final page for eligibility rules and filing dates.",
            ),
            (
                "Check your property details",
                "Verify your name, property address and tax ID against your bill.",
            ),
            (
                "Complete lines 6 to 19 where applicable",
                "Add the last four SSN digits privately and verify your occupancy date.",
            ),
            (
                "Review the certification, then sign and date",
                "Check lines 20 to 22. Leave the government section blank.",
            ),
        ]
        note = (
            "Detroit Taxpayer Service Center  /  Office of the Assessor",
            "2 Woodward Ave, Suite 130, Detroit, MI 48226     (313) 224-3035",
        )
    else:
        income = fields.get("annual_income")
        amount = f"${float(income):,.2f}" if income is not None else "Check amount"
        text(64, 545, "People in your household", 12, teal, True)
        text(300, 545, "Annual household income", 12, teal, True)
        text(
            64,
            510,
            _clean(fields.get("household_size")) or "Check size",
            22,
            navy,
            True,
        )
        text(300, 510, amount, 22, navy, True)
        text(
            64,
            485,
            "Use these totals to check your entries in Parts 6 and 10.",
            12,
            muted,
        )
        steps = [
            (
                "Check your property details and Part 3",
                "Read the built-in affirmation before checking any boxes.",
            ),
            (
                "Complete every applicable section",
                "List each income source in Part 6 and each resident in Part 10.",
            ),
            (
                "Gather your documents",
                "Check Detroit's HOPE instructions for the current document list.",
            ),
            (
                "Sign and date Part 15 after review",
                "Read the certification on the last page before signing it.",
            ),
        ]
        note = (
            "Check the filing window with Detroit's Board of Review.",
            "This state form is only one part of Detroit's HOPE application.",
        )
    for i, (title, detail) in enumerate(steps):
        y = 380 - 67 * i
        pdf.setStrokeColor(HexColor(teal))
        pdf.rect(47, y - 1, 13, 13)
        text(77, y, title, 14, navy, True)
        text(77, y - 21, detail, 12, muted)
    pdf.setFillColor(HexColor("#FFF3D8"))
    pdf.roundRect(46, 56, 520, 69, 8, fill=1, stroke=0)
    text(64, 98, note[0], 13, navy, True)
    text(64, 75, note[1], 12)
    pdf.save()
    return PdfReader(stream).pages[0]


def _draft(fields, output_path, number, include_cover):
    reader = _blank(number)
    writer = PdfWriter(clone_from=reader)
    cells = _fields(fields, number)
    values = {}
    for key, (value, _, _, width) in cells.items():
        if value:
            size = min(12, width / max(1, stringWidth(value, "Helvetica", 1)))
            if size < 7:
                raise ValueError(f"Please shorten the entry for {key} and try again.")
            values[key] = (value, "/Helv", size)
    widgets = writer.get_fields() or {}
    city_box = number == "2368" and "Local Unit" in values
    if all(key in widgets and not widgets[key].get("/Ff", 0) & 1 for key in values):
        if city_box and "Check Box2" in widgets:
            # Michigan sets the location widget's export values to /Yes for
            # Township and /No for City. All eligibility answers stay blank.
            values["Check Box2"] = "/No"
        writer.update_page_form_field_values(
            writer.pages[0], values, auto_regenerate=False
        )
    else:
        # Flattened copy of the same layout. Stamp only the six known data cells.
        overlay = BytesIO()
        pdf = Canvas(overlay, pagesize=letter)
        for key, (value, _, size) in values.items():
            _, left, bottom, _ = cells[key]
            pdf.setFont("Helvetica", size)
            pdf.drawString(left, bottom, value)
        if city_box:
            pdf.setFont("Helvetica-Bold", 9)
            pdf.drawString(310, 587, "X")
        pdf.save()
        writer.pages[0].merge_page(PdfReader(overlay).pages[0])
    if include_cover:
        writer.insert_page(_cover(fields, number), 0)
    parcel = (
        re.sub(r"[^A-Za-z0-9_-]", "", _clean(fields.get("parcel_id")))[:48] or "draft"
    )
    path = (
        Path(output_path)
        if output_path
        else ROOT / "outputs" / f"filled_{number}_{parcel}.pdf"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    writer.write(path)
    return path


def fill_pdf(fields: dict, output_path=None, *, include_cover=True) -> Path:
    """Draft Form 5737. Keep household totals on the guide, separate from income sources."""
    return _draft(fields, output_path, "5737", include_cover)


def fill_pre(fields: dict, output_path=None, *, include_cover=True) -> Path:
    """Draft Form 2368. Never infer an occupancy date, percentage, SSN or certification."""
    return _draft(fields, output_path, "2368", include_cover)
