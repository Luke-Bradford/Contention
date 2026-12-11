#!/usr/bin/env python3
"""Writes the `trees` array of data/maps/greybox_01/map.json (#617, docs/design/destruction.md 10).

The map's lone trees (avenue, yard, orchard, churchyard, marsh, ridge and open ground) were chosen by the
dressing tool at run time (Source/Contention/Private/ContentionDressing.cpp, docs/design/map01-dressing.md
2.6); now the map holds them, and the dressing reads them. This script places them by the same rules, with
its own seeded generator (the run-time one is Unreal's FRandomStream, so the positions are not the old ones):

  - avenue: `main_road`, east side only (the power line is on the west), 4 m outside the road cells, every
    15 m from 7.5 m, skipped in the village, on a feature, water, road or track cell, and within 2 cells of
    a hedge, a wall, urban or track terrain (ContentionDressing.cpp PlaceAlongLines / NearGapOrVillage);
  - the counted trees of dressing.json `areas` (farm yard and willows, village fruit and churchyard limes,
    marsh alders and snags, ridge birches) and the open-ground birches (0.3 per hectare);
  - every tree is on a cell with no feature and no water, road, track or forest terrain, at least 2 empty
    cells from a building (the churchyard limes: 1 from the walls), one per cell, and clear of the power
    line's spans by its crown radius + wire_clear_m (map01-dressing.md 2.6.1).

Keeping the file (#685): the map's trees are data, and the generator last ran before #667 gave the buildings
their new outlines, so a fresh run would move 27 of the 123 trees and every hash with them. By default the script
therefore keeps the `trees` block as it is and only applies `MOVED` (`tree_fruit_002`, which the plots spec
moves to a plot corner, map01-plots.md 3, and `tree_plot_e3_1`, whose cell became the barn in #696). Hand-placed
trees (`is_hand`: every id the script does not make as `tree_<kind>_NNN`: the `tree_plot_*` ones, `tree_yard_w2`,
`tree_yard_e3` and `tree_pine_*`, 22 + 2 + 4 since #696) are kept and written after the last fruit tree, each
row as the file has it; the script reproduces the committed file byte for byte, so a second run changes nothing.
`--regen` places the generated trees by the rules above again (hand-placed trees are kept and their cells taken,
then `MOVED` applies); use it only when the rules or the map are meant to move the trees, and say so in the PR
(the reference hashes move).

Not here: trees of the woods (forest cells), hedge standards (inside hedge cells) and the dressing's other
small objects. Run from the repository root: `python simcore/tools/gen_map01_trees.py`; it rewrites the
`trees` block in place and leaves the rest of map.json byte for byte as it was. Deterministic: the same
inputs give the same file.
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "data"))
import map_checks as mc  # noqa: E402  (the validator's rasteriser: one definition of the cells)

MAP = ROOT / "data" / "maps" / "greybox_01" / "map.json"
DRESSING = ROOT / "data" / "maps" / "greybox_01" / "dressing.json"
CELL = 2.0
ROW = re.compile(r'    \{"id": "(?P<id>[^"]+)".*\},?$')
GENERATED_ID = re.compile(r"tree_[a-z]+_\d{3}")  # the ids this script makes; any other id is hand-placed


def is_hand(tree_id: str) -> bool:
    """Hand-placed: per plot (`tree_plot_*`, map01-plots.md 3; the density pass adds more, map01-village-density.md
    7), the yard trees `tree_yard_w2` / `_e3` and the pines `tree_pine_*`. Never generated, always kept."""
    return GENERATED_ID.fullmatch(tree_id) is None


# id -> the spec's position: a generated tree moved to a plot corner (map01-plots.md 3), and a hand-placed one
# whose cell became a building (`tree_plot_e3_1`: its cell is now the barn, map01-village-density.md 7).
MOVED = {"tree_fruit_002": (556.5, 481.5), "tree_plot_e3_1": (572.5, 537.5)}
MASK = (1 << 64) - 1


class Rng:
    """splitmix64: a few lines, no library, the same on every platform."""

    def __init__(self, seed: int):
        self.s = seed & MASK

    def next(self) -> int:
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def unit(self) -> float:
        return (self.next() >> 11) / float(1 << 53)

    def below(self, n: int) -> int:
        return self.next() % n

    def between(self, lo: float, hi: float) -> float:
        return lo + (hi - lo) * self.unit()


def seed_of(base: int, text: str) -> int:
    h = 0xCBF29CE484222325
    for ch in text.encode():
        h = ((h ^ ch) * 0x100000001B3) & MASK
    return (h ^ base) & MASK


class World:
    def __init__(self, m: dict, d: dict):
        self.m, self.d = m, d
        self.n = m["size_m"] // 2
        n = self.n
        self.terr = [[m["default_terrain"]] * n for _ in range(n)]
        for t in m["terrain"]:  # painted in file order, later entries win (maps.md 1)
            if "line" in t:
                cells = mc.line_cells([tuple(p) for p in t["line"]], t.get("half_width_cells", 0), n)
            else:
                cells = mc.polygon_cells([tuple(p) for p in t["polygon"]], n)
            for x, y in cells:
                self.terr[y][x] = t["class"]
        self.feature_cells: set[tuple[int, int]] = set()
        self.building_cells: set[tuple[int, int]] = set()
        self.wall_cells: set[tuple[int, int]] = set()
        self.near_gap_cells: set[tuple[int, int]] = set()  # hedge or wall cells (avenue rule)
        self.owner: dict[str, set[tuple[int, int]]] = {}
        for f, cells in mc.feature_cells(m):
            self.feature_cells |= cells
            self.owner[f["id"]] = cells
            if f["type"] == "building":
                self.building_cells |= cells
            if f["type"] in ("hedge", "wall"):
                self.near_gap_cells |= cells
            if f["type"] == "wall":
                self.wall_cells |= cells
        self.taken: set[tuple[int, int]] = set()
        self.crown = {k: v["crown_radius_m"] for k, v in d["assets"].items() if "crown_radius_m" in v}
        self.heights = {k: v["height_m"] for k, v in d["assets"].items() if "crown_radius_m" in v}
        self.spans = self.pole_spans()
        self.trees: list[dict] = []
        self.counts: dict[str, int] = {}

    def in_grid(self, c) -> bool:
        return 0 <= c[0] < self.n and 0 <= c[1] < self.n

    def terrain(self, c) -> str:
        return self.terr[c[1]][c[0]]

    def cheb_to(self, c, cells, reach: int) -> int:
        """Smallest Chebyshev distance from c to a cell of `cells`, searched up to `reach` (reach + 1 if none)."""
        for r in range(0, reach + 1):
            for j in range(-r, r + 1):
                for i in range(-r, r + 1):
                    if max(abs(i), abs(j)) == r and (c[0] + i, c[1] + j) in cells:
                        return r
        return reach + 1

    def line_of(self, tid: str):
        t = next(t for t in self.m["terrain"] if t["id"] == tid)
        return [tuple(p) for p in t["line"]], t.get("half_width_cells", 0)

    def pole_spans(self):
        """The power line's spans (2.6.1): the road's west side at 8 m, the farm track's north side at 4 m."""
        spans = []
        for tid, off, west in (("main_road", 8.0, True), ("track_farm", 4.0, False)):
            line, _ = self.line_of(tid)
            for a, b in zip(line, line[1:]):
                ln = math.dist(a, b)
                ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
                lx, ly = -uy, ux
                if west and lx > 0:
                    lx, ly = -lx, -ly
                if not west and ly < 0:
                    lx, ly = -lx, -ly
                spans.append(((a[0] + lx * off, a[1] + ly * off), (b[0] + lx * off, b[1] + ly * off)))
        return spans

    def span_dist(self, p) -> float:
        best = 1e18
        for a, b in self.spans:
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy))
        return best

    def clear(self, c, asset: str, p, gap: int = 2, walls_gap: int | None = None) -> bool:
        """The keep-clear rules for a tree standing at metre point p in cell c."""
        if not self.in_grid(c) or c in self.taken or c in self.feature_cells:
            return False
        if self.terrain(c) in ("road", "track", "water", "forest"):
            return False
        if self.cheb_to(c, self.building_cells, gap) <= gap:  # 2 empty cells = Chebyshev distance 3
            return False
        if walls_gap is not None and self.cheb_to(c, self.wall_cells, walls_gap - 1) < walls_gap:
            return False
        return self.span_dist(p) >= self.crown[asset] + self.d["power_lines"]["wire_clear_m"]

    def add(self, kind: str, asset: str, p, rng: Rng) -> None:
        lo, hi = self.heights[asset]
        x, y = round(p[0], 2), round(p[1], 2)
        self.counts[kind] = self.counts.get(kind, 0) + 1
        self.trees.append({"id": f"tree_{kind}_{self.counts[kind]:03d}", "at": [x, y],
                           "height_m": round(rng.between(lo, hi), 1), "asset": asset})
        self.taken.add((int(x // CELL), int(y // CELL)))


def cell_of(p) -> tuple[int, int]:
    return (int(p[0] // CELL), int(p[1] // CELL))


def centre(c, rng: Rng, jitter: float = 0.8):
    return ((c[0] + 0.5) * CELL + rng.between(-jitter, jitter), (c[1] + 0.5) * CELL + rng.between(-jitter, jitter))


def avenue(w: World) -> None:
    line, half = w.line_of("main_road")
    asset, spacing = "tree_lime_avenue", 15.0
    rng = Rng(seed_of(w.d["seed"], "main_road/" + asset))
    half_road = (half + 0.5) * CELL
    offsets = (half_road + 4.0, -(half_road + 4.0))
    carry = spacing * 0.5
    for a, b in zip(line, line[1:]):
        ln = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        lx, ly = -uy, ux
        s = carry
        while s < ln:
            for off in offsets:
                if (off > 0) != (lx > 0):  # the power line is on the west: the avenue keeps the east side
                    continue
                p = (round(a[0] + ux * s + lx * off, 2), round(a[1] + uy * s + ly * off, 2))
                c = cell_of(p)
                if not w.in_grid(c) or c in w.taken or c in w.feature_cells:
                    continue
                if w.terrain(c) in ("road", "track", "water"):
                    continue
                near = [(c[0] + i, c[1] + j) for i in range(-2, 3) for j in range(-2, 3)]
                if any(q in w.near_gap_cells or (w.in_grid(q) and w.terrain(q) in ("urban", "track")) for q in near):
                    continue
                w.add("avenue", asset, p, rng)
            s += spacing
        carry = (carry - ln) % spacing


def pick(w: World, kind: str, asset: str, pool, count: int, rng: Rng, apart_m: float = 0.0, **kw) -> None:
    pool = sorted(pool)
    placed: list[tuple[float, float]] = []
    while count > 0 and pool:
        c = pool.pop(rng.below(len(pool)))
        p = centre(c, rng)
        if not w.clear(c, asset, p, **kw) or any(math.dist(p, q) < apart_m for q in placed):
            continue
        w.add(kind, asset, p, rng)
        placed.append(p)
        count -= 1


def terrain_cells(w: World, tid: str):
    t = next(t for t in w.m["terrain"] if t["id"] == tid)
    return {c for c in mc.polygon_cells([tuple(p) for p in t["polygon"]], w.n) if w.terrain(c) == t["class"]}


def near_building(w: World, bid: str, lo_m: float, hi_m: float):
    b = w.owner[bid]
    out = set()
    for c in b:
        for j in range(-8, 9):
            for i in range(-8, 9):
                q = (c[0] + i, c[1] + j)
                if w.in_grid(q):
                    out.add(q)
    return {q for q in out if lo_m <= min(math.hypot(q[0] - c[0], q[1] - c[1]) * CELL for c in b) <= hi_m}


def others(w: World) -> None:
    seed = w.d["seed"]
    # farm: one yard tree by the farmhouse, one by the shed, two willows on the pond bank
    farm = terrain_cells(w, "farmyard")
    for bid in ("farmhouse", "farm_shed"):
        pick(w, "yard", "tree_yard", farm & near_building(w, bid, 6.0, 14.0), 1, Rng(seed_of(seed, "farm/yard/" + bid)))
    pond = next(t for t in w.m["terrain"] if t["id"] == "farm_pond")
    pond_cells = mc.polygon_cells([tuple(p) for p in pond["polygon"]], w.n)
    bank = {(x + i, y + j) for x, y in pond_cells for i in range(-2, 3) for j in range(-2, 3)} - pond_cells
    pick(w, "willow", "tree_willow", {c for c in bank if w.in_grid(c) and w.terrain(c) == "open"}, 2,
         Rng(seed_of(seed, "farm/tree_willow")), apart_m=8.0)
    # village: twelve fruit trees in the gardens (urban cells, 2 empty cells from every building), the
    # churchyard limes (1 empty cell from the walls)
    village = terrain_cells(w, "village")
    pick(w, "fruit", "tree_fruit", village, 12, Rng(seed_of(seed, "village/tree_fruit")), apart_m=6.0)
    churchyard = next(f for f in w.m["features"] if f["id"] == "wall_churchyard")
    yard = mc.polygon_cells([tuple(p) for p in churchyard["line"][:-1]], w.n)
    pick(w, "lime", "tree_lime_avenue", yard, 2, Rng(seed_of(seed, "village/tree_lime_avenue")), apart_m=10.0,
         gap=1, walls_gap=2)
    # marsh: four alders on its edge, six drowned snags
    marsh = terrain_cells(w, "marsh_e")
    edge = {c for c in marsh if any((c[0] + i, c[1] + j) not in marsh for i in range(-3, 4) for j in range(-3, 4))}
    pick(w, "alder", "tree_alder", edge, 4, Rng(seed_of(seed, "marsh/tree_alder")), apart_m=6.0)
    pick(w, "snag", "snag_dead", marsh, 6, Rng(seed_of(seed, "marsh/snag_dead")), apart_m=6.0)
    # ridge: three lone birches near the crest, 30 m apart
    crest = [tuple(p) for p in w.m["relief"][0]["crest"]]
    near_crest = {c for c in (w_cells(w)) if dist_to_line(((c[0] + .5) * CELL, (c[1] + .5) * CELL), crest) <= 25.0
                  and w.terrain(c) == "open"}
    pick(w, "ridge", "tree_birch", near_crest, 3, Rng(seed_of(seed, "ridge/tree_birch")), apart_m=30.0)
    # open ground: 0.3 per hectare, each open cell draws its share (map01-dressing.md 2.2)
    rng = Rng(seed_of(seed, "open_ground/tree_birch"))
    p_cell = 0.3 * CELL * CELL / 10000.0
    for y in range(w.n):
        for x in range(w.n):
            if w.terr[y][x] != "open" or rng.unit() >= p_cell:
                continue
            c = (x, y)
            p = centre(c, rng)
            if w.clear(c, "tree_birch", p):
                w.add("open", "tree_birch", p, rng)


def w_cells(w: World):
    return ((x, y) for y in range(w.n) for x in range(w.n))


def dist_to_line(p, line) -> float:
    best = 1e18
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy))
    return best


def block(trees: list[dict], raw: dict[str, str]) -> str:
    """One row per tree. A kept tree that has not moved keeps its row as the file has it (`5.0` stays `5.0`), so
    a run on a file the script did not write changes nothing."""
    rows = []
    for t in trees:
        row = (f'    {{"id": "{t["id"]}", "at": [{t["at"][0]:g}, {t["at"][1]:g}], "height_m": {t["height_m"]:g}, '
               f'"asset": "{t["asset"]}"}}')
        old = raw.get(t["id"])
        if old is not None and json.loads(old) == t:
            row = old
        rows.append(row)
    return ',\n  "trees": [\n' + ",\n".join(rows) + "\n  ]\n}\n"


def main() -> int:
    args = sys.argv[1:]
    if any(a != "--regen" for a in args):
        print("usage: gen_map01_trees.py [--regen]", file=sys.stderr)
        return 2
    regen = bool(args)
    raw = MAP.read_bytes().decode("utf-8")
    if "\r\n" in raw:
        print("map.json has CRLF line ends: expected LF", file=sys.stderr)
        return 1
    m = json.loads(raw)
    d = json.loads(DRESSING.read_text(encoding="utf-8"))
    old = m.pop("trees", [])  # the world is built without the old trees
    rows = {m_["id"]: line.rstrip(",") for line in raw.splitlines() if (m_ := ROW.match(line))}
    hand = [t for t in old if is_hand(t["id"])]
    if regen or not old:
        w = World(m, d)
        for t in hand:
            w.taken.add(cell_of(t["at"]))
        avenue(w)
        others(w)
        trees = w.trees
        note = ", ".join(f"{k} {v}" for k, v in sorted(w.counts.items())) + f", hand {len(hand)}"
    else:
        trees = [t for t in old if not is_hand(t["id"])]
        note = f"kept, hand {len(hand)}"
    for t in trees + hand:
        if t["id"] in MOVED:
            t["at"] = [round(v, 2) for v in MOVED[t["id"]]]
    last_fruit = max((i for i, t in enumerate(trees) if t["asset"] == "tree_fruit"), default=-1)
    trees = trees[: last_fruit + 1] + hand + trees[last_fruit + 1:]
    if '"trees"' in raw:
        head = re.sub(r',\n  "trees": \[.*\]\n\}\n$', "", raw, flags=re.S)
    elif raw.endswith("\n}\n"):
        head = raw[: -len("\n}\n")]
    else:
        print("map.json does not end with a closing brace on its own line", file=sys.stderr)
        return 1
    MAP.write_bytes((head + block(trees, rows)).encode("utf-8"))
    print(f"{len(trees)} trees: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
