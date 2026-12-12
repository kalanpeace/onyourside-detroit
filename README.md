# OnYourSide Detroit

| OnYourSide Detroit | Build Day Detroit |
| --- | --- |
| **Track** | City Hall Decoded · Detroit, Michigan |
| **Problem** | A confusing tax letter can leave a homeowner unsure what they owe, which deadline applies or where to get help. |
| **Claude** | [Claude Opus 5.5](agent/extract_bill.py) reads bills and mail, identifies missing details and explains the next step. |
| **Tavily** | [Search + Extract](agent/research_detroit.py) check official pages. Two workflows build on those tools. [List](agent/free_help.py) finds local help and [Monitor](agent/hope_monitor.py) checks for changes to Detroit’s HOPE dates and income limits. |
| **Resident receives** | A plan, a call script and, when appropriate, an editable Michigan form to review and sign. Nothing is submitted automatically. |

[Detroit approved more than 15,000 homeowners for HOPE in 2025](https://detroitmi.gov/news/city-starts-outreach-earlier-year-connecting-qualified-homeowners-hope-property-tax-exemption). The app separates current tax, county debt and a missing school tax exemption so residents know which office to call.

![Demo of a fictional homeowner reviewing a plan, a draft and official guidance](demo.gif)

[App screenshot](proof/app.png) · [Homeowner plan](proof/plan.png) · [13 scenarios · 8 fictional uploads](USE_CASES.md) · [Live evaluation](proof/eval_results.md) · [Creation receipt](proof/creation_2368.json) · [PDF from that exact download](proof/download_2368.pdf)

## Try the live help search

Choose **Want more free local help?** on the first screen or after preparing a form. Type `48219`, then `48216`. The fifth digit reorders mapped offices without another paid search. **Back** returns to the same draft.

| What to check | How to verify it |
| --- | --- |
| [Tavily List workflow](agent/free_help.py) | Three Search calls plus Extract gather public pages. Python checks each phone in its listing. Claude selects supported services. Duplicate names and phone numbers are removed. |
| [Live run receipt](proof/local_help_check.json) | Five contacts from 14 distinct pages, with request IDs. Two offices had map locations. Other contacts remain available by phone. The full provider list stays out of Git. |
| [Local ZIP ranking](agent/help_distance.py) | The app uses [Detroit ZIP area centers](https://services2.arcgis.com/qvkbeam7Wirps6zC/ArcGIS/rest/services/City_of_Detroit_Zip_Code_Tabulation_Areas/FeatureServer/0) and public office parcels. It shows straight-line estimates and flags conflicting ZIPs. All 34 returned areas passed the ordering check. |

The directory shows up to six matches. Call first to confirm eligibility, cost and appointment availability. The ZIP field only sorts the results on this computer. Open **How Tavily and Claude checked these contacts** for the run details.

## Verify a form update

A resident can start with a mailed form and fill in details the photo cannot supply. Open **Fill in more fields** and choose **Update my PDF**. The new answers stay local. The app writes a new file and reads back every filled field before exposing the download. It leaves Social Security numbers, declarations and signatures to the resident.

| Official form | Follow-up questions | Browser downloads from fictional cases |
| --- | --- | --- |
| 2368 · Principal residence | Daytime phone, co-owner and different mailing address | [Six entries](proof/download_2368.pdf) → [Nine entries](proof/updated_2368.pdf) · [Receipt](proof/updated_2368.json) |
| 5737 · Property tax relief | Daytime phone, time at the home and mortgage company | [Six entries](proof/sample_filled_5737.pdf) → [Nine entries](proof/updated_5737.pdf) · [Receipt](proof/updated_5737.json) |

Open page two to see the official form after the detachable checklist. Both nine-entry examples came from new live browser runs. The six-entry files are separate baseline runs. The GIF shows the original draft step. No forms were signed or submitted.

**Why three hashes match.** With the same template, entered values and pinned dependencies, [PDF generation](agent/fill_pdf.py) is deterministic, so the [bill run](proof/sample_pre_log.json), [mail run](proof/sample_mail_log.json) and [browser download](proof/creation_2368.json) produced the same six-entry Form 2368 and SHA-256. The [nine-entry update](proof/updated_2368.json) has a different hash.

**Why the app prepares Form 5737.** [Detroit’s HOPE checklist](https://detroitmi.gov/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope) still lists Form 5739 separately. [Michigan’s State Tax Commission](https://www.michigan.gov/treasury/-/media/Project/Websites/treasury/STC/Bulletins/2025/Bulletin-15-of-2025---Procedural-Changes-for-2026.pdf#page=2) retired Form 5739 and incorporated the affirmation into [Form 5737, Part 3](assets/form_5737_blank.pdf). Ask Detroit’s [Board of Review](https://detroitmi.gov/government/boards/property-assessment-board-review) which additional documents the current city packet requires.

## Run locally

Use Python 3.11+, internet access and your own Anthropic and Tavily API keys. From the repository root, enter both keys in the local file.

```sh
(umask 077 && cp -n .env.example .env)
nano .env
./start.sh
```

The launcher installs dependencies in `.venv` and runs `streamlit run app.py` at [localhost:3000](http://localhost:3000). Browser assistance needs Brave. Set `BRAVE_PATH` for a nonstandard installation.

The launcher serves the [walkthrough](demo/index.html) at [localhost:3001](http://localhost:3001). If you started Streamlit directly, run `python3 -m http.server 3001 --bind 127.0.0.1 --directory demo` separately.

The [13 scenarios](USE_CASES.md) use **8 fictional uploads** drawn from five bills, two mailed forms and one county notice. Two scenarios use the same winter bill and four need no upload. The app processes each image live. [Sample inputs and expected values](tests/fixtures/fictional.json) are kept separate from the reader.

## Try it

- **A letter in the mail.** Choose **I got a letter**, upload **07** and select **What does this mean?** Confirm the home and download Form 5737 and its creation receipt. **08** shows a $640 prior-year balance and the Wayne County contact.
- **A missing bill.** Type `19922` in the opening box. Add street letters to narrow suggestions. Click a home or use the arrow keys and Enter. [Detroit parcel records](https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/Parcels_Current/FeatureServer/0) exclude names from this lookup and cannot establish payment deadlines or balances.
- **A possible tax reduction.** Upload **01** and choose **Check my options and prepare forms**. For Marcus, confirm ownership, two people and $24,000 annual income. His potential 2026 HOPE savings were **$2,575** if approved ($2,450 tax plus $125 off the waste fee). His $1,180 winter installment remains due. In **02**, Dana’s 0% Principal Residence Exemption (PRE) prompts a check of [up to 18 mills](https://www.michigan.gov/taxes/property/principal) on $65,000 of taxable value, or **up to $1,170** a year.

**As of December 12, 2026**, [Detroit’s HOPE application window](https://detroitmi.gov/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope) closed November 6. Confirm the next local packet with the Board of Review. [Wayne County automatically considers](https://detroitmi.gov/news/behind-detroit-property-taxes-hope-and-pays-may-help-you-keep-your-home) HOPE-approved Detroit homeowners with delinquent taxes for Pay As You Stay. Approval and savings are never guaranteed.

## How it works

The [Streamlit app](app.py) calls the modules below. [Tavily List](https://github.com/tavily-ai/skills/blob/main/skills/tasks/tavily-list/SKILL.md) and Monitor are workflows built with Tavily Search and Extract. The monitor uses Extract with a local comparison and runs while the app is open.

1. [Claude](agent/extract_bill.py) reads bills, [routes questions](agent/intake.py), [explains mail](agent/mail.py) and selects a public research topic. [Python checks](agent/strategize.py) income tiers and savings. Residents can translate explanations into Spanish, Arabic or Bengali, print a visit checklist or save a bill reminder.
2. [Tavily Search and Extract](agent/research_detroit.py) run three searches and check pages on Detroit, Wayne County and Michigan government domains. Only public topics go to Tavily. If a lookup fails, the app labels any previously verified guidance used within 24 hours. [Tavily Monitor](agent/hope_monitor.py) compares the official HOPE page with a local snapshot. Choose **Check for changes** or opt into daily checks while the tab stays open.
3. [Local PDF preparation](agent/pipeline.py) reads the saved fields back and checks the official pages. The receipt lists the timestamp, filename, verified fields, SHA-256 and submission status. The app drafts [5737](https://www.michigan.gov/treasury/local/stc/poverty-exemption-forms-and-policy-related-to-pa-253-of-2020) or [2368](https://www.michigan.gov/en/taxes/property/forms/instructions/principal-residence-exemption-forms), leaving signatures and sensitive declarations blank.
4. [Playwright opens Brave](agent/browser_agent.py), highlights the relevant guidance and pauses for review. It can fill clearly labeled fields on an open HOPE page. When fields are unavailable, it provides a separate local reference tab. **Nothing is submitted.**

## Inspect the evidence

| Live run | Saved result |
| --- | --- |
| Marcus and Dana | [HOPE log](proof/sample_action_log.json) · [5737 PDF](proof/sample_filled_5737.pdf) · [PRE log](proof/sample_pre_log.json) · [2368 PDF](proof/sample_filled_2368.pdf) |
| Mailed form | [Opus read Form 2368 and produced a Spanish explanation](proof/sample_mail_log.json) |
| Bill reading | [Opus matched 55 of 55 fields](proof/eval_results.md), including 15 left blank. [A blank image stopped drafting](proof/unreadable.json). Five synthetic variants of one layout cannot establish real-world accuracy. |
| Earlier Sonnet comparison | [Same questions with and without Tavily](proof/comparison.json). Live evidence supplied deadlines, but the model blurred two phone lines’ roles. The app checks contacts by office. |

```sh
uv pip install --python .venv/bin/python -r requirements-dev.txt
./check.sh          # Offline lint, formatting and unit tests
./check.sh --live   # Also run live bills, headless Brave, mail, help and evaluation
.venv/bin/python -m scripts.check_help   # Only the live help and ZIP checks
```

The two bill logs omit the contact directory. Live checks use API credits. The GIF shortens wait times. The forms in the live evaluation and the separate browser download were created in different sessions. For the browser recording, compare `shasum -a 256 proof/download_2368.pdf` with the SHA-256 in `proof/creation_2368.json`.

## Privacy and limits

The app runs locally. Anthropic receives uploaded images, questions and relevant household details. Address searches go to Detroit’s ArcGIS service. Cover private numbers and signatures before uploading. A website may receive typed data before submission. Keep `.env`, `data/` and `outputs/` private. Drafts remain on disk. This independent guide cannot determine eligibility, extend a deadline or stop foreclosure.

[MIT license](LICENSE) for the software. Government forms retain their source terms. Images via Wikimedia Commons include [Detroit skyline by TheWxResearcher, CC0](https://commons.wikimedia.org/wiki/File:Detroit_Skyline_from_Windsor_2026-07-28_1026.jpg) and [MorningSide homes by Candice Williams, public domain](https://commons.wikimedia.org/wiki/File:MorningSide_habitat_homes.jpg).
