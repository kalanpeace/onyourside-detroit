"""Brave review windows. The only actions on official sites are navigation, highlighting and fill."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import TimeoutError as BrowserTimeout
from playwright.sync_api import sync_playwright

# The city's appointment link leaves .gov. Highlight it, but never follow it automatically.
HOPE = "https://detroitmi.gov/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope"
GOVERNMENT_HOSTS = {"detroitmi.gov", "waynecountymi.gov", "michigan.gov"}
TARGETS = {
    "hope_portal": HOPE,
    "appointment": HOPE,
    "pays": "https://www.waynecountymi.gov/Government/Elected-Officials/Treasurer/Payment-Plans",
    "pre": "https://www.michigan.gov/en/taxes/property/forms/instructions/principal-residence-exemption-forms",
}

BRAVE = Path(
    os.environ.get(
        "BRAVE_PATH", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
    )
)
LABELS = {
    "owner_name": (
        "Owner name",
        r"(?:owner|homeowner|applicant)(?:'s)? (?:full )?name|full name",
    ),
    "property_address": (
        "Property address",
        r"(?:full )?property address|address of property",
    ),
    "parcel_id": ("Parcel ID", r"(?:property |tax )?parcel (?:number|id|#)"),
}
FOCUS = {
    "hope_portal": (
        r"deadline for submitting .*HOPE applications|^\d{4} E-HOPE APPLICATION$",
        "Check the highlighted application deadline.",
    ),
    "appointment": (
        r"schedule a HOPE appointment",
        "The city’s appointment link is highlighted. Check availability before planning a visit.",
    ),
    "pays": (
        r"^Pay As You Stay \(PAYS\)$",
        "Expand Pay As You Stay (PAYS) to check the county's requirements.",
    ),
    "pre": (r"^2368$", "Select Form 2368 for the principal residence affidavit."),
}


def allowed_url(url: str) -> bool:
    """Match exact HTTPS government hosts, with optional www. No credentials or ports."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return (
        parts.scheme == "https"
        and parts.netloc.lower().removeprefix("www.") in GOVERNMENT_HOSTS
    )


def _guard(route):
    """No mutations. Inspect every document before Chromium can follow a redirect."""
    req = route.request
    if req.method not in {"GET", "HEAD"}:
        return route.abort()
    if not req.is_navigation_request():
        return route.continue_()
    if not allowed_url(req.url):
        return route.abort()
    try:
        response = route.fetch(max_redirects=0, timeout=18000)
        if 300 <= response.status < 400:
            return route.abort()
        return route.fulfill(response=response)
    except BrowserError:
        return route.abort()


def _reference(context, bill):
    """An isolated, offline tab lets residents copy details without exposing them to page scripts."""
    draft = context.new_page()
    draft.set_content("""<!doctype html><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';form-action 'none'">
    <title>Your details · OnYourSide</title>
    <style>
    body{font:18px/1.5 system-ui;background:#f4f7f6;color:#16372e;margin:8vh auto;max-width:590px;padding:0 6%}
    article{background:white;border-radius:20px;padding:36px;border:1px solid #c7dcd5}
    b{color:#00714f}h1{line-height:1.1}label{font-size:15px;font-weight:600}
    input{width:100%;box-sizing:border-box;font:inherit;color:#14372c;margin:6px 0 20px;
          padding:12px;border:1px solid #87ac9e;border-radius:8px}
    </style><article><b>OnYourSide Detroit &nbsp; / &nbsp; Private reference</b>
    <h1>Details from your bill</h1>
    <p>Check each value before copying it into the official site in the other tab.
    This local draft has no submit button.</p>
    <label>Owner name<input id="owner_name"></label>
    <label>Property address<input id="property_address"></label>
    <label>Parcel ID<input id="parcel_id"></label></article>""")
    for key in LABELS:
        value = bill.get(key)
        if value:
            draft.locator("#" + key).fill(str(value))
    draft.locator("input").evaluate_all("""inputs => inputs.forEach(input => {
        input.readOnly = true;
        input.addEventListener('focus', () => input.select());
    })""")


def _prefill(page, bill):
    """Reject search boxes, newsletters, generic name fields and ambiguous matches."""
    fields = []
    for key, (label, pattern) in LABELS.items():
        field = page.get_by_label(
            re.compile(rf"^\s*(?:{pattern})\s*\*?:?\s*$", re.IGNORECASE)
        )
        if (
            bill.get(key)
            and field.count() == 1
            and field.is_visible()
            and field.is_editable()
            and field.evaluate("""el =>
                    el.matches('input[type=text],input:not([type]),textarea') && !el.value &&
                    !el.closest('header,footer,nav,[role=search]')""")
        ):
            fields.append((key, label, field))
    if not any(key != "owner_name" for key, _, _ in fields):
        return []
    filled = []
    for key, label, field in fields:
        field.fill(str(bill[key]), timeout=2000)
        filled.append(label)
    return filled


