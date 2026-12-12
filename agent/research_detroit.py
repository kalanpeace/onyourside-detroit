"""Read public Detroit guidance using Tavily, without sending household information."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from tavily import TavilyClient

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


def _has_income_table(text):
    return "income guidelines" in text.lower() and bool(
        re.search(r"(?m)^\s*\|\s*1\s*\|\s*\$", text)
    )


def _audit(response):
    return {
        "request_id": response.get("request_id"),
        "count": len(response.get("results", [])),
        "seconds": response.get("response_time"),
    }


def research_detroit():
    """Run all three searches and extract primary sources fresh on each request."""
    load_dotenv(ROOT / ".env")
    started = datetime.now(UTC).isoformat()
    with ThreadPoolExecutor(max_workers=4) as pool:
        extract = pool.submit(
            TavilyClient().extract,
            urls=[url for url in PAGES if official_url(url)],
            extract_depth="advanced",
            timeout=15,
        )
        searches = list(pool.map(_search, QUERIES))
        pages = extract.result()

    fetched_at = datetime.now(UTC).isoformat()
    raw = {
        row["url"]: row["raw_content"]
        for row in pages["results"]
        if official_url(row["url"]) and row["url"] in PAGES and row.get("raw_content")
    }
    extracted = list(raw)
    # If a municipal page blocks extraction, use Tavily's raw search document only
    # when it matches that same official URL. Never substitute a model-generated table.
    if not _has_income_table(raw.get(HOPE_URL, "")):
        for row in searches[0]["results"]:
            if row["url"] == HOPE_URL and _has_income_table(
                row.get("raw_content") or ""
            ):
                raw[HOPE_URL] = row["raw_content"]
                break
    if not _has_income_table(raw.get(HOPE_URL, "")):
        raise RuntimeError(
            "We couldn't verify Detroit's live HOPE income table. Please retry."
        )

    contacts = _contacts(raw)
    sources, context = [], []
    for url, title in PAGES.items():
        if url not in raw:
            continue
        sources.append({"title": title, "url": url, "fetched_at": fetched_at})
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
        "sources": sources,
        "extracted_context": "\n\n".join(context),
        "audit": {
            "searched_at": started,
            "search": [{"query": q, **_audit(r)} for q, r in zip(QUERIES, searches)],
            "extract": {"urls": extracted, **_audit(pages)},
        },
    }


if __name__ == "__main__":
    result = research_detroit()
    destination = Path("data/research.json")
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"{len(result['sources'])} live sources saved to {destination}")
    print(json.dumps(result["audit"], indent=2))
