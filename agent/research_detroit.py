"""Read public Detroit guidance using Tavily, without sending household information."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from dotenv import load_dotenv
from tavily import TavilyClient, errors

CITY = "https://detroitmi.gov"
HOPE_URL = (
    CITY
    + "/government/mayors-office/chief-financial-officer/homeowners-property-exemption-hope"
)
PAYS_URL = (
    CITY
    + "/news/behind-detroit-property-taxes-hope-and-pays-may-help-you-keep-your-home"
)
APPOINTMENT_URL = "https://detroithousingnetwork.my.site.com/DetroitHOPE/s/"
ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = json.loads((ROOT / "detroit_sources.json").read_text(encoding="utf-8"))
DOMAINS = ["detroitmi.gov", "waynecountymi.gov", "michigan.gov"]
PRE_URL = "https://www.michigan.gov/taxes/property/principal"
VETERANS_URL = CITY + "/node/80326"
PAGES = {
    HOPE_URL: "Detroit • HOPE income limits, application and tax deadlines",
    PAYS_URL: "Detroit • Wayne County Pay As You Stay (PAYS)",
    PRE_URL: "Michigan Treasury • Principal Residence Exemption and 18 mills",
    VETERANS_URL: "Detroit • Board of Review and disabled veterans Form 5107",
    "https://www.waynecountymi.gov/Government/Elected-Officials/Treasurer/Payment-Plans": "Wayne County • Payment plans",
    "https://www.michigan.gov/en/taxes/property/forms/instructions/principal-residence-exemption-forms": "Michigan Treasury • Principal Residence Exemption forms",
}
for contact in DIRECTORY["contacts"].values():
    PAGES.setdefault(contact["url"], contact["name"] + " • Contact information")

for route in DIRECTORY["filing"].values():
    PAGES.setdefault(route["url"], route["title"])
    if "email_url" in route:
        PAGES.setdefault(route["email_url"], "Detroit • Assessor contact for Form 2368")


def filing_checks(raw):
    """Only display a directory email when official pages support its specific use."""
    checks = {}
    for topic, route in DIRECTORY["filing"].items():
        page = raw.get(route["url"], "").casefold()
        address = route.get("email")
        contact = raw.get(route.get("email_url"), "").casefold()
        verified = bool(
            address
            and re.search(
                r"(?<![\w.+-])" + re.escape(address.casefold()) + r"(?![\w-]|\.\w)",
                contact,
            )
            and page
        )
        if topic == "pre":
            verified = (
                verified
                and "electronically via email" in page
                and "principal residence" in page
            )
        elif topic == "hope":
            verified = verified and "application can also be mailed" in contact
        elif topic == "pays":
            verified = verified and "apply for a payment plan" in contact
        checks[topic] = {"page": bool(page), "email": verified}
    return checks


def official_url(url):
    """Never send an off-list extract URL or surface an off-list search result."""
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and parsed.netloc.lower().removeprefix("www.") in DOMAINS
        )
    except (ValueError, AttributeError):
        return False


def _phone_match(phone, content):
    """Match the named office's number in its own document, never across pages."""
    if phone == "211":
        # Avoid matching the tax statute MCL 211.7u or parts of longer numbers.
        return bool(
            re.search(r"\b(?:dial|call)\s+2[- ]?1[- ]?1\b", content, re.IGNORECASE)
        )
    digits = re.sub(r"\D", "", phone)
    pattern = r"[() .\u00a0\t\u2010-\u2014-]*".join(digits)
    return bool(re.search(rf"(?<!\d){pattern}(?!\d)", content))


def _contacts(raw):
    return {
        role: {
            **item,
            "checked_at": DIRECTORY["last_checked"],
            "verified": _phone_match(item["phone"], raw.get(item["url"], "")),
        }
        for role, item in DIRECTORY["contacts"].items()
        if official_url(item["url"])
    }


QUERIES = (
    "site:detroitmi.gov Homeowners Property Exemption HOPE income guidelines 2026 2027",
    "site:detroitmi.gov Detroit property tax assistance PAYS Principal Residence Exemption",
    "Detroit housing foreclosure prevention free legal aid Wayne County",
)
# A model may choose the topic, never the query string or household details.
FOCUS_QUERIES = {
    "hope": QUERIES[1],
    "pre": "site:michigan.gov Principal Residence Exemption 18 mills Form 2368 filing dates",
    "pays": "site:waynecountymi.gov Detroit Pay As You Stay PAYS delinquent property taxes payment plans",
    "review": "site:detroitmi.gov Detroit Taxpayer Service Center winter property tax bill interest deadline",
}
PUBLIC_CACHE = ROOT / "data" / "tavily_last_verified.json"
MAX_AGE = timedelta(hours=24)

