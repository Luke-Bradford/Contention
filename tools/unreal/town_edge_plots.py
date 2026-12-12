"""Garden plots of TownEdge (#733): pure Python (no engine, no numpy), tested by test_town_edge_plots.py.

The target's right half and the spaces between its houses are a patchwork: plots of about 10 x 15 m separated by earth paths, each with a use (vegetable beds
in dug rows, fruit trees in grass, fallow), a fence or a hedge on its lines, and now and then a shed. The plan's garden polygons (register canopy groups and
garden ground objects, in sim metres) are cut into plots on a grid turned to the street's direction; plots on a building or on the avenue are dropped.

  plots(polygon, seed, keep_out)  -> [{"quad": 4 points, "use": "beds"|"orchard"|"fallow", "rows_angle": deg, "shed": (x, y, yaw) or None,
                                       "edges": [("fence"|"hedge"|None, a, b), ...]}]
Same polygon and seed, same plots. town_edge_ground.py paints the beds and paths from them; setup_town_edge.py builds the fences, hedges and sheds.
"""
import math
import random

from town_edge_tables import check_plan_keys

CELL = (10.0, 15.0)        # plot size along and across the rows, metres (a plot of the target's patchwork is about 8 x 13 m)
PATH_W = 1.5               # the earth path between plots
USES = {"beds": 0.5, "orchard": 0.3, "fallow": 0.2}


def inside(pt, poly):
    x, y = pt
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def plots(polygon, seed, keep_out=(), angle_deg=-8.0, cell=CELL):
    rng = random.Random(seed)
    a = math.radians(angle_deg)
    u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    reach = max(max(xs) - min(xs), max(ys) - min(ys)) * 0.75
    out = []
    i0 = -int(reach / cell[0]) - 1
    for i in range(i0, -i0 + 1):
        for j in range(i0, -i0 + 1):
            c = (cx + u[0] * i * cell[0] + w[0] * j * cell[1], cy + u[1] * i * cell[0] + w[1] * j * cell[1])
            hu, hw = cell[0] / 2 - PATH_W / 2, cell[1] / 2 - PATH_W / 2
            quad = [(c[0] - u[0] * hu - w[0] * hw, c[1] - u[1] * hu - w[1] * hw), (c[0] + u[0] * hu - w[0] * hw, c[1] + u[1] * hu - w[1] * hw),
                    (c[0] + u[0] * hu + w[0] * hw, c[1] + u[1] * hu + w[1] * hw), (c[0] - u[0] * hu + w[0] * hw, c[1] - u[1] * hu + w[1] * hw)]
            probes = quad + [c]
            if not inside(c, polygon) or sum(inside(p, polygon) for p in quad) < 3:      # the centre and three corners in the garden: its edge may cut a corner
                continue
            if any(inside(p, k) for k in keep_out for p in probes + [((quad[0][0] + quad[1][0]) / 2, (quad[0][1] + quad[1][1]) / 2)]):
                continue
            t, use = rng.random(), "fallow"
            acc = 0.0
            for name, share in USES.items():
                acc += share
                if t <= acc:
                    use = name
                    break
            edges = []
            for k in range(4):
                kind = rng.choices(["fence", "hedge", None], weights=[0.6, 0.25, 0.15])[0]
                edges.append((kind, quad[k], quad[(k + 1) % 4]))
            shed = None
            if rng.random() < 0.35:
                k = rng.randrange(4)
                p = quad[k]
                inward = (c[0] - p[0], c[1] - p[1])
                ln = math.hypot(*inward) or 1.0
                shed = (p[0] + inward[0] / ln * 2.6, p[1] + inward[1] / ln * 2.6, math.degrees(a) + rng.choice([0, 90]))
            out.append({"quad": quad, "use": use, "rows_angle": angle_deg + rng.choice([0.0, 0.0, 90.0]), "shed": shed, "edges": edges, "centre": c})
    return out


GARDEN_IDS = ("gardens_r_low", "gardens_r_mid", "back_gardens_r", "plots_mid_trees", "garden_beds_r", "plots_mid_l", "church_trees")


def _grow(poly, d):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        ln = math.hypot(x - cx, y - cy) or 1.0
        out.append((x + (x - cx) / ln * d, y + (y - cy) / ln * d))
    return out


def garden_plots(objects):
    """{garden id: [plots]} for the plan's garden polygons, kept off the buildings (2 m clear), the avenue, the rail and the square."""
    check_plan_keys(objects)        # the loops below index tier and quad_world directly
    by = {o["id"]: o for o in objects}
    keep = []
    for o in objects:
        if o["kind"] == "building" and o["tier"] != "far":       # town_edge_tables.check_plan_keys has made sure of both keys at plan load
            keep.append(_grow([(p[0], p[1]) for p in o["quad_world"]], 2.5))
        elif o["kind"] in ("avenue_part", "rail") or o["id"] in ("square", "zebra"):
            keep.append([(p[0], p[1]) for p in o["world"]])
        elif o["kind"] == "shop":
            keep.append(_grow([(p[0], p[1]) for p in o.get("footprint", [])], 2.0) if o.get("footprint") else [])
    keep = [k for k in keep if len(k) >= 3]
    out = {}
    for oid in GARDEN_IDS:
        if oid in by:
            poly = [(p[0], p[1]) for p in by[oid]["world"]]
            out[oid] = plots(poly, sum(map(ord, oid)), keep)
    return out
