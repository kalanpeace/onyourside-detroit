"""Read Detroit assessor records, never taxpayer identities or payment histories."""

import json
import re
from urllib.parse import urlencode
from urllib.request import urlopen

LAYER = "https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/Parcels_Current/FeatureServer/0"
FIELDS = (
    "address,zip_code,parcel_number,property_class,property_class_desc,"
    "tax_status,homestead_pre,assessed_value,taxable_value"
)
SUFFIXES = {
    "STREET": "ST",
    "AVENUE": "AVE",
    "BOULEVARD": "BLVD",
    "ROAD": "RD",
    "DRIVE": "DR",
    "COURT": "CT",
    "PLACE": "PL",
    "LANE": "LN",
    "PARKWAY": "PKWY",
    "TERRACE": "TER",
    "HIGHWAY": "HWY",
    "CIRCLE": "CIR",
    "WAY": "WAY",
}
DIRECTIONS = {"EAST": "E", "WEST": "W", "NORTH": "N", "SOUTH": "S"}


def _parts(address):
    # Restrict ArcGIS SQL to a street number and a small alphabet of literal names.
    if not isinstance(address, str) or len(address) > 140:
        return None
    clean = " ".join(address.upper().replace(".", "").replace(",", ", ").split())
    match = re.fullmatch(
        r"([0-9]{1,6} [A-Z0-9][A-Z0-9 -]{0,65}?)(?:,? DETROIT)?"
        r"(?:,? MI(?:CHIGAN)?)?(?:,? ([0-9]{5})(?:-[0-9]{4})?)?",
        clean,
    )
    if not match or "--" in clean:
        return None
    words = match[1].split()
    if len(words) > 2:
        words[1] = DIRECTIONS.get(words[1], words[1])
    return words, match[2]


def _where(address):
    parsed = _parts(address)
    if not parsed:
        return None
    words, zip_code = parsed
    suffix = SUFFIXES.get(words[-1], words[-1])
    # Some Detroit addresses omit the street suffix entirely (e.g. Roselawn).
    if len(words) > 2 and suffix in SUFFIXES.values():
        root = " ".join(words[:-1])
        names = [f"{root} {suffix}", root]
    else:
        root = " ".join(words)
        names = [root, *(f"{root} {s}" for s in SUFFIXES.values())]
    options = ", ".join(f"'{name}'" for name in names)
    where = f"address IN ({options})"
    if zip_code:
        where += f" AND zip_code = '{zip_code}'"
    return where


def _url(where, *, suggestions=False):
    return (
        LAYER
        + "/query?"
        + urlencode(
            {
                "where": where,
                "outFields": FIELDS,
                "returnGeometry": "false",
                "resultRecordCount": 5,
                "f": "json" if suggestions else "pjson",
                **(
                    {"orderByFields": "address ASC,parcel_number ASC"}
                    if suggestions
                    else {}
                ),
            }
        )
    )


def _property(row):
    street = row["address"]
    zip_code = row.get("zip_code") or ""
    code = str(row.get("property_class") or "")
    category = str(row.get("property_class_desc") or "")
    parcel = str(row["parcel_number"])
    result = {
        "property_address": f"{street}, Detroit, MI {zip_code}".strip(),
        "parcel_id": parcel,
        "source_url": _url("parcel_number = '" + parcel.replace("'", "''") + "'"),
        "property_class": " • ".join(s for s in (code, category.capitalize()) if s),
    }
    # Residential-improved and condominium codes are distinct from vacant land.
    if code:
        result["residential"] = code in {"401", "407"}
    if row.get("tax_status"):
        result["tax_exempt"] = row["tax_status"].upper().startswith("EXEMPT")
    for name in ("taxable_value", "assessed_value"):
        if row.get(name) is not None:
            result[name] = row[name]
    pre = row.get("homestead_pre")
    if isinstance(pre, (float, int)) and 0 <= pre <= 100:
        result["principal_residence_percent"] = pre
    # The current parcels layer does not publish a tax year or a balance due.
    return result


