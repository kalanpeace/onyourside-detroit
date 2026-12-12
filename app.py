"""OnYourSide Detroit • a homeowner's bill, plan and printable forms."""

import json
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
NEEDS = {
    "mail": ("I got a letter", "mail"),
    "hope": ("I need tax relief", "home"),
    "lost": ("I lost my bill", "search"),
    "pays": ("I owe back taxes", "payments"),
}
state = st.session_state


def header():
    photo = b64encode((ASSETS / "detroit.jpg").read_bytes()).decode()
    st.html(
        """<style>
    [data-testid="stHeader"],[data-testid="stToolbar"] {display:none}
    .stMainBlockContainer {max-width:800px;padding:1rem 1.2rem 2.5rem}
    .stMainBlockContainer p,.stMainBlockContainer li {font-size:17px}
    .oys-brand {font-size:14px;color:#a5edd4;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-top:6px}
    .oys-week {background:#fff;border:2px solid #006d5b;border-radius:18px;padding:18px 20px}
    .oys-week h3 {margin:0 0 8px;font-size:22px;color:#0b3b33}
    .oys-week .call {font-size:clamp(26px,5vw,34px);font-weight:800;color:#006d5b;text-decoration:none}
    .oys-week .who {font-size:17px;color:#112f43;margin:2px 0 10px}
    .oys-week .say {background:#f3f6f5;border-radius:10px;padding:10px 12px;font-size:16px;color:#1d3a47}
    .oys-week .due {margin-top:10px;font-size:16px;color:#7a3d00;font-weight:650}
    .oys-pillbox {display:inline-block;padding:5px 12px;border-radius:999px;font-size:14px;font-weight:700}
    .oys-pillbox.ok {background:#dcf3e8;color:#0a5a3e}
    .oys-pillbox.check {background:#fff1d6;color:#7a4300}
    .oys-pillbox.no {background:#fde2df;color:#8a1a10}
    .oys-chips {display:flex;flex-wrap:wrap;gap:6px}
    .oys-chips a {display:inline-block;padding:5px 11px;border-radius:999px;background:#eaf3f0;
        border:1px solid #c5d6d4;font-size:14px;color:#044f42;text-decoration:none}
    .oys-guide {background:#fff;border:1px solid #dde2da;border-radius:14px;padding:14px 16px;margin:4px 0}
    .oys-guide h4 {margin:0 0 4px;font-size:19px;color:#0b3b33}
    .oys-guide ol {padding-left:22px;margin:6px 0}
    .oys-guide li {margin:4px 0;font-size:16px}
    .oys-guide .bring {background:#f3f6f5;border-radius:10px;padding:8px 12px;margin-top:6px;font-size:16px}
    .oys-guide .gnote {font-size:15px;color:#435d68;margin-top:6px}
    .st-key-intake,[class*="st-key-plan"] {background:white;border:1px solid #dde2da;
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
    [class*="st-key-plan"] details summary:after {content:"+";margin-left:auto;font-size:21px;color:#006656}
    [class*="st-key-plan"] details[open] summary:after {content:"−"}
    .oys-label {font-size:14px;font-weight:650;color:#294858}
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
    .st-key-intake button[kind],[class*="st-key-plan"] button[kind],[class*="st-key-plan"] summary {min-height:44px}
    .st-key-intake button[kind=primary],[class*="st-key-plan"] button[kind=primary] {min-height:50px}
    .st-key-intake button[kind] p,[class*="st-key-plan"] button[kind] p {font-weight:600;font-size:15px}
    .st-key-intake button[kind=secondary] p {font-size:14px}
    .st-key-intake button[kind=primary] p,[class*="st-key-plan"] button[kind=primary] p {font-size:16px}
    [class*="st-key-plan"] a {color:#046755;text-underline-offset:3px}
    .oys-money {padding:19px 22px;border-radius:15px;background:#0e3a41;color:white}
    .oys-money strong {display:block;color:#aaf5da;font-size:clamp(36px,4.2vw,54px);
        font-weight:600;line-height:1.2;letter-spacing:-.035em}
    .oys-money div {font-size:15px;line-height:1.5;color:#e3f4f4}
    .oys-step {margin:12px 0}
    .oys-phone {border-left:3px solid #21866f;padding-left:13px;font-size:16px}
    .oys-phone a {font-weight:650;display:inline-block;margin-right:8px}
    [class*="st-key-plan"] [data-testid="stExpander"] summary {background:#fbfcfa}
    [class*="st-key-plan"] [data-testid="stDownloadButton"] {width:100%}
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
    [class*="st-key-plan"] [data-testid=stExpander] summary p {font-weight:570;font-size:16px}
    .st-key-intake [data-testid="stWidgetLabel"] p {font-size:16px}
    .st-key-intake [data-testid="stNumberInput"] input {font-size:17px}
    .oys-pill {font-size:15px;font-weight:600;color:#894912;background:#fff6df;padding:10px 14px;border-radius:10px}
    .oys-link {font-size:14px;display:block;line-height:1.35}
    .oys-phone {margin-bottom:2px}
    .oys-hero p {font-size:18px;margin-top:5px}
    [class*="st-key-plan"] [data-testid=stExpander] summary {border-radius:10px}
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
      .st-key-intake,[class*="st-key-plan"] {padding:16px}
      .st-key-intake [data-testid="stWidgetLabel"] p {font-size:14px}
    }
    .stMainBlockContainer {max-width:756px;padding-top:1.5rem}
    .oys-hero {padding:24px 26px;border-radius:17px;background-position:center,right 54%}
    .oys-hero h1 {font-size:clamp(29px,4vw,42px)}
    .oys-hero p {font-size:16px;max-width:60%;line-height:1.4}
    .oys-powered {margin-top:13px;font-size:13px;color:#d9eeef}
    .oys-title {letter-spacing:-.025em}
    .oys-line,.oys-reading {font-size:17px;line-height:1.5}
    .oys-email {font-weight:600;overflow-wrap:anywhere}
    .oys-proof {background:#eaf5f0;padding:11px 14px;border-radius:10px}
    .st-key-intake {gap:14px}
    .st-key-intake [data-testid="stTextInput"] input {font-size:17px}
    .st-key-intake [data-baseweb="input"] {min-height:52px;background:white;border:1px solid #96afa8}
    .st-key-intake [class*="st-key-need_"] button {background:#f7faf9;color:#214951;justify-content:flex-start;border-color:#d2dfdc}
    .st-key-intake [class*="st-key-need_"] button p {font-size:15px}
    .st-key-intake button[kind] {min-height:48px}
    .stMainBlockContainer:has(.st-key-plan_help) [data-stale="true"] {display:none!important}
    .st-key-local_help_button button {border:1px solid #8acabe;background:#e4f5ef;color:#00594b}
    .st-key-local_help_button button p {font-weight:650}
    .oys-office {border-top:1px solid #d4e3df;padding:15px 0 2px}
    .oys-office h3 {font-size:20px;margin:0;color:#112f43;line-height:1.2;padding:0}
    .oys-office .purpose {font-size:14px;font-weight:650;color:#006855;margin-bottom:4px}
    .oys-office .tel {font-size:22px;color:#006656;font-weight:700;display:inline-block;margin:3px 0}
    .oys-office .refs {font-size:14px;margin-top:5px;color:#435d68}
    .oys-office .refs a {color:#135c72}
    .st-key-restart button {margin-left:auto}
    .st-key-nav [data-testid=stHorizontalBlock] {flex-wrap:nowrap}
    .st-key-nav [data-testid=stColumn] {min-width:0}
    .st-key-nav button {margin-bottom:0}
    .oys-note {line-height:1.5}
    @media (max-width:560px) {
      .oys-hero {padding:18px}
      .oys-hero p {max-width:95%}
      .st-key-intake [class*="st-key-need_"] button {padding:.52rem .35rem}
      .st-key-intake [class*="st-key-need_"] button p {font-size:14px}
      .st-key-intake [class*="st-key-need_"] [data-testid="stIconMaterial"] {display:none}
    }
    </style>""".replace("PHOTO", photo)
    )
    st.html("""<div class="oys-hero">
        <h1>OnYourSide <span>Detroit</span></h1>
        <p>Help with your Detroit property taxes,<br>one question at a time.</p>
        <div class="oys-powered">Powered by <b>Claude</b> <span>+</span> <b>Tavily</b></div>
    </div>""")


