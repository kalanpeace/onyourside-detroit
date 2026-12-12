# Live tax bill reading check

**5/5 notices matched all fields. 55/55 fields matched overall.**

Claude Vision returned 40/40 printed values correctly. It left 15/15 absent or unreadable values blank.

Run on 2026-12-12 19:09 UTC with `claude-opus-5-5`. The production reader received only the image and its transcription instructions.

| Fictional notice | What this tests | Printed | Blank | Result |
|---|---|---:|---:|---|
| [sample_detroit_bill.png](../assets/sample_detroit_bill.png) | Separate winter, annual, waste and overdue amounts | 9/9 | 2/2 | Pass |
| [sample_pre_bill.png](../assets/sample_pre_bill.png) | Keep 0% PRE, $65,000 taxable value and 01000000-01 distinct | 10/10 | 1/1 | Pass |
| [sample_winter_only.png](../assets/sample_winter_only.png) | Read the grayscale scan, $0 debt and final parcel dot without inventing annual tax | 8/8 | 3/3 | Pass |
| [sample_arrears.png](../assets/sample_arrears.png) | Separate the property from the mailing address and $3,905.11 in arrears from $716.25 due | 9/9 | 2/2 | Pass |
| [sample_cropped.png](../assets/sample_cropped.png) | Leave the cropped parcel, date and annual amount unknown | 4/4 | 7/7 | Pass |

## Mismatches

No field mismatches in this run.

## What this check cannot tell us

The [cropped photo](../assets/sample_cropped.png) leaves the annual tax label visible but cuts off its amount, the parcel ID and the due date. A homeowner needs a complete photo to verify those values. Even a correct reading of the winter installment cannot establish annual savings.

Five synthetic variations of one layout cannot establish accuracy for real Detroit notices, glare or handwriting. This check measures transcription only. It does not validate a tax determination or a filing.

## Reproduce

From the project root, run `python eval.py` with the dependencies installed and an Anthropic API key in `.env`. This incurs live API usage. Repeated runs may differ.

The [fixture definitions](../scripts/generate_sample_bill.py) specify all expected fields. Dates use ISO format. Issuer wording ignores case and punctuation. Other text, parcel punctuation, amounts, percentages and missing values must match exactly.

## Live request receipts

- `msg_011ChxMjrcGhpozsExb6Ap7f` · 3.7 s
- `msg_011ChxMk8B9Wz2kKKaGy1NMP` · 3.22 s
- `msg_011ChxMkPNTFZzA5NXTHMFzL` · 4.1 s
- `msg_011ChxMkfhxuAsMiVvCXvXri` · 3.72 s
- `msg_011ChxMkvvFpMmG7DnUtvLPa` · 3.14 s
