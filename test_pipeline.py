"""Live end-to-end checks for fictional households. Run python test_pipeline.py [--check-sites]."""

import hashlib
import json
import sys
from io import BytesIO

from PIL import Image
from pypdf import PdfReader

from agent.extract_bill import ROOT, extract_bill
from agent.pipeline import analyze

OUT = ROOT / "outputs"
# Independent expectations, including Treasury's spelling and its /No export for City.
EXPECTED = {
    "5737": {
        "Petitioner's Name": "Marcus Vance",
        "Property Parcel Identification Number": "16029412",
        "Property Address of Principal Residence": "14285 Roselawn St",
        "Principal Residence City": "Detroit",
        "Principal Residence State": "MI",
        "Principle Residence ZIP Code": "48238",
    },
    "5739": {
        "Owner Name": "Marcus Vance",
        "Parcel Identification Number": "16029412",
        "Homestead Property Address": "14285 Roselawn St",
        "Homestead Property City": "Detroit",
        "Homestead Property State": "MI",
        "Homestead Property ZIP Code": "48238",
    },
    "2368": {
        "Name": "Dana Ellis",
        "Property ID Number": "01000000-01",
        "Street Address": "100 Example Ave, Detroit, MI 48214",
        "Local Unit": "Detroit",
        "County": "Wayne",
        "Check Box2": "/No",
    },
}
PRIVATE = {
    "5737": ["Date of certification", "Printed Name for certification", "First income"],
    "5739": ["Date of Signature", "Owner or Legal Designee Name", "Mailing Address"],
    "2368": ["SSN", "SSN1", "Date", "Percentage", "Parcel Number"],
}


def save(name, data):
    (OUT / name).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def verify_pdf(document):
    number = document["number"]
    path = OUT / f"sample_filled_{number}.pdf"
    path.write_bytes(document["data"])
    pdf = PdfReader(path)
    blank = PdfReader(ROOT / "assets" / f"form_{number}_blank.pdf")
    values = {k: str(v.get("/V", "")) for k, v in pdf.get_fields().items()}
    filled = {k: v for k, v in values.items() if v not in ("", "/Off")}
    assert filled == EXPECTED[number] and values.keys() == blank.get_fields().keys()
    assert all(not values[k] for k in PRIVATE[number])
    # Signature lines are printed, not editable widgets. Verify no ink was added.
    pages = pdf.pages[-len(blank.pages) :]
    for a, b in zip(pages, blank.pages, strict=True):
        assert a.get_contents().get_data() == b.get_contents().get_data()
        assert len(a.annotations or []) == len(b.annotations or [])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(path.name, len(filled), "fields verified, SHA-256", digest)
    return {
        "form": number,
        "file": path.name,
        "sha256": digest,
        "filled_fields": filled,
        "other_fields_blank": len(values) - len(filled),
        "verified_blank": {k: values[k] for k in PRIVATE[number]},
        "signature_lines_unchanged": True,
    }


def review_sites(bill):
    from agent import browser_agent as web

    checks = []
    with web.sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=str(web.BRAVE), headless=True)
        for key in web.TARGETS:
            context = browser.new_context(service_workers="block")
            status = web._review(context, bill, key)
            assert status["status"] == "paused" and web.allowed_url(status["url"])
            banner = context.pages[0].locator("#on-your-side-review").inner_text()
            assert "Review paused · Nothing submitted" in banner
            checks.append({**status, "submitted": False, "browser": "Brave (headless)"})
            print(key, status["status"])
            context.close()
        browser.close()
    return checks


def run_case(pre=False, sites=False):
    name = "Dana" if pre else "Marcus"
    image = "sample_pre_bill.png" if pre else "sample_detroit_bill.png"
    size, income = (1, 65000) if pre else (2, 24000)
    result = analyze(ROOT / "assets" / image, size, income, True)
    plan, bill, audit = result["plan"], result["bill"], result["audit"]
    if pre:
        assert bill["owner_name"] == "Dana Ellis" and bill["parcel_id"] == "01000000-01"
        assert bill["principal_residence_percent"] == 0
        assert bill["taxable_value"] == 65000 and plan["pre_max"] == 1170
        assert plan["route"] == "pre"
    else:
        assert bill["owner_name"] == "Marcus Vance" and bill["parcel_id"] == "16029412"
        assert bill["winter_tax_due"] == 1180 and bill["due_date"] == "2027-01-15"
        assert bill["delinquent_balance"] == 640 and plan["route"] == "hope"
        assert plan["hope_exemption_tier"] == "100%"
        assert plan["estimated_annual_savings_dollars"] == 2575
    assert bill["parcel_id"] in plan["phone_script"] and not audit["submitted"]
    assert {call["stage"] for call in audit["claude"]} == {"vision", "strategy"}
    tavily = audit["tavily"]
    assert len(tavily["search"]) == 3 and tavily["extract"]["count"] > 0
    docs = result.pop("documents")
    assert [d["number"] for d in docs] == (["2368"] if pre else ["5737", "5739"])
    result["documents"] = [verify_pdf(d) for d in docs]
    assert [d["sha256"] for d in result["documents"]] == [
        d["sha256"] for d in audit["forms"]
    ]
    result["example"] = {
        "fictional": True,
        "file": image,
        "household_size": size,
        "annual_income": income,
        "owns_and_occupies": True,
    }
    if sites:
        audit["browser_reviews"] = review_sites(bill)
    save("sample_pre_log.json" if pre else "sample_action_log.json", result)
    print(name, plan["route"], audit["total_seconds"], "seconds")


def unreadable():
    image, trace = BytesIO(), []
    Image.new("RGB", (640, 840), "white").save(image, format="PNG")
    try:
        extract_bill(image.getvalue(), audit=trace)
    except ValueError as exc:
        assert trace and str(exc).startswith(("Use a City", "We couldn't read"))
        save(
            "unreadable.json",
            {
                "input": "Blank synthetic photo",
                "claude": trace,
                "handled_error": str(exc),
                "forms": [],
                "submitted": False,
            },
        )
        print("Blank photo stopped at vision.", exc)
    else:
        raise AssertionError("A blank image was incorrectly accepted as a bill")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    run_case(sites="--check-sites" in sys.argv)
    run_case(pre=True)
    unreadable()
    print("Passed 2 bills, 3 forms, 18 filled fields and 1 blank-photo rejection.")
