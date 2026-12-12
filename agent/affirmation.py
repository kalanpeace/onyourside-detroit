"""Fill only the identity and homestead fields of Treasury's editable Form 5739."""

import re
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfbase.pdfmetrics import stringWidth

ROOT = Path(__file__).resolve().parents[1]
BLANK = ROOT / "assets/form_5739_blank.pdf"


def fill_affirmation(fields: dict, output_path=None) -> Path:
    """Keep the mailing address, prior approvals, affirmations and signature blank."""
    name = " ".join(str(fields.get("owner_name") or "").split())
    parcel = " ".join(str(fields.get("parcel_id") or "").split())
    address = " ".join(str(fields.get("property_address") or "").split())
    parts = re.fullmatch(
        r"(.+?)[,\s]+Detroit(?:[,\s]+(MI|Michigan))?(?:[,\s]+(\d{5}(?:-\d{4})?))?[, ]*",
        address,
        re.IGNORECASE,
    )
    # Never guess a ZIP code, substitute a mailing address or attest for the owner.
    cells = {
        "Owner Name": (name, 342),
        "Parcel Identification Number": (parcel, 250),
        "Homestead Property Address": (parts[1] if parts else address, 250),
        "Homestead Property City": ("Detroit" if parts else "", 142),
        "Homestead Property State": ("MI" if parts and parts[2] else "", 24),
        "Homestead Property ZIP Code": (parts[3] or "" if parts else "", 70),
    }
    reader = PdfReader(BLANK)
    if not cells.keys() <= (reader.get_fields() or {}).keys():
        raise ValueError("Check the Form 5739 fields before using this revision.")

    values = {}
    for field, (text, width) in cells.items():
        if text:
            size = min(11, width / max(1, stringWidth(text, "Helvetica", 1)))
            if size < 7:
                raise ValueError(f"Please shorten the entry for {field}.")
            values[field] = (text, "/Helv", size)

    writer = PdfWriter(clone_from=reader)
    writer.update_page_form_field_values(writer.pages[0], values, auto_regenerate=False)
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", parcel)[:48] or "draft"
    path = (
        Path(output_path)
        if output_path
        else ROOT / "outputs" / f"filled_5739_{safe_id}.pdf"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    writer.write(path)
    return path
