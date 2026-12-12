# OnYourSide Detroit

**Turn a Detroit property tax bill into a plan for keeping your home.**

Upload a bill or find a Detroit home by address. Claude Opus 5.5 reads the bill and Tavily checks government guidance.

Review possible savings, download editable Michigan forms and call the right office with a personalized script. **Nothing is filed automatically.**

![A homeowner checks a sample bill, previews a draft and opens Detroit’s guidance in Brave](demo.gif)

[Opening screen](proof/app.png) · [Homeowner plan](proof/plan.png) · [Filled application](proof/sample_filled_5737.pdf) · [Live run log](proof/sample_action_log.json) · [Five-bill evaluation](proof/eval_results.md)

[Five resident questions](USE_CASES.md) · Lower my bill · Catch up on back taxes · Check my home exemption · Replace my bill · Get help applying

## Try two fictional households

1. **Marcus · Tax help → Prepare my forms** for a two-person household earning $24,000. Under the 2026 HOPE rules, Marcus could save **$2,575 per year** if approved ($2,450 tax + half the $250 waste fee). The 2026 filing window is closed. His **$1,180 winter installment** is still due January 15, 2027. He needs to call the county now about **$640 in prior debt**.
2. **Dana · No PRE → Prepare my forms** for a bill showing 0% Principal Residence Exemption (PRE). Her $65,000 taxable value × [up to 18 mills](https://www.michigan.gov/taxes/property/principal) means **up to $1,170 per year**. She gets Form 2368 and a prompt to confirm eligibility with the assessor.
3. Open **Go to the official site**. Brave highlights the relevant section and pauses. When the application window is closed, it shows a deadline and a local reference card.

## Why Detroit

[Detroit reports more than 15,000 homeowners received HOPE approval in 2025](https://detroitmi.gov/news/city-starts-outreach-earlier-year-connecting-qualified-homeowners-hope-property-tax-exemption). One family may need three offices for current taxes, old debt and a missing exemption.

| Homeowner question | Guidance checked December 12, 2026 |
| --- | --- |
| Can I still file for HOPE? | [Detroit’s Homeowners Property Exemption](https://detroitmi.gov/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope) closed November 6 at 4:30 p.m. Prepare for 2027 and confirm the next packet. The Board of Review decides, subject to a $12,000 household asset limit. |
| What about old debt? | [Wayne County automatically considers](https://detroitmi.gov/news/behind-detroit-property-taxes-hope-and-pays-may-help-you-keep-your-home) HOPE-approved Detroit homeowners with delinquent taxes for Pay As You Stay (PAYS). Call **313-224-5990** now about your own deadline. |
| I lost my bill. | Search [Detroit’s public parcel records](https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/Parcels_Current/FeatureServer/0). The lookup excludes taxpayer names and cannot establish what is owed or when. Call **313-224-3560** for a replacement. |
| Does the veterans deadline apply to me? | Detroit lists **December 23, 2026 at 4:30 p.m. EST** for receipt of [Form 5107 and supporting documents](https://detroitmi.gov/node/80326) in person or by drop box. Deadline guidance only. |

## Run locally

Use Python 3.11+ and an internet connection. From the repository root, enter your own `ANTHROPIC_API_KEY` and `TAVILY_API_KEY` in the local file. The [template](.env.example) contains blank placeholders.

```sh
(umask 077 && cp -n .env.example .env)
nano .env
./start.sh
```

Open [localhost:3000](http://localhost:3000) in Brave. The launcher installs pinned packages in a virtual environment. With dependencies installed, `streamlit run app.py` also works. Set `BRAVE_PATH` in your shell if Brave is outside the standard macOS location. Direct links remain available without automation.

## How a bill becomes a plan

```text
Photo → Claude Vision ─────┐
                           ├→ Tavily Search + Extract → Claude reasoning + checked math
Address → Detroit parcels ─┘                              ↓
                                   Editable PDFs → Brave review → homeowner decides
```

- [Vision](agent/extract_bill.py) labels each field read, missing or uncertain. Uncertain values are cleared. Incomplete identity or an unclear photo stops form preparation.
- [Tavily](agent/research_detroit.py) runs three public searches and extracts primary pages. Only `detroitmi.gov`, `waynecountymi.gov` and `michigan.gov` and their www hosts are accepted. Opus chooses a permitted topic from the bill. Only that label or the selected resident question changes the public query. The app checks phone numbers in a [dated directory](detroit_sources.json) against retrieved pages. Search terms contain no personal details. If live retrieval fails, a clearly marked copy of previously verified public guidance can be used for up to 24 hours. Without one, the run stops. Claude still needs a connection.
- [Reasoning](agent/strategize.py) combines the household, bill and retrieved rules. Python checks the income thresholds and dollar math. Without the annual tax and separate fee, the app withholds the HOPE dollar estimate. The 10% tier requires foreclosure risk or at least 20% income loss. Use `CLAUDE_MODEL` to override the default reasoning model, Claude Opus 5.5.
- [PDF preparation](agent/fill_pdf.py) fills known fields and leaves sensitive declarations, dates and signatures for review. [Playwright](agent/browser_agent.py) can fill clearly labeled fields on an open HOPE page. It never submits or follows an external scheduler automatically.
- Homeowners can print a visit checklist, save a dated bill reminder and request a [translated explanation](agent/language.py) in Spanish, Arabic or Bengali. The official PDFs stay in English.

## Inspect the evidence

| Test | Inspect the result |
| --- | --- |
| Marcus | [Action log](proof/sample_action_log.json) · [5737 application](proof/sample_filled_5737.pdf) · [5739 affirmation](proof/sample_filled_5739.pdf) |
| Dana | [Action log](proof/sample_pre_log.json) · [2368 affidavit](proof/sample_filled_2368.pdf) |
| Missing information | [Blank image stopped before drafting](proof/unreadable.json) · [55/55 fields on five synthetic bills](proof/eval_results.md). Claude read 40 printed values and left all 15 unavailable fields blank. All five examples share one layout. |
| What did Tavily change? | [Paired run](proof/comparison.json) with Claude Sonnet 5.5. With identical questions and instructions, Claude alone declined to confirm all three answers. With live evidence, it found both precise deadlines and the contact numbers. It blurred the roles of the phone lines. Use **313-628-0722** for Board questions and **866-313-2520** for application help. |

The end-to-end logs use Opus 5.5. The paired comparison and five-bill evaluation used Sonnet 5.5. Logs record the model and request IDs. Repeated runs and real photos may differ.

```sh
source .venv/bin/activate
python -m unittest discover -s tests   # Offline rules and input checks
python test_pipeline.py                # Live cases, PDF fields and unreadable photo
python eval.py                         # Live transcription check
python -m scripts.compare_evidence      # Live paired comparison
```

Live runs use API credits. Append `--check-sites` to `python test_pipeline.py` to test all four review destinations in background Brave. The in-app button opens a visible Brave window. The GIF shortens waiting time and shows the same review module running in the background.

## Built on December 12

The team connected the live bill reader and local rule checks, prepared three editable form types, tested the four review destinations, and verified both example households from a clean clone. The benefit amount for 2027 remains unknown.

## Privacy and scope

Streamlit and PDF generation run locally. Anthropic receives the uploaded photo and relevant household details. Address search sends the street query to the city’s ArcGIS service. An official website may receive data entered in its fields even before submission. Review every draft and keep your payment deadlines. Uploaded photos are processed in memory. Drafts remain in the ignored local outputs folder. This independent tool provides information, not legal advice. It cannot determine eligibility, file a claim or stop foreclosure.

Keep `.env`, `data/` and `outputs/` private. They are ignored by Git. Development hooks block commits of runtime outputs. Only reviewed demonstration copies using fictional households appear in [proof](proof/).

[MIT license](LICENSE) for the software. Government forms retain their source terms. Michigan Treasury publishes [5737 and 5739](https://www.michigan.gov/treasury/local/stc/poverty-exemption-forms-and-policy-related-to-pa-253-of-2020) and [2368](https://www.michigan.gov/en/taxes/property/forms/instructions/principal-residence-exemption-forms). Photos via Wikimedia Commons include [Detroit skyline by TheWxResearcher, CC0](https://commons.wikimedia.org/wiki/File:Detroit_Skyline_from_Windsor_2026-07-28_1026.jpg) and [MorningSide homes by Candice Williams, public domain](https://commons.wikimedia.org/wiki/File:MorningSide_habitat_homes.jpg).

Next we plan to explore DTE Energy bills, Detroit water assistance and homeowner-approved live chat.
