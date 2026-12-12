"""Draw five fictional Detroit tax notices from known values for repeatable vision tests."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NAVY, TEAL, RULE = "#132f44", "#00655d", "#b9c8ce"


@dataclass(frozen=True)
class Notice:
    owner_name: str
    property_address: str
    parcel_id: str | None
    winter_tax_due: float
    annual_tax_estimate: float | None = None
    solid_waste_fee: float | None = None
    delinquent_balance: float | None = None
    principal_residence_percent: int | None = None
    taxable_value: float | None = None
    due_date: str | None = "2027-01-15"
    issuer: str = "City of Detroit, Office of the Treasury"


# These are fictional printed facts, never API responses. Missing fields remain unknown.
NOTICES = {
    "sample_detroit_bill.png": Notice(
        "Marcus Vance",
        "14285 Roselawn St, Detroit, MI 48238",
        "16029412",
        1180,
        2450,
        250,
        delinquent_balance=640,
    ),
    "sample_pre_bill.png": Notice(
        "Dana Ellis",
        "100 Example Ave, Detroit, MI 48214",
        "01000000-01",
        1350,
        3200,
        250,
        principal_residence_percent=0,
        taxable_value=65000,
    ),
    "sample_winter_only.png": Notice(
        "Taylor Example",
        "300 Sample Ave, Detroit, MI 48210",
        "00002407.",
        438.27,
        delinquent_balance=0,
        principal_residence_percent=100,
    ),
    "sample_arrears.png": Notice(
        "Jordan Demo",
        "400 Example Blvd, Detroit, MI 48226",
        "03100405-06",
        716.25,
        1820.89,
        250,
        delinquent_balance=3905.11,
    ),
    "sample_cropped.png": Notice(
        "Riley Sample",
        "500 Fictional St, Detroit, MI 48207",
        None,
        682.55,
        due_date=None,
    ),
}


def font(size, bold):
    name = "Arial Bold" if bold else "Arial"
    for face in (
        f"/System/Library/Fonts/Supplemental/{name}.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(face, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def money(amount):
    return f"${amount:,.2f}"


def generate(filename):
    bill = NOTICES[filename]
    page = Image.new("RGB", (1360, 1550), "white")
    draw = ImageDraw.Draw(page)

    def put(x, y, value, size=32, bold=False, color=NAVY, right=False):
        draw.text(
            (x, y),
            value,
            font=font(size, bold),
            fill=color,
            anchor="rt" if right else "lt",
        )

    draw.rectangle((0, 0, 1360, 66), fill="#ffe9ba")
    put(
        70,
        21,
        "SAMPLE ONLY    /    FICTIONAL TAX BILL    /    DO NOT PAY",
        26,
        True,
        "#673b00",
    )
    put(70, 121, "CITY OF DETROIT", 54, True)
    put(70, 196, "Office of the Treasury", 34, False, TEAL)
    put(1290, 121, "2026", 56, True, TEAL, True)
    put(1290, 197, "WINTER PROPERTY TAX BILL", 28, True, NAVY, True)
    draw.line((70, 277, 1290, 277), fill=NAVY, width=6)
    put(70, 330, "OWNER OF RECORD", 24, True, TEAL)
    put(70, 378, bill.owner_name, 42, True)
    put(1290, 330, "PARCEL ID", 24, True, TEAL, True)
    if bill.parcel_id is not None:
        put(1290, 378, bill.parcel_id, 42, True, NAVY, True)
    put(70, 475, "PROPERTY ADDRESS", 24, True, TEAL)
    put(70, 518, bill.property_address, 40)
    draw.rectangle((70, 620, 1290, 837), fill="#e8f3f1")
    put(106, 667, "2026 WINTER TAX DUE", 26, True, TEAL)
    put(106, 727, money(bill.winter_tax_due), 62, True)
    put(1250, 667, "PENALTY-FREE DUE DATE", 26, True, TEAL, True)
    if bill.due_date:
        pattern = "%m/%d/%Y" if filename == "sample_winter_only.png" else "%B %d, %Y"
        put(
            1250,
            737,
            date.fromisoformat(bill.due_date).strftime(pattern),
            46,
            True,
            NAVY,
            True,
        )
    put(70, 921, "ACCOUNT DETAILS", 26, True, TEAL)
    amounts = {
        "Estimated annual property tax": bill.annual_tax_estimate,
        "Solid waste fee": bill.solid_waste_fee,
        "Delinquent prior year balance": bill.delinquent_balance,
        "Taxable value": bill.taxable_value,
    }
    rows = [(key, money(val)) for key, val in amounts.items() if val is not None]
    if filename == "sample_cropped.png":
        # Only the label will survive the crop. Ground truth for the amount is null.
        rows.append(("Estimated annual property tax", "$1,456.25"))
    if bill.principal_residence_percent is not None:
        rows.append(
            (
                "Principal Residence Exemption (PRE)",
                f"{bill.principal_residence_percent}%",
            )
        )
    if filename == "sample_arrears.png":
        rows.reverse()
        rows.append(("Mailing address", "PO Box 006, Detroit, MI 48226"))
    spacing = 313 // max(len(rows), 3)
    for i, (key, value) in enumerate(rows):
        y = 984 + spacing * i
        draw.line((70, y, 1290, y), fill=RULE, width=2)
        put(70, y + (spacing - 38) // 2, key, 36)
        put(1290, y + (spacing - 38) // 2, value, 36, True, NAVY, True)
    draw.line((70, 1297, 1290, 1297), fill=RULE, width=2)
    if bill.annual_tax_estimate is not None and bill.solid_waste_fee is not None:
        put(
            70,
            1358,
            "Annual property tax is shown separately from the solid waste fee.",
            29,
        )
    put(
        70,
        1432,
        "OnYourSide Detroit   /   Synthetic training example. No payment is requested.",
        26,
        True,
        TEAL,
    )
    if filename == "sample_winter_only.png":
        page = page.convert("L")
    elif filename == "sample_cropped.png":
        # Simulate a phone photo that cuts off the parcel and due date.
        page = page.crop((0, 0, 885, 1550)).resize((531, 930), Image.Resampling.LANCZOS)
    output = ROOT / "assets" / filename
    output.parent.mkdir(exist_ok=True)
    page.save(output)
    return output


if __name__ == "__main__":
    for name in NOTICES:
        print(generate(name))
