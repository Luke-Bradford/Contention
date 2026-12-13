"""Map 01 cover oracle (#811): the measure of docs/design/map01-cover.md section 2.

For each approach and flank route it prints the share of the path within 15 m of cover, the longest open
crossing, and the path length; then the wheeled and tracked route lengths of section 5.1. A design yardstick:
nothing in the sim reads it.

usage: python3 docs/research/44-map-cover-oracle.py [--data DATA_DIR]
  DATA_DIR defaults to the repository's data/ (needs numpy; reuses tools/data/map_checks.py's rasteriser).

Rules (map01-cover.md section 2):
- a cover cell against threat cell G is walkable on foot and has terrain cover, a covering feature or prop on
  it, a covering feature within cover_reach_cells steps along the line to G, or summed opacity >= 1 over the
  first 15 steps (30 m) of that line;
- a path cell is covered when a cover cell's centre lies within 15 m (Euclidean) of its centre;
- paths are cheapest 8-neighbour foot paths (cost = mult_foot x 2 m, x sqrt 2 diagonal, no corner cutting);
  start-zone cells and the last 30 m round the point are left out;
- the "covered" variant (section 11) multiplies the cost of every uncovered cell by COVERED_ROUTE_OPEN_COST.
"""
import argparse
import csv
import heapq
import json
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools", "data"))
# tools/data/map_checks.py (the validator's reference rasteriser) on main, as used here:
#   def line_cells(line: list[Point], half_width: int, n: int) -> set[Cell]:
#   def polygon_cells(poly: list[Point], n: int) -> set[Cell]:
#   def feature_cells(m: dict, terrain=None) -> list[tuple[dict, set[Cell]]]:
import map_checks as mc  # noqa: E402

CELL_M = 2
COVER_RADIUS_M = 15
SCREEN_STEPS = 15  # 30 m of line to the threat
STOP_RADIUS_M = 30  # the point's own fight is left out
COVERED_ROUTE_OPEN_COST = 3.0
DIAG = 1.4142  # path cost factor on a diagonal step
DIAG_STEP_M = 2.828  # metres counted for a diagonal step in lengths and open runs

FARM, VILL, RIDGE = (206, 385), (512, 520), (690, 720)
# name: (side, +1 = ADC attacks north / -1 = EDP attacks south, waypoints in metres, point or None for a flank)
LANES = {
    "ADC west (farm)": (1, [(200, 60), FARM], FARM),
    "ADC centre-west (village)": (1, [(400, 60), VILL], VILL),
    "ADC centre-east (village)": (1, [(620, 60), VILL], VILL),
    "ADC east (ridge)": (1, [(820, 60), RIDGE], RIDGE),
    "EDP west (farm)": (-1, [(300, 964), FARM], FARM),
    "EDP centre-west (village)": (-1, [(420, 940), VILL], VILL),
    "EDP centre-east (village)": (-1, [(640, 964), VILL], VILL),
    "EDP east (ridge)": (-1, [(740, 930), RIDGE], RIDGE),
    "ADC west flank (farm -> village W edge)": (1, [FARM, (436, 520)], None),
    "ADC east flank (start E -> village E edge)": (1, [(820, 60), (588, 520)], None),
    "EDP west flank (start W -> village W edge)": (-1, [(300, 964), (436, 520)], None),
    "EDP east flank (ridge -> village E edge)": (-1, [RIDGE, (588, 520)], None),
}
START_ZONE = {1: lambda c: CELL_M * c[1] + 1 < 120, -1: lambda c: CELL_M * c[1] + 1 > 904}
PARKS = ((264, 100), (710, 920))
ROUTE_POINTS = (("farm", (230, 430)), ("village", VILL), ("ridge", RIDGE))
# which feature or prop a cell shows when two overlap (the stronger obstacle)
PRIORITY = {"building": 9, "shed": 8, "vehicle": 7, "pile": 6, "bales": 5, "wall": 4, "hulk": 4, "hedge": 3, "fence": 2}
LEVEL = {"none": 0, "light": 1, "heavy": 2}


