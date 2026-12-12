"""Run live Claude Vision on the five synthetic notices. No household uploads are read."""

import os
import re
import sys
from dataclasses import asdict
from datetime import UTC, datetime

from agent.extract_bill import ROOT, Bill, extract_bill
from scripts.generate_sample_bill import NOTICES, generate

REPORT = ROOT / "outputs" / "eval_results.md"
CHECKS = {
    "sample_detroit_bill.png": "Separate winter, annual, waste and overdue amounts",
    "sample_pre_bill.png": "Keep 0% PRE, $65,000 taxable value and 01000000-01 distinct",
    "sample_winter_only.png": "Read the grayscale scan, $0 debt and final parcel dot without inventing annual tax",
    "sample_arrears.png": "Separate the property from the mailing address and $3,905.11 in arrears from $716.25 due",
    "sample_cropped.png": "Leave the cropped parcel, date and annual amount unknown",
}


def matches(field, expected, actual):
    if field == "issuer" and isinstance(actual, str):
        # Heading lines may be joined with a comma, dash or space.
        return re.findall(r"\w+", expected.casefold()) == re.findall(
            r"\w+", actual.casefold()
        )
    return expected == actual


def evaluate():
    rows, differences, requests = [], [], []
    hits = blanks = printed = passed = 0
    for filename, notice in NOTICES.items():
        expected = asdict(notice)
        if set(expected) != set(Bill.model_fields):
            raise ValueError(
                "The notice fields and the production extraction schema differ."
            )
        image = ROOT / "assets" / filename
        if not image.is_file():
            generate(filename)
        actual = extract_bill(image, audit=requests)
        misses = []
        known = sum(value is not None for value in expected.values())
        correct = absent = 0
        for field, value in expected.items():
            if matches(field, value, actual[field]):
                if value is None:
                    absent += 1
                else:
                    correct += 1
            else:
                misses.append(field)
                differences.append(
                    f"- `{filename}` · `{field}` expected `{value!r}`, received `{actual[field]!r}`."
                )
        passed += not misses
        hits += correct
        printed += known
        blanks += absent
        status = "Pass" if not misses else f"Check {', '.join(misses)}"
        print(f"{filename}  {correct + absent}/{len(expected)}  {status}", flush=True)
        rows.append(
            f"| [{filename}](../assets/{filename}) | {CHECKS[filename]} | {correct}/{known} | {absent}/{len(expected) - known} | {status} |"
        )
    total = len(NOTICES) * len(Bill.model_fields)
    models = ", ".join(sorted({r["model"] for r in requests}))
    checked = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    summary = f"{passed}/{len(NOTICES)} notices matched all fields. {hits + blanks}/{total} fields matched overall."
    lines = [
        "# Live tax bill reading check",
        "",
        f"**{summary}**",
        "",
        f"Claude Vision returned {hits}/{printed} printed values correctly. It left {blanks}/{total - printed} absent or unreadable values blank.",
        "",
        f"Run on {checked} with `{models}`. The production reader received only the image and its transcription instructions.",
        "",
        "| Fictional notice | What this tests | Printed | Blank | Result |",
        "|---|---|---:|---:|---|",
        *rows,
        "",
        "## Mismatches",
        "",
        *(differences or ["No field mismatches in this run."]),
        "",
        "## What this check cannot tell us",
        "",
        "The [cropped photo](../assets/sample_cropped.png) leaves the annual tax label visible but cuts off its amount, the parcel ID and the due date. A homeowner needs a complete photo to verify those values. Even a correct reading of the winter installment cannot establish annual savings.",
        "",
        "Five synthetic variations of one layout cannot establish accuracy for real Detroit notices, glare or handwriting. This check measures transcription only. It does not validate a tax determination or a filing.",
        "",
        "## Reproduce",
        "",
        "From the project root, run `python eval.py` with the dependencies installed and an Anthropic API key in `.env`. This incurs live API usage. Repeated runs may differ.",
        "",
        "The [fixture definitions](../scripts/generate_sample_bill.py) specify all expected fields. Dates use ISO format. Issuer wording ignores case and punctuation. Other text, parcel punctuation, amounts, percentages and missing values must match exactly.",
        "",
        "## Live request receipts",
        "",
        *[f"- `{r['message_id']}` · {r['seconds']} s" for r in requests],
    ]
    report = "\n".join(lines) + "\n"
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(report, encoding="utf-8")
    print(summary, REPORT.relative_to(ROOT))
    return 1 if differences else 0


if __name__ == "__main__":
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY in .env to run the live vision check.")
    sys.exit(evaluate())
