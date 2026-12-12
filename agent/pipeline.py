"""The same live pipeline powers Streamlit and the command-line demo."""

import hashlib
import io
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from time import monotonic

import pypdfium2 as pdfium
from pypdf import PdfReader

from agent.extract_bill import Bill, extract_bill
from agent.fill_pdf import FORMS as TEMPLATES
from agent.fill_pdf import ROOT, _fields, fill_pdf, fill_pre
from agent.research_detroit import research_detroit
from agent.strategize import strategize

FORMS = {
    "5737": ("Property tax exemption application and affirmation", fill_pdf),
    "2368": ("Principal Residence Exemption affidavit", fill_pre),
}
# PDFium isn't thread-safe. Serialize the short write/read/render step across local sessions.
PDF_LOCK = Lock()


def preview(content: bytes, page_number: int) -> bytes:
    """Render the completed official page, skipping the detachable cover when present."""
    png = io.BytesIO()
    with pdfium.PdfDocument(content) as pdf:
        pdf.init_forms()
        page = pdf[page_number]
        bitmap = page.render(scale=1.65, may_draw_forms=True)
        bitmap.to_pil().save(png, format="PNG")
        bitmap.close()
        page.close()
    return png.getvalue()


def _verified_keys(number, fields, content):
    """Read the saved PDF back. Reject extra answers, changed values or new ink."""
    source = (ROOT / "assets" / f"form_{number}_blank.pdf").read_bytes()
    if hashlib.sha256(source).hexdigest() != TEMPLATES[number][2]:
        raise ValueError(
            "The state form has changed. Check this revision before filling it."
        )
    blank = PdfReader(io.BytesIO(source))
    draft = PdfReader(io.BytesIO(content))
    expected = {
        key: text for key, (text, *_) in _fields(fields, number).items() if text
    }
    if number == "2368" and "Local Unit" in expected:
        expected["Check Box2"] = "/No"  # Treasury's export value for City.
    widgets = draft.get_fields() or {}
    actual = {
        key: str(widget["/V"])
        for key, widget in widgets.items()
        if widget.get("/V") not in (None, "", "/Off")
    }
    if (
        not expected
        or actual != expected
        or widgets.keys() != (blank.get_fields() or {}).keys()
    ):
        raise ValueError(
            "I couldn't verify all the draft fields. Please review the blank form."
        )
    # Signature lines are printed on the official pages. Only the guide is new.
    if len(draft.pages) != len(blank.pages) + 1 or any(
        filled.get_contents().get_data() != original.get_contents().get_data()
        or len(filled.annotations or []) != len(original.annotations or [])
        for filled, original in zip(draft.pages[1:], blank.pages, strict=True)
    ):
        raise ValueError(
            "The original pages changed. I couldn't verify the signature lines."
        )
    return sorted(actual)


def prepare_form(number: str | int, fields: dict) -> dict:
    """Prepare one current state form. Keep all declarations and signatures blank."""
    number = str(number)
    if number not in FORMS:
        raise ValueError(
            "Choose current Michigan Form 5737 or 2368 to prepare a draft."
        )
    title, fill = FORMS[number]
    with PDF_LOCK:
        created = datetime.now(UTC)
        folder = ROOT / "outputs"
        folder.mkdir(exist_ok=True)
        # Reserve a unique, owner-only file without putting any household details in the name.
        with NamedTemporaryFile(
            dir=folder,
            prefix=f"draft_{number}_{created:%Y%m%dT%H%M%SZ}_",
            suffix=".pdf",
            delete=False,
        ) as reserved:
            path = Path(reserved.name)
        verified = False
        try:
            fill(fields, output_path=path)
            content = path.read_bytes()
            keys = _verified_keys(number, fields, content)
            image = preview(content, 1)
            verified = True
        finally:
            if not verified:
                path.unlink(missing_ok=True)
        return {
            "number": number,
            "title": title,
            "filename": path.name,
            "entries": dict(fields),
            "data": content,
            "preview": image,
            "receipt": {
                "filename": path.name,
                "created_at": created.isoformat(timespec="seconds"),
                "sha256": hashlib.sha256(content).hexdigest(),
                "form": number,
                "filled_count": len(keys),
                "filled_keys": keys,
                "submitted": False,
            },
        }