def title(text):
    st.html(f'<h2 class="oys-title">{escape(text)}</h2>')


def note(text, style="note"):
    st.html(f'<div class="oys-{style}">{escape(text)}</div>')


def reset():
    for key in list(state.keys()):
        del state[key]


def move(page):
    state.history = [*state.get("history", []), state.page]
    state.page = page
    st.rerun()


def back():
    if state.page == "help":
        state.page = state.history.pop()
        state.pop("local_help", None)
        return
    state.page = state.history.pop()
    if state.page in ("owner", "people", "income"):
        state[state.page] = None
    if state.page in ("address", "photo", "source"):
        state.pop("source", None)

    for key in (
        "result",
        "browser_result",
        "translations",
        "draft",
        "mail_translations",
    ):
        state.pop(key, None)
    if state.page == "start":
        reset()


def advance():
    from agent.intake import next_question

    move(next_question(state.goal, state.owner, state.people, state.income))


def choose(goal, details=None):
    details = details or {}
    if goal == "unrelated":
        st.warning(
            "I can help with Detroit property taxes, home exemptions and tax letters. Try a Detroit address or a photo."
        )
        return
    state.need = goal
    state.goal = goal if goal in ("hope", "pays", "pre") else "auto"
    state.routing = details.get("audit", [])
    state.suggested_question = details.get("follow_up")
    for k in ("people", "income", "owner"):
        state[k] = details.get(k)
    if details.get("street") and goal != "mail":
        state.address_query = details["street"]
        move("address")
    if goal == "lost":
        move("address")
    if goal == "mail":
        move("photo")
    move("source")


def select_home(row):
    state.source = dict(row)
    if state.need in ("auto", "lost", "help"):
        state.goal = "pre" if row.get("principal_residence_percent") == 0 else "auto"
    advance()