def _review(context, bill, target):
    url = TARGETS.get(target, "")
    if not allowed_url(url):
        raise ValueError("Choose an official Detroit, Wayne County or Michigan page.")
    context.route("**/*", _guard)
    page = context.new_page()
    page.set_default_timeout(6000)
    response = page.goto(url, wait_until="domcontentloaded", timeout=23000)
    if not response or not response.ok or page.url != url:
        raise RuntimeError("The official page changed or is unavailable.")
    pattern, tip = FOCUS[target]
    matched = re.compile(pattern, re.IGNORECASE)
    focus = (
        page.locator("a").filter(has_text=matched)
        if target == "appointment"
        else page.get_by_text(matched)
    ).first
    focus.wait_for(state="visible", timeout=11000)
    text = " ".join(focus.inner_text().split())
    closed = (
        target == "hope_portal" and "deadline" in text.lower() and "was" in text.lower()
    )
    if closed:
        tip = "This HOPE application period has closed. Keep your draft for the next cycle."
    if target == "pays":
        focus = focus.locator('xpath=ancestor::a[@role="button"][1]')
    if target == "pre":
        focus = focus.locator("xpath=ancestor::tr[1]")
    if page.url != url:
        raise RuntimeError("The official page changed.")
    filled = _prefill(page, bill) if target == "hope_portal" and not closed else []
    if not filled:
        _reference(context, bill)
        page.bring_to_front()
    focus.evaluate("""el => {
        el.style.cssText += ';outline:3px solid #078261;outline-offset:5px;border-radius:4px';
        if (el.getAttribute('role') === 'button') {
            el.style.boxShadow='inset 0 0 0 4px #ffce65';
        } else { el.style.background='#ddf7e5'; }
        el.scrollIntoView({block:'center',behavior:'instant'});
    }""")
    if filled:
        note = "Check the prefilled details before deciding whether to file."
        detail = "Filled " + ", ".join(filled) + "."
    else:
        note = tip
        detail = "Your private details are in the other tab."
    page.evaluate(
        """([note,detail]) => {
        const bar = document.createElement('aside');
        bar.id='on-your-side-review';
        bar.setAttribute('role','status');
        bar.style.cssText='position:fixed;z-index:2147483647;top:14px;left:50%;transform:translateX(-50%);'
          +'width:min(90vw,900px);background:#07593e;color:white;padding:16px 21px;'
          +'border-radius:14px;box-shadow:0 6px 32px #142f2544;font:600 16px/1.45 system-ui;text-align:left';
        bar.textContent='Review paused · Nothing submitted';
        const line = document.createElement('div');
        line.style.cssText='font:400 15px/1.5 system-ui;color:#d9f8e9;margin-top:4px';
        line.textContent=note + ' ' + detail;
        bar.append(line);
        document.body.append(bar);
    }""",
        [note, detail],
    )
    return {
        "status": "paused",
        "target": target,
        "url": page.url,
        "fields": filled,
        "message": f"Review paused · Nothing submitted. {note} {detail}",
    }


def _error(target, message):
    return {
        "status": "error",
        "target": target,
        "url": TARGETS.get(target),
        "fields": [],
        "error": message,
        "message": message,
    }


def _worker(target):
    """Own the Playwright loop independently of Streamlit's reruns."""
    bill = json.load(sys.stdin)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False, slow_mo=250, executable_path=str(BRAVE)
        )
        context = browser.new_context(no_viewport=True, service_workers="block")
        try:
            result = _review(context, bill, target)
        except BrowserTimeout:
            result = _error(
                target,
                "The page took too long. Try the direct link. Nothing submitted.",
            )
        except (ValueError, RuntimeError, BrowserError):
            result = _error(
                target, "Couldn’t verify the official page. Nothing submitted."
            )
        print(json.dumps(result), flush=True)
        while browser.is_connected() and context.pages:
            try:
                context.pages[0].wait_for_timeout(600)
            except BrowserError:
                if not browser.is_connected():
                    break


def launch_browser(bill: dict, target_mode="hope_portal") -> dict:
    """Launch visible Brave with just the three relevant bill fields. Never send API keys."""
    if not allowed_url(TARGETS.get(target_mode, "")):
        raise ValueError("Unknown Detroit review page")
    if not BRAVE.is_file():
        return _error(
            target_mode, "Brave isn’t installed here. Use the direct link instead."
        )
    worker = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), target_mode],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        start_new_session=True,
        env={
            k: v
            for k, v in os.environ.items()
            if k not in {"ANTHROPIC_API_KEY", "TAVILY_API_KEY"}
        },
    )
    with worker.stdin:
        json.dump({k: bill.get(k) for k in LABELS}, worker.stdin)
    with worker.stdout:
        reply = worker.stdout.readline()
    if not reply:
        return _error(
            target_mode,
            "Brave couldn’t open the page. Use the direct link.",
        )
    return json.loads(reply)


if __name__ == "__main__":
    _worker(sys.argv[1])
