"""OnYourSide Detroit • a homeowner's bill, plan and printable forms."""

from base64 import b64encode
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import anthropic
import streamlit as st

from agent.research_detroit import DIRECTORY, HOPE_URL, PAYS_URL, PRE_URL, VETERANS_URL
from agent.take_home import build_sheet, calendar_reminder

ASSETS = Path(__file__).parent / "assets"
SAMPLES = {
    "Marcus": ("sample_detroit_bill.png", 2, 24000, "Tax help"),
    "Dana": ("sample_pre_bill.png", 1, 65000, "No PRE"),
}
NEEDS = {
    "hope": (
        "I can’t afford my tax bill",
        "home",
        "HOPE closed Nov 6, 2026. Prepare for 2027. Ask about payments now.",
    ),
    "pays": (
        "I owe back taxes",
        "calendar_month",
        "Approved for HOPE and behind on taxes? Wayne County considers you for PAYS automatically.",
    ),
    "pre": (
        "My home exemption is missing",
        "fact_check",
        "Check for a missing home exemption. We’ll prepare Form 2368 if needed.",
    ),
    "lost": (
        "I lost my bill",
        "location_on",
        "Search for your home. To replace your bill, call 313-224-3560.",
    ),
    "help": (
        "I need help applying",
        "call",
        "Call 866-313-2520 for free help with Detroit’s HOPE packet.",
    ),
}
state = st.session_state