def help_button():
    if st.button(
        "Want more free local help?",
        icon=":material/volunteer_activism:",
        key="local_help_button",
        width="stretch",
    ):
        move("help")


def help_step():
    from agent.free_help import HELPLINE, LIMIT, SERVICES, find_help
    from agent.help_distance import AREAS, ZIP, local_first
    from agent.help_zip import choose_zip

    title("Free help in Detroit")
    if "local_help" not in state:
        status = st.empty()
        try:
            with st.spinner("Checking local services…"):
                state.local_help = find_help(status.info)
        except (ValueError, OSError, RuntimeError, anthropic.APIError):
            state.local_help = None
        finally:
            status.empty()
    report = state.local_help
    if not report:
        st.warning(
            "I couldn’t check local contacts right now. Try again or visit the City’s helpline page."
        )
        st.link_button("Detroit Housing Resource HelpLine", HELPLINE, width="stretch")
    else:
        rows = report["rows"]
        stamp = datetime.fromisoformat(report["checked"]).strftime(
            "%b %-d, %Y · %-I:%M %p ET"
        )
        st.html(
            f'<div class="oys-proof"><span>Tavily List · {len(rows)} contacts</span>'
            f"<span>{report['pages']} official pages checked</span><span>{stamp}</span></div>"
        )
        note(
            "Call first to check who qualifies for free help and whether you need an appointment.",
            "line",
        )
        if not all(check["ok"] for check in report["checks"]):
            note(
                "Some searches didn’t finish. Only contacts we could verify are shown.",
                "hint",
            )

        bill = (state.get("result") or {}).get("bill") or {}
        mail = (state.get("mail") or {}).get("reading") or {}
        source = state.get("source")
        home = bill or mail or (source if isinstance(source, dict) else {})
        detected = ZIP.search(home.get("property_address") or "")
        zip_code = choose_zip(detected[0] if detected else "")
        ranked = local_first(rows, zip_code, report["geo"])
        if zip_code:
            if not report["geo"]["areas"]:
                note(
                    "Detroit’s map is unavailable. Matching ZIP codes come first where listed."
                )
            elif zip_code not in report["geo"]["areas"]:
                note(
                    "I couldn’t match that ZIP to a Detroit neighborhood. Check the digits or use the citywide phone numbers below.",
                    "hint",
                )
            elif any(row["distance"] is not None for row in ranked):
                note(
                    f"Near {zip_code} · Closest offices first. Miles are straight-line estimates from the ZIP area center.",
                    "hint",
                )
            else:
                note(
                    "No office locations could be mapped. You can still call these Detroit services."
                )
        for row in ranked:
            category, question = SERVICES[row["service"]]
            phone_number = row["phone"]
            name = escape(row["name"])
            location = (
                f'<div class="oys-line">{escape(row["address"])}</div>'
                if row["address"]
                else ""
            )
            refs = f'<a target="_blank" rel="noopener noreferrer" href="{escape(row["url"])}">Official listing</a>'
            if row["conflict"]:
                street = escape(row["address"].split(", Detroit")[0])
                location = f'<div class="oys-line">{street}, Detroit</div><div class="oys-note">City records disagree on the ZIP. Call before visiting.</div>'
            if row["distance"] is not None:
                category += f" · About {row['distance']:.1f} mi"
            elif zip_code and not row["address"]:
                category += " · By phone"
            if row["source"] != row["url"]:
                refs += f' · <a target="_blank" rel="noopener noreferrer" href="{escape(row["source"])}">Services</a>'
            st.html(f"""<article class="oys-office">
                <div class="purpose">{escape(category)}</div>
                <h3>{name}</h3>{location}
                <a class="tel" href="tel:+1{phone_number.replace("-", "")}">{phone_number}</a>
                <div class="oys-line">“{escape(question)}”</div>
                <div class="refs">{refs}</div></article>""")
        with st.expander(
            "How Tavily and Claude checked these contacts", icon=":material/fact_check:"
        ):
            note(
                f"Tavily searched public sites and read government pages. Claude matched services. The app removed duplicate contacts and checked the phone listings. Up to {LIMIT} matches, checked in {report['seconds']} seconds."
            )
            st.markdown(
                f"[Detroit ZIP areas]({AREAS}) · [Detroit parcel locations](https://services2.arcgis.com/qvkbeam7Wirps6zC/ArcGIS/rest/services/Parcels_Current/FeatureServer/0)"
            )
            for check in report["checks"]:
                details = (
                    f"{len(check['urls'])} pages" if check["ok"] else "Unavailable"
                )
                note(f"Tavily {check['kind']} · {details}", "label")
                if check["id"]:
                    st.caption(check["id"])
            for call in report["claude"]:
                st.caption(f"{call['model']} · {call['message_id']}")
    if st.button("Check again", icon=":material/refresh:", width="stretch"):
        state.pop("local_help", None)
        st.rerun()


