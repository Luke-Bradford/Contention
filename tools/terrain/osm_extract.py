#!/usr/bin/env python3
"""Extract a real place's layout from OpenStreetMap as anonymous map layers.

Issue #30. A real town is the *blueprint* for a generic map: we keep the shape
of things (footprints, storey counts, road classes, fences, lamps, woods) and
drop everything that identifies the place (names, addresses, websites, refs).
ADR-0004 (real terrain data), ADR-0008 (fictional names).

    python tools/terrain/osm_extract.py --bbox 51.95,20.13,51.97,20.16 --out build/terrain/skierniewice.json

Output (JSON, local metres, origin at the bbox centre, +x east, +y north):
    {"origin": [lat, lon], "size_m": [w, h], "attribution": "...",
     "features": [{"layer": "building", "kind": "house", "levels": 2,
                   "pts": [[x, y], ...], "closed": true}, ...]}

The output is a derived database of OSM data: it stays under ODbL and must
carry the attribution. It is written to build/ (git-ignored), not committed.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from osm_score import parse_bbox, post  # noqa: E402

ATTRIBUTION = "Map data © OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)"

# Tags that describe *shape and kind* only. Everything else (name, addr:*,
# website, operator, ref, wikidata...) is dropped on the way in.
KEEP_TAGS = {
    "building", "building:levels", "height", "roof:shape", "highway", "lanes", "surface",
    "barrier", "landuse", "natural", "leisure", "waterway", "water", "amenity", "shop",
    "railway", "bridge", "tunnel", "layer", "service", "leaf_type",
    # read to place things correctly, never written out:
    "indoor", "location", "covered", "width",
}

# (layer, test) in priority order: the first rule that matches wins.
def classify(tags: dict[str, str]) -> tuple[str, str] | None:
    """(layer, kind) for a feature's tags, or None to skip it."""
    if "building" in tags:
        kind = tags["building"]
        if kind == "yes" and "shop" in tags:
            kind = "retail"
        return ("building", kind)
    hw = tags.get("highway")
    if hw == "street_lamp":
        return ("lamp", "street_lamp")
    if hw in ("motorway", "trunk", "primary", "secondary", "tertiary"):
        return ("road_main", hw)
    if hw in ("residential", "unclassified", "living_street", "road"):
        return ("road_local", hw)
    if hw == "service":
        return ("road_service", tags.get("service", "service"))
    if hw in ("footway", "path", "pedestrian", "steps", "cycleway", "track", "bridleway"):
        return ("path", hw)
    if tags.get("railway") in ("rail", "light_rail", "tram"):
        return ("rail", tags["railway"])
    if tags.get("barrier") in ("wall", "fence", "hedge", "retaining_wall", "city_wall"):
        return ("barrier", tags["barrier"])
    if tags.get("natural") == "tree":
        return ("tree", tags.get("leaf_type", "tree"))
    if tags.get("natural") == "water" or "water" in tags or tags.get("waterway") in ("riverbank",):
        return ("water", tags.get("water", "water"))
    if tags.get("waterway") in ("river", "stream", "canal", "ditch", "drain"):
        return ("waterway", tags["waterway"])
    if tags.get("landuse") == "forest" or tags.get("natural") in ("wood", "scrub"):
        return ("wood", tags.get("leaf_type", "mixed"))
    lu = tags.get("landuse")
    if lu in ("farmland", "meadow", "orchard", "grass", "allotments", "farmyard", "vineyard"):
        return ("field", lu)
    if lu in ("residential", "commercial", "retail", "industrial", "garages", "railway"):
        return ("zone", lu)
    if tags.get("leisure") in ("garden", "park", "pitch", "playground", "sports_centre"):
        return ("green", tags["leisure"])
    if tags.get("amenity") == "parking":
        return ("parking", "parking")
    return None


# Tag values are free text: a mistagged `building=kowalski` would carry a real
# name through. Every kind that comes from a free-text value must be on its
# layer's list; anything else becomes "other". Layers not listed here only ever
# get kinds from the fixed tuples in classify().
KINDS: dict[str, frozenset[str]] = {
    "building": frozenset({
        "yes", "house", "detached", "semidetached_house", "terrace", "apartments", "residential",
        "bungalow", "farm", "retail", "commercial", "office", "supermarket", "kiosk", "industrial",
        "warehouse", "garage", "garages", "shed", "roof", "carport", "hut", "barn", "farm_auxiliary",
        "greenhouse", "stable", "cowshed", "service", "transformer_tower", "church", "chapel",
        "school", "kindergarten", "university", "hospital", "public", "civic", "government",
        "train_station", "fire_station", "hotel", "dormitory", "sports_hall", "construction", "ruins",
    }),
    "road_service": frozenset({"service", "alley", "driveway", "parking_aisle", "drive-through", "emergency_access"}),
    "tree": frozenset({"tree", "broadleaved", "needleleaved", "mixed", "leafless"}),
    "wood": frozenset({"mixed", "broadleaved", "needleleaved", "leafless"}),
    "water": frozenset({"water", "pond", "lake", "river", "reservoir", "basin", "canal", "oxbow", "ditch", "stream_pool"}),
}