def _query(where, *, suggestions=False):
    if not where:
        return []
    try:
        with urlopen(
            _url(where, suggestions=suggestions), timeout=5 if suggestions else 20
        ) as response:
            payload = json.load(response)
        rows = [f["attributes"] for f in payload["features"]]
        if suggestions:
            # Check again before displaying results if the parcel service changes.
            rows = [
                row
                for row in rows
                if str(row.get("property_class")) in {"401", "407"}
                and row.get("tax_status") == "TAXABLE"
            ]
            rows.sort(
                key=lambda r: (str(r.get("address")), str(r.get("parcel_number")))
            )
        return [
            _property(r)
            for r in rows[:5]
            if r.get("address") and r.get("parcel_number")
        ]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(
            "Detroit’s parcel service could not be reached. Please retry or upload your bill."
        ) from exc


def lookup_address(address: str) -> list[dict]:
    """Return up to five exact Detroit parcel matches for the homeowner to review."""
    return _query(_where(address))


def _suggestion_parts(text: str) -> tuple[str, str | None] | None:
    """Only a literal street fragment may leave the address box."""
    if not isinstance(text, str) or len(text) > 140 or not text.isascii():
        return None
    clean = text.strip().upper()
    if re.fullmatch(r"[1-9][0-9]{2,5}", clean):
        return clean, None
    if not re.fullmatch(r"[1-9][0-9]{0,5} +[A-Z0-9#., -]+", clean):
        return None
    # Allow "St." and "E.", but never turn decimals or phone numbers into addresses.
    if re.search(r"(?<![A-Z])\.|\.(?![, ]|$)", clean):
        return None
    clean = re.sub(r" +(?:APT\.?|UNIT|#) *(?=[0-9])", " ", clean)
    parsed = _parts(clean)
    if not parsed:
        return None
    words, zip_code = parsed
    if zip_code and not zip_code.startswith("482"):
        return None
    # Numeric units follow the suffix in condo addresses, e.g. E Jefferson Ave #100.
    unit = words.pop() if len(words) > 2 and words[-1].isdigit() else None
    if unit and len(unit) > 4:
        return None
    if len(words) > 2 and SUFFIXES.get(words[-1], words[-1]) in SUFFIXES.values():
        words.pop()
    street = (
        words[2:] if len(words) > 2 and words[1] in DIRECTIONS.values() else words[1:]
    )
    if not 1 <= len(street) <= 4:
        return None
    if (
        re.fullmatch("[1-9]", street[0])
        and len(street) == 2
        and "MILE".startswith(street[1])
    ):
        street = street[1:]
    if not all(re.fullmatch(r"(?:[0-9]{1,2})?[A-Z]+(?:-[A-Z]+)?", s) for s in street):
        return None
    # Reject prose, money, other cities after a street suffix, and query syntax.
    if any(SUFFIXES.get(s, s) in SUFFIXES.values() for s in street[1:]):
        return None
    if len(" ".join(street)) > 2 and re.search(
        r"\b(?:MY|OWE|PAY|NEED|HELP|BILLS?|DOLLARS?|USD|INCOME|YEARS?|PEOPLE|"
        r"TAX(?:ES)?|FORM|HOPE|DEBT|DUE|BACK|MONTH|AND|OR|SELECT|DROP|UNION|"
        r"WHERE|FROM|INTO|INSERT|UPDATE|DELETE|DETROIT|HOW|CAN|HAVE|LIVING|LIVE)\b",
        " ".join(street),
    ):
        return None
    if unit:
        words.append(unit)
    return " ".join(words), zip_code


def address_prefix(text: str) -> str | None:
    """Normalize a candidate locally before any request to Detroit."""
    parsed = _suggestion_parts(text)
    return parsed[0] if parsed else None


def suggest_homes(address: str) -> list[dict]:
    """Five taxable Detroit homes at most, starting at three digits or one initial."""
    parsed = _suggestion_parts(address)
    if not parsed:
        return []
    prefix, zip_code = parsed
    where = (
        f"address LIKE '{prefix}%' AND property_class IN ('401','407')"
        " AND tax_status = 'TAXABLE'"
    )
    if zip_code:
        where += f" AND zip_code = '{zip_code}'"
    return _query(where, suggestions=True)
