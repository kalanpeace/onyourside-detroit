"""A printable Detroit office checklist and a private, all-day calendar reminder."""

from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from zoneinfo import ZoneInfo

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

CITY = "https://detroitmi.gov"
ASSESSOR = (
    CITY + "/departments/office-chief-financial-officer/ocfo-divisions/office-assessor"
)
COUNTY = "https://www.waynecountymi.gov/Government/Elected-Officials/Treasurer"
CENTER = (
    CITY
    + "/departments/office-chief-financial-officer/detroit-taxpayer-service-center-dtsc"
)
HOPE = (
    CITY
    + "/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope"
)
PROGRAMS = {
    "hope": (
        "Prepare for property tax relief",
        "The 2026 HOPE deadline passed on November 6.",
        "Ask for Detroit’s local HOPE packet and the next filing dates.",
        "Detroit lists 5739. Michigan includes that statement in Part 3 of Form 5737.",
        "Call 866-313-2520 and ask for help with your property taxes.",
        [
            "Your tax bill, any overdue notices and photo IDs with addresses for adults",
            "Proof of ownership, such as a deed or registered land contract",
            "Income records for everyone, including children, and proof of assets",
            "Adults’ tax returns or Form 4988 for each adult who need not file",
            "Proof of residence for children and your draft of Michigan Form 5737",
        ],
        ("Detroit HOPE", HOPE),
    ),
    "pre": (
        "Check your home exemption",
        "Ask the assessor what is already on file.",
        "Check the principal residence exemption (PRE) for this parcel.",
        "A missing or zero entry on a bill cannot establish a refund.",
        "Ask which years can be reviewed before signing Form 2368.",
        [
            "Your tax bill or assessment notice showing your parcel number",
            "Your photo ID and a copy of your deed or ownership record",
            "Documents showing when you owned and lived in the home",
            "Any prior exemption notices or correspondence from the assessor",
            "Form 2368 for review. Fill in private identifiers yourself.",
        ],
        ("Assessor FAQ", ASSESSOR + "/office-assessor-faqs"),
    ),
    "pays": (
        "Ask about back taxes",
        "Call Wayne County before visiting.",
        "HOPE approval plus back taxes triggers automatic consideration",
        "for Pay As You Stay (PAYS). The county decides any reduction.",
        "Ask for the next deadline and other plans if you lack approval.",
        [
            "Your parcel number and a photo ID",
            "Any delinquent tax, forfeiture or foreclosure notices",
            "Your latest tax statement and payment receipts",
            "Any HOPE approval letter or application correspondence",
            "Any existing county payment agreement or payment schedule",
        ],
        ("County plans", COUNTY + "/Payment-Plans"),
    ),
    "review": (
        "Review your tax bill",
        "Ask the city to verify your record.",
        "Check the owner name, parcel number and property address.",
        "Ask about the current balance, deadlines and payment options.",
        "Have the city confirm which forms, if any, apply to you.",
        [
            "Your parcel number, property address and photo ID",
            "A copy of your tax bill or assessment notice, if available",
            "Recent receipts or a mortgage escrow statement",
            "Letters about an exemption, denial or change in ownership",
            "Questions about any missing or unexpected charges",
        ],
        ("Billing FAQ", CITY + "/node/54666"),
    ),
}


def _due(bill):
    raw = bill.get("due_date")
    try:
        due = date.fromisoformat(raw)
        return due if raw == due.isoformat() and due < date.max else None
    except (TypeError, ValueError):
        return None


