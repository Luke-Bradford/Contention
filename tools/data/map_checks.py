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


Cell = tuple[int, int]
FOUR = ((1, 0), (-1, 0), (0, 1), (0, -1))


def walk(a: Cell, b: Cell) -> list[Cell]:
    """The supercover ray walk of combat.md §1.1 from cell a to cell b, both included."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    sx, sy, nx, ny = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0), abs(dx), abs(dy)
    x, y = a
    ix = iy = 0
    cells = [a]
    while ix < nx or iy < ny:
        p, q = (2 * ix + 1) * ny, (2 * iy + 1) * nx
        if p < q:
            x += sx
            ix += 1
        elif p > q:
            y += sy
            iy += 1
        else:
            cells += [(x + sx, y), (x, y + sy)]
            x += sx
            y += sy
            ix += 1
            iy += 1
        cells.append((x, y))
    return cells


def line_cells(line: list[Point], half_width: int, n: int) -> set[Cell]:
    """maps.md §1 line entry: walked cells of each segment (point (x, y) is in cell (x div 2, y div 2)),
    widened by Chebyshev distance `half_width` and clipped to the n x n grid."""
    walked: set[Cell] = set()
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        walked.update(walk((int(ax) // 2, int(ay) // 2), (int(bx) // 2, int(by) // 2)))
    return {(x + i, y + j) for x, y in walked for i in range(-half_width, half_width + 1)
            for j in range(-half_width, half_width + 1) if 0 <= x + i < n and 0 <= y + j < n}


def polygon_cells(poly: list[Point], n: int) -> set[Cell]:
    """Rule P over the polygon's bounding box: cells whose centre (2x + 1, 2y + 1) is inside."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return {(x, y) for x in range(max(0, int(min(xs)) // 2), min(n, int(max(xs)) // 2 + 1))
            for y in range(max(0, int(min(ys)) // 2), min(n, int(max(ys)) // 2 + 1))
            if inside((2 * x + 1, 2 * y + 1), poly)}


def terrain_lookup(m: dict):
    """The painted terrain class of a cell (maps.md §1: later entries win, else `default_terrain`). Only the
    cells asked for are looked up, so a check near a few features never paints the whole grid."""
    n = m["size_m"] // 2
    painted = [(t["class"], line_cells([tuple(p) for p in t["line"]], t.get("half_width_cells", 0), n)
                if "line" in t else None, [tuple(p) for p in t["polygon"]] if "polygon" in t else None)
               for t in m["terrain"]]

    def terrain(c: Cell) -> str:
        for cls, cells, poly in reversed(painted):
            if (c in cells) if cells is not None else inside((2 * c[0] + 1, 2 * c[1] + 1), poly):
                return cls
        return m["default_terrain"]

    return terrain


def building_footprints(m: dict, mult_foot: dict[str, float]) -> list[tuple[str, float, set[Cell], set[Cell]]]:
    """Per building, in file order: (id, height_m, cells, door cells) (buildings.md §1). `mult_foot` maps
    each terrain class to its terrain.csv `mult_foot`. Terrain and features are looked up only where a door
    could be (maps.md §1 and §3, the same rules the sim rasterises with)."""
    n = m["size_m"] // 2
    buildings = [(f["id"], f["height_m"], polygon_cells([tuple(p) for p in f["polygon"]], n))
                 for f in m["features"] if f["type"] == "building"]
    owned = set().union(*(cells for _, _, cells in buildings)) if buildings else set()
    terrain = terrain_lookup(m)
    linear = set().union(*(line_cells([tuple(p) for p in f["line"]], 0, n) for f in m["features"]
                           if "line" in f)) if any("line" in f for f in m["features"]) else set()
    result = []
    for bid, height, cells in buildings:
        doors = set()
        for x, y in cells:
            for i, j in FOUR:
                c = (x + i, y + j)
                if c in owned or not (0 <= c[0] < n and 0 <= c[1] < n):
                    continue
                cls = terrain(c)
                if mult_foot.get(cls, 0) > 0 and (c not in linear or cls in ("road", "track")):
                    doors.add(c)
        result.append((bid, height, cells, doors))
    return result


def building_table(m: dict, g: dict, mult_foot: dict[str, float]) -> list[dict]:
    """Per building, in file order, the numbers of buildings.md §3: cells, floors, capacity, facade
    cells, window slots and door cells. `g` is combat_rules.json `garrison`."""
    rows = []
    for bid, height, cells, doors in building_footprints(m, mult_foot):
        floors = max(1, min(g["max_floors"], int(height // g["floor_height_m"])))
        facade = sum(1 for x, y in cells if any((x + i, y + j) not in cells for i, j in FOUR))
        rows.append({"id": bid, "cells": len(cells), "floors": floors,
                     "capacity": min(g["max_capacity"], len(cells) * 4 * floors // g["m2_per_soldier"]),
                     "facade": facade, "slots": facade * floors, "doors": len(doors)})
    return rows


# A door cell on side S of a building has a building cell on the side away from S (buildings.md §1).
SIDE_STEP = {"E": (-1, 0), "W": (1, 0), "N": (0, -1), "S": (0, 1)}


def dressing_errors(d: dict, folder: str, m: dict, mult_foot: dict[str, float]) -> list[str]:
    """#252 checks 2-7 on one schema-valid data/maps/<folder>/dressing.json against its map.json
    (docs/design/map01-dressing.md)."""
    where = f"maps/{folder}/dressing.json"
    errors: list[str] = []
    if d["map"] != folder:                                                              # 2
        errors.append(f"{where}: map '{d['map']}' is not this folder's map '{folder}'")
    ids = {"terrain_ids": {t["id"] for t in m["terrain"]}, "feature_ids": {f["id"] for f in m["features"]},
           "relief_ids": {r["id"] for r in m.get("relief", [])}}
    seen: set[str] = set()
    for area in d["areas"]:
        label = f"{where}: area '{area['id']}'"
        if area["id"] in seen:
            errors.append(f"{label}: duplicate id")
        seen.add(area["id"])
        for key, known in ids.items():                                                  # 3
            for i in area["where"].get(key, []):
                if i not in known:
                    errors.append(f"{label}: {key} '{i}' is not in map.json")
        for item in area["items"]:
            if item["asset"] not in d["assets"]:                                        # 4
                errors.append(f"{label}: asset '{item['asset']}' is not in assets")
            band = item.get("band_m")
            if band is not None and band[1] is not None and not band[1] > band[0]:      # 7
                errors.append(f"{label}: {item['asset']} band_m to {band[1]} must exceed from {band[0]}")
    footprints = {bid: (cells, doors) for bid, _, cells, doors in building_footprints(m, mult_foot)}
    listed = [b["id"] for b in d["buildings"]]
    for bid in sorted(set(footprints) - set(listed)):                                   # 5
        errors.append(f"{where}: building '{bid}' has no entry in buildings")
    for bid in sorted({b for b in listed if listed.count(b) > 1}):
        errors.append(f"{where}: building '{bid}' is listed more than once")
    for b in d["buildings"]:
        label = f"{where}: building '{b['id']}'"
        if b["look"] not in d["looks"]:                                                 # 4
            errors.append(f"{label}: look '{b['look']}' is not in looks")
        if b["id"] not in footprints:                                                   # 5
            errors.append(f"{label}: not a building feature in map.json")
            continue
        cells, doors = footprints[b["id"]]
        sides = [e["side"] for e in b["entrances"]]
        for s in sorted({s for s in sides if sides.count(s) > 1}):                      # 6
            errors.append(f"{label}: two entrances on side {s}")
        for e in b["entrances"]:
            x, y = e["cell"]
            i, j = SIDE_STEP[e["side"]]
            if (x, y) not in doors:
                errors.append(f"{label}: {e['side']} entrance cell ({x}, {y}) is not a door cell")
            elif (x + i, y + j) not in cells:
                errors.append(f"{label}: {e['side']} entrance cell ({x}, {y}) is not on the building's "
                              f"{e['side']} side")
    return errors


def garrison_map_errors(m: dict, folder: str, g: dict, mult_foot: dict[str, float]) -> list[str]:
    """buildings.md §18 checks 1-3 (#224) on one schema-valid map: no cell in two buildings, a door cell per
    building, and window slots >= capacity; and §19.15 (#296): facade cells >= intact capacity, so a full
    garrison fits on the ground floor once its building has lost floors (§19.5)."""
    where = f"maps/{folder}/map.json"
    n = m["size_m"] // 2
    errors: list[str] = []
    owner: dict[Cell, str] = {}
    shared: dict[tuple[str, str], Cell] = {}
    for f in m["features"]:
        if f["type"] != "building":
            continue
        for c in sorted(polygon_cells([tuple(p) for p in f["polygon"]], n), key=lambda c: (c[1], c[0])):
            if c in owner:
                shared.setdefault((owner[c], f["id"]), c)
            else:
                owner[c] = f["id"]
    for (a, b), (x, y) in shared.items():                                               # 1
        errors.append(f"{where}: buildings '{a}' and '{b}' share cell ({x}, {y})")
    if shared:
        return errors  # doors and slots assume disjoint footprints
    for row in building_table(m, g, mult_foot):
        if row["doors"] == 0:                                                           # 2
            errors.append(f"{where}: building '{row['id']}' has no door cell")
        if row["slots"] < row["capacity"]:                                              # 3
            errors.append(f"{where}: building '{row['id']}': {row['slots']} window slots < capacity "
                          f"{row['capacity']}")
        if row["facade"] < row["capacity"]:                                             # 4 (§19.15)
            errors.append(f"{where}: building '{row['id']}': {row['facade']} facade cells < capacity "
                          f"{row['capacity']} (a full garrison must fit on the ground floor)")
    return errors


def battle_building_errors(b: dict, file_name: str, folder: str, m: dict) -> list[str]:
    """buildings.md §19.15 (#296) on one schema-valid battle file: each buildings[].id is a building feature
    of the map, listed at most once."""
    where = f"maps/{folder}/{file_name}"
    known = {f["id"] for f in m["features"] if f["type"] == "building"}
    ids = [e["id"] for e in b.get("buildings", [])]
    errors = [f"{where}: buildings[{i}]: '{bid}' is not a building of map '{folder}'"
              for i, bid in enumerate(ids) if bid not in known]
    errors += [f"{where}: building '{bid}' is listed more than once"
               for bid in sorted({i for i in ids if ids.count(i) > 1})]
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
        if "face" in f:  # vehicles.md §10.7 (#382): optional point the squad spawns facing; #383 adds it to the schema
            # The scenario schema rejects `face` until #383 types it, but guard the shape so a schema that
            # admits a bad value still gets a message, not a crash.
            face = f["face"]
            if not (isinstance(face, list) and len(face) == 2
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in face)):
                errors.append(f"{label}: face must be [x, y] in metres")
            elif not (0 <= face[0] < size and 0 <= face[1] < size):
                errors.append(f"{label}: face ({face[0]}, {face[1]}) is outside the map")
            elif tuple(face) == (x, y):
                errors.append(f"{label}: face equals at, so it gives no heading")
    if "victory" in s:
        errors += victory_errors(s, where, m)
    return errors


CROSSING_VEHICLE_MOBILITY = ("wheeled", "tracked")  # crossing.md §10 check 2
WOUNDED_CLASSES = ("infantry", "engineer")          # crossing.md §10 check 6


def crossing_errors(s: dict, file_stem: str, folder: str, m: dict, units: dict[str, dict]) -> list[str]:
    """docs/design/crossing.md §10 (#1254) on one schema-valid scenario. `units` maps each units.csv id to its
    row (load_rows keeps schema-invalid rows, so fields are read with .get). Both `crossing` and a force's
    `wounded` are optional: with no `crossing` block only the last check runs (a force with `wounded` is an
    error); an unknown unit id is reported by scenario_errors and skipped here."""
    where = f"maps/{folder}/scenario_{file_stem}.json"
    errors: list[str] = []
    forces = s["forces"]
    if "crossing" not in s:
        for i, f in enumerate(forces):
            if "wounded" in f:
                errors.append(f"{where}: force {i} ({f['unit']}): wounded without a crossing block")
        return errors
    c = s["crossing"]
    side = c["side"]
    if side not in [sd["player"] for sd in s["sides"]]:                                   # 1
        errors.append(f"{where}: crossing: side {side} is not a sides player")
    listed: list[int] = []  # the valid, distinct force indices of `vehicles`, for check 5
    for v in c["vehicles"]:                                                                # 2
        label = f"{where}: crossing: vehicles entry {v}"
        if not 0 <= v < len(forces):  # the schema says minimum 0; a negative index would read from the end
            errors.append(f"{label} is not a force index (there are {len(forces)} forces)")
            continue
        if v in listed:
            errors.append(f"{label} is listed twice")
            continue
        listed.append(v)
        f = forces[v]
        if f["player"] != side:
            errors.append(f"{label} ({f['unit']}) is player {f['player']}'s, not side {side}'s")
        u = units.get(f["unit"])
        if u is not None and u.get("mobility") not in CROSSING_VEHICLE_MOBILITY:
            errors.append(f"{label} ({f['unit']}) has mobility '{u.get('mobility')}', "
                          f"not one of {list(CROSSING_VEHICLE_MOBILITY)}")
    deadlines = len(c["deadlines_s"])
    side_wounded = 0
    for i, f in enumerate(forces):
        if "wounded" not in f:
            continue
        k = f["wounded"]
        label = f"{where}: force {i} ({f['unit']})"
        if f["player"] != side:                                                            # 3
            errors.append(f"{label}: wounded on player {f['player']}, not the crossing side {side}")
        else:
            side_wounded += k
        u = units.get(f["unit"])
        if u is not None:                                                                  # 6
            if u.get("class") not in WOUNDED_CLASSES:
                errors.append(f"{label}: wounded on class '{u.get('class')}', not one of {list(WOUNDED_CLASSES)}")
            size = u.get("size")
            if not isinstance(size, int) or isinstance(size, bool):  # load_rows keeps schema-invalid rows
                errors.append(f"{label}: unit size {size!r} is not an integer, so wounded {k} can't be checked")
            elif k >= size:
                errors.append(f"{label}: wounded {k} is not below the unit's size {size} (the leader must be fit)")
    if side_wounded != deadlines:                                                          # 3
        errors.append(f"{where}: crossing: side {side}'s forces have {side_wounded} wounded "
                      f"but deadlines_s lists {deadlines}")
    if c["wounded_needed"] > deadlines:                                                    # 4
        errors.append(f"{where}: crossing: wounded_needed {c['wounded_needed']} is more than the "
                      f"{deadlines} listed wounded")
    size_m = m["size_m"]
    zone = [tuple(p) for p in c["exit_zone"]]
    for x, y in zone:                                                                      # 5
        if not (0 <= x < size_m and 0 <= y < size_m):
            errors.append(f"{where}: crossing: exit_zone point ({x}, {y}) is outside the map")
    for v in listed:
        if inside(tuple(forces[v]["at"]), zone):
            errors.append(f"{where}: crossing: vehicles entry {v} starts inside the exit zone")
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


# Map props (#248, docs/design/props.md §2 and §4; #273). A prop entry is the only feature entry with an
# `asset` (map.schema.json), so that is how one is told apart without a second list of type names.
RING_TERRAIN = ("road", "track", "water")  # props.md §4.1: no prop cell within 1 cell of these
GAP_TERRAIN = ("road", "track")            # maps.md §3: these cut gaps in hedges, walls and fences
PROP_RING_CELLS = 2                        # props.md §4.1: Chebyshev distance >= 2 cells
PROP_SPAWN_CLEAR_M = 40                    # props.md §4.2: prop cell centre to every force `at`
DEMO_SCENARIO_ID = "demo"                  # maps.md "Demo scenario": spawns clear of every feature cell
DEMO_SPAWN_CLEAR_M = 100


def is_prop(f: dict) -> bool:
    return "asset" in f


def entry_cells(f: dict, n: int) -> set[Cell]:
    """A feature entry's raw cells: rule P for polygons, the walked cells for lines (gaps not yet cut)."""
    if "polygon" in f:
        return polygon_cells([tuple(p) for p in f["polygon"]], n)
    return line_cells([tuple(p) for p in f["line"]], 0, n)


def feature_cells(m: dict, terrain=None) -> list[tuple[dict, set[Cell]]]:
    """Per feature entry, in file order: its cells as the sim keeps them, i.e. line entries (hedge, wall,
    fence) without the cells a road or track cuts out of them (maps.md §3, props.md §2.1)."""
    n = m["size_m"] // 2
    terrain = terrain or terrain_lookup(m)
    result = []
    for f in m["features"]:
        cells = entry_cells(f, n)
        if "line" in f:
            cells = {c for c in cells if terrain(c) not in GAP_TERRAIN}
        result.append((f, cells))
    return result


def props_map_errors(m: dict, folder: str, props_doc: dict) -> list[str]:
    """props.md §4 checks 1 and 4 (#273 items 2 and 4) on one schema-valid map against a schema-valid
    props.json: each prop entry's type is a prop type of the right shape, a polygon prop covers 1 to
    max_cells cells, and every prop cell keeps the clear ring."""
    where = f"maps/{folder}/map.json"
    n = m["size_m"] // 2
    types, max_cells = props_doc["props"], props_doc["max_cells"]
    props = [f for f in m["features"] if is_prop(f)]
    if not props:
        return []
    errors: list[str] = []
    for f in props:                                                                     # type and shape
        t = types.get(f["type"])
        shape = "polygon" if "polygon" in f else "line"
        if t is None:
            errors.append(f"{where}: prop '{f['id']}': type '{f['type']}' is not in props.json")
        elif t["shape"] != shape:
            errors.append(f"{where}: prop '{f['id']}': type '{f['type']}' needs a {t['shape']}, not a {shape}")
    terrain = terrain_lookup(m)
    owners: dict[Cell, list[str]] = {}
    for f in m["features"]:
        for c in entry_cells(f, n):
            owners.setdefault(c, []).append(f["id"])
    reach = PROP_RING_CELLS - 1
    for f in props:
        cells = entry_cells(f, n)
        if "polygon" in f and not 1 <= len(cells) <= max_cells:                          # size
            errors.append(f"{where}: prop '{f['id']}' covers {len(cells)} cells, needs 1 to {max_cells}")
        # Clear ring: report each offender (a terrain class or another entry) once, at its first cell in
        # (y, x) order. A gap cell is a road or track cell, so the terrain test covers it too.
        found: dict[str, tuple[Cell, Cell]] = {}
        for x, y in sorted(cells, key=lambda c: (c[1], c[0])):
            for j in range(-reach, reach + 1):
                for i in range(-reach, reach + 1):
                    c = (x + i, y + j)
                    if not (0 <= c[0] < n and 0 <= c[1] < n):
                        continue
                    cls = terrain(c)
                    if cls in RING_TERRAIN:
                        found.setdefault(f"{cls} terrain", ((x, y), c))
                    for other in owners.get(c, []):
                        if other != f["id"]:
                            found.setdefault(f"'{other}'", ((x, y), c))
        for what, ((x, y), (cx, cy)) in found.items():
            errors.append(f"{where}: prop '{f['id']}': cell ({x}, {y}) is within {reach} cell of {what} at "
                          f"({cx}, {cy}) (clear ring: {PROP_RING_CELLS} cells)")
    return errors


def props_asset_errors(m: dict, folder: str, d: dict | None) -> list[str]:
    """props.md §4.3 (#273 item 3): each prop entry's asset is a bulky asset of the map's dressing.json for
    its type, and each bulky asset is drawn by as many entries as its area counts plan. `d` is the
    schema-valid dressing.json, or None when the map has none.

    The count rule runs only once the map places a prop: the dressing plan came first (#244) and the
    entries arrive with the props loader (#248), so a map with no prop entries yet is not wrong."""
    where = f"maps/{folder}/map.json"
    props = [f for f in m["features"] if is_prop(f)]
    if not props:
        return []
    if d is None:
        return [f"{where}: {len(props)} prop entries name assets, but there is no dressing.json"]
    errors: list[str] = []
    assets = d["assets"]
    for f in props:
        label = f"{where}: prop '{f['id']}': asset '{f['asset']}'"
        a = assets.get(f["asset"])
        if a is None:
            errors.append(f"{label} is not in dressing.json assets")
        elif a["class"] != "bulky":
            errors.append(f"{label} is class '{a['class']}', not 'bulky'")
        elif a["prop"] != f["type"]:
            errors.append(f"{label} draws prop '{a['prop']}', not '{f['type']}'")
    drawn: dict[str, int] = {}
    for f in props:
        drawn[f["asset"]] = drawn.get(f["asset"], 0) + 1
    for aid, a in assets.items():
        if a["class"] != "bulky":
            continue
        planned = sum(item.get("count", 0) for area in d["areas"] for item in area["items"] if item["asset"] == aid)
        if planned != drawn.get(aid, 0):
            errors.append(f"{where}: bulky asset '{aid}': dressing.json areas count {planned}, "
                          f"map entries draw {drawn.get(aid, 0)}")
    return errors


def spawn_feature_errors(s: dict, file_stem: str, folder: str, cells: list[tuple[dict, set[Cell]]]) -> list[str]:
    """Spawn clearance (#273 item 5) on one schema-valid scenario; `cells` is feature_cells() of its map.

    - props.md §4.2: every force `at` is >= 40 m from every prop cell centre (Chebyshev, in metres).
    - maps.md "Demo scenario": in the demo, every spawn is >= 100 m (Chebyshev) from every feature cell,
      props included. Measured cell to cell (2 m per cell between the spawn's cell and the feature cell),
      the measure map 01 was laid out with: its rifle squad at (400, 60) is 99 m from the centre of hedge
      cell (150, 70) but 50 cells from it."""
    where = f"maps/{folder}/scenario_{file_stem}.json"
    errors: list[str] = []
    demo = s["id"] == DEMO_SCENARIO_ID
    for i, force in enumerate(s["forces"]):
        x, y = force["at"]
        sx, sy = int(x) // 2, int(y) // 2
        for f, fcells in cells:
            if not fcells:
                continue
            checks = []
            if is_prop(f):
                d, c = min((max(abs(x - (2 * c[0] + 1)), abs(y - (2 * c[1] + 1))), c) for c in fcells)
                checks.append((d, c, PROP_SPAWN_CLEAR_M, "prop", ""))
            if demo:
                d, c = min((2 * max(abs(sx - c[0]), abs(sy - c[1])), c) for c in fcells)
                checks.append((d, c, DEMO_SPAWN_CLEAR_M, "feature", " (demo spawn clearance)"))
            for d, (cx, cy), need, what, why in checks:
                if d < need:
                    errors.append(f"{where}: force {i} ({force['unit']}): ({x}, {y}) is {d} m from {what} "
                                  f"'{f['id']}' cell ({cx}, {cy}), needs {need} m{why}")
    return errors


# Georeference (#303; docs/design/maps.md "Georeference"). The schema already enforces shape, ranges, the
# EPSG:NNNN pattern and which keys real and nominal maps carry; these are the checks it cannot make.
GEO_DECIMALS = {"origin_lat": 7, "origin_lon": 7, "north_deg": 4}  # maps.md field table
GEO_LATLON_TOL_DEG = 1e-6   # origin_lat/lon vs PROJ inverse of origin_en (7-decimal rounding is 5e-8)
GEO_NORTH_TOL_DEG = 0.001   # north_deg vs meridian convergence at the centre (4-decimal rounding is 5e-5)
PYPROJ_PIN = "pyproj==3.8.0"  # keep equal to the pin in .github/workflows/data.yml


def geo_errors(m: dict, folder: str) -> list[str]:
    """Georeference checks on one schema-valid map.json (#303).

    1. Every map with `geo`: origin_lat and origin_lon have at most 7 decimals, north_deg at most 4, judged on the
       JSON number as written (round(v, n) == v).
    2. Real maps (nominal false), through pyproj:
       a. crs is projected, with two axes in metres pointing east and north (in either order);
       b. origin_lat/lon equal the PROJ inverse of origin_en (always_xy: origin_en is [easting, northing] even
          where the CRS declares north first, as EPSG:2180 does) within GEO_LATLON_TOL_DEG;
       c. north_deg equals pyproj's meridian convergence at the map centre within GEO_NORTH_TOL_DEG.
       b and c run only when a passes; a PROJ failure in them is an error, not a crash. pyproj is imported only
       for a real map; without it a real map is an error, never a silent pass."""
    geo = m.get("geo")
    if geo is None:
        return []
    where = f"maps/{folder}/map.json: geo"
    errors = [f"{where}.{k}: {geo[k]} has more than {n} decimals"
              for k, n in GEO_DECIMALS.items() if round(geo[k], n) != geo[k]]
    if geo["nominal"]:
        return errors
    try:
        from pyproj import CRS, Proj, Transformer
        from pyproj.exceptions import CRSError, ProjError
    except ImportError:
        return errors + [f"{where}: a real map needs pyproj to check its crs ({PYPROJ_PIN})"]
    try:
        crs = CRS(geo["crs"])
    except CRSError:
        return errors + [f"{where}.crs: '{geo['crs']}' is not a CRS pyproj knows"]
    axes = crs.axis_info
    # Metres by conversion factor (1.0 to the metre), not by unit name, which PROJ may spell differently across
    # versions and definitions; is_projected guarantees linear axes. The compare is exact on purpose (#374):
    # PROJ defines the metre with factor exactly 1.0 (pinned by Georeference.test_metre_factor_is_exact), and
    # the schema allows only EPSG:NNNN codes. Use math.isclose if custom (non-EPSG) definitions are ever allowed.
    if not crs.is_projected or len(axes) != 2 or any(a.unit_conversion_factor != 1.0 for a in axes) \
            or sorted(a.direction for a in axes) != ["east", "north"]:
        return errors + [f"{where}.crs: {geo['crs']} is not a projected CRS with east and north axes in metres"]
    try:  # errcheck: a point PROJ cannot transform raises instead of returning inf
        inverse = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        e0, n0 = geo["origin_en"]
        lon0, lat0 = inverse.transform(e0, n0, errcheck=True)
        half = m["size_m"] / 2
        lon_c, lat_c = inverse.transform(e0 + half, n0 + half, errcheck=True)
        gamma = Proj(crs).get_factors(lon_c, lat_c, errcheck=True).meridian_convergence
    except ProjError as e:
        return errors + [f"{where}: PROJ could not transform origin_en through {geo['crs']}: {e}"]
    if not (abs(lon0 - geo["origin_lon"]) <= GEO_LATLON_TOL_DEG and abs(lat0 - geo["origin_lat"]) <= GEO_LATLON_TOL_DEG):
        errors.append(f"{where}: origin_lat/lon ({geo['origin_lat']}, {geo['origin_lon']}) differ from origin_en "
                      f"through {geo['crs']} ({lat0:.7f}, {lon0:.7f}) by more than {GEO_LATLON_TOL_DEG} degrees")
    if not abs(gamma - geo["north_deg"]) <= GEO_NORTH_TOL_DEG:
        errors.append(f"{where}.north_deg: {geo['north_deg']} differs from the meridian convergence at the map "
                      f"centre ({gamma:.4f}) by more than {GEO_NORTH_TOL_DEG} degrees")
    return errors


MAX_POLYGON_PROPS = 256   # destruction.md §16, §17 item 1: polygon prop entries per map
MAX_LINE_CELLS = 8192     # destruction.md §16: fence + hedge + wall cells per map (gaps cut)
LINE_CELL_TYPES = ("fence", "hedge", "wall")
FALLEN_STATE = 3          # buildings.md §19.4: the half that falls is chosen on reaching state 3


def building_halves(poly: list[Point], cells: set[Cell]) -> tuple[set[Cell], set[Cell], set[Cell]]:
    """destruction.md §8.3: (low, high, facade). Facade cells whose centre lies strictly in the low half,
    strictly in the high half, and all of them. The halves split the polygon's bounding box across its long
    side (width >= height: on y, else on x)."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    on_y = max(xs) - min(xs) >= max(ys) - min(ys)
    mid = (min(ys) + max(ys)) / 2 if on_y else (min(xs) + max(xs)) / 2
    facade = {(x, y) for x, y in cells if any((x + i, y + j) not in cells for i, j in FOUR)}
    along = (lambda c: 2 * c[1] + 1) if on_y else (lambda c: 2 * c[0] + 1)
    return ({c for c in facade if along(c) < mid}, {c for c in facade if along(c) > mid}, facade)


def prop_state_errors(m: dict, where: str, doc: dict) -> list[str]:
    """destruction.md §17 item 9 (#611, #622): a prop entry's `state` names a state id of its type's class in
    combat_rules.json destruction.classes, and that state has no `lasts_s` (a placed prop is at rest, not
    mid-burn). Nothing is checked when the block is absent."""
    classes = doc.get("destruction", {}).get("classes")
    if classes is None:
        return []
    errors: list[str] = []
    for f in m["features"]:
        if not is_prop(f) or "state" not in f:
            continue
        states = {st["id"]: st for st in classes.get(f["type"], {}).get("states", [])}
        label = f"{where}: prop '{f['id']}' state '{f['state']}'"
        if f["state"] not in states:
            errors.append(f"{label} is not a state of destruction class '{f['type']}'")
        elif "lasts_s" in states[f["state"]]:
            errors.append(f"{label} has lasts_s (a timed state cannot be a placed state)")
    return errors


MAX_TREES = 1024                           # #617: lone trees per map
TREE_BANNED_TERRAIN = ("water", "road", "track", "forest")


def tree_map_errors(m: dict, folder: str, d: dict | None) -> list[str]:
    """Lone trees (#617, destruction.md) on one schema-valid map with a `trees` array; `d` is its schema-valid
    dressing.json, or None when the map has none. Each tree: an id unique among trees and not a terrain,
    relief or feature id; `at` inside the map; an asset of dressing.json with crown_radius_m (a tree asset),
    and height_m inside that asset's height_m range; its cell (x div 2, y div 2) is not a feature cell (gaps
    cut) or water, road, track or forest terrain, and holds no other tree. At most MAX_TREES trees."""
    trees = m.get("trees")
    if not trees:
        return []
    where = f"maps/{folder}/map.json"
    if d is None:
        return [f"{where}: {len(trees)} trees name assets, but there is no dressing.json"]
    errors: list[str] = []
    if len(trees) > MAX_TREES:
        errors.append(f"{where}: {len(trees)} trees, at most {MAX_TREES}")
    other_ids = {e["id"] for key in ("terrain", "relief", "features") for e in m.get(key, [])}
    size = m["size_m"]
    terrain = terrain_lookup(m)
    owners: dict[Cell, str] = {}
    for f, cells in feature_cells(m, terrain):
        for c in cells:
            owners.setdefault(c, f["id"])
    seen: dict[str, int] = {}
    placed: dict[Cell, str] = {}
    for t in trees:
        label = f"{where}: tree '{t['id']}'"
        seen[t["id"]] = seen.get(t["id"], 0) + 1
        if seen[t["id"]] == 2:
            errors.append(f"{label}: id appears more than once among trees")
        if t["id"] in other_ids:
            errors.append(f"{label}: id is also a terrain, relief or feature id")
        x, y = t["at"]
        if not (0 <= x < size and 0 <= y < size):
            errors.append(f"{label}: at ({x}, {y}) is outside [0, {size})")
            continue
        a = d["assets"].get(t["asset"])
        if a is None or "crown_radius_m" not in a:
            errors.append(f"{label}: asset '{t['asset']}' is not a tree asset of dressing.json (needs crown_radius_m)")
        else:
            lo, hi = a["height_m"]
            if not lo <= t["height_m"] <= hi:
                errors.append(f"{label}: height_m {t['height_m']} is outside asset '{t['asset']}' height_m [{lo}, {hi}]")
        c = (int(x // 2), int(y // 2))
        if c in owners:
            errors.append(f"{label}: cell {c} is a cell of feature '{owners[c]}'")
        cls = terrain(c)
        if cls in TREE_BANNED_TERRAIN:
            errors.append(f"{label}: cell {c} is {cls} terrain")
        if c in placed:
            errors.append(f"{label}: cell {c} already holds tree '{placed[c]}'")
        else:
            placed[c] = t["id"]
    return errors


def destruction_map_errors(m: dict, folder: str, doc: dict) -> list[str]:
    """destruction.md §17 item 1 (#611) on one schema-valid map: each building keeps at least its state-3
    capacity in facade cells outside either half (§8.3), and the map stays within the prop and line caps.
    `doc` is combat_rules.json, with `garrison` and `building_damage`."""
    where = f"maps/{folder}/map.json"
    n = m["size_m"] // 2
    g, s3 = doc["garrison"], doc["building_damage"]["states"][FALLEN_STATE]
    errors: list[str] = []
    for f in m["features"]:
        if f["type"] != "building":
            continue
        poly = [tuple(p) for p in f["polygon"]]
        cells = polygon_cells(poly, n)
        floors = max(1, min(g["max_floors"], int(f["height_m"] // g["floor_height_m"])))
        floors3 = max(1, floors - s3["floors_lost"])
        if "floors_cap" in s3:
            floors3 = min(s3["floors_cap"], floors3)
        capacity3 = min(g["max_capacity"], len(cells) * 4 * floors3 * s3["capacity_pct"]
                        // (100 * g["m2_per_soldier"]))
        low, high, facade = building_halves(poly, cells)
        for name, half in (("low", low), ("high", high)):
            left = len(facade) - len(half)
            if left < capacity3:
                errors.append(f"{where}: building '{f['id']}': {left} facade cells outside the {name} half "
                              f"< state-3 capacity {capacity3} (the half that falls must leave room)")
    errors += prop_state_errors(m, where, doc)  # item 9
    polygon_props = sum(1 for f in m["features"] if is_prop(f) and "polygon" in f)
    if polygon_props > MAX_POLYGON_PROPS:
        errors.append(f"{where}: {polygon_props} polygon props, at most {MAX_POLYGON_PROPS}")
    line_cells: set[Cell] = set()
    for f, cells in feature_cells(m):
        if f["type"] in LINE_CELL_TYPES:
            line_cells |= cells
    if len(line_cells) > MAX_LINE_CELLS:
        errors.append(f"{where}: {len(line_cells)} fence, hedge and wall cells, at most {MAX_LINE_CELLS}")
    return errors


# construction.md §11 item 1 (#711): data/constructions.json cross-references.
CONSTRUCTIONS_FILE = "constructions.json"
LAYER_SKIN = "skin"
WALL_KEYS = ("walls", "upper_walls")        # construction keys naming a `walls` record
SKIN_KEYS = ("skin", "upper_skin")          # construction keys naming a material of layer skin
RECORD_TABLES = {"walls": "walls", "upper_walls": "walls", "roof": "roofs", "floors": "floors"}  # key -> table
OPENINGS_KEY = "openings"                   # list of `openings` keys


def construction_ref_errors(where: str, c: dict, con: dict) -> list[str]:
    """Check 3 of #711 on one construction `c` (a map building's, a default, a part's or an asset's): every
    record it names exists in `con` (constructions.json) and every skin is a material of layer skin."""
    errors: list[str] = []
    for key, table in RECORD_TABLES.items():
        if key in c and c[key] not in con[table]:
            errors.append(f"{where}.{key}: '{c[key]}' is not a {table} key in {CONSTRUCTIONS_FILE}")
    for i, name in enumerate(c.get(OPENINGS_KEY, [])):
        if name not in con[OPENINGS_KEY]:
            errors.append(f"{where}.{OPENINGS_KEY}[{i}]: '{name}' is not an {OPENINGS_KEY} key in {CONSTRUCTIONS_FILE}")
    for key in SKIN_KEYS:
        if key not in c:
            continue
        material = con["materials"].get(c[key])
        if material is None:
            errors.append(f"{where}.{key}: '{c[key]}' is not a materials key in {CONSTRUCTIONS_FILE}")
        elif material["layer"] != LAYER_SKIN:
            errors.append(f"{where}.{key}: '{c[key]}' is a material of layer '{material['layer']}', "
                          f"not '{LAYER_SKIN}'")
    return errors


def construction_sim_errors(where: str, c: dict, con: dict) -> list[str]:
    """Check 4 of #711: every wall a building's construction (or a default) names has a `sim` block, which the
    sim reads (construction.md §5). A name that is not a wall is check 3's, not this one's."""
    return [f"{where}.{key}: wall '{c[key]}' has no sim block (a building's wall needs one)"
            for key in WALL_KEYS if key in c and c[key] in con["walls"] and "sim" not in con["walls"][c[key]]]


def building_construction(f: dict, con: dict) -> dict:
    """con(b) (construction.md §1): the map entry's `construction`, else `defaults[kind]`."""
    return f["construction"] if "construction" in f else con["defaults"][f["kind"]]


def construction_map_errors(m: dict, folder: str, con: dict) -> list[str]:
    """Checks 3-5 of #711 on one schema-valid map against a schema-valid constructions.json: a building's own
    `construction` names real records and sim walls; its (or its default's) `upper_from_m` is below its height_m."""
    errors: list[str] = []
    for f in m["features"]:
        if f["type"] != "building":
            continue
        where = f"maps/{folder}/map.json: building '{f['id']}': construction"
        c = building_construction(f, con)
        if "construction" in f:  # a default is checked once, under defaults.<kind>
            errors += construction_ref_errors(where, c, con)
            errors += construction_sim_errors(where, c, con)
        if "upper_from_m" in c and not c["upper_from_m"] < f["height_m"]:                    # 5
            errors.append(f"{where}.upper_from_m {c['upper_from_m']} must be below height_m {f['height_m']}")
    return errors


def construction_dressing_errors(d: dict, folder: str, con: dict) -> list[str]:
    """Check 6 of #711 on one schema-valid dressing.json: each part's `construction` and each asset's
    `construction` pass check 3. A part is checked on the keys it sets: merged over its building's construction
    (construction.md §4) every other key is the building's own, which construction_map_errors reports. A part or
    asset names no sim wall (art only), so check 4 does not apply."""
    where = f"maps/{folder}/dressing.json"
    errors: list[str] = []
    for b in d["buildings"]:
        for part in b["parts"]:
            if "construction" in part:
                errors += construction_ref_errors(f"{where}: building '{b['id']}': part '{part['name']}': construction",
                                                  part["construction"], con)
    for name, asset in d["assets"].items():
        if "construction" in asset:
            errors += construction_ref_errors(f"{where}: asset '{name}': construction", asset["construction"], con)
    return errors
