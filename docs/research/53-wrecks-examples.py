"""Expected values of docs/design/wrecks.md sections 3, 4 and 12 (#1319): hulk footprints and hit chances.

Footprint (wrecks.md 3.1) in float32 as the sim computes it (numpy float32, one rounding per operation, in the
order the design writes). Hit chances (wrecks.md 4.4) in float64: they are worked examples, not test literals.
Run: python 53-wrecks-examples.py
"""
import numpy as np

f32 = np.float32


def footprint(px, py, hx, hy, length, width, blocked=()):
    """wrecks.md 3.1: cells of the 5 x 5 block round cell(P) whose centre is inside the hull rectangle, plus
    cell(P); minus the cells that cannot take a hulk (`blocked`). Row order: y, then x."""
    px, py, hx, hy = f32(px), f32(py), f32(hx), f32(hy)
    half_l = f32(f32(length) * f32(0.5))
    half_w = f32(f32(width) * f32(0.5))
    cx, cy = int(np.floor(px / f32(2))), int(np.floor(py / f32(2)))
    cells = []
    for y in range(cy - 2, cy + 3):
        for x in range(cx - 2, cx + 3):
            dx = f32(f32(2 * x + 1) - px)
            dy = f32(f32(2 * y + 1) - py)
            along = f32(f32(hx * dx) + f32(hy * dy))
            across = f32(f32(hx * dy) - f32(hy * dx))
            inside = abs(along) <= half_l and abs(across) <= half_w
            if (inside or (x, y) == (cx, cy)) and (x, y) not in blocked:
                cells.append((x, y))
    return cells


def show(name, cells):
    print(f"{name}: {len(cells)} cells: {' '.join(f'({x},{y})' for x, y in cells)}")


D = f32(0.70710677)  # 1 / sqrt(2) in float32: a heading the mover keeps normalised
print("Footprints (wrecks.md 3.3 and T-HULK-1)")
show("E1 MBT 7.6 x 3.6 at (101, 101) heading east", footprint(101, 101, 1, 0, 7.6, 3.6))
show("E2 MBT 7.6 x 3.6 at (100, 100) heading east", footprint(100, 100, 1, 0, 7.6, 3.6))
show("E3 MBT 7.6 x 3.6 at (101, 101) heading north-east", footprint(101, 101, D, D, 7.6, 3.6))
show("E4 truck 6.0 x 2.5 at (101, 101) heading north", footprint(101, 101, 0, 1, 6.0, 2.5))
show("E5 MBT 7.6 x 3.6 at (100.5, 101.3) heading east, wall at (49, 50)",
     footprint(100.5, 101.3, 1, 0, 7.6, 3.6, blocked={(49, 50)}))
show("E6 IFV 6.8 x 3.2 at (101, 101) heading east", footprint(101, 101, 1, 0, 6.8, 3.2))

# Largest reach of any footprint cell from cell(P), over a sweep of positions and headings at the schema's
# largest hull (8 x 4): must be <= 2 (wrecks.md 3.1, the peek guarantee).
worst = 0
for i in range(0, 20):
    for j in range(0, 20):
        for k in range(0, 72):
            a = np.deg2rad(5 * k)
            px, py = 100 + 0.1 * i, 100 + 0.1 * j
            cx, cy = int(np.floor(px / 2)), int(np.floor(py / 2))
            for x, y in footprint(px, py, np.cos(a), np.sin(a), 8.0, 4.0):
                worst = max(worst, abs(x - cx), abs(y - cy))
print(f"largest Chebyshev reach at 8 x 4 m over 28,800 placements: {worst}")

# Mean cell count over sub-cell positions (unbiased rule: mean = area / 4).
for name, l, w in (("mbt", 7.6, 3.6), ("ifv", 6.8, 3.2), ("apc", 7.4, 2.9), ("truck", 6.0, 2.5),
                   ("artillery", 7.2, 3.4), ("aa", 7.4, 3.3)):
    n = []
    for i in range(10):
        for j in range(10):
            for k in range(0, 18):
                a = np.deg2rad(5 * k)
                n.append(len(footprint(100 + 0.2 * i + 0.1, 100 + 0.2 * j + 0.1, np.cos(a), np.sin(a), l, w)))
    print(f"{name} {l} x {w}: mean {np.mean(n):.2f} cells (area / 4 = {l * w / 4:.2f}), min {min(n)}, max {max(n)}")

print()
print("Hit chances at a still rifleman behind cover, calm shooter, clear line (wrecks.md 4.4)")


def p_hit(acc_s, acc_l, rng, half, dist, posture=0.6, hit_mult=0.4):
    p = acc_s + (acc_l - acc_s) * dist / rng
    r = dist / half
    p = p / (1 + r * r)
    return p * posture * hit_mult


# Stop thresholds (wrecks.md 4.2: pen <= max(heavy block_pen 2, armour_side)): the lowest side armour of each class in
# units.csv, so a value printed for a class holds for every vehicle of it. MBTs 6-10, APCs 4, light vehicles 0-2
# (so 2).
STOP_MBT, STOP_APC, STOP_LIGHT = 6, 4, 2

for name, acc_s, acc_l, rng, half, pen in (("rifle_556", 0.35, 0.08, 400, 150, 0),
                                           ("gpmg_762", 0.25, 0.07, 900, 200, 1),
                                           ("hmg_127", 0.22, 0.06, 1500, 200, 3)):
    p = p_hit(acc_s, acc_l, rng, half, 200)
    wall = p * 0.5 if pen <= 2 else p
    mbt = p * 0.5 if pen <= STOP_MBT else p
    light = p * 0.5 if pen <= STOP_LIGHT else p
    print(f"{name} (pen {pen}) at 200 m: hits {p:.5f}; hurts behind a wall {wall:.5f}, "
          f"any MBT hulk (side 6-10) {mbt:.5f}, a light-vehicle hulk (side 0-2, so 2) {light:.5f}")
p = 0.45 + (0.20 - 0.45) * 200 / 2000  # autocannon_30: kind cannon, no man_target factor; still man in heavy cover
p = p * 0.4
pen = 5
print(f"autocannon_30 (pen {pen}) at 200 m: hits {p:.5f}; hurts behind a wall {p:.5f}, "
      f"any MBT hulk {p * 0.5 if pen <= STOP_MBT else p:.5f}, "
      f"a light-vehicle hulk {p * 0.5 if pen <= STOP_LIGHT else p:.5f}, "
      f"an APC hulk (side 4) {p * 0.5 if pen <= STOP_APC else p:.5f}")