def start():
    title("What’s going on?")
    note("Tell me what happened, or just type your Detroit address.", "line")
    from agent.home_search import question_box

    concern, home = question_box("concern")
    if home:
        select_home(home)
    if concern is not None:
        if concern.isdecimal() and 3 <= len(concern) <= 6:
            state.address_query = concern
            move("address")
        from agent.intake import route_question

        try:
            with st.spinner("Claude is reading your question…"):
                details = route_question(concern)
        except (ValueError, RuntimeError, OSError, anthropic.APIError):
            st.warning(
                "I couldn’t read that. Try a few words or choose an option below."
            )
        else:
            choose(details["goal"], details)
    note("Or choose one", "label")
    for pair in (("mail", "hope"), ("lost", "pays")):
        for col, key in zip(st.columns(2), pair):
            label, icon = NEEDS[key]
            if col.button(
                label,
                key="need_" + key,
                icon=f":material/{icon}:",
                width="stretch",
                wrap=True,
            ):
                choose(key)
    help_button()
    st.link_button(
        "See examples and practice uploads",
        "http://localhost:3001/",
        icon=":material/open_in_new:",
        width="stretch",
    )
    note(
        "Claude reads your words. Detroit looks up addresses. Tavily sees only public search topics."
    )


def source_step():
    title(state.get("suggested_question") or "Do you have your tax bill handy?")
    if state.need == "help":
        note(
            "For free application help, call the Detroit Housing Network at 866-313-2520.",
            "hint",
        )
        source_link(
            DIRECTORY["contacts"]["hope"]["url"],
            "Detroit Housing Network",
            DIRECTORY["last_checked"],
        )
        help_button()
    if st.button(
        "Upload a photo", icon=":material/add_a_photo:", type="primary", width="stretch"
    ):
        move("photo")
    if st.button(
        "I don’t have it · Use my address", icon=":material/home:", width="stretch"
    ):
        move("address")


def photo_step():
    title("Can you show me what came in the mail?")
    note(
        "Take a photo of your Detroit tax bill, form or letter. Cover private numbers, bank details and signatures before uploading.",
        "line",
    )
    upload = st.file_uploader(
        "Choose a photo",
        type=["jpg", "jpeg", "png", "webp"],
        label_visibility="collapsed",
    )
    image = upload.getvalue() if upload else None
    if image:
        from agent.mail import photo_preview

        try:
            preview = photo_preview(image)
        except ValueError as exc:
            st.warning(str(exc))
            image = None
        else:
            with st.expander("Check my photo"):
                st.image(preview, width="stretch")
    if st.button(
        "What does this mean?", type="primary", width="stretch", disabled=not image
    ):
        from agent.mail import read_mail

        with st.status("Claude is reading your photo…", expanded=True) as status:
            try:
                report = read_mail(
                    image,
                    lambda step: status.update(
                        label="Tavily is checking official sources…"
                        if step == 1
                        else "Your explanation is ready"
                    ),
                )
            except ValueError as exc:
                status.update(label="Please check the photo", state="error")
                st.warning(str(exc))
            except (RuntimeError, OSError, anthropic.APIError):
                status.update(
                    label="I couldn’t verify that page. Please try again.",
                    state="error",
                )
            else:
                state.mail = report
                state.source = image
                if report["reading"]["kind"] == "bill" and state.need in (
                    "auto",
                    "mail",
                    "help",
                ):
                    state.goal = "auto"
                state.pop("draft", None)
                state.pop("mail_translations", None)
                move("mail")
    if (
        upload is None
        and not image
        and st.button("Use my address instead", width="stretch")
    ):
        move("address")
    note("The photo goes to Claude for reading. Tavily never receives your photo.")


def address_step():
    from agent.address import suggest_homes

    title("Which Detroit home is yours?")
    if state.need == "lost":
        note(
            "For a replacement bill, call 313-224-3560. We can still look up your parcel now.",
            "hint",
        )
        source_link(
            DIRECTORY["contacts"]["review"]["url"],
            "Detroit Taxpayer Service Center",
            DIRECTORY["last_checked"],
        )
    from agent.home_search import question_box

    initial = state.get("address_query", "")
    if initial and "house_search" not in state:
        try:
            homes = suggest_homes(initial)
        except RuntimeError:
            homes = []
        state.house_search = (
            initial,
            homes,
            "Select your home below."
            if homes
            else "Check the street name and try again.",
        )
    note("Start typing the house number. Choose the matching Detroit parcel.", "line")
    submitted, home = question_box("house", address_only=True, initial=initial)
    if home:
        select_home(home)
    if submitted is not None:
        try:
            homes = suggest_homes(submitted)
        except RuntimeError:
            st.warning("The city lookup didn’t respond. Try again in a moment.")
        else:
            if homes:
                state.address_query = submitted
                state.house_search = (submitted, homes, "Select your home below.")
                st.rerun()
            else:
                st.warning(
                    "No match. Try the house number and the first letters of your street."
                )
    note(
        "Only taxable Detroit homes are shown. Public records cannot confirm your balance."
    )


def homeowner_step():
    title("Do you own this home and live in it?")
    note("It should be your main home, even if you still have a mortgage.", "line")
    for label, value in (
        ("Yes, it’s my main home", True),
        ("No or I’m not sure", False),
    ):
        if st.button(label, width="stretch"):
            state.owner = value
            advance()


