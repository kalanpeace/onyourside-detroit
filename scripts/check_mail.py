"""Live test with fictional mail only. Run python -m scripts.check_mail."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader

from agent.intake import route_question
from agent.language import translate_plan
from agent.mail import confirmed_fields, read_mail
from agent.pipeline import prepare_form
from agent.research_detroit import official_url
from scripts.generate_sample_bill import FIXTURES, NOTICES, ROOT

CHECK = FIXTURES["mail_check"]
ENCLOSURE = FIXTURES["mail"][CHECK["kind"]]
PHOTO = ROOT / "assets" / ENCLOSURE["file"]
QUESTION = CHECK["question"]


def verify_draft(document):
    number = document["number"]
    assert number == CHECK["kind"]
    pdf = PdfReader(BytesIO(document["data"]))
    values = {key: str(field.get("/V", "")) for key, field in pdf.get_fields().items()}
    filled = {k: v for k, v in values.items() if v not in ("", "/Off")}
    assert filled == FIXTURES["expected_pdf_fields"][number]
    blank = FIXTURES["required_blank_fields"][number]
    assert all(not values[key] for key in blank)
    original = PdfReader(ROOT / "assets" / f"form_{number}_blank.pdf").pages[0]
    official = pdf.pages[1]  # The detachable checklist is page 0.
    assert official.get_contents().get_data() == original.get_contents().get_data()
    assert len(official.annotations or []) == len(original.annotations or [])
    return {
        "form": document["number"],
        "sha256": sha256(document["data"]).hexdigest(),
        "filled_fields": filled,
        "verified_blank": blank,
        "signature_lines_unchanged": True,
    }


def main():
    start = datetime.now(UTC).isoformat()
    route = route_question(QUESTION)
    assert route["goal"] == CHECK["goal"]
    trace = route.pop("audit")
    print("Mail question routed. Reading the synthetic photograph.", flush=True)
    result = read_mail(PHOTO)
    trace.extend(result["audit"]["claude"])
    tavily = result["audit"]["tavily"]
    assert not tavily["cached"] and len(tavily["search"]) == 3
    assert tavily["extract"]["request_id"] and tavily["extract"]["count"] > 0
    assert all(s["request_id"] for s in tavily["search"])
    assert all(official_url(s["url"]) for s in result["sources"])
    item = result["reading"]
    assert (
        result["topic"] == CHECK["topic"]
        and item["kind"] == CHECK["kind"]
        and item["action_date"] == CHECK["action_date"]
    )

    # Use only the three independently known details from the fictional insert.
    resident = NOTICES[ENCLOSURE["bill"]]
    entered = confirmed_fields(
        item["owner_name"], item["property_address"], item["parcel_id"]
    )
    assert entered == confirmed_fields(
        resident.owner_name, resident.property_address, resident.parcel_id
    )
    for search in tavily["search"]:
        assert not any(v in search["query"] for v in entered.values())
    draft = verify_draft(prepare_form(item["kind"], entered))
    spanish = translate_plan(result["plan"], CHECK["language"], audit=trace)
    assert (
        CHECK["kind"] in spanish["next_step"]
        and spanish["summary"] != result["plan"]["summary"]
    )
    assert {t["stage"] for t in trace} == {"intake", "mail_vision", "translation"}
    assert all(t["model"] and t["message_id"] for t in trace)
    assert result["audit"]["submitted"] is False
    receipt = {
        "example": {"fictional": True, "file": PHOTO.name, "question": QUESTION},
        "route": route,
        "reading": item,
        "plan": result["plan"],
        "spanish": spanish,
        "confirmed_fields": entered,
        "document": draft,
        "filing_checks": result["filing_checks"],
        "sources": result["sources"],
        "audit": {
            "started_at": start,
            "finished_at": datetime.now(UTC).isoformat(),
            "claude": trace,
            "tavily": tavily,
            "submitted": False,
        },
    }
    path = ROOT / "outputs" / "sample_mail_log.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Verified Form {draft['form']}, {len(draft['filled_fields'])} filled fields, English and {CHECK['language']}, and no submission."
    )
    print(
        f"{len(trace)} Claude calls, 3 Tavily searches, {tavily['extract']['count']} pages extracted."
    )
    print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