def safe_kind(layer: str, kind: str) -> str:
    allowed = KINDS.get(layer)
    return kind if allowed is None or kind in allowed else "other"


def extract_query(bbox: tuple[float, float, float, float]) -> str:
    b = ",".join(f"{v:.6f}" for v in bbox)
    return (
        f"[out:json][timeout:180][bbox:{b}];("
        'way["building"];way["highway"];node["highway"="street_lamp"];way["barrier"];'
        'way["landuse"];way["natural"];node["natural"="tree"];way["leisure"];'
        'way["waterway"];way["railway"];way["amenity"="parking"];'
        ");out tags geom;"
    )


class Projector:
    """lat/lon -> local metres around an origin. Equirectangular: under 0.1%
    error across a few km, far below OSM's own accuracy."""

    def __init__(self, lat0: float, lon0: float):
        self.lat0, self.lon0 = lat0, lon0
        self.ky = 111_320.0
        self.kx = 111_320.0 * math.cos(math.radians(lat0))

    def __call__(self, lat: float, lon: float) -> list[float]:
        return [round((lon - self.lon0) * self.kx, 2), round((lat - self.lat0) * self.ky, 2)]


def levels_of(tags: dict[str, str]) -> int | None:
    raw = tags.get("building:levels", "").split(";")[0].strip()
    try:
        v = float(raw.replace(",", "."))
    except ValueError:
        return None
    return int(v) if 0 < v < 200 else None


ROAD_LAYERS = ("road_main", "road_local", "road_service", "path")
DEFAULT_WIDTH_M = {"road_main": 9.0, "road_local": 6.0, "road_service": 3.5, "path": 1.8}
LANE_WIDTH_M = 3.25


def width_of(layer: str, tags: dict[str, str]) -> float:
    """Carriageway width: the mapped `width`, else lanes x 3.25 m, else the class default."""
    raw = tags.get("width", "").replace(",", ".").removesuffix("m").strip()
    try:
        w = float(raw)
        if 0.5 <= w <= 40:
            return round(w, 1)
    except ValueError:
        pass
    lanes = tags.get("lanes", "")
    if layer != "path" and lanes.isdigit() and 1 <= int(lanes) <= 8:
        return round(int(lanes) * LANE_WIDTH_M, 1)
    return DEFAULT_WIDTH_M[layer]


def surface_state(tags: dict[str, str]) -> str | None:
    """None: not on the ground surface at all (indoor corridors, tunnels) -> dropped.
    "under": passes under a roof (gateway through a block, covered walkway).
    "open": ordinary surface road or path."""
    if tags.get("indoor", "no") != "no" or tags.get("location") in ("underground", "indoor"):
        return None
    tunnel = tags.get("tunnel", "no")
    if tunnel == "building_passage" or tags.get("covered", "no") == "yes":
        return "under"
    if tunnel != "no":
        return None
    return "open"