def number_step():
    size = state.page == "people"
    title(
        "How many people live in your home?"
        if size
        else "About how much does your household earn a year?"
    )
    note(
        "Count yourself and everyone who lives with you."
        if size
        else "Use the total before taxes, in dollars. This helps check property tax relief.",
        "line",
    )
    key = "people" if size else "income"
    with st.form("answer_" + key, border=False):
        value = st.number_input(
            "Household size" if size else "Annual income ($)",
            min_value=1 if size else 0,
            max_value=99 if size else 999999999,
            step=1 if size else 1000,
            value=state.get(key),
            placeholder="Number of people" if size else "Annual dollars",
        )
        if st.form_submit_button("Continue", type="primary", width="stretch"):
            if value is None:
                st.warning("Please enter a number to continue.")
            else:
                state[key] = value
                advance()


def review_step():
    title("Does this look right?")
    if isinstance(state.source, dict):
        row = state.source
        note(row["property_address"] + " · Parcel " + row["parcel_id"], "hint")
        source_link(row["source_url"], "Detroit parcel record", date.today())
        if state.owner:
            owner = st.text_input(
                "Full name for the draft (optional)",
                value=row.get("owner_name") or "",
                max_chars=80,
            )
            row["owner_name"] = owner.strip() or None
        else:
            row.pop("owner_name", None)
    else:
        with st.expander("View the photo"):
            st.image(state.source, width="stretch")
    details = []
    details.append(
        "Owner and resident" if state.owner else "Ownership or residence unconfirmed"
    )
    if state.owner and state.goal in ("auto", "hope"):
        details.append(f"{state.people} in the home · {money(state.income)} a year")
    note(" · ".join(details), "line")
    if st.button("Change my answers", type="tertiary"):
        state.owner = state.income = state.people = None
        # Return to the selected home after editing, never to stale answers.
        while state.history and state.history[-1] in ("people", "owner", "income"):
            state.history.pop()
        state.page = "owner"
        st.rerun()
    note(
        "I’ll check official sources and prepare any relevant forms. Nothing will be submitted."
    )
    if st.button(
        "Prepare my forms" if state.owner else "Check my options",
        key="run",
        type="primary",
        width="stretch",
        icon=":material/arrow_forward:",
        icon_position="right",
    ):
        analyze_source(state.source)
        if state.get("result"):
            move("results")


def money(amount):
    if amount is None:
        return "Unknown"
    return f"${amount:,.0f}" if int(amount) == amount else f"${amount:,.2f}"


def steps(address=False):
    return [
        "Your home matched Detroit records" if address else "Claude reads your bill",
        "Tavily checks detroitmi.gov live",
        "Claude builds your plan",
        "Prepare your next steps",
    ]


def analyze_source(source):
    progress = st.empty()
    tasks = steps(isinstance(source, dict))

    def update(stage):
        with progress.container():
            title("Checking your options…")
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
            state.people if state.owner and state.goal in ("auto", "hope") else None,
            state.income if state.owner and state.goal in ("auto", "hope") else None,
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
            label = "If approved · 2026 HOPE rules"
            metric = "Up to " + money(estimate) + " a year"
            text = f"{tier} HOPE tier · {money(plan['tax_reduction'])} tax relief + {money(plan['fee_reduction'])} off the trash fee"
        limit = "HOPE closed November 6, 2026. Confirm the next packet with the Board of Review. Your winter bill is still due."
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


def complete_more(document):
    """Only local PDF generation sees these optional follow-up answers."""
    from agent.pipeline import prepare_form

    number = document["number"]
    entries = document.get("entries")
    if entries is None:
        return
    questions = [
        ("owner_name", "Whose name goes on this form?", 80),
        ("daytime_phone", "What daytime phone number should the office use?", 20),
    ]
    if number == "2368":
        questions.extend(
            [
                ("co_owner", "Is there a co-owner? Enter their name if so.", 80),
                (
                    "mailing_address",
                    "Where should the assessor send mail if different from the home?",
                    120,
                ),
            ]
        )
    else:
        questions.extend(
            [
                ("residence_length", "How long have you lived here?", 32),
                ("mortgage_company", "Which company holds your mortgage, if any?", 72),
            ]
        )
    with st.expander("Fill in more fields", icon=":material/edit_note:"):
        note(
            "Only add details you know. These answers stay on this device. Leave Social Security numbers and signatures for the paper form."
        )
        with st.form("more_" + number, border=False):
            answers = {}
            for key, label, limit in questions:
                answers[key] = st.text_input(
                    label, value=entries.get(key) or "", max_chars=limit
                ).strip()
            if st.form_submit_button("Update my PDF", type="primary", width="stretch"):
                if not answers["owner_name"]:
                    st.warning("Please enter the owner’s name before updating.")
                    return
                try:
                    updated = prepare_form(number, {**entries, **answers})
                except ValueError as exc:
                    st.warning(str(exc))
                except (OSError, RuntimeError, KeyError):
                    st.warning(
                        "I couldn’t verify a new PDF. Your earlier draft is still available."
                    )
                else:
                    document.update(updated)
                    if state.get("result"):
                        for item in state.result["audit"]["forms"]:
                            if item["form"] == number:
                                item["sha256"] = updated["receipt"]["sha256"]
                    state.updated_pdf = updated["filename"]
                    st.rerun()
    if state.get("updated_pdf") == document["filename"]:
        st.success(
            f"Your updated PDF has {document['receipt']['filled_count']} verified entries. Review the blanks and sign it yourself."
        )