def header():
    photo = b64encode((ASSETS / "detroit.jpg").read_bytes()).decode()
    st.html(
        """<style>
    [data-testid="stHeader"],[data-testid="stToolbar"] {display:none}
    .stMainBlockContainer {max-width:1220px;padding:1rem 2rem 2.5rem}
    .st-key-intake,.st-key-plan {background:white;border:1px solid #dde2da;
        border-radius:20px;padding:clamp(16px,1.8vw,26px);box-shadow:0 5px 14px #092c4114;gap:10px}
    .oys-hero {--photo:url(data:image/jpeg;base64,PHOTO);background-color:#0c2d42;background-image:linear-gradient(90deg,#0c2d42 35%,
        #0c2d42eb 49%,#0c2d4200 83%),var(--photo);
        background-size:100% 100%,65% auto;background-position:center,right 56%;
        background-repeat:no-repeat;border-radius:20px;padding:21px 30px}
    .oys-hero h1,.oys-title {font-family:Georgia,serif;font-weight:500;letter-spacing:-.035em;
        text-wrap:balance;padding:0;line-height:1.1;margin:0}
    .oys-hero h1 {font-size:clamp(34px,3.8vw,50px);color:#fff}
    .oys-hero h1 span {color:#a5edd4}
    .oys-hero p {font-size:17px;max-width:54%;margin:10px 0 0;line-height:1.4;color:white}
    .oys-title {font-size:clamp(25px,2.4vw,32px);color:#112f43}
    .oys-note,.oys-step,.oys-line {font-size:15px;line-height:1.45;color:#435d68}
    .oys-note {font-size:14px}
    .st-key-plan details summary:after {content:"+";margin-left:auto;font-size:21px;color:#006656}
    .st-key-plan details[open] summary:after {content:"−"}
    .oys-label {font-size:14px;font-weight:650;color:#294858}
    .st-key-plan [class*="st-key-need_"] button {justify-content:flex-start;min-height:58px;
        text-align:left;border-radius:13px;padding:12px 18px;gap:12px;border-color:#c5d6d4}
    .st-key-plan [class*="st-key-need_"] button[kind=secondary] {background:#f8fbfa;color:#11394a}
    .st-key-plan [class*="st-key-need_"] button[kind=secondary]:hover {border-color:#006d5b;background:#ecf8f1}
    .st-key-plan [class*="st-key-need_"] button::after {content:"›";font-size:25px;margin-left:auto;line-height:1}
    .st-key-plan [class*="st-key-need_"] button p {font-size:17px;text-align:left}
    .st-key-plan [class*="st-key-need_"] button[kind=secondary] [data-testid=stIconMaterial] {color:#006d5b}
    .oys-hint {background:#eff6f4;padding:14px 16px;border-radius:12px;font-size:15px;color:#194c43}
    .oys-hero p,.oys-note,.oys-line,.oys-hint {text-wrap:pretty}
    .st-key-intake [data-testid="stFileUploaderDropzone"] {padding:.65rem;border-color:#719388;
        background:#f6faf9;border-radius:12px}
    .st-key-intake [data-testid="stFileUploaderDropzone"] small {display:none}
    .st-key-intake [data-testid="stFileUploaderDropzone"] span {font-size:14px}
    .st-key-intake [data-testid="stHorizontalBlock"] {flex-wrap:nowrap;gap:10px;align-items:end}
    .st-key-intake [data-testid="stHorizontalBlock"] [data-testid="stColumn"] {min-width:0}
    .st-key-intake [data-testid="stVerticalBlock"] {gap:10px}
    .st-key-intake [data-testid="stWidgetLabel"] p {font-size:15px;font-weight:550}
    .st-key-intake button[kind],.st-key-plan button[kind],.st-key-plan summary {min-height:44px}
    .st-key-intake button[kind=primary],.st-key-plan button[kind=primary] {min-height:50px}
    .st-key-intake button[kind] p,.st-key-plan button[kind] p {font-weight:600;font-size:15px}
    .st-key-intake button[kind=secondary] p {font-size:14px}
    .st-key-intake button[kind=primary] p,.st-key-plan button[kind=primary] p {font-size:16px}
    .st-key-plan a {color:#046755;text-underline-offset:3px}
    .oys-money {padding:19px 22px;border-radius:15px;background:#0e3a41;color:white}
    .oys-money strong {display:block;color:#aaf5da;font-size:clamp(36px,4.2vw,54px);
        font-weight:600;line-height:1.2;letter-spacing:-.035em}
    .oys-money div {font-size:15px;line-height:1.5;color:#e3f4f4}
    .oys-step {margin:12px 0}
    .oys-phone {border-left:3px solid #21866f;padding-left:13px;font-size:16px}
    .oys-phone a {font-weight:650;display:inline-block;margin-right:8px}
    .st-key-intake [data-testid="stButtonGroup"] button {flex:1;min-height:40px}
    .st-key-intake div[data-testid="stSegmentedControl"] button {min-height:40px}
    .st-key-intake .st-key-run button {min-height:50px}
    .st-key-plan [data-testid="stExpander"] summary {background:#fbfcfa}
    .st-key-plan [data-testid="stDownloadButton"] {width:100%}
    .oys-step b {margin-right:10px;color:#006d5b}
    .oys-current {font-weight:650;color:#006458}
    .oys-powered {font-size:14px;font-weight:450;color:white;letter-spacing:.01em;margin:0 0 3px}
    .oys-powered b {font-weight:700}
    .oys-powered span {color:#a5edd4}
    .oys-proof {display:flex;align-items:center;justify-content:space-between;gap:5px 10px;flex-wrap:wrap;
        font-size:14px;line-height:1.2;color:#0a5649;font-weight:600}
    .oys-proof span {display:inline-block}
    .oys-money {position:relative;overflow:hidden;padding:17px 20px}
    .oys-money.hasform {padding-right:27%}
    .oys-money .paper {position:absolute;right:4%;width:19%;top:20px;transform:rotate(5deg);box-shadow:0 4px 16px #001c21a1;background:white;border-radius:3px}
    .st-key-plan [class*="st-key-need_"] button > div {justify-content:flex-start!important; margin-right:auto}
    .st-key-plan [class*="st-key-need_"] button p {font-size:17px!important;text-align:left}
    .st-key-plan [class*="st-key-need_"] button {min-height:56px!important;}
    .st-key-plan [class*="st-key-need_"] button span {font-size:1.3rem}
    .st-key-plan [data-testid=stExpander] summary p {font-weight:570;font-size:16px}
    .st-key-intake [data-testid="stWidgetLabel"] p {font-size:16px}
    .st-key-intake [data-testid="stNumberInput"] input {font-size:17px}
    .oys-pill {font-size:15px;font-weight:600;color:#894912;background:#fff6df;padding:10px 14px;border-radius:10px}
    .oys-link {font-size:14px;display:block;line-height:1.35}
    .oys-phone {margin-bottom:2px}
    .oys-hero p {font-size:18px;margin-top:5px}
    .st-key-plan [data-testid=stExpander] summary {border-radius:10px}
    @media(max-width:520px) {
      .oys-money .paper{display:none}
      .oys-money.hasform{padding-right:15px}
      .oys-proof{font-size:13px}
      .oys-powered{font-size:13px}
    }
    @media (max-width:930px) {
      .stMainBlockContainer {padding:.85rem}
      .oys-hero p {max-width:66%}
      .oys-hero {padding:22px;background-size:100% 100%,72% auto}
    }
    @media (max-width:720px) {
      .oys-hero {background-image:linear-gradient(90deg,#0c2d42 5%,#0c2d42a8),
          var(--photo);background-size:cover}
      .oys-hero p {font-size:15px;max-width:100%}
      .oys-hero h1 {font-size:31px}
      .st-key-intake,.st-key-plan {padding:16px}
      .st-key-intake [data-testid="stWidgetLabel"] p {font-size:14px}
    }
    </style>""".replace("PHOTO", photo)
    )
    st.html("""<div class="oys-hero">
        <div class="oys-powered">Powered by <b>Claude</b> <span>+</span> <b>Tavily</b></div>
        <h1>OnYourSide <span>Detroit</span></h1>
        <p>Property tax help for Detroit homeowners.</p>
    </div>""")