def load(data):
    def read_csv(name):
        with open(os.path.join(data, name), encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def read_json(*parts):
        with open(os.path.join(data, *parts), encoding="utf-8") as f:
            return json.load(f)

    return (read_json("maps", "greybox_01", "map.json"), read_json("props.json")["props"],
            {r["class"]: r for r in read_csv("terrain.csv")}, {r["id"]: r for r in read_csv("features.csv")},
            read_json("combat_rules.json"))


class Grid:
    def __init__(self, data):
        m, props, terr, feat, rules = load(data)
        self.n = n = m["size_m"] // CELL_M
        self.reach = rules["los"]["cover_reach_cells"]
        classes = list(terr)
        index = {c: i for i, c in enumerate(classes)}
        cls = np.full((n, n), index[m["default_terrain"]], dtype=np.int8)
        for t in m["terrain"]:
            cells = (mc.line_cells([tuple(p) for p in t["line"]], t.get("half_width_cells", 0), n) if "line" in t
                     else mc.polygon_cells([tuple(p) for p in t["polygon"]], n))
            for x, y in cells:
                cls[x, y] = index[t["class"]]
        on = {}
        for f, cells in mc.feature_cells(m, lambda c: classes[cls[c[0], c[1]]]):
            for c in cells:
                if c not in on or PRIORITY[f["type"]] > PRIORITY[on[c]["type"]]:
                    on[c] = f
        self.mult = {}
        for mob in ("foot", "wheeled", "tracked"):
            arr = np.zeros((n, n))
            for i, c in enumerate(classes):
                arr[cls == i] = float(terr[c]["mult_" + mob])
            self.mult[mob] = arr
        self.tcover = np.zeros((n, n), dtype=np.int8)
        topac = np.zeros((n, n))
        for i, c in enumerate(classes):
            self.tcover[cls == i] = LEVEL[rules["terrain"][c]["cover"]]
            topac[cls == i] = rules["terrain"][c]["opacity_per_m"] * CELL_M
        self.fcover = np.zeros((n, n), dtype=np.int8)
        fopac = np.zeros((n, n))
        for c, f in on.items():
            row = props.get(f["type"]) or dict(rules["features"][f["type"]], **feat[f["type"]])
            for mob, arr in self.mult.items():
                k = float(row["mult_" + mob])
                arr[c] = 0 if arr[c] == 0 or k == 0 else arr[c] * k
            self.fcover[c] = LEVEL[row["cover"]]
            fopac[c] = float(row["opacity"])
        self.opac = fopac + topac
        r = COVER_RADIUS_M // CELL_M
        self.offsets = [(i, j) for i in range(-r, r + 1) for j in range(-r, r + 1)
                        if CELL_M * CELL_M * (i * i + j * j) <= COVER_RADIUS_M ** 2]
        self.near_cache = {}

    def near(self, mask):
        n, out = self.n, np.zeros_like(mask)
        for i, j in self.offsets:
            out[max(0, i):n + min(0, i), max(0, j):n + min(0, j)] |= \
                mask[max(0, -i):n + min(0, -i), max(0, -j):n + min(0, -j)]
        return out

    def covered_near(self, g):
        """cells within 15 m of a cover cell against threat cell g (the line to g stepped one cell along its
        longer axis at a time, rounded)."""
        if g not in self.near_cache:
            n = self.n
            x, y = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
            dx, dy = g[0] - x, g[1] - y
            span = np.maximum(np.maximum(abs(dx), abs(dy)), 1)
            ok = (self.tcover > 0) | (self.fcover > 0)
            opac = np.zeros((n, n))
            for k in range(1, SCREEN_STEPS + 1):
                live = span >= k
                sx = np.clip(np.rint(x + dx / span * k).astype(int), 0, n - 1)
                sy = np.clip(np.rint(y + dy / span * k).astype(int), 0, n - 1)
                if k <= self.reach:
                    ok |= live & (self.fcover[sx, sy] > 0)
                opac += np.where(live, self.opac[sx, sy], 0)
            ok |= opac >= 1
            self.near_cache[g] = self.near(ok & (self.mult["foot"] > 0))
        return self.near_cache[g]

    def path(self, a, b, cost):
        """cheapest 8-neighbour path between points a and b (metres), as a cell list; None if there is none."""
        s, g = cell(a), cell(b)
        dist, prev, pq = {s: 0.0}, {}, [(0.0, s)]
        while pq:
            d, c = heapq.heappop(pq)
            if c == g:
                break
            if d > dist[c]:
                continue
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    nb = (c[0] + i, c[1] + j)
                    if (not i and not j) or not (0 <= nb[0] < self.n and 0 <= nb[1] < self.n) or cost[nb] <= 0:
                        continue
                    if i and j and (cost[c[0] + i, c[1]] <= 0 or cost[c[0], c[1] + j] <= 0):
                        continue
                    nd = d + cost[nb] * (DIAG if i and j else 1.0) * CELL_M
                    if nd < dist.get(nb, float("inf")):
                        dist[nb], prev[nb] = nd, c
                        heapq.heappush(pq, (nd, nb))
        if g not in dist:
            return None
        out = [g]
        while out[-1] != s:
            out.append(prev[out[-1]])
        return out[::-1]


def cell(p):
    return (int(p[0]) // CELL_M, int(p[1]) // CELL_M)


def length_m(cells):
    return sum(DIAG_STEP_M if a[0] != b[0] and a[1] != b[1] else CELL_M for a, b in zip(cells, cells[1:]))


def measure(grid, cells, side, goal, threat):
    if goal:
        cells = [c for c in cells if (CELL_M * c[0] + 1 - goal[0]) ** 2 + (CELL_M * c[1] + 1 - goal[1]) ** 2
                 > STOP_RADIUS_M ** 2]
    cells = [c for c in cells if not START_ZONE[side](c)]
    near = grid.covered_near(cell(threat))
    cov = [bool(near[c]) for c in cells]
    run = best = 0.0
    for k, c in enumerate(cells):
        if cov[k]:
            run = 0.0
        elif run == 0.0:
            run = CELL_M
        else:
            run += DIAG_STEP_M if c[0] != cells[k - 1][0] and c[1] != cells[k - 1][1] else CELL_M
        best = max(best, run)
    return 100.0 * sum(cov) / len(cov), best, length_m(cells)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(REPO, "data"))
    args = ap.parse_args()
    grid = Grid(args.data)
    foot = grid.mult["foot"]
    for name, (side, points, goal) in LANES.items():
        threat = goal or VILL
        near = grid.covered_near(cell(threat))
        for how, cost in (("cheapest", foot), ("covered", foot * np.where(near, 1.0, COVERED_ROUTE_OPEN_COST))):
            cells = []
            for a, b in zip(points, points[1:]):
                leg = grid.path(a, b, cost)
                if leg is None:
                    sys.exit(f"{name}: no foot path {a} -> {b}")
                cells += leg if not cells else leg[1:]
            share, open_m, length = measure(grid, cells, side, goal, threat)
            print(f"{name:45s} {how:8s} {length:5.0f} m  within 15 m {share:5.1f} %  longest open {open_m:4.0f} m")
    for mob in ("wheeled", "tracked"):
        row = []
        for park in PARKS:
            for name, pt in ROUTE_POINTS:
                p = grid.path(park, pt, grid.mult[mob])
                row.append(f"{park}->{name} " + (f"{length_m(p):.0f} m" if p else "NO ROUTE"))
        print(mob + ": " + "; ".join(row))


if __name__ == "__main__":
    main()