def downloads(documents):
    for document in documents:
        number = document["number"]
        complete_more(document)
        label = f"Download filled Form {number} · PDF"
        st.download_button(
            label,
            document["data"],
            file_name=document["filename"],
            mime="application/pdf",
            on_click="ignore",
            width="stretch",
            icon=":material/download:",
            type="primary",
        )
        proof = document["receipt"]
        created = (
            datetime.fromisoformat(proof["created_at"])
            .astimezone(ZoneInfo("America/Detroit"))
            .strftime("%b %d · %I:%M:%S %p ET")
        )
        note(
            f"Created locally · {created} · {proof['filled_count']} fields verified · Unsigned",
            "proof",
        )
        with st.expander("How this PDF was created", icon=":material/verified:"):
            note(
                "Saved in the local outputs folder. Every filled field was read back from the PDF.",
                "line",
            )
            st.code(proof["filename"], language=None, wrap_lines=True)
            note("Verified fields · " + " · ".join(proof["filled_keys"]))
            note("File fingerprint · SHA-256", "label")
            st.code(proof["sha256"], language=None, wrap_lines=True)
            st.download_button(
                "Save creation receipt",
                json.dumps(proof, indent=2),
                file_name=document["filename"].removesuffix(".pdf") + ".json",
                mime="application/json",
                on_click="ignore",
                width="stretch",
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


def status_pill(plan):
    route = plan["route"]
    if route == "hope" and plan.get("estimated_annual_savings_dollars"):
        kind, text = "check", "2026 closed · Preparing for the next cycle"
    elif route in ("hope", "pre", "pays"):
        kind, text = "check", "Check with office"
    else:
        kind, text = "check", "Confirm your options with the city"
    st.html(f'<span class="oys-pillbox {kind}">{escape(text)}</span>')


def do_this_week(plan, bill):
    contacts = plan.get("who_to_call") or []
    contact = contacts[0] if contacts else None
    parts = ['<div class="oys-week"><h3>📞 Do this week</h3>']
    if contact:
        number = escape(str(contact.get("phone", "")))
        digits = "".join(c for c in number if c.isdigit())
        if contact.get("verified") and digits:
            parts.append(f'<a class="call" href="tel:{digits}">Call {number}</a>')
        parts.append(f'<div class="who">{escape(str(contact.get("name", "")))}</div>')
    script = plan.get("phone_script")
    if script:
        parts.append(
            '<div class="say" dir="auto"><b>What to say</b><br> '
            + escape(script)
            + "</div>"
        )
    if plan.get("deadlines"):
        parts.append('<div class="due">' + escape(plan["deadlines"][0]) + "</div>")
    parts.append("</div>")
    st.html("".join(parts))


def form_guide(docs):
    numbers = [str(doc["number"]) for doc in docs]
    from agent.language import FORM_GUIDE_LANGUAGES, explain_forms

    language = st.selectbox(
        "Show my form guide in", list(FORM_GUIDE_LANGUAGES), key="guide_language"
    )
    cache = state.setdefault("form_guides", {})
    cache_key = (language, tuple(numbers))
    if cache_key not in cache:
        try:
            if language == "English":
                cache[cache_key] = explain_forms(numbers, "English")
            else:
                with st.spinner("Claude is translating your form guide…"):
                    cache[cache_key] = explain_forms(numbers, language)
        except Exception:  # noqa: BLE001 - never show raw provider errors
            st.warning(
                "We couldn’t translate the guide right now. Here it is in English."
            )
            english = ("English", tuple(numbers))
            if english not in cache:
                try:
                    cache[english] = explain_forms(numbers, "English")
                except Exception:  # noqa: BLE001
                    note("The form guide isn’t available right now.")
                    return
            cache_key = english
    for form in cache[cache_key] or []:
        steps_html = "".join(
            f"<li><b>{escape(str(step.get('section', '')))}</b> — {escape(str(step.get('what_to_do', '')))}</li>"
            for step in form.get("steps", [])
        )
        bring = "".join(
            f"<div>☐ {escape(str(item))}</div>" for item in form.get("bring", [])
        )
        parts = [
            f'<div class="oys-guide" dir="auto"><h4>Form {escape(str(form.get("number", "")))} · {escape(str(form.get("title", "")))}</h4>',
            f"<div>{escape(str(form.get('what_it_is', '')))}</div>",
        ]
        if form.get("who_files_it"):
            parts.append(
                f'<div class="gnote">Who files it: {escape(str(form["who_files_it"]))}</div>'
            )
        if steps_html:
            parts.append(f"<ol>{steps_html}</ol>")
        if bring:
            parts.append(f'<div class="bring"><b>Bring these</b>{bring}</div>')
        if form.get("note"):
            parts.append(f'<div class="gnote">{escape(str(form["note"]))}</div>')
        parts.append("</div>")
        st.html("".join(parts))


def results(result):
    plan, bill, docs = result["plan"], result["bill"], result["documents"]
    title("Here’s what I found")
    status_pill(plan)
    do_this_week(plan, bill)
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
    if docs:
        st.subheader(":material/description: Your forms", anchor=False)
    downloads(docs)
    if route == "hope":
        note(
            "Ask the Board of Review for Detroit’s packet. These drafts are only part of it."
        )
    if route == "pays" and docs:
        note("These are HOPE forms. Ask the county if your approval is on file.")
    if docs:
        with st.expander("Understand my forms", icon=":material/translate:"):
            form_guide(docs)
    receipt(result)
    with st.expander(
        "Full call script, checklist & translations", icon=":material/call:"
    ):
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
        filing(result, route)
        browser_options(result)


def filing(result, topic):
    route = DIRECTORY["filing"][topic]
    checked = result.get("filing_checks", {}).get(topic, {})
    audit = result["audit"]["tavily"]
    stamp = audit["fetched_at"]
    if checked.get("page") and not audit["cached"]:
        st.link_button(
            route["title"], route["url"], icon=":material/open_in_new:", width="stretch"
        )
        if topic == "pre":
            note(
                "In person · Detroit Taxpayer Service Center, 2 Woodward Ave, Suite 130.",
                "line",
            )
        if checked.get("email"):
            email = escape(route["email"])
            st.html(
                f'<div class="oys-email"><a href="mailto:{email}">{email}</a></div>'
            )
            note(route["email_use"])
            source_link(route["email_url"], "Official email source", stamp)
        elif "email" in route:
            note("Email was not verified. Call the office first.")
    else:
        note(
            "I couldn’t confirm current filing instructions. Check the official page before sending anything.",
            "pill",
        )
        source_link(route["url"], route["title"], DIRECTORY["last_checked"])


def receipt(result):
    audit = result["audit"]
    tavily = audit["tavily"]
    stamp = tavily["fetched_at"]
    when = (
        datetime.fromisoformat(stamp)
        .astimezone(ZoneInfo("America/Detroit"))
        .strftime("%b %d, %Y · %I:%M %p ET")
    )
    if tavily.get("cached"):
        st.warning(
            "Live check unavailable. Using previously verified public sources from "
            + when
            + ". Confirm with the office."
        )
    else:
        count = len(tavily["search"])
        pages = len(tavily["extract"]["urls"])
        note(
            f"✓ Claude + Tavily · {count} searches · {pages} official pages · {when}",
            "proof",
        )
    with st.expander("See Tavily sources and checks", icon=":material/fact_check:"):
        if state.get("routing"):
            trace = state.routing[-1]
            note(
                f"Claude read your question · {trace['model']} · {trace['seconds']:.1f}s"
            )
        if "reading" in result:
            note("Document read by " + audit["claude"][-1]["model"])
            for q in tavily["search"]:
                note(q["query"])
            for item in result["sources"]:
                source_link(item["url"], item["title"], item.get("fetched_at", stamp))
        else:
            evidence_panel(result)


def draft_step():
    from agent.mail import confirmed_fields
    from agent.pipeline import prepare_form

    original = state.mail["reading"]
    number = original["kind"]
    title(f"Shall I fill in Form {number}?")
    note(
        "Check these details first. You’ll finish the private questions and signature yourself.",
        "line",
    )
    if number == "5737":
        note(
            "This is one part of Detroit’s HOPE packet. Confirm the current packet with the Board of Review.",
            "pill",
        )
    with st.form("confirm_fields", border=False):
        name = st.text_input(
            "Owner’s full name", value=original["owner_name"] or "", max_chars=80
        )
        address = st.text_input(
            "Detroit property address",
            value=original["property_address"] or "",
            placeholder="Street, Detroit, MI and ZIP",
            max_chars=120,
        )
        parcel = st.text_input(
            "Parcel ID", value=original["parcel_id"] or "", max_chars=24
        )
        consent = st.checkbox("I checked the details and this is my primary home.")
        if st.form_submit_button("Create my draft", type="primary", width="stretch"):
            if not consent:
                st.warning(
                    "Check the details and confirm this is your primary home first."
                )
            else:
                try:
                    fields = confirmed_fields(name, address, parcel)
                    state.draft = prepare_form(number, fields)
                except ValueError as exc:
                    st.warning(str(exc))
                except (OSError, RuntimeError, KeyError):
                    st.warning(
                        "I couldn’t fill this revision. Call the office before using it."
                    )
                else:
                    move("ready")


def mail_results():
    from agent.language import LANGUAGES, translate_plan
    from agent.mail import TITLES

    result = state.mail
    reading = result["reading"]
    kind = reading["kind"]
    title("Here’s what your mail means")
    note(TITLES[kind], "label")
    amount = reading.get("prior_balance")
    if amount is not None and kind in ("bill", "pays"):
        note(
            "Older balance printed on the page · "
            + money(amount)
            + " · Confirm with Wayne County.",
            "pill",
        )
    language = st.selectbox(
        "Read this explanation in", ["English", *LANGUAGES], key="letter_language"
    )
    views = state.setdefault("mail_translations", {})
    if language != "English" and language not in views:
        try:
            with st.spinner("Claude is translating the explanation…"):
                views[language] = translate_plan(result["plan"], language)
        except (ValueError, RuntimeError, OSError, anthropic.APIError):
            st.warning(
                "I couldn’t verify that translation. The original explanation is below."
            )
    view = views.get(language, result["plan"])
    st.html('<div class="oys-reading" dir="auto">' + escape(view["summary"]) + "</div>")
    if reading["action_date"]:
        deadline = date.fromisoformat(reading["action_date"])
        past = deadline < datetime.now(ZoneInfo("America/Detroit")).date()
        note(
            ("Date passed · " if past else "Date on your page · ")
            + deadline.strftime("%B %d, %Y")
            + " · Confirm with the office.",
            "pill",
        )
    if view["document_checklist"]:
        with st.expander(
            "What the page asks you to do", expanded=language != "English"
        ):
            for instruction in view["document_checklist"]:
                st.html('<div dir="auto">• ' + escape(instruction) + "</div>")
    st.html('<div dir="auto" class="oys-hint">' + escape(view["next_step"]) + "</div>")
    if kind in ("5737", "2368"):
        if st.button(
            f"Help me fill out Form {kind}",
            type="primary",
            width="stretch",
            icon=":material/edit_document:",
        ):
            move("draft")
        with st.expander(
            "Translate or explain each section", icon=":material/translate:"
        ):
            form_guide([{"number": kind}])
    elif kind == "bill":
        if st.button(
            "Check my options and prepare forms", type="primary", width="stretch"
        ):
            advance()
    elif kind == "5739":
        source_link(
            "https://www.michigan.gov/treasury/-/media/Project/Websites/treasury/STC/Bulletins/2025/Bulletin-17-of-2025---Poverty-Exemption.pdf",
            "Michigan’s change to Form 5737",
            DIRECTORY["last_checked"],
        )
    elif st.button("Check this home by address", width="stretch"):
        state.goal = result["topic"] if result["topic"] != "review" else "auto"
        move("address")
    phone({**result["contact"], "checked_at": result["audit"]["tavily"]["fetched_at"]})
    filing(result, result["topic"])
    with st.expander("What to say when you call", icon=":material/call:"):
        st.html('<div dir="auto">' + escape(view["phone_script"]) + "</div>")
    receipt(result)


def ready_step():
    title("Your draft is ready")
    note(
        "Review the PDF, complete the blanks and sign only if everything is correct. Nothing has been sent.",
        "hint",
    )
    downloads([state.draft])
    with st.expander("Translate or explain each section", icon=":material/translate:"):
        form_guide([state.draft])
    phone(state.mail["contact"])
    filing(state.mail, state.mail["topic"])
    receipt(state.mail)


PAGES = {
    "start": ("Your question", 0.1, start),
    "help": ("Free local help", 1.0, help_step),
    "source": ("Your document", 0.24, source_step),
    "photo": ("Your photo", 0.32, photo_step),
    "address": ("Your address", 0.32, address_step),
    "mail": ("Your explanation", 0.65, mail_results),
    "draft": ("Check your details", 0.85, draft_step),
    "ready": ("Your draft", 1.0, ready_step),
    "owner": ("Your home", 0.52, homeowner_step),
    "people": ("Your household", 0.65, number_step),
    "income": ("Your household", 0.76, number_step),
    "review": ("Review", 0.88, review_step),
    "results": ("Your plan", 1.0, lambda: results(state.result)),
}


def main():
    st.set_page_config(
        page_title="OnYourSide Detroit", page_icon=":material/home:", layout="centered"
    )
    for key, value in {
        "page": "start",
        "history": [],
        "need": "auto",
        "goal": "auto",
        "people": None,
        "income": None,
        "owner": None,
    }.items():
        state.setdefault(key, value)
    header()
    label, fraction, render = PAGES[state.page]
    if state.page != "start":
        left, right = st.container(key="nav").columns(2)
        left.button(
            "Back", icon=":material/arrow_back:", type="tertiary", on_click=back
        )
        right.button(
            "Start over",
            icon=":material/refresh:",
            type="tertiary",
            on_click=reset,
            key="restart",
        )
        if state.page != "help":
            st.progress(fraction, text=label)
    with st.container(
        key="plan_help"
        if state.page == "help"
        else "plan_out"
        if state.page in ("mail", "results", "ready")
        else "intake"
    ):
        render()
        if state.page in ("mail", "results", "ready"):
            help_button()
    from agent.hope_monitor import render_monitor

    if state.page in ("start", "results", "ready", "mail"):
        render_monitor()
    note("Independent Detroit guide · Not legal advice. Nothing is submitted for you.")


if __name__ == "__main__":
    main()
