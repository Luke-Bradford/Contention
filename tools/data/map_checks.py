"""Cross-checks on grey-box map data (#73, #92) that JSON Schema can't express.

Pure functions over already-parsed, schema-valid documents, so validate.py and the tests share them.
Geometry follows docs/design/maps.md: rule P for points in polygons; polygons must not self-intersect.
"""

Point = tuple[float, float]


def inside(p: Point, poly: list[Point]) -> bool:
    """Rule P (maps.md): even-odd crossing test, half-open, no division."""
    px, py = p
    result = False
    n = len(poly)
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[(i + 1) % n]
        if (yi > py) != (yj > py):
            lhs = (px - xi) * (yj - yi)
            rhs = (py - yi) * (xj - xi)
            if (lhs < rhs) if yj > yi else (lhs > rhs):
                result = not result
    return result


def area2(poly: list[Point]) -> float:
    """Twice the signed area (shoelace)."""
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly)))


def _orient(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Point, b: Point, c: Point) -> bool:
    """c lies on segment ab, given the three are collinear."""
    return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])


def _segments_touch(a: Point, b: Point, c: Point, d: Point) -> bool:
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0) and 0 not in (o1, o2, o3, o4):
        return True
    return ((o1 == 0 and _on_segment(a, b, c)) or (o2 == 0 and _on_segment(a, b, d))
            or (o3 == 0 and _on_segment(c, d, a)) or (o4 == 0 and _on_segment(c, d, b)))


def self_intersects(poly: list[Point]) -> bool:
    """Any two non-adjacent edges touch (adjacent edges share only their common vertex)."""
    n = len(poly)
    edges = [(poly[i], poly[(i + 1) % n]) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _segments_touch(*edges[i], *edges[j]):
                return True
    return False


def _point_segment_dist2(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    len2 = dx * dx + dy * dy
    t = 0.0 if len2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2))
    cx, cy = a[0] + t * dx, a[1] + t * dy
    return (p[0] - cx) ** 2 + (p[1] - cy) ** 2


def segment_polygon_dist2(a: Point, b: Point, poly: list[Point]) -> float:
    """Squared distance from segment ab to a polygon (0 if they touch or ab is inside it)."""
    n = len(poly)
    if inside(a, poly):
        return 0.0
    best = float("inf")
    for i in range(n):
        c, d = poly[i], poly[(i + 1) % n]
        if _segments_touch(a, b, c, d):
            return 0.0
        best = min(best, _point_segment_dist2(a, c, d), _point_segment_dist2(b, c, d),
                   _point_segment_dist2(c, a, b), _point_segment_dist2(d, a, b))
    return best


def map_errors(m: dict, folder: str) -> list[str]:
    """Checks 3 and 4 of #92 on one schema-valid map.json in data/maps/<folder>/."""
    where = f"maps/{folder}/map.json"
    errors: list[str] = []
    size = m["size_m"]
    if m["id"] != folder:
        errors.append(f"{where}: id '{m['id']}' does not match its folder")
    entries = [("terrain", e) for e in m["terrain"]] + [("relief", e) for e in m.get("relief", [])] + \
        [("features", e) for e in m["features"]]
    seen: set[str] = set()
    for section, e in entries:
        if e["id"] in seen:
            errors.append(f"{where}: duplicate id '{e['id']}'")
        seen.add(e["id"])
        for key in ("polygon", "line", "crest"):
            for x, y in e.get(key, []):
                if not (0 <= x < size and 0 <= y < size):
                    errors.append(f"{where}: {section} '{e['id']}': point ({x}, {y}) is outside 0..{size}")
        if "polygon" in e:
            poly = [tuple(p) for p in e["polygon"]]
            if area2(poly) == 0:
                errors.append(f"{where}: {section} '{e['id']}': polygon has zero area")
            elif self_intersects(poly):
                errors.append(f"{where}: {section} '{e['id']}': polygon intersects itself")
    # Check 4 (conservative stand-in for the rasteriser, maps.md): a building may not come within
    # (half_width_cells + 1) cells of 2 m of a road or track centre line (the painted width plus a cell of
    # walk slack), nor touch a water polygon.
    for f in m["features"]:
        if f["type"] != "building":
            continue
        poly = [tuple(p) for p in f["polygon"]]
        for t in m["terrain"]:
            hit = False
            if t["class"] in ("road", "track") and "line" in t:
                reach = (t.get("half_width_cells", 0) + 1) * 2.0
                line = [tuple(p) for p in t["line"]]
                hit = any(segment_polygon_dist2(line[i], line[i + 1], poly) < reach * reach
                          for i in range(len(line) - 1))
            elif t["class"] == "water" and "polygon" in t:
                water = [tuple(p) for p in t["polygon"]]
                hit = any(segment_polygon_dist2(water[i], water[(i + 1) % len(water)], poly) == 0
                          for i in range(len(water))) or inside(poly[0], water)
            if hit:
                errors.append(f"{where}: building '{f['id']}' sits on '{t['id']}'")
                break
    return errors