class BuildingIndex:
    """Point-in-footprint lookups over closed building outlines (uniform grid)."""

    CELL = 25.0

    def __init__(self, outlines: list[list[list[float]]]):
        self.outlines = outlines
        self.grid: dict[tuple[int, int], list[int]] = {}
        for i, pts in enumerate(outlines):
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            for gx in range(int(min(xs) // self.CELL), int(max(xs) // self.CELL) + 1):
                for gy in range(int(min(ys) // self.CELL), int(max(ys) // self.CELL) + 1):
                    self.grid.setdefault((gx, gy), []).append(i)

    def inside(self, x: float, y: float) -> bool:
        for i in self.grid.get((int(x // self.CELL), int(y // self.CELL)), ()):
            pts, c = self.outlines[i], False
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    c = not c
            if c:
                return True
        return False


def split_under_buildings(pts: list[list[float]], index: BuildingIndex, step: float = 2.0) -> list[tuple[bool, list[list[float]]]]:
    """Split a polyline into runs that are under a building or not, judging every
    <= step metres of centreline. Returns [(under, points), ...] in order."""
    runs: list[tuple[bool, list[list[float]]]] = []
    cur: list[list[float]] = [pts[0]]
    state: bool | None = None
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.hypot(x2 - x1, y2 - y1) / step))
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            mid = index.inside(x1 + (x2 - x1) * (t0 + t1) / 2, y1 + (y2 - y1) * (t0 + t1) / 2)
            if state is not None and mid != state:
                cut = [round(x1 + (x2 - x1) * t0, 2), round(y1 + (y2 - y1) * t0, 2)]
                if cur[-1] != cut:
                    cur.append(cut)
                runs.append((state, cur))
                cur = [cut]
            state = mid
        if cur[-1] != [x2, y2]:
            cur.append([x2, y2])
    runs.append((bool(state), cur))
    return [(u, r) for u, r in runs if len(r) >= 2]


class CarriagewayIndex:
    """Is a point on a road's carriageway (within half its width of the centreline)?"""

    CELL = 20.0

    def __init__(self, roads: list[dict]):
        self.grid: dict[tuple[int, int], list[tuple[float, float, float, float, float]]] = {}
        for f in roads:
            half = f["width_m"] / 2
            for (x1, y1), (x2, y2) in zip(f["pts"], f["pts"][1:]):
                seg = (x1, y1, x2, y2, half)
                for gx in range(int((min(x1, x2) - half) // self.CELL), int((max(x1, x2) + half) // self.CELL) + 1):
                    for gy in range(int((min(y1, y2) - half) // self.CELL), int((max(y1, y2) + half) // self.CELL) + 1):
                        self.grid.setdefault((gx, gy), []).append(seg)

    def on_road(self, x: float, y: float) -> bool:
        for x1, y1, x2, y2, half in self.grid.get((int(x // self.CELL), int(y // self.CELL)), ()):
            dx, dy = x2 - x1, y2 - y1
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
            if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) < half:
                return True
        return False


def convert(response: dict, bbox: tuple[float, float, float, float]) -> dict:
    s, w, n, e = bbox
    proj = Projector((s + n) / 2, (w + e) / 2)
    features = []
    for el in response.get("elements", []):
        tags = {k: v for k, v in el.get("tags", {}).items() if k in KEEP_TAGS}
        cls = classify(tags)
        if cls is None:
            continue
        layer, kind = cls[0], safe_kind(*cls)
        if el.get("type") == "node":
            pts = [proj(el["lat"], el["lon"])]
        elif el.get("type") == "way" and el.get("geometry"):
            pts = [proj(g["lat"], g["lon"]) for g in el["geometry"] if g]
        else:
            continue
        if not pts:
            continue
        nodes = el.get("nodes") or []
        closed = len(pts) > 2 and (pts[0] == pts[-1] or (len(nodes) > 2 and nodes[0] == nodes[-1]))
        feat = {"layer": layer, "kind": kind, "pts": pts, "closed": closed}
        if layer == "building":
            lv = levels_of(tags)
            if lv:
                feat["levels"] = lv
        if layer in ROAD_LAYERS:
            state = surface_state(tags)
            if state is None:
                continue
            feat["width_m"] = width_of(layer, tags)
            if state == "under":
                feat["under"] = True
        features.append(feat)

    # Buildings are authoritative: a road or path never runs over a footprint.
    # Where its centreline enters one it becomes an "under" run (a gateway or
    # passage), and mapped trees inside footprints or on carriageways go.
    index = BuildingIndex([f["pts"] for f in features if f["layer"] == "building" and f["closed"]])
    placed = []
    for f in features:
        if f["layer"] in ROAD_LAYERS and not f.get("under") and len(f["pts"]) >= 2:
            for under, pts in split_under_buildings(f["pts"], index):
                part = dict(f, pts=pts, closed=f["closed"] and pts[0] == pts[-1])
                if under:
                    part["under"] = True
                placed.append(part)
        else:
            placed.append(f)
    roads = CarriagewayIndex([f for f in placed if f["layer"] in ("road_main", "road_local", "road_service")
                              and not f.get("under")])
    features = [f for f in placed if f["layer"] != "tree"
                or not (index.inside(*f["pts"][0]) or roads.on_road(*f["pts"][0]))]
    # Total order over everything written, so the same data gives the same file
    # whatever order Overpass returns it in.
    features.sort(key=lambda f: (f["layer"], f["pts"], f["kind"], f["closed"], f.get("levels", 0),
                                f.get("width_m", 0), f.get("under", False)))
    sw, ne = proj(s, w), proj(n, e)
    return {
        "origin": [round((s + n) / 2, 6), round((w + e) / 2, 6)],
        "size_m": [round(ne[0] - sw[0], 1), round(ne[1] - sw[1], 1)],
        "attribution": ATTRIBUTION,
        "features": features,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--bbox", required=True, help="south,west,north,east")
    ap.add_argument("--out", required=True, type=pathlib.Path)
    args = ap.parse_args()
    bbox = parse_bbox(args.bbox)
    data = convert(post(extract_query(bbox), timeout=300), bbox)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    counts: dict[str, int] = {}
    for f in data["features"]:
        counts[f["layer"]] = counts.get(f["layer"], 0) + 1
    print(f"{args.out}: {len(data['features'])} features {dict(sorted(counts.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
