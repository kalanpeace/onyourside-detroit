"""One paid public-source check. Print an audit summary without a contact list."""

import json

from agent.free_help import LIMIT, TOPICS, find_help
from agent.help_distance import local_first
from agent.research_detroit import official_url


def main():
    report = find_help()
    rows = report["rows"]
    services = {row["service"] for row in rows}
    if not ({"application", "housing", "legal"} <= services and len(rows) <= LIMIT):
        raise SystemExit("Live source coverage changed. Inspect the local help page.")
    if not all(official_url(r["url"]) and official_url(r["source"]) for r in rows):
        raise SystemExit("Non-government listing")
    if len({r["phone"] for r in rows}) != len(rows):
        raise SystemExit("Duplicate phone")
    if len(report["checks"]) != len(TOPICS) + 1 or not all(
        c["ok"] and c["urls"] for c in report["checks"]
    ):
        raise SystemExit("One or more live searches did not return official pages")
    geo = report["geo"]
    if not geo["areas"] or not any(geo["offices"].values()):
        raise SystemExit("City geography unavailable")
    for code in geo["areas"]:
        ranked = local_first(rows, code, geo)
        distances = [r["distance"] for r in ranked if r["distance"] is not None]
        if (
            not distances
            or distances != sorted(distances)
            or ranked[0]["distance"] != distances[0]
        ):
            raise SystemExit("Office ordering failed")
    print(
        json.dumps(
            {
                "checked": report["checked"],
                "seconds": report["seconds"],
                "contacts": len(rows),
                "services": sorted(services),
                "pages": report["pages"],
                "zip_areas_tested": len(geo["areas"]),
                "offices_mapped": sum(r["distance"] is not None for r in ranked),
                "tavily": [
                    {"kind": c["kind"], "request_id": c["id"], "pages": len(c["urls"])}
                    for c in report["checks"]
                ],
                "claude": report["claude"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