def title(text):
    st.html(f'<h2 class="oys-title">{escape(text)}</h2>')


def note(text, style="note"):
    st.html(f'<div class="oys-{style}">{escape(text)}</div>')


def invalidate():
    state.pop("result", None)
    state.pop("browser_result", None)
    state.pop("translations", None)
    state.pop("language", None)


def sample(name):
    invalidate()
    _, state.people, state.income, _ = SAMPLES[name]
    state.owner = True
    state.sample_name = name
    if state.need in ("lost", "help"):
        state.need = None
    state.upload_version += 1


def change_upload():
    invalidate()
    state.sample_name = None


def bill_input():
    upload = st.file_uploader(
        "Upload a photo of your Detroit property tax bill (JPG, PNG or WebP)",
        type=["png", "jpg", "jpeg", "webp"],
        on_change=change_upload,
        key=f"bill_{state.upload_version}",
        label_visibility="collapsed",
    )
    note("Try a sample bill", "label")
    for col, (name, (_, _, _, reason)) in zip(st.columns(2), SAMPLES.items()):
        col.button(
            f"{name} · {reason}",
            key=f"sample_{name}",
            on_click=sample,
            args=(name,),
            width="stretch",
        )
    image = upload.getvalue() if upload else None
    if state.sample_name:
        image = (ASSETS / SAMPLES[state.sample_name][0]).read_bytes()
        with st.expander(
            f"{state.sample_name}’s sample loaded · View bill",
            icon=":material/check_circle:",
        ):
            st.image(
                image, width="stretch", alt=f"{state.sample_name}’s fictional tax bill"
            )
    return image


def clear_address():
    invalidate()
    state.pop("matches", None)
    state.pop("chosen_record", None)
    state.pop("draft_name", None)
    state.owner = False


def fill_address(street):
    clear_address()
    state.street = street
    state.request_match = True
    state.owner = False