def prepare_documents(plan):
    if plan["route"] == "pre":
        return [prepare_form("2368", plan["form_5737_fields"])]
    if plan["route"] in ("hope", "pays") and plan["hope_exemption_tier"] != "0%":
        # Treasury revision 10-25 includes the affirmation in Part 3 of Form 5737.
        return [prepare_form("5737", plan["form_5737_fields"])]
    return []


def parcel_bill(parcel):
    """A parcel is not a tax bill. Do not invent an amount due, a date or an owner."""
    address = str(parcel.get("property_address") or "")
    if not parcel.get("parcel_id") or "detroit" not in address.casefold():
        raise ValueError("Choose a City of Detroit property from the search results.")
    return Bill(
        owner_name=str(parcel.get("owner_name") or "").strip() or None,
        property_address=address,
        parcel_id=str(parcel["parcel_id"]),
        issuer="Detroit Office of the Assessor (parcel lookup)",
        principal_residence_percent=parcel.get("principal_residence_percent"),
        taxable_value=parcel.get("taxable_value"),
        annual_tax_estimate=None,
        winter_tax_due=None,
        delinquent_balance=None,
        solid_waste_fee=None,
        due_date=None,
    ).model_dump()


def analyze(
    image: bytes | dict | Path,
    household_size: int | None,
    annual_income: float | None,
    owns_and_occupies: bool,
    *,
    progress=lambda stage: None,
    goal="auto",
):
    """Require real API evidence on every run. Never reuse an earlier household's results."""
    trace = []
    timings = []
    start = last = monotonic()

    def stage(name, calls):
        nonlocal last
        now = monotonic()
        timings.append({"name": name, "seconds": round(now - last, 2), "calls": calls})
        last = now
        progress(len(timings))

    started = datetime.now(UTC).isoformat()
    is_address = isinstance(image, dict)
    if is_address:
        if image.get("residential") is False or image.get("tax_exempt"):
            raise ValueError(
                "This record is exempt or not marked residential. Check the address with the assessor at 313-224-3035."
            )
        bill = parcel_bill(image)
    else:
        bill = extract_bill(image, trace)
        missing = [
            name.replace("_", " ")
            for name in ("owner_name", "property_address", "parcel_id")
            if not bill[name]
        ]
        if missing:
            raise ValueError(
                "Confirm "
                + ", ".join(missing)
                + " with a clearer full-page photo or switch to Detroit address. No forms were filled."
            )
        if any(v == "uncertain" for v in trace[-1].get("field_status", {}).values()):
            raise ValueError(
                "The photo has unclear fields. Retake it in good light or use your Detroit address before filling forms."
            )
    stage("Confirmed parcel" if is_address else "Claude Vision", len(trace))
    vision_calls = len(trace)
    focus = goal
    if goal == "auto":
        if is_address:
            focus = "pre" if bill.get("principal_residence_percent") == 0 else "hope"
        else:
            focus = trace[-1]["research_focus"]
    # A four-value topic label is the only signal the search layer receives.
    research = research_detroit(focus=focus)
    if research["audit"]["cached"]:
        stage("Prior public guidance · live check failed", 0)
    else:
        stage("Tavily Search + Extract", len(research["audit"]["search"]) + 1)
    plan = strategize(
        bill,
        household_size,
        annual_income,
        owns_and_occupies,
        research,
        goal=goal,
        audit=trace,
    )
    stage("Claude analysis", len(trace) - vision_calls)
    documents = prepare_documents(plan)
    stage("Local editable forms", 0)
    sources = list(research["sources"])
    if is_address and str(image.get("source_url", "")).startswith(
        "https://services2.arcgis.com/"
    ):
        sources.insert(
            0,
            {
                "title": "Detroit • Property assessment records",
                "url": image["source_url"],
            },
        )
    audit = {
        "started_at": started,
        "timings": timings,
        "total_seconds": round(monotonic() - start, 2),
        "finished_at": datetime.now(UTC).isoformat(),
        "input": "parcel" if is_address else "bill",
        "claude": trace,
        "tavily": research["audit"],
        "forms": [
            {"form": d["number"], "sha256": hashlib.sha256(d["data"]).hexdigest()}
            for d in documents
        ],
        "submitted": False,
    }
    return {
        "bill": bill,
        "plan": plan,
        "filing_checks": research.get("filing_checks", {}),
        "sources": sources,
        "documents": documents,
        "audit": audit,
    }