RELEVANT = re.compile(
    r"deadline|20[2-9]\d homeowner|income guidelines|^\| [1-8] \||maximum income|above eight|"
    r"10% exemption|assets|fee is discounted|january 15|occupy|approval|may approve|"
    r"573[79]|4988|2368|proof of|government ID|tax returns|delinquent|treasurer|"
    r"\bPAYS\b|tax relief fund|313|211|boardofreview@|woodward|housing specialist|"
    r"18 mills|5107|Veteran|December 23|drop box|Monday|Friday|suite 130|2-1-1|866|foreclosure|assistance|exemption affidavit|2027|principal residence exemption|taxpayer service",
    re.IGNORECASE,
)


def _search(query):
    return TavilyClient().search(
        query=query,
        max_results=4,
        timeout=12,
        include_domains=DOMAINS,
        include_raw_content="markdown" if query == QUERIES[0] else False,
    )


def _excerpt(content):
    """Keep the actual income table and filing conditions, dropping menus and links."""
    lines = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", content).replace("**", "")
    return "\n".join(
        line.strip()
        for line in lines.splitlines()
        if RELEVANT.search(line.strip())
        and "2025 hope application" not in line.lower()
        and "December 23, 2025" not in line
    )


class _UnreadableTable(ValueError):
    """The government page was reachable but could not support a safe calculation."""


def _has_income_table(text):
    section = text.split("\n\n[", 1)[0]
    if "2026 homeowners property exemption" not in section.lower():
        return False
    for number in range(1, 9):
        row = re.search(rf"^\s*\|\s*{number}\s*\|(.+)$", section, re.MULTILINE)
        if not row:
            return False
        limits = [
            int(n.replace(",", "")) for n in re.findall(r"\$([0-9][\d,]*)", row[1])
        ]
        if len(limits) != 5 or sorted(limits) != limits:
            return False
    extra = next((s for s in section.splitlines() if "above eight" in s.lower()), "")
    return len(re.findall(r"\$\d+,\d{3}[.,]00", extra)) == 5


def _audit(response):
    return {
        "request_id": response.get("request_id"),
        "count": len(response.get("results", [])),
        "seconds": response.get("response_time"),
    }


def _live(focus, started):
    queries = (QUERIES[0], FOCUS_QUERIES[focus], QUERIES[2])
    with ThreadPoolExecutor(max_workers=4) as pool:
        extract = pool.submit(
            TavilyClient().extract,
            urls=[url for url in PAGES if official_url(url)],
            extract_depth="advanced",
            timeout=15,
        )
        searches = list(pool.map(_search, queries))
        pages = extract.result()

    fetched_at = datetime.now(UTC).isoformat(timespec="seconds")
    raw = {
        row["url"]: row["raw_content"]
        for row in pages["results"]
        if official_url(row["url"]) and row["url"] in PAGES and row.get("raw_content")
    }
    extracted = list(raw)
    # If a municipal page blocks extraction, use Tavily's raw search document only
    # when it matches that same official URL. Never substitute a model-generated table.
    if not _has_income_table(_excerpt(raw.get(HOPE_URL, ""))):
        for row in searches[0]["results"]:
            if row["url"] == HOPE_URL and _has_income_table(
                _excerpt(row.get("raw_content") or "")
            ):
                raw[HOPE_URL] = row["raw_content"]
                break
    if not _has_income_table(_excerpt(raw.get(HOPE_URL, ""))):
        raise _UnreadableTable

    contacts = _contacts(raw)
    sources, context = [], []
    for url, title in PAGES.items():
        if url not in raw:
            continue
        sources.append({"title": title, "url": url, "fetched_at": fetched_at})
        if (
            url
            in {route.get("email_url") for route in DIRECTORY["filing"].values()}
            | {DIRECTORY["filing"][k]["url"] for k in ("pre", "review")}
            and url != VETERANS_URL
        ):
            continue  # Only the filing checks use these pages. Keep unrelated text out of benefit math.
        excerpt = _excerpt(raw[url])
        if url == VETERANS_URL:
            # Keep the filing instructions even when long general Board FAQs precede them.
            start = excerpt.find("5107")
            if start >= 0:
                excerpt = excerpt[excerpt.rfind("\n", 0, start) + 1 :]
        elif url in {c["url"] for c in contacts.values()} and url != PAYS_URL:
            # Restrict directories to the relevant contact. A single page can list
            # hundreds of unrelated clinics, government services or outdated dates.
            excerpt = "\n".join(
                f"{c['name']} {c['phone']}"
                for c in contacts.values()
                if c["url"] == url and c["verified"]
            )
        if excerpt:
            context.append(f"[{title}]\n{excerpt[: 8000 if url == HOPE_URL else 2600]}")

    for search in searches[1:]:
        for row in search["results"]:
            url = row["url"]
            if (
                not official_url(url)
                or url in PAGES
                or urlsplit(url).path.startswith(("/es/", "/sites/"))
                or any(s["url"] == url for s in sources)
            ):
                continue
            excerpt = _excerpt(row.get("content", ""))
            if excerpt:
                title = row["title"]
                sources.append({"title": title, "url": url, "fetched_at": fetched_at})
                context.append(f"[{title}]\n{excerpt[:900]}")
                break

    # Navigation only. The off-domain scheduler is never searched or extracted.
    return {
        "appointment_url": APPOINTMENT_URL,
        "contacts": contacts,
        "filing_checks": filing_checks(raw),
        "sources": sources,
        "extracted_context": "\n\n".join(context),
        "audit": {
            "focus": focus,
            "cached": False,
            "stale": False,
            "fallback_reason": None,
            "searched_at": started,
            "fetched_at": fetched_at,
            "search": [{"query": q, **_audit(r)} for q, r in zip(queries, searches)],
            "extract": {"urls": extracted, **_audit(pages)},
        },
    }


