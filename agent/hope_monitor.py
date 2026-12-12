"""Tavily Monitor for one public Detroit page. No household data or scheduler."""

import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from tavily import TavilyClient, errors

from agent.research_detroit import HOPE_URL, ROOT

DIRECTORY = ROOT / "data" / "monitors" / "Detroit HOPE application dates"
DETROIT = ZoneInfo("America/Detroit")
LOCK = Lock()
CONFIG = f"""# Detroit HOPE application dates

- Cadence: daily when enabled in an open local tab, or on request
- Kind: extract
- URLs: {HOPE_URL}
- Alert when: the extracted page hash changes. Show changes to filing dates and income limits.
- Snapshot: snapshot.json

## Run again

Run the same Tavily Extract on this URL. Compare the page hash and the watched
lines with the last successful snapshot. Keep the previous snapshot on failure.
"""
DATES = re.compile(
    r"\b2027\b|deadline (?:for submitting )?HOPE|(?:HOPE|applications?).{0,75}"
    r"(?:deadline|open|clos|accept|available|begin|start|due by|20\d\d)|"
    r"(?:deadline|accept|open).{0,50}applications?",
    re.IGNORECASE,
)
INCOME = re.compile(
    r"^\|\s*(?:\d+|number in household)\s*\||above eight|"
    r"20\d\d homeowners property exemption|income (?:limits?|guidelines?|thresholds?)",
    re.IGNORECASE,
)


def _snapshot(page, now):
    """Keep the page fingerprint and only the public passages needed for comparison."""
    if page.get("url") != HOPE_URL:
        raise ValueError("Unexpected source")
    raw = page.get("raw_content") or ""
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw).replace("**", "")
    lines = dict.fromkeys(" ".join(s.lstrip("#- ").split()) for s in plain.splitlines())
    dates = [s for s in lines if DATES.search(s)]
    limits = [s for s in lines if INCOME.search(s)]
    if "hope" not in plain.lower() or not dates:
        raise ValueError("The City’s application information could not be read.")
    return {
        "ran_at": now.isoformat(timespec="seconds"),
        "kind": "extract",
        "pages": [
            {
                "url": HOPE_URL,
                "sha256": hashlib.sha256(raw.encode()).hexdigest(),
                "excerpt": {"dates": dates, "income": limits},
            }
        ],
    }


def _read(folder):
    try:
        saved = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
        page = saved["pages"][0]
        if (
            page["url"] == HOPE_URL
            and page["sha256"]
            and datetime.fromisoformat(saved["ran_at"]).tzinfo
            and all(isinstance(page["excerpt"][k], list) for k in ("dates", "income"))
        ):
            return saved
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    return None


def _record(page, now, folder):
    current = _snapshot(page, now)
    old = _read(folder)
    data = current["pages"][0]
    status = "baseline"
    changed = {}
    if old:
        previous = old["pages"][0]
        status = "unchanged" if previous["sha256"] == data["sha256"] else "page"
        for key, lines in data["excerpt"].items():
            before = previous["excerpt"][key]
            removed = [s for s in before if s not in lines]
            added = [s for s in lines if s not in before]
            if removed or added:
                status = "changed"
                changed[key] = {"previous": removed, "current": added}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "monitor.md").write_text(CONFIG, encoding="utf-8")
    with NamedTemporaryFile("w", dir=folder, encoding="utf-8", delete=False) as tmp:
        json.dump(current, tmp, ensure_ascii=False, indent=2)
    Path(tmp.name).replace(folder / "snapshot.json")
    return {
        "status": status,
        "previous_at": old and old["ran_at"],
        "checked_at": current["ran_at"],
        "url": HOPE_URL,
        "changes": changed,
    }


def check_for_changes():
    """Extract only the fixed City page. Never replace the last good check on failure."""
    with LOCK:
        try:
            load_dotenv(ROOT / ".env")
            result = TavilyClient().extract(
                urls=[HOPE_URL], extract_depth="advanced", timeout=15
            )
            report = _record(result["results"][0], datetime.now(DETROIT), DIRECTORY)
            return {**report, "request_id": result.get("request_id")}
        except (
            OSError,
            RuntimeError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            errors.TimeoutError,
            errors.BadRequestError,
            errors.ForbiddenError,
            errors.UsageLimitExceededError,
            errors.InvalidAPIKeyError,
            errors.MissingAPIKeyError,
            errors.KeylessUnsupportedEndpointError,
            errors.TavilyKeylessLimitError,
        ):
            # Vendor errors can include API details. Only show a safe local message.
            return {"status": "error", "url": HOPE_URL}


def render_monitor():
    import streamlit as st

    with st.expander("Watch for new HOPE dates", icon=":material/notifications:"):
        st.caption(
            "Tavily checks Detroit’s application dates and income limits. Only the public page is sent."
        )
        daily = st.toggle("Check daily while this tab is open", key="hope_daily")
        if daily:
            st.caption(
                "Checks once a day. Uses Tavily credits. No emails or background service."
            )

        @st.fragment(run_every=timedelta(hours=1) if daily else None)
        def controls():
            now = datetime.now(DETROIT)
            last = st.session_state.get("hope_attempt")
            manual = st.button("Check for changes", key="hope_check")
            if manual or (daily and (not last or now - last >= timedelta(days=1))):
                st.session_state.hope_attempt = now
                with st.spinner("Checking Detroit’s HOPE page…"):
                    st.session_state.hope_report = check_for_changes()
            result = st.session_state.get("hope_report", {})
            status = result.get("status")
            if status == "error":
                st.warning(
                    "Couldn’t verify a new update. Your previous check is unchanged. Try again or visit the City page."
                )
            elif status == "baseline":
                st.success("First check saved. The next check will show what changed.")
            elif status in ("unchanged", "page"):
                st.info("No change to the dates or income limits we could read.")
            elif status == "changed":
                st.warning(
                    "The City’s wording changed. Confirm the details before applying."
                )
                for field, diff in result["changes"].items():
                    st.write(
                        "Application dates" if field == "dates" else "Income limits"
                    )
                    for key, label in (("previous", "Previously"), ("current", "Now")):
                        if diff[key]:
                            st.caption(
                                label
                                + " · "
                                + result[
                                    "previous_at" if key == "previous" else "checked_at"
                                ][:10]
                            )
                            st.text("\n".join(diff[key]))
            saved = _read(DIRECTORY)
            if saved:
                stamp = datetime.fromisoformat(saved["ran_at"]).strftime(
                    "%b %d, %Y · %I:%M %p %Z"
                )
                st.caption("Last successful check · " + stamp)
                st.text(saved["pages"][0]["excerpt"]["dates"][0])
            st.markdown(f"[Read Detroit’s HOPE page]({HOPE_URL})")

        controls()