def calendar_reminder(bill: dict) -> bytes | None:
    """One seven-day alert. Keep personal details out of the calendar provider."""
    due = _due(bill)
    if not due or due < datetime.now(ZoneInfo("America/Detroit")).date():
        return None
    day = due.strftime("%Y%m%d")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//OnYourSide Detroit//Tax bill reminder//EN",
        "BEGIN:VEVENT",
        f"UID:detroit-property-tax-{day}@onyourside.local",
        f"DTSTAMP:{datetime.now(UTC):%Y%m%dT%H%M%SZ}",
        f"DTSTART;VALUE=DATE:{day}",
        f"DTEND;VALUE=DATE:{due + timedelta(days=1):%Y%m%d}",
        "SUMMARY:Detroit winter property tax due",
        "DESCRIPTION:Check the deadline and amount on your original bill.",
        "CLASS:PRIVATE",
        "TRANSP:TRANSPARENT",
        "BEGIN:VALARM",
        "TRIGGER:-P7D",
        "ACTION:DISPLAY",
        "DESCRIPTION:Detroit winter property tax is due in one week.",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def build_sheet(bill: dict, plan: dict) -> bytes:
    """One page. Suggest what to bring without certifying eligibility or filing."""
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=letter)
    pdf.setTitle("OnYourSide Detroit | Your visit checklist")
    navy, teal, muted = "#122F42", "#00695E", "#425B68"

    def text(x, y, content, size=12, color=navy, bold=False, width=None):
        font = "Helvetica-Bold" if bold else "Helvetica"
        label = " ".join(str(content).split())
        width = width or (566 - x)
        size = max(10, min(size, width / max(1, stringWidth(label, font, 1))))
        if stringWidth(label, font, size) > width:
            while stringWidth(label + "...", font, size) > width:
                label = label[:-1]
            label += "..."
        pdf.setFont(font, size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, y, label)

    route = plan.get("route", "review")
    title, action, line1, line2, line3, items, source = PROGRAMS.get(
        route, PROGRAMS["review"]
    )
    text(46, 744, "OnYourSide Detroit", 16, teal, True)
    text(392, 745, "PRIVATE  /  VISIT CHECKLIST", 11, muted, True)
    pdf.setStrokeColor(HexColor(teal))
    pdf.setLineWidth(2)
    pdf.line(46, 725, 566, 725)

    text(46, 681, title, 30, navy, True)
    text(
        46,
        650,
        bill.get("owner_name") or "Name ______________________",
        15,
        navy,
        True,
        305,
    )
    text(
        365,
        650,
        "Parcel   " + str(bill.get("parcel_id") or "____________"),
        13,
        teal,
        True,
    )
    text(
        46,
        627,
        bill.get("property_address") or "Address ___________________________________",
        13,
    )
    due, amount = _due(bill), bill.get("winter_tax_due")
    if due:
        price = f"   ${amount:,.2f}" if amount is not None else ""
        text(
            46,
            605,
            f"Winter bill{price}    /    Due {due:%B %d, %Y}    /    Verify against your bill.",
            12,
            muted,
        )
    else:
        text(
            46,
            605,
            "Ask the city to confirm your current bill and due date.",
            12,
            muted,
        )

    pdf.setFillColor(HexColor("#E8F4F0"))
    pdf.roundRect(46, 477, 520, 107, 10, fill=1, stroke=0)
    text(62, 555, action, 16, teal, True, 488)
    for i, line in enumerate((line1, line2, line3)):
        text(62, 531 - 19 * i, line, 13, navy, False, 488)

    text(46, 439, "What to bring", 20, navy, True)
    for i, item in enumerate(items):
        y = 411 - 25 * i
        pdf.setLineWidth(1.4)
        pdf.rect(47, y - 1, 12, 12)
        text(71, y, item, 12.5)

    text(46, 271, "Where to go", 20, navy, True)
    center = "2 Woodward Ave, Suite 130, Detroit, MI 48226"
    if route == "pays":
        office = "Wayne County Treasurer   /   313-224-5990"
        address = "400 Monroe St, 5th floor, Detroit, MI 48226"
        hours = "Appointment required. Monday to Friday, 8 am to 4:30 pm."
        footer = (
            "For current bills, call Detroit at 313-224-3560.",
            center,
            "Detroit Taxpayer Service Center  /  Mon to Fri, 8 am to 4:30 pm",
        )
    else:
        address = center
        if route == "pre":
            office = "Detroit Taxpayer Service Center   /   Assessor   313-224-3035"
            hours = (
                "PRE filings    Mon to Thu, 8 am to 4:30 pm    /    Fri, 8 am to noon"
            )
        else:
            office = "Detroit Taxpayer Service Center   /   313-224-3560"
            hours = "In person    Monday to Friday, 8 am to 4:30 pm. Call before you travel."
        debt = bill.get("delinquent_balance")
        if debt and debt > 0:
            footer = (
                f"Earlier balance of ${debt:,.2f}    /    Wayne County   313-224-5990",
                "Call now for the next deadline. HOPE approval plus back taxes",
                "triggers automatic PAYS review. Only the county can confirm relief.",
            )
        else:
            footer = (
                "Before you leave",
                "Ask for a copy of any paperwork and the next deadline.",
                "Write down the name of the person who helped you.",
            )
    text(46, 242, office, 14, teal, True)
    text(46, 220, address, 13)
    text(46, 199, hours, 12.5)
    pdf.setFillColor(HexColor("#FFF3D8"))
    pdf.roundRect(46, 89, 520, 86, 9, fill=1, stroke=0)
    for i, line in enumerate(footer):
        text(62, 149 - 21 * i, line, 13 if not i else 12.5, navy, not i, 488)

    text(
        46,
        60,
        "Nothing has been filed. This checklist is for information only.",
        11,
        muted,
    )
    links = (
        source,
        ("Detroit service center", CENTER),
        ("Wayne County", COUNTY + "/Contact-Us"),
    )
    for x, (label, url) in zip((46, 225, 435), links):
        text(x, 37, label, 11, teal, True)
        pdf.linkURL(url, (x, 34, x + stringWidth(label, "Helvetica-Bold", 11), 50))
    pdf.save()
    return stream.getvalue()