def scenario_errors(s: dict, file_stem: str, folder: str, m: dict, faction_ids: set[str],
                    unit_faction: dict[str, str]) -> list[str]:
    """Check 5 of #92 on one schema-valid scenario_<id>.json next to its map."""
    where = f"maps/{folder}/scenario_{file_stem}.json"
    errors: list[str] = []
    if s["map"] != m["id"]:
        errors.append(f"{where}: map '{s['map']}' is not this folder's map '{m['id']}'")
    if s["id"] != file_stem:
        errors.append(f"{where}: id '{s['id']}' does not match the file name")
    sides: dict[int, dict] = {}
    for side in s["sides"]:
        if side["player"] in sides:
            errors.append(f"{where}: player {side['player']} has two sides")
        sides[side["player"]] = side
        if side["faction"] not in faction_ids:
            errors.append(f"{where}: player {side['player']}: unknown faction '{side['faction']}'")
    size = m["size_m"]
    for i, f in enumerate(s["forces"]):
        label = f"{where}: force {i} ({f['unit']})"
        side = sides.get(f["player"])
        if side is None:
            errors.append(f"{label}: player {f['player']} has no side")
            continue
        if f["unit"] not in unit_faction:
            errors.append(f"{label}: unknown unit")
        elif unit_faction[f["unit"]] != side["faction"]:
            errors.append(f"{label}: unit is not from faction '{side['faction']}'")
        x, y = f["at"]
        if not (0 <= x < size and 0 <= y < size):
            errors.append(f"{label}: ({x}, {y}) is outside the map")
        elif not inside((x, y), [tuple(p) for p in side["start_zone"]]):
            errors.append(f"{label}: ({x}, {y}) is outside player {f['player']}'s start zone")
    if "victory" in s:
        errors += victory_errors(s, where, m)
    return errors


def victory_errors(s: dict, where: str, m: dict) -> list[str]:
    """docs/design/scenarios.md §10 on a scenario's schema-valid `victory` block. Whole metres, so every
    comparison is exact integer maths."""
    errors: list[str] = []
    size = m["size_m"]
    players = [side["player"] for side in s["sides"]]
    if len(players) != 2:                                                           # 1
        errors.append(f"{where}: victory needs exactly two sides, found {len(players)}")
    for p in players:                                                               # 7
        if not any(f["player"] == p for f in s["forces"]):
            errors.append(f"{where}: victory: player {p} has no forces (annihilated on tick 0)")
    buildings = [(f["id"], [tuple(q) for q in f["polygon"]]) for f in m["features"] if f["type"] == "building"]
    water = [(t["id"], [tuple(q) for q in t["polygon"]]) for t in m["terrain"]
             if t["class"] == "water" and "polygon" in t]
    points = s["victory"]["points"]
    seen: set[str] = set()
    for pt in points:
        label = f"{where}: point '{pt['id']}'"
        (x, y), r = pt["at"], pt["radius_m"]
        if pt["id"] in seen:                                                        # 2
            errors.append(f"{label}: duplicate id")
        seen.add(pt["id"])
        if not (r <= x and x + r < size and r <= y and y + r < size):               # 3
            errors.append(f"{label}: circle of radius {r} at ({x}, {y}) leaves the map")
        if pt["owner"] is not None and pt["owner"] not in players:                  # 5
            errors.append(f"{label}: owner {pt['owner']} is not a side's player")
        for bid, poly in buildings:                                                 # 6
            if inside((x, y), poly):
                errors.append(f"{label}: centre is inside building '{bid}'")
        cell_centre = (2 * (x // 2) + 1, 2 * (y // 2) + 1)
        for wid, poly in water:
            if inside(cell_centre, poly):
                errors.append(f"{label}: centre is on water '{wid}'")
    for i, a in enumerate(points):                                                  # 4
        for b in points[i + 1:]:
            dx, dy, rr = a["at"][0] - b["at"][0], a["at"][1] - b["at"][1], a["radius_m"] + b["radius_m"]
            if dx * dx + dy * dy <= rr * rr:
                errors.append(f"{where}: points '{a['id']}' and '{b['id']}' overlap")
    return errors