def address_input():
    query = st.text_input(
        "Detroit house number and street",
        key="street",
        placeholder="Type a few letters, e.g. 2247 Glad",
        on_change=clear_address,
        max_chars=100,
    )
    note("Example home searches", "label")
    examples = st.columns(2)
    for col, street in zip(examples, ("2247 Gladstone St", "6533 E Jefferson Ave")):
        col.button(
            street,
            key="example_" + street.split()[0],
            on_click=fill_address,
            args=(street,),
            width="stretch",
        )
    search = st.button(
        "Find my home",
        width="stretch",
        icon=":material/search:",
        disabled=not query.strip(),
        key="search_home",
    )
    auto = state.pop("request_match", False)
    if query.strip() and (auto or search or "matches" not in state):
        clear_address()
        try:
            from agent.address import suggest_homes

            with st.spinner("Finding Detroit homes…"):
                state.matches = suggest_homes(query)
        except (OSError, ValueError, RuntimeError):
            st.warning(
                "City records are unavailable. Try a bill photo, or call 313-224-3560."
            )
            return None
    matches = state.get("matches")
    if matches is None:
        note("Try a Detroit address above. Only taxable homes are listed.")
        return None
    if not matches:
        st.warning(
            "No taxable Detroit home matched. Check the street, or try your bill photo."
        )
        return None
    if len(matches) > 1:
        selected = st.radio(
            "Pick your home",
            range(len(matches)),
            index=None,
            format_func=lambda i: matches[i]["property_address"],
            key="chosen_record",
            on_change=invalidate,
        )
        if selected is None:
            return None
    else:
        selected = 0
    row = matches[selected]
    note(row["property_address"], "label")
    note("Parcel " + row["parcel_id"] + " · Detroit assessor records")
    if row.get("principal_residence_percent") == 0:
        note("This home shows 0% PRE. That can be correct for a rental.")
    source_link(
        row["source_url"],
        "City parcel record",
        datetime.now(ZoneInfo("America/Detroit")).date(),
    )
    owner = st.text_input(
        "Name for the draft (optional)",
        key="draft_name",
        max_chars=90,
        on_change=invalidate,
    )
    return {**row, "owner_name": owner.strip() or None}


def intake():
    defaults = {
        "upload_version": 0,
        "sample_name": None,
        "people": 2,
        "income": 24000,
        "owner": True,
        "goal": "auto",
        "need": None,
    }
    for key, value in defaults.items():
        state.setdefault(key, value)
    title("Start here")
    mode = st.segmented_control(
        "How would you like to start?",
        ["Bill photo", "Detroit address"],
        default="Bill photo",
        required=True,
        width="stretch",
        label_visibility="collapsed",
        key="intake_mode",
        on_change=change_mode,
    )
    source = bill_input() if mode == "Bill photo" else address_input()
    left, right = st.columns([4, 6])
    left.number_input(
        "Household size",
        min_value=1,
        max_value=99,
        step=1,
        key="people",
        on_change=invalidate,
    )
    right.number_input(
        "Yearly income ($)",
        min_value=0,
        step=1000,
        key="income",
        on_change=invalidate,
    )
    st.checkbox(
        "I own this home. It’s my main residence.",
        key="owner",
        on_change=invalidate,
    )
    run = st.button(
        "Prepare my forms" if state.owner else "Check my options",
        key="run",
        type="primary",
        icon=":material/arrow_forward:",
        icon_position="right",
        width="stretch",
        disabled=source is None,
    )
    note("Claude reads your details. Tavily searches public rules only.")
    return source, run


def choose_help(key):
    invalidate()
    state.need = None if key == state.need else key
    state.goal = state.need if state.need in ("hope", "pre", "pays") else "auto"
    if state.need == "lost":
        state.intake_mode = "Detroit address"
        state.owner = False


def change_mode():
    invalidate()
    if state.need == "lost":
        state.need = None
    if state.intake_mode == "Detroit address":
        state.owner = False