def _previous(focus, started, reason):
    """Only a genuine prior public retrieval can qualify. Never refresh its clock."""
    try:
        saved = json.loads(PUBLIC_CACHE.read_text(encoding="utf-8"))
        previous = saved["audit"]
        fetched = previous["fetched_at"]
        age = datetime.now(UTC) - datetime.fromisoformat(fetched)
        if (
            previous["cached"]
            or not timedelta(0) <= age <= MAX_AGE
            or not previous["extract"]["request_id"]
            or not previous["extract"]["count"]
            or not all(s["request_id"] for s in previous["search"])
            or len(previous["search"]) != 3
            or saved["sources"][0]["url"] != HOPE_URL
            or not all(
                official_url(s["url"]) and s["fetched_at"] == fetched
                for s in saved["sources"]
            )
            or not _has_income_table(saved["extracted_context"])
        ):
            raise ValueError
        # Do not ascribe any saved request IDs, counts or fresh checks to this attempt.
        saved["audit"] = {
            "focus": focus,
            "source_focus": previous["focus"],
            "cached": True,
            "stale": True,
            "fallback_reason": reason,
            "searched_at": started,
            "fetched_at": fetched,
            "search": [],
            "extract": {"urls": [], "count": 0, "request_id": None, "seconds": None},
        }
        for item in saved["contacts"].values():
            item.update(stale=True, verified_at_fetch=item["verified"], verified=False)
        return saved
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise RuntimeError(
            f"{reason} No verified Detroit guidance from the last 24 hours is available. Please retry."
        ) from None


def research_detroit(*, focus="hope"):
    """Always try fresh public searches first. The cache never holds household data."""
    if focus not in FOCUS_QUERIES:
        raise ValueError("Choose hope, pre, pays or review for the research topic.")
    load_dotenv(ROOT / ".env")
    started = datetime.now(UTC).isoformat(timespec="seconds")
    try:
        result = _live(focus, started)
        if not result["audit"]["extract"]["urls"]:
            raise RuntimeError("No government pages were extracted.")
        if not _has_income_table(result["extracted_context"]):
            raise _UnreadableTable
    except _UnreadableTable:
        return _previous(
            focus, started, "Detroit’s live HOPE income table could not be verified."
        )
    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        errors.TimeoutError,
        errors.BadRequestError,
        errors.ForbiddenError,
        errors.InvalidAPIKeyError,
        errors.MissingAPIKeyError,
        errors.UsageLimitExceededError,
    ):
        # The SDK raises several unrelated errors. Never copy provider messages or keys.
        return _previous(
            focus, started, "The live Tavily lookup could not be completed."
        )

    try:
        PUBLIC_CACHE.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            "w", dir=PUBLIC_CACHE.parent, encoding="utf-8", delete=False
        ) as tmp:
            json.dump(result, tmp, ensure_ascii=False)
        Path(tmp.name).replace(PUBLIC_CACHE)
    except OSError:
        pass  # Read-only storage must not discard a successful live run.
    return result


if __name__ == "__main__":
    result = research_detroit()
    destination = Path("data/research.json")
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    status = "previously verified" if result["audit"]["cached"] else "live"
    print(f"{len(result['sources'])} {status} sources saved to {destination}")
    print(json.dumps(result["audit"], indent=2))
