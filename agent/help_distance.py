"""Use City parcel positions and ZIP centers, without sending a resident location."""

import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import urlopen

from agent.address import LAYER, _where

AREAS = (
    "https://services2.arcgis.com/qvkbeam7Wirps6zC/ArcGIS/rest/services/"
    "City_of_Detroit_Zip_Code_Tabulation_Areas/FeatureServer/0"
)
ZIP = re.compile(r"\b48[12][0-9]{2}\b")


def _centers(layer, where, fields):
    params = urlencode(
        {
            "f": "json",
            "where": where,
            "outFields": fields,
            "outSR": 4326,
            "returnGeometry": "false",
            "returnCentroid": "true",
        }
    )
    try:
        with urlopen(f"{layer}/query?{params}", timeout=5) as response:
            rows = json.load(response).get("features", [])
        result = {}
        for item in rows:
            attrs, point = item["attributes"], item.get("centroid")
            if (
                not point
                or str(attrs.get("has_deliverable_bldg_detroit", True)).lower()
                != "true"
            ):
                continue
            if 42 < point["y"] < 43 and -84 < point["x"] < -82:
                result[attrs["zip_code"]] = (point["y"], point["x"])
        return result
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _office(address):
    street = re.split(r"[,#]", address)[0].strip()
    where = _where(street)
    if where:
        locations = _centers(LAYER, where, "address,zip_code")
        if len(locations) == 1:
            return next(iter(locations.items()))
    return None


def geography(records):
    """Fetch the same public geography for every resident, before any ZIP entry."""
    addresses = {row["address"] for row in records if row["address"]}
    with ThreadPoolExecutor(max_workers=5) as pool:
        areas = pool.submit(
            _centers, AREAS, "1=1", "zip_code,has_deliverable_bldg_detroit"
        )
        offices = dict(zip(addresses, pool.map(_office, addresses)))
    return {"areas": areas.result(), "offices": offices}


def _miles(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    chord = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 7918 * math.asin(math.sqrt(chord))


def local_first(rows, zip_code, geo):
    """Return new rows so clearing the field restores the original ordering."""
    center = geo["areas"].get(zip_code)
    ranked = []
    for row in rows:
        office = geo["offices"].get(row["address"])
        distance = _miles(center, office[1]) if center and office else None
        conflict = bool(office and not row["address"].endswith(office[0]))
        ranked.append({**row, "distance": distance, "conflict": conflict})
    if center:
        ranked.sort(
            key=lambda r: r["distance"] if r["distance"] is not None else math.inf
        )
    elif ZIP.fullmatch(zip_code) and not geo["areas"]:
        ranked.sort(key=lambda r: not r["address"].endswith(zip_code))
    return ranked
