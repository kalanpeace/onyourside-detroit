"""Create a fictitious Detroit winter statement for repeatable vision tests."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NAVY, TEAL, RULE = "#132f44", "#00655d", "#b9c8ce"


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


def generate(pre=False):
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
    put(70, 378, "Dana Ellis" if pre else "Marcus Vance", 42, True)
    put(1290, 330, "PARCEL ID", 24, True, TEAL, True)
    put(1290, 378, "DEMO-2368" if pre else "16029412", 42, True, NAVY, True)
    put(70, 475, "PROPERTY ADDRESS", 24, True, TEAL)
    put(
        70,
        518,
        "100 Example Ave, Detroit, MI 48214"
        if pre
        else "14285 Roselawn St, Detroit, MI 48238",
        40,
    )
    draw.rectangle((70, 620, 1290, 837), fill="#e8f3f1")
    put(106, 667, "2026 WINTER TAX DUE", 26, True, TEAL)
    put(106, 727, "$1,350.00" if pre else "$1,180.00", 62, True)
    put(1250, 667, "PENALTY-FREE DUE DATE", 26, True, TEAL, True)
    put(1250, 737, "January 15, 2027", 46, True, NAVY, True)
    put(70, 921, "ACCOUNT DETAILS", 26, True, TEAL)
    rows = [
        ("Estimated annual property tax", "$3,200.00" if pre else "$2,450.00"),
        ("Solid waste fee", "$250.00"),
        ("Principal Residence Exemption (PRE)", "0%")
        if pre
        else ("Delinquent prior year balance", "$640.00"),
    ]
    for i, (key, value) in enumerate(rows):
        y = 984 + 104 * i
        draw.line((70, y, 1290, y), fill=RULE, width=2)
        put(70, y + 33, key, 36)
        put(1290, y + 33, value, 36, True, NAVY, True)
    draw.line((70, 1297, 1290, 1297), fill=RULE, width=2)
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
    output = (
        ROOT / "assets" / ("sample_pre_bill.png" if pre else "sample_detroit_bill.png")
    )
    output.parent.mkdir(exist_ok=True)
    page.save(output)
    print(output)


if __name__ == "__main__":
    generate()
    generate(pre=True)
