#!/usr/bin/env python3
"""Score candidate map areas by how much real-world detail OpenStreetMap has.

Issue #30. The first map uses a real place only as a *blueprint* for a
generic, believable one (no landmarks, fictional names: ADR-0004, ADR-0008),
so what matters is the detail that makes a place look real: typed buildings,
the road hierarchy down to alleys and footpaths, walls/fences/hedges, street
lamps, gardens, shops, apartment blocks, and woods and fields at the edges.

    python tools/terrain/osm_score.py --town Garwolin --town Sochaczew
    python tools/terrain/osm_score.py --bbox 51.89,21.59,51.91,21.62

One Overpass query per area (counts only, a few KB). Network goes through
HTTPS_PROXY if set (the home server's bandwidth cap). Prints a Markdown table.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "contention-terrain-pipeline/0.1 (+https://github.com/Luke-Bradford/Contention)"

# (key, Overpass selector, weight). Order matters: one `out count;` per entry,
# and the response lists the counts in the same order.
CATEGORIES: list[tuple[str, str, float]] = [
    ("buildings", 'way["building"]', 1.0),
    ("typed_buildings", 'way["building"]["building"!="yes"]', 1.5),
    ("levels", 'way["building"]["building:levels"]', 1.0),
    ("apartments", 'way["building"="apartments"]', 1.0),
    ("shops", 'nwr["shop"]', 1.0),
    ("main_roads", 'way["highway"~"^(primary|secondary|tertiary)$"]', 0.5),
    ("local_roads", 'way["highway"~"^(residential|unclassified|living_street)$"]', 1.0),
    ("service_alleys", 'way["highway"="service"]', 1.0),
    ("paths", 'way["highway"~"^(footway|path|pedestrian|steps|cycleway|track)$"]', 1.0),
    ("walls", 'way["barrier"="wall"]', 1.0),
    ("fences", 'way["barrier"="fence"]', 1.0),
    ("hedges", 'way["barrier"="hedge"]', 0.75),
    ("street_lamps", 'node["highway"="street_lamp"]', 1.0),
    ("gardens", 'way["leisure"="garden"]', 0.75),
    ("woods", 'way["landuse"="forest"];way["natural"="wood"]', 0.75),
    ("farmland", 'way["landuse"~"^(farmland|meadow|orchard|grass)$"]', 0.75),
    ("trees", 'node["natural"="tree"]', 0.5),
]

# Features a believable mixed map needs at least some of.
MIX_REQUIRED = ("apartments", "shops", "woods", "farmland", "paths")


def bbox_around(lat: float, lon: float, size_km: float) -> tuple[float, float, float, float]:
    """(south, west, north, east) of a square of side size_km centred on lat/lon."""
    if not (-85 < lat < 85) or not (-180 <= lon <= 180) or not (0 < size_km <= 20):
        raise ValueError("lat/lon out of range or size not in (0, 20] km")
    half = size_km / 2
    dlat = half / 111.32
    dlon = half / (111.32 * math.cos(math.radians(lat)))
    return (round(lat - dlat, 6), round(lon - dlon, 6), round(lat + dlat, 6), round(lon + dlon, 6))


def parse_bbox(text: str) -> tuple[float, float, float, float]:
    parts = [float(p) for p in text.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must be south,west,north,east")
    s, w, n, e = parts
    if not (-90 <= s < n <= 90 and -180 <= w < e <= 180):
        raise ValueError("bbox must satisfy south < north and west < east")
    if (n - s) > 0.5 or (e - w) > 0.5:
        raise ValueError("bbox larger than 0.5 degrees: too big for a scoring query")
    return (s, w, n, e)


def count_query(bbox: tuple[float, float, float, float]) -> str:
    """Overpass QL: one `out count;` per category, in CATEGORIES order."""
    b = ",".join(f"{v:.6f}" for v in bbox)
    lines = [f"[out:json][timeout:90][bbox:{b}];"]
    for _key, selector, _w in CATEGORIES:
        parts = "".join(f"{s.strip()};" for s in selector.split(";") if s.strip())
        lines.append(f"({parts});out count;")
    return "\n".join(lines)


def town_query(name: str, country_iso: str) -> str:
    # The name goes into a quoted Overpass string: refuse anything that could
    # break out of it rather than trying to escape it.
    if not name or any(c in name for c in '"\\\n\r;[]{}()'):
        raise ValueError(f"unsupported characters in town name: {name!r}")
    if not (len(country_iso) == 2 and country_iso.isalpha()):
        raise ValueError("country must be a 2-letter ISO code")
    return (
        f'[out:json][timeout:60];area["ISO3166-1"="{country_iso.upper()}"][admin_level=2]->.c;'
        f'node["place"~"^(town|city|village)$"]["name"="{name}"](area.c);out;'
    )


PLACE_RANK = {"city": 0, "town": 1, "village": 2}


def pick_place(elements: list[dict]) -> dict | None:
    """Several places share a name (a village called Łuków as well as the town):
    take the biggest kind, then the most populous, then the lowest id (stable)."""
    nodes = [e for e in elements if e.get("type") == "node" and "lat" in e and "lon" in e]

    def key(e: dict) -> tuple[int, int, int]:
        tags = e.get("tags", {})
        pop = tags.get("population", "")
        return (PLACE_RANK.get(tags.get("place", ""), 9), -int(pop) if pop.isdigit() else 0, e.get("id", 0))

    return min(nodes, key=key) if nodes else None


def parse_counts(response: dict) -> dict[str, int]:
    counts = [e for e in response.get("elements", []) if e.get("type") == "count"]
    if len(counts) != len(CATEGORIES):
        raise ValueError(f"expected {len(CATEGORIES)} count blocks, got {len(counts)}")
    return {key: int(c["tags"]["total"]) for (key, _s, _w), c in zip(CATEGORIES, counts)}


def score(counts: dict[str, int], area_km2: float) -> tuple[float, list[str]]:
    """Detail score: weighted log density per km^2, scaled by feature mix.

    Log density so one hugely over-mapped category can't dominate; the mix
    factor drops a place that is all town or all farmland.
    """
    total = 0.0
    for key, _s, w in CATEGORIES:
        total += w * math.log1p(counts.get(key, 0) / area_km2)
    typed = counts.get("typed_buildings", 0) / max(1, counts.get("buildings", 0))
    missing = [k for k in MIX_REQUIRED if counts.get(k, 0) == 0]
    mix = 1.0 - 0.15 * len(missing)
    return round(total * (0.5 + 0.5 * typed) * mix, 1), missing


RETRY_STATUS = (429, 502, 503, 504)  # Overpass "busy": all query slots taken


# Phrases in an HTML (status 200) error page that mean "try again later".
# Not "timed out": a query that exceeds its own [timeout:] fails the same way every
# time, so retrying it only wastes the server's slots.
BUSY_PHRASES = ("too busy", "rate_limited", "dispatcher_client", "at capacity")


class OverpassBusy(RuntimeError):
    """The server is overloaded; the same query may succeed later."""


def decode_response(content_type: str, body: bytes) -> dict:
    """Overpass reports runtime errors as an HTML page with status 200: refuse those,
    and mark the ones that mean "busy" so the caller retries them."""
    if "json" not in content_type.lower():
        text = " ".join(re.sub(r"<[^>]+>", " ", body.decode("utf-8", "replace")).split())[:300]
        busy = any(p in text.lower() for p in BUSY_PHRASES)
        raise (OverpassBusy if busy else RuntimeError)("Overpass error: " + text)
    return json.loads(body)


def retry_delay(attempt: int, retry_after: str | None) -> float:
    """Seconds to wait before retry number attempt+1: the server's Retry-After
    when it gives one in seconds (capped at 5 min), else 10, 20, 40, 80 s."""
    if retry_after and retry_after.strip().isdigit():
        return float(min(int(retry_after.strip()), 300))
    return 10.0 * 2 ** attempt


def comment_safe(text: str) -> str:
    """Error text comes from the network: keep it inside a Markdown/HTML comment."""
    return " ".join(str(text).replace("--", "- -").replace(">", ")").split())


def post(query: str, timeout: float = 120, attempts: int = 5, endpoint: str = OVERPASS) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode()
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    for attempt in range(attempts):
        req = urllib.request.Request(endpoint, data=data, headers=headers)
        retry_after = None
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # honours HTTPS_PROXY
                return decode_response(r.headers.get("Content-Type", ""), r.read())
        except urllib.error.HTTPError as e:  # must stay first: HTTPError is a URLError subclass
            if e.code not in RETRY_STATUS or attempt == attempts - 1:
                raise
            retry_after = e.headers.get("Retry-After") if e.headers else None
        except (TimeoutError, ConnectionError, urllib.error.URLError, OverpassBusy):
            # dropped connections (reset by a proxy, DNS blips) are worth another try too
            if attempt == attempts - 1:
                raise
        time.sleep(retry_delay(attempt, retry_after))
    raise AssertionError("unreachable")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--town", action="append", default=[], help="town name (repeatable)")
    ap.add_argument("--bbox", action="append", default=[], help="south,west,north,east (repeatable)")
    ap.add_argument("--country", default="PL")
    ap.add_argument("--size-km", type=float, default=2.0)
    ap.add_argument("--pause", type=float, default=3.0, help="seconds between requests (be polite)")
    args = ap.parse_args()
    # Town names are not ASCII (Łuków); a Windows console defaults to cp1252.
    sys.stdout.reconfigure(encoding="utf-8")

    def locate(name: str) -> tuple[float, float, float, float] | None:
        res = post(town_query(name, args.country))
        time.sleep(args.pause)
        place = pick_place(res.get("elements", []))
        return bbox_around(place["lat"], place["lon"], args.size_km) if place else None

    jobs = [(name, lambda n=name: locate(n)) for name in args.town]
    jobs += [(text, lambda t=text: parse_bbox(t)) for text in args.bbox]

    keys = [k for k, _s, _w in CATEGORIES]
    print("| Area | Score | Missing | " + " | ".join(keys) + " | bbox |")
    print("|---|---|---|" + "---|" * (len(keys) + 1), flush=True)
    failed = 0
    for label, get_bbox in jobs:
        # One area failing (not found, server error) must not lose the others.
        try:
            bbox = get_bbox()
            if bbox is None:
                print(f"<!-- {comment_safe(label)}: not found -->", flush=True)
                failed += 1
                continue
            counts = parse_counts(post(count_query(bbox)))
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"<!-- {comment_safe(label)}: {comment_safe(exc)} -->", flush=True)
            failed += 1
            continue
        s, w, n, e = bbox
        km2 = ((n - s) * 111.32) * ((e - w) * 111.32 * math.cos(math.radians((n + s) / 2)))
        sc, missing = score(counts, km2)
        print(f"| {label} | {sc} | {', '.join(missing) or '-'} | " + " | ".join(str(counts[k]) for k in keys) + f" | {s},{w},{n},{e} |", flush=True)
        time.sleep(args.pause)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
