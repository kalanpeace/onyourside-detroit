# OnYourSide Detroit

A Detroit homeowner can turn a tax bill or street address into prefilled Michigan forms, a savings estimate when the bill supports it, and a call script for the right office.

**Five ways to start** · I can’t afford my taxes · I owe back taxes · My exemption is missing · I lost my bill · I need help applying

## Live demo

Open [the local app](http://localhost:3000). Select **Marcus** and **Run OnYourSide Agent**. Check the figures, preview the filled state application and download it. Switch to **Dana** to see how a missing principal residence exemption leads to a different form.

[Read the homeowner walkthrough](USE_CASES.md)

## Run locally

Use a Python 3.11+ virtual environment. Fill in the two keys in the ignored local file.

```sh
pip install -r requirements.txt
cp -n .env.example .env && ${EDITOR:-nano} .env
streamlit run app.py
```

**No automatic filing.** Only the Board of Review can approve HOPE. The 2026 window closed November 6. Get ready for the next cycle and contact Wayne County separately for old debt.