def welcome():
    title("What do you need?")

    for key, (question, icon, guidance) in NEEDS.items():
        selected = state.need == key
        st.button(
            question,
            key=f"need_{key}",
            width="stretch",
            icon=f":material/{icon}:",
            type="primary" if selected else "secondary",
            on_click=choose_help,
            args=(key,),
        )
        if selected:
            note(guidance, "hint")
            if key in ("hope", "lost", "pays", "pre", "help"):
                ref = DIRECTORY["contacts"][
                    {"help": "hope", "lost": "review"}.get(key, key)
                ]
                url = {"hope": HOPE_URL, "pays": PAYS_URL}.get(key, ref["url"])
                source_link(url, "Official guidance", DIRECTORY["last_checked"])
            if key == "help":
                from agent.browser_agent import TARGETS

                st.link_button(
                    "Find the city’s appointment link",
                    TARGETS["appointment"],
                    icon=":material/open_in_new:",
                )
    if not state.need:
        note(
            "You review the forms. Nothing gets filed automatically.",
            "hint",
        )


def money(amount):
    if amount is None:
        return "Unknown"
    return f"${amount:,.0f}" if int(amount) == amount else f"${amount:,.2f}"


def steps(address=False):
    return [
        "Match your parcel with Detroit"
        if address
        else "Read your tax bill with Claude Vision",
        "Check Detroit and Wayne County sources with Tavily",
        "Compare relief options and calculate savings with Claude",
        "Prepare your forms and next steps",
    ]


def analyze_source(source):
    invalidate()
    progress = st.empty()
    tasks = steps(isinstance(source, dict))

    def update(stage):
        with progress.container():
            title("Checking your options")
            st.progress(stage / len(tasks))
            for index, task in enumerate(tasks):
                mark = "✓" if index < stage else str(index + 1)
                style = "oys-current" if index == stage else ""
                st.html(f'<div class="oys-step {style}"><b>{mark}</b>{task}</div>')

    try:
        update(0)
        from agent.pipeline import analyze

        state.result = analyze(
            source,
            state.people,
            state.income,
            state.owner,
            goal=state.goal,
            progress=update,
        )
    except Exception as exc:  # noqa: BLE001 - never display raw provider exceptions to homeowners
        # Keep API exception bodies, credentials and uploaded content out of the UI.
        message = str(exc)
        if (
            type(exc) is ValueError
            and len(message) < 220
            and message.startswith(
                (
                    "Use a ",
                    "Confirm ",
                    "The photo",
                    "The image",
                    "Please ",
                    "We could",
                    "This record",
                    "Check ",
                    "The city",
                    "Call ",
                    "We couldn",
                    "Photograph ",
                    "This bill",
                    "Claude could",
                )
            )
        ):
            st.warning(message)
        else:
            if (
                isinstance(exc, RuntimeError)
                or "tavily" in type(exc).__module__.lower()
            ):
                st.warning(
                    "Live city sources didn’t load. Try again or call 313-224-3560."
                )
            else:
                st.warning(
                    "Try a clear photo of the full bill, or use a Detroit address."
                )
    finally:
        progress.empty()


def source_link(url, label, stamp):
    if urlsplit(url).scheme != "https":
        return
    st.html(
        f'<span class="oys-link"><a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)}</a> · {escape(str(stamp)[:10])}</span>'
    )


