"""Worked examples of formations.md section 14 (#1346): the route rule and the group dash on small open grids.

Plain Python, no dependencies: `python3 docs/research/55-cover-use-examples.py` prints the numbers the design page
quotes. Terrain is open ground and the only features are wall cells (heavy cover, no opacity), so a cell's rank is 2
when the walk toward Q meets a wall within 2 cells, else 0 (formations.md 11.1).
"""
import heapq
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "..", "..", "data", "combat_rules.json"), encoding="utf-8") as f:
    RULES = json.load(f)
ROUTE, DASH = RULES["cover_use"]["route"], RULES["cover_use"]["dash"]
REACH = RULES["los"]["cover_reach_cells"]
UNDER_FIRE = RULES["take_cover"]["under_fire_radius_cells"]
OPEN_COST = 19  # round(1.2 x 16): open ground on foot (terrain.csv mult_foot, maps.md 4)
WALL_COST = round(1.2 * 3.0 * 16)


def walk(a, b):
    """The supercover walk of combat.md 1.1: the cells after a, b last; both side cells at an exact corner."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    nx, ny = abs(dx), abs(dy)
    x, y = a
    ix = iy = 0
    while ix < nx or iy < ny:
        tx, ty = (2 * ix + 1) * ny, (2 * iy + 1) * nx
        if tx < ty:
            x, ix = x + sx, ix + 1
        elif tx > ty:
            y, iy = y + sy, iy + 1
        else:
            yield (x + sx, y)
            yield (x, y + sy)
            x, y, ix, iy = x + sx, y + sy, ix + 1, iy + 1
        yield (x, y)


def rank(c, q, walls):
    for v in walk(c, q):
        if max(abs(v[0] - c[0]), abs(v[1] - c[1])) > REACH:
            return 0
        if v in walls:
            return 2
    return 0


def clear(a, b, walls):
    return all(v not in walls for v in walk(a, b))


def centre(c):
    return (2 * c[0] + 1, 2 * c[1] + 1)


def cell(p):
    return (int(p[0] // 2), int(p[1] // 2))


def route(start, goal, walls, size, hug):
    """A* of path.h with the open-ground penalty of 14.2. Returns (cost, cells)."""
    near = set()
    if hug:
        r = ROUTE["near_cells"]
        near = {(x + i, y + j) for x, y in walls for i in range(-r, r + 1) for j in range(-r, r + 1)}
    best, came, heap = {start: 0}, {}, [(0, start)]
    while heap:
        g, c = heapq.heappop(heap)
        if c == goal:
            out = [c]
            while c in came:
                c = came[c]
                out.append(c)
            return g, out[::-1]
        if g > best[c]:
            continue
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                n = (c[0] + i, c[1] + j)
                if n == c or not (0 <= n[0] < size and 0 <= n[1] < size):
                    continue
                step = (WALL_COST if n in walls else OPEN_COST) * (14 if i and j else 10)
                if hug and n not in near:
                    step += step * ROUTE["open_penalty_pct"] // 100
                if g + step < best.get(n, 1 << 60):
                    best[n] = g + step
                    came[n] = c
                    heapq.heappush(heap, (g + step, n))
    return None


def dash(men, threat, walls, radius=None):
    """14.3 for a halted squad: (anchor, score, [cell per man]) or None.

    The only cover here is walls, which give rank 2 or nothing, so 14.3's light_value term is always 0 and left out."""
    r = DASH["radius_cells"] if radius is None else radius
    b, n, q = DASH["block_cells"], len(men), cell(threat)
    cx, cy = sum(p[0] for p in men) / n, sum(p[1] for p in men) / n
    at = cell((cx, cy))
    here = sum(rank(cell(p), q, walls) == 2 for p in men)
    if n - here < DASH["gain_men"]:
        return None
    tx, ty = threat[0] - cx, threat[1] - cy
    dq = math.hypot(tx, ty) or 1.0  # Q = C: tx = ty = 0, so near = 0 (14.3)

    def usable(c):
        return c not in walls and rank(c, q, walls) == 2

    best, anchor = here + DASH["gain_men"] - 1e-4, None
    for y in range(-r, r + 1):
        for x in range(-r, r + 1):
            c = (at[0] + x, at[1] + y)
            if x * x + y * y > r * r or not usable(c) or (2 * x * tx + 2 * y * ty) / dq > DASH["forward_m"]:
                continue
            count = sum(usable((c[0] + i, c[1] + j)) for i in range(-b, b + 1) for j in range(-b, b + 1))
            score = min(count, n) - 2 * math.hypot(x, y) / DASH["metres_per_man"]
            if score > best and clear(at, c, walls):
                best, anchor = score, c
    if anchor is None:
        return None
    taken, out = set(), []
    for p in men:
        mc, pick, d = cell(p), None, 1e9
        for j in range(-b, b + 1):
            for i in range(-b, b + 1):
                c = (anchor[0] + i, anchor[1] + j)
                if c in taken or not usable(c):
                    continue
                dd = (centre(c)[0] - p[0]) ** 2 + (centre(c)[1] - p[1]) ** 2
                if dd < d and (c == mc or clear(mc, c, walls)):
                    pick, d = c, dd
        if pick is None:
            pick = mc
        taken.add(pick)
        out.append(pick)
    return anchor, best, out


def main():
    walls = {(x, 26) for x in range(16, 49)}
    for name, hug in (("fast (shortest)", False), ("normal", True)):
        cost, cells = route((12, 32), (52, 32), walls, 64, hug)
        near = sum(min(abs(c[1] - 26) if 16 <= c[0] <= 48 else 99, 99) <= ROUTE["near_cells"] for c in cells)
        metres = sum(2 * math.dist(a, b) for a, b in zip(cells, cells[1:]))
        print(f"route {name}: cost {cost}, {metres:.1f} m, {near} of {len(cells)} cells beside the wall")
    walls = {(x, 60) for x in range(40, 61)}
    men = [(101, 113), (105, 111), (97, 111), (101, 109)]
    for wall_y, label in ((60, "wall 8 m ahead"), (64, "wall 16 m ahead")):
        w = {(x, wall_y) for x, _ in walls}
        got = dash(men, (101, 213), w)
        if got is None:
            print(f"dash, {label}: none")
            continue
        anchor, score, cells = got
        print(f"dash, {label}: anchor {anchor}, score {score:.3f}, goals {[centre(c) for c in cells]}")


if __name__ == "__main__":
    main()
