"""Render two fictional form enclosures and a clearly marked back-tax letter."""

from io import BytesIO

import pypdfium2 as pdfium
from PIL import Image, ImageDraw
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

if __package__:
    from .generate_sample_bill import FIXTURES, NOTICES, ROOT
else:
    from generate_sample_bill import FIXTURES, NOTICES, ROOT

MAIL = FIXTURES["mail"]


def mailing_slip(number="2368"):
    """Use only fictional names and identifiers. Keep official forms blank."""
    enclosure = MAIL[number]
    resident = NOTICES[enclosure["bill"]]
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(612, 225), invariant=1)
    navy, teal = "#132f44", "#00655d"

    def text(x, y, label, size, color=navy, bold=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x, y, label)

    pdf.setFillColor(HexColor("#ffe9ba"))
    pdf.rect(0, 193, 612, 32, fill=1, stroke=0)
    text(
        28,
        204,
        "DEMO ONLY    /    FICTIONAL MAIL    /    DO NOT FILE",
        12,
        "#673b00",
        True,
    )
    text(28, 156, "City of Detroit", 24, navy, True)
    text(432, 158, enclosure["office"], 14, teal, True)
    pdf.setStrokeColor(HexColor(teal))
    pdf.setLineWidth(1.5)
    pdf.line(28, 142, 584, 142)
    text(28, 121, "PROPERTY OWNER", 10, teal, True)
    text(28, 99, resident.owner_name, 16, navy, True)
    text(28, 78, resident.property_address, 14)
    text(421, 121, "PROPERTY TAX ID", 10, teal, True)
    text(421, 99, resident.parcel_id, 16, navy, True)
    pdf.setFillColor(HexColor("#e8f3f1"))
    pdf.rect(28, 16, 556, 45, fill=1, stroke=0)
    text(40, 43, enclosure["enclosed"], 13, navy, True)
    text(40, 26, enclosure["instructions"], 12)
    pdf.save()
    return stream.getvalue()


def first_page(source):
    with pdfium.PdfDocument(source) as document:
        page = document[0]
        bitmap = page.render(scale=2, may_draw_forms=False)
        image = bitmap.to_pil().convert("RGB")
        bitmap.close()
        page.close()
        return image


def generate(number="2368"):
    slip = first_page(mailing_slip(number))
    form = first_page(ROOT / f"assets/form_{number}_blank.pdf")
    photo = Image.new(
        "RGB", (form.width + 64, slip.height + form.height + 88), "#dedfdc"
    )
    draw = ImageDraw.Draw(photo)
    for sheet, y in [(slip, 32), (form, slip.height + 56)]:
        draw.rectangle(
            (36, y + 5, 36 + sheet.width, y + sheet.height + 5), fill="#c3c6c3"
        )
        photo.paste(sheet, (32, y))
    path = ROOT / "assets" / MAIL[number]["file"]
    photo.save(path, optimize=True)
    return path


def county_notice():
    """Back taxes are separate from a seasonal bill. Give no fabricated payment deadline."""
    enclosure = MAIL["pays"]
    resident = NOTICES[enclosure["bill"]]
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(612, 698), invariant=1)
    navy, teal = "#132f44", "#00655d"

    def text(y, label, size=14, color=navy, bold=False, x=42):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x, y, label)

    pdf.setFillColor(HexColor("#ffe9ba"))
    pdf.rect(0, 656, 612, 42, fill=1, stroke=0)
    text(
        672,
        "SAMPLE ONLY    /    FICTIONAL MAIL    /    DO NOT PAY",
        13,
        "#673b00",
        True,
    )
    text(597, enclosure["office"], 27, navy, True)
    text(573, "Detroit, Michigan   /   Delinquent property taxes", 15, teal)
    pdf.setStrokeColor(HexColor(teal))
    pdf.setLineWidth(1.5)
    pdf.line(42, 550, 570, 550)
    text(518, "PROPERTY OWNER", 10, teal, True)
    text(493, resident.owner_name, 17, navy, True)
    text(473, "Property address", 11, teal, True)
    text(454, resident.property_address, 14)
    text(518, "PARCEL ID", 10, teal, True, 424)
    text(493, resident.parcel_id, 17, navy, True, 424)
    text(400, enclosure["title"], 22, navy, True)
    pdf.setFillColor(HexColor("#e8f3f1"))
    pdf.rect(42, 297, 528, 74, fill=1, stroke=0)
    text(327, "Prior-year balance", 17, teal, True, 60)
    text(324, f"${resident.delinquent_balance:,.2f}", 29, navy, True, 425)
    for y, line in zip((258, 236), enclosure["description"], strict=True):
        text(y, line)
    text(192, "What to do next", 17, teal, True)
    for y, line in zip((162, 141, 120), enclosure["instructions"], strict=True):
        text(y, line)
    pdf.line(42, 77, 570, 77)
    text(
        46,
        "OnYourSide Detroit   /   Fictional training example. No payment is requested.",
        12,
        teal,
        True,
    )
    pdf.save()
    path = ROOT / "assets" / enclosure["file"]
    first_page(stream.getvalue()).save(path, optimize=True)
    return path


if __name__ == "__main__":
    print(generate())
    print(generate("5737"))
    print(county_notice())
