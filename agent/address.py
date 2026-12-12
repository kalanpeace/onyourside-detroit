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


def _where(address):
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
    if match[2]:
        where += f" AND zip_code = '{match[2]}'"
    return where


def _url(where):
    return (
        LAYER
        + "/query?"
        + urlencode(
            {
                "where": where,
                "outFields": FIELDS,
                "returnGeometry": "false",
                "resultRecordCount": 5,
                "f": "pjson",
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


def lookup_address(address: str) -> list[dict]:
    """Return up to five exact Detroit parcel matches for the homeowner to review."""
    where = _where(address)
    if not where:
        return []
    try:
        with urlopen(_url(where), timeout=20) as response:
            payload = json.load(response)
        rows = [f["attributes"] for f in payload["features"][:5]]
        return [
            _property(r) for r in rows if r.get("address") and r.get("parcel_number")
        ]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(
            "Detroit’s parcel service could not be reached. Please retry or upload your bill."
        ) from exc