def headline(bill, plan, docs):
    route = plan["route"]
    tier = plan["hope_exemption_tier"]
    estimate = plan["estimated_annual_savings_dollars"]
    if route == "hope":
        label = "Possible annual savings · 2026 HOPE rules"
        if estimate is None:
            label = "Possible 2026 HOPE income tier"
            metric = tier
            text = "A dollar estimate needs the annual tax and trash fee shown on your bill."
        else:
            metric = money(estimate)
            text = f"{tier} HOPE tier · {money(plan['tax_reduction'])} tax relief + {money(plan['fee_reduction'])} off the trash fee"
        limit = (
            "2026 HOPE closed Nov 6. Prepare for 2027. Your current bill is still due."
        )
        if plan.get("special_condition"):
            limit += " The 10% tier also requires a risk of tax foreclosure or at least a 20% drop in household income from the prior year."
    elif route == "pre":
        label = "Principal residence exemption"
        metric = "Check Form 2368"
        if plan.get("pre_max") is not None:
            metric = "Up to " + money(plan["pre_max"])
        percent = bill.get("principal_residence_percent")
        text = (
            f"The record shows {percent:g}% PRE."
            if percent is not None
            else "Check which exemption is on file with Detroit."
        )
        if plan.get("pre_max") is not None:
            text = f"{money(bill['taxable_value'])} taxable value × up to 18 mills per year."
        limit = "Confirm your exemption with the assessor at 313-224-3035. Savings aren’t guaranteed."
    elif route == "pays":
        label = "Past property taxes"
        amount = bill.get("delinquent_balance")
        metric = money(amount) if amount else "Check your balance"
        text = "Wayne County · Pay As You Stay (PAYS)"
        limit = (
            "HOPE approval plus back taxes triggers automatic PAYS consideration. Call Wayne County about your deadline."
            if plan["pays_verified"]
            else "PAYS rules weren’t verified. Check with Wayne County."
        )
    else:
        label = "Your property tax review"
        metric = "Check with Detroit"
        text = "Call the Taxpayer Service Center for a closer look."
        limit = "We couldn’t confirm an exemption from these details. Check the bill before paying."
    paper = ""
    if docs:
        encoded = b64encode(docs[0]["preview"]).decode()
        paper = f'<img alt="Your draft" class="paper" src="data:image/png;base64,{encoded}">'
    st.html(
        f'<div class="oys-money {"hasform" if docs else ""}">{paper}<div>{escape(label)}</div><strong>{escape(metric)}</strong><div>{escape(text)}</div></div>'
    )
    note(limit, "line")


def downloads(documents):
    for document in documents:
        number = document["number"]
        label = f"Download filled Form {number} · PDF"
        if str(number) == "5739":
            label = "Download Form 5739 · Ownership"
        st.download_button(
            label,
            document["data"],
            file_name=document["filename"],
            mime="application/pdf",
            on_click="ignore",
            width="stretch",
            icon=":material/download:",
            type="primary" if str(number) != "5739" else "secondary",
        )
    if documents:
        with st.expander("Preview my filled forms", icon=":material/description:"):
            note(
                "Check every entry and finish the blank fields. Signature and date lines are for you."
            )
            for doc in documents:
                note("Michigan " + doc["number"] + " · " + doc["title"], "label")
                official = (
                    "https://www.michigan.gov/taxes/property/forms/instructions/principal-residence-exemption-forms"
                    if doc["number"] == "2368"
                    else "https://www.michigan.gov/treasury/local/stc/poverty-exemption-forms-and-policy-related-to-pa-253-of-2020"
                )
                source_link(
                    official, "Michigan Treasury originals", DIRECTORY["last_checked"]
                )
                st.image(
                    doc["preview"],
                    alt=f"Draft of Michigan Form {doc['number']}",
                    width="stretch",
                )


def browser_options(result):
    from agent.browser_agent import TARGETS, launch_browser

    plan = result["plan"]
    choices = {
        "hope": ["hope_portal", "appointment"],
        "pre": ["pre"],
        "pays": ["pays", "appointment"],
        "review": ["appointment"],
    }[plan["route"]]
    if plan.get("prior_debt") and "pays" not in choices:
        choices.append("pays")
    labels = {
        "hope_portal": "Open Detroit HOPE portal",
        "appointment": "Find the appointment link",
        "pays": "Open Wayne County payment plans",
        "pre": "Open Michigan’s Form 2368 page",
    }

    note("Brave opens the official page and pauses for you. Nothing is submitted.")
    for key in choices:
        if st.button(
            labels[key],
            key=f"open_{key}",
            icon=":material/open_in_new:",
            width="stretch",
        ):
            try:
                with st.spinner("Opening Brave and checking the official page…"):
                    state.browser_result = launch_browser(
                        result["bill"], target_mode=key
                    )
            except (ValueError, OSError, RuntimeError):
                state.browser_result = {
                    "status": "error",
                    "message": "Brave couldn’t open. You can use the direct link instead.",
                    "target": key,
                }
    if status := state.get("browser_result"):
        if status["status"] == "paused":
            st.success(status["message"])
        else:
            st.warning(status["message"])
            st.link_button("Open the official link directly", TARGETS[status["target"]])


