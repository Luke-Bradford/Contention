"""Oracle for opponent-ai.md 5.7 (#1051): which building a holder garrisons.

Independent of simcore. Rule P (maps.md 1: a cell is a building cell when its centre is inside the polygon,
the crossing test of map.cpp), facade cells (buildings.md 1), the slot order against a threat cell
(buildings.md 6.2: squared cell distance, upper floor first, then y, then x) and the reach test of
opponent-ai.md 5.7 rule 6: k = how many of the first n slots have their cell centre within the point's
circle; the building qualifies when k >= max(1, ceil(n x garrison_in_circle_pct / 100)).

    python docs/research/50-ai-garrison-oracle.py          # the T-AI-17..20 geometry, then map 01's points
"""
import json
import math
import os

CELL = 2.0


def inside(poly, px, py):
    """map.cpp insidePolygon on integer metres (cell centres are odd metres)."""
    res = False
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (ay > py) != (by > py):
            lhs = (px - ax) * (by - ay)
            rhs = (py - ay) * (bx - ax)
            if (lhs < rhs) if by > ay else (lhs > rhs):
                res = not res
    return res


def cells(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    out = []
    for y in range(min(ys) // 2 - 1, max(ys) // 2 + 2):
        for x in range(min(xs) // 2 - 1, max(xs) // 2 + 2):
            if x >= 0 and y >= 0 and inside(poly, 2 * x + 1, 2 * y + 1):
                out.append((x, y))
    return out


def facade(cs):
    s = set(cs)
    return [c for c in cs if any((c[0] + dx, c[1] + dy) not in s for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]


def centre(c):
    return ((c[0] + 0.5) * CELL, (c[1] + 0.5) * CELL)


def cell_of(p):
    return (math.floor(p[0] / CELL), math.floor(p[1] / CELL))


def slot_order(fac, floors, tc):
    slots = [((f[0] - tc[0]) ** 2 + (f[1] - tc[1]) ** 2, -k, f[1], f[0]) for f in fac for k in range(floors)]
    slots.sort()
    return [((s[3], s[2]), -s[1]) for s in slots]


def reach(poly, floors, point, radius, T, n, pct=50):
    """(k, need, first n slots) for a holder of n men at the point, threat point T."""
    fac = facade(cells(poly))
    first = slot_order(fac, floors, cell_of(T))[:n]
    k = sum(1 for c, _ in first
            if (centre(c)[0] - point[0]) ** 2 + (centre(c)[1] - point[1]) ** 2 <= radius * radius)
    need = max(1, math.ceil(n * pct / 100))
    return k, need, first


def floors_of(height, floor_h=3.5, max_floors=3):
    return max(1, min(max_floors, math.floor(height / floor_h)))


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def tests():
    print("== T-AI-17..20 (open grid, rifle squad n = 8, H (110, 120) r 20, E (110, 400): T = E's centre)")
    H, r, E = (110.0, 120.0), 20.0, (110.0, 400.0)
    cases = {
        "B behind H (y 92..104)": rect(100, 92, 120, 104),
        "B between H and E (y 136..148)": rect(100, 136, 120, 148),
        "B far (y 200..212)": rect(100, 200, 120, 212),
    }
    for name, poly in cases.items():
        cs = cells(poly)
        fl = floors_of(7)
        cap = min(24, len(cs) * 4 * fl // 24)
        k, need, first = reach(poly, fl, H, r, E, 8)
        print(f" {name}: cells {len(cs)}, facade {len(facade(cs))}, floors {fl}, capacity {cap}; k {k} need {need} "
              f"-> {'chosen' if k >= need else 'not chosen'}; first cell {cs[0]} centre {centre(cs[0])}")
        print("   first 8 slots:", [(c, f, tuple(round(v, 2) for v in centre(c)),
                                     round(math.dist(centre(c), H), 2)) for c, f in first])
    print("== T-AI-19 (N (100, 400) r 20, threat squad at (100, 505))")
    poly = rect(90, 370, 110, 382)
    k, need, first = reach(poly, floors_of(7), (100.0, 400.0), 20.0, (100.0, 505.0), 8)
    print(f" B south of N: k {k} need {need}; slots",
          [(c, f, round(math.dist(centre(c), (100, 400)), 2)) for c, f in first])
    print("== T-AI-18 / T-AI-20 (b): B behind H on one floor (burnt shell, or state 2), capacity 60 * 4 * 1 / 24")
    poly = rect(100, 92, 120, 104)
    k, need, first = reach(poly, 1, H, r, E, 8)
    print(f" capacity {len(cells(poly)) * 4 // 24}; k {k} need {need}; slots",
          [(c, f, round(math.dist(centre(c), H), 2)) for c, f in first])
    print("== T-AI-21: B (index 0) and B2 (index 1): facade cells within r of H decide")
    for name, poly in (("B", rect(100, 92, 120, 104)), ("B2", rect(100, 124, 120, 136))):
        fac = facade(cells(poly))
        inside_r = sum(1 for c in fac if math.dist(centre(c), H) <= r)
        k, need, _ = reach(poly, floors_of(7), H, r, E, 8)
        print(f" {name}: k {k} need {need}; facade in circle {inside_r}/{len(fac)}; first cell centre "
              f"{centre(cells(poly)[0])}")
    print("== T-AI-22: one B, H1 (95, 120) and H2 (125, 120), r 25")
    for P in ((95.0, 120.0), (125.0, 120.0)):
        k, need, first = reach(rect(100, 92, 120, 104), floors_of(7), P, 25.0, E, 8)
        print(f" {P}: k {k} need {need}; slot distances", [round(math.dist(centre(c), P), 2) for c, _ in first])


def map01():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.join(here, "..", "..", "data")
    m = json.load(open(os.path.join(root, "maps", "greybox_01", "map.json")))
    sc = json.load(open(os.path.join(root, "maps", "greybox_01", "scenario_slice.json")))
    blds = [f for f in m["features"] if f.get("feature", f.get("type")) == "building"]
    pts = sc["victory"]["points"]
    print("== map 01, slice points: facade cells in each circle; k for a 9-man ADC / 8-man EDP holder")
    for p in pts:
        C = tuple(map(float, p["at"]))
        r = float(p["radius_m"])
        for i, b in enumerate(blds):
            # map.schema.json: vertices are integer metres (map.cpp rule P works on integers); refuse anything else.
            if not all(isinstance(c, int) and not isinstance(c, bool) for v in b["polygon"] for c in v):
                raise ValueError(f"building {b['id']}: polygon vertices must be integers")
            poly = [tuple(v) for v in b["polygon"]]
            cs = cells(poly)
            fac = facade(cs)
            inc = sum(1 for c in fac if math.dist(centre(c), C) <= r)
            if inc == 0:
                continue
            fl = floors_of(b["height_m"])
            # the enemy comes from the other side's start zone: ADC from the south (y 0..120), EDP from the north
            kA, need9, _ = reach(poly, fl, C, r, (C[0], 1023.0), 9)  # ADC holder, threat EDP from the north
            kE, need8, _ = reach(poly, fl, C, r, (C[0], 0.0), 8)  # EDP holder, threat ADC from the south
            print(f" {p['id']}: b{i} {b['id']}: facade in circle {inc}/{len(fac)}; ADC holder (threat north) "
                  f"k {kA}/{need9}; EDP holder (threat south) k {kE}/{need8}")


if __name__ == "__main__":
    tests()
    map01()