def phone(contact):
    name, number, detail = (escape(str(contact[k])) for k in ("name", "phone", "note"))
    if contact.get("verified"):
        digits = "".join(c for c in number if c.isdigit())
        st.html(
            f'<div class="oys-phone"><a href="tel:{digits}">{number}</a>{name}<div class="oys-note">{detail}</div></div>'
        )
    else:
        note(name + " · Phone not verified. Check the source.")
    source_link(contact["url"], "Office information", contact["checked_at"])


def live_receipt(result):
    audit = result["audit"]
    tavily = audit["tavily"]
    if tavily.get("cached"):
        st.warning(
            "Live check failed. Using government guidance last checked "
            + tavily["fetched_at"][:16].replace("T", " ")
            + " UTC. Verify before signing."
        )
        return
    count = len(tavily["search"])
    pages = len(tavily["extract"]["urls"])
    label = "Bill read" if audit["input"] == "bill" else "Parcel matched"
    st.html(
        f'<div class="oys-proof"><span>✓ {label}</span><span>✓ Tavily · {count} searches · {pages} pages</span><span>{audit["total_seconds"]:.1f}s</span></div>'
    )


def call_guide(plan):
    from agent.language import LANGUAGES, translate_plan

    phone(plan["who_to_call"][0])
    language = st.selectbox(
        "Read my call script and checklist in", ["English", *LANGUAGES], key="language"
    )
    translations = state.setdefault("translations", {})
    if language != "English" and language not in translations:
        try:
            with st.spinner("Claude is translating your plan…"):
                translations[language] = translate_plan(plan, language)
        except (ValueError, RuntimeError, OSError, anthropic.APIError):
            st.warning("Translation could not be verified. The original is below.")
    view = translations.get(language, plan)
    st.code(view["phone_script"], language=None, wrap_lines=True)
    if view is not plan:
        st.html(
            '<div dir="auto">'
            + escape(view["summary"])
            + " "
            + escape(view["next_step"])
            + "</div>"
        )
    note("What to bring", "label")
    for doc in view["document_checklist"]:
        st.html('<div dir="auto" class="oys-line">• ' + escape(doc) + "</div>")
    note("Other contacts", "label")
    for contact in plan["who_to_call"][1:]:
        phone(contact)


def evidence_panel(result):
    audit = result["audit"]
    bill = result["bill"]
    plan = result["plan"]
    note(
        "Current check · "
        + datetime.fromisoformat(audit["finished_at"])
        .astimezone(ZoneInfo("America/Detroit"))
        .strftime("%b %d, %Y at %I:%M %p ET"),
        "label",
    )
    for item in audit["timings"]:
        note(
            f"✓ {item['name']} · {item['seconds']:.1f}s · {item['calls']} API calls",
            "line",
        )
    note("Model · " + audit["claude"][-1]["model"])
    tavily = audit["tavily"]
    if tavily.get("cached"):
        note(
            "Previous official sources · "
            + tavily["fetched_at"][:10]
            + " · "
            + tavily["fallback_reason"]
        )
    else:
        note(
            "Tavily searched these public terms · "
            + tavily.get("focus", "general").upper(),
            "label",
        )
    for query in audit["tavily"]["search"]:
        note(query["query"])
    note("Official sources with check dates", "label")
    for entry in result["sources"]:
        source_link(
            entry["url"], entry["title"], entry.get("fetched_at", audit["started_at"])
        )
    note("What we read", "label")
    flags = audit["claude"][0].get("field_status", {})
    for key, value in bill.items():
        field = key.replace("_", " ").capitalize()
        status = flags.get(key, "record" if value is not None else "missing")
        note(f"{field} · {value if value is not None else '—'} · {status}")
    if plan.get("income_limit"):
        note(
            f"For {state.people} people, the 2026 {plan['hope_exemption_tier']} HOPE income limit was {money(plan['income_limit'])}. Your entry was {money(state.income)}."
        )
        note(
            "The Board of Review also checks the $12,000 asset limit. The 10% tier requires foreclosure risk or at least a 20% drop in income."
        )


def results(result, address):
    plan, bill, docs = result["plan"], result["bill"], result["documents"]
    live_receipt(result)
    headline(bill, plan, docs)
    route = plan["route"]
    if route in ("hope", "pre", "pays"):
        link, label = {
            "hope": (HOPE_URL, "Detroit HOPE rules"),
            "pre": (PRE_URL, "Michigan PRE rules"),
            "pays": (PAYS_URL, "Detroit PAYS rules"),
        }[route]
        stamp = plan["references"].get(link)
        if stamp:
            source_link(link, label, stamp)
        else:
            note(label + " · Not verified in this check")
    downloads(docs)
    if route == "hope":
        note(
            "Ask the Board of Review for Detroit’s packet. These drafts are only part of it."
        )
    if route == "pays" and docs:
        note("These are HOPE forms. Ask the county if your approval is on file.")
    with st.expander("Who to call and what to say", icon=":material/call:"):
        call_guide(plan)
    with st.expander("My deadlines and printout", icon=":material/event:"):
        note(plan["summary"], "line")
        note(plan["next_step"], "hint")
        if bill.get("winter_tax_due") is not None:
            note("Winter bill · " + money(bill["winter_tax_due"]), "label")
        if plan["prior_debt"]:
            note(
                "Older balance · "
                + money(bill["delinquent_balance"])
                + " · Call Wayne County now.",
                "label",
            )
        for deadline in plan["deadlines"]:
            note(deadline, "line")
        if plan["veteran_due"]:
            source_link(
                VETERANS_URL,
                "Disabled veteran instructions",
                plan["references"][VETERANS_URL],
            )
        st.download_button(
            "Print my visit checklist · PDF",
            build_sheet(bill, plan),
            file_name="Detroit-visit.pdf",
            mime="application/pdf",
            width="stretch",
            on_click="ignore",
            icon=":material/print:",
        )
        if (
            bill.get("due_date")
            and date.fromisoformat(bill["due_date"])
            >= datetime.now(ZoneInfo("America/Detroit")).date()
        ):
            st.download_button(
                "Save the bill date to my calendar",
                calendar_reminder(bill),
                file_name="Detroit-winter.ics",
                mime="text/calendar",
                on_click="ignore",
                width="stretch",
            )
        for program in plan["additional_programs"]:
            note(program, "line")
    with st.expander("Go to the official site", icon=":material/open_in_new:"):
        browser_options(result)
    with st.expander(
        "See what Claude and Tavily checked", icon=":material/fact_check:"
    ):
        evidence_panel(result)
    st.button("Start another check", key="restart", on_click=reset, width="stretch")


def reset():
    for key in list(state.keys()):
        del state[key]


def main():
    st.set_page_config(
        page_title="OnYourSide Detroit", page_icon=":material/home:", layout="wide"
    )
    header()
    left, right = st.columns([0.44, 0.56])
    with left, st.container(key="intake"):
        source, run = intake()
    with right, st.container(key="plan"):
        if run and source is not None:
            analyze_source(source)
        if state.get("result"):
            results(state.result, isinstance(source, dict))
        else:
            welcome()
    note("Independent Detroit guide · Not legal advice. Nothing is submitted for you.")


if __name__ == "__main__":
    main()
