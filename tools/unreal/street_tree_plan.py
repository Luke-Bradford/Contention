"""Which winter tree stands where on the look-dev street (#573). Plain Python, no Unreal, so the rules have tests
(test_street_tree_plan.py); street_trees.py turns the plan into instanced meshes, setup_street_map.py supplies the sites.

The kit is the art pipeline's winter trees (D:/Contention/work/assets-r5, imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json): six variants, three LODs each.
  winter_poplar, winter_poplar_young   narrow upright street trees, old (19.7 m) and young (13.3 m)
  winter_pollard                       a pollarded willow (9.1 m)
  winter_maple, winter_maple_young     spreading yard trees, old (14.2 m, 13 m across) and young (10.8 m)
  winter_snag                          a storm-snapped tree (9.3 m), only near damage

Inputs are sites, (x, y) in sim metres, from setup_street_map.py's row and clump rules; the plan picks a variant, a scale
and a yaw for each from its own random stream, so a change here never moves the shrubs, weeds or skirts that share the
level's stream.
"""
import math
import random

# (variant, share) per kind of site; the shares need not sum to 1.
ROW_MIX = (("winter_poplar", 0.40), ("winter_poplar_young", 0.30), ("winter_pollard", 0.30))
CLUMP_MIX = (("winter_maple", 0.32), ("winter_maple_young", 0.28), ("winter_poplar", 0.16),
             ("winter_poplar_young", 0.14), ("winter_pollard", 0.10))
MIXES = {"row": ROW_MIX, "clump": CLUMP_MIX}
SNAG = "winter_snag"
VARIANTS = tuple(sorted({v for mix in MIXES.values() for v, _s in mix} | {SNAG}))
SCALE = {"row": (0.9, 1.15), "clump": (0.8, 1.15), "snag": (0.95, 1.2)}
SEED = 573
# A snag stands this far from a damage's centre (min, max metres), and no nearer than SNAG_GAP to another tree.
SNAG_RING = (9.0, 16.0)
SNAG_GAP = 6.0
SNAG_ANGLES = 24
SNAG_ZONES = 3   # the first this-many damages (the strongest by weight) get one


class TreePlanError(ValueError):
    pass


def pick(mix, u):
    """The variant of mix a draw u in 0..1 chooses."""
    total = sum(share for _v, share in mix)
    at = u * total
    for variant, share in mix:
        if at < share:
            return variant
        at -= share
    return mix[-1][0]


def snag_sites(damage, others, clear):
    """Where the snapped trees stand: for each of the SNAG_ZONES heaviest damages (x, y, radius, weight), the first
    position on a ring round its centre (SNAG_RING, starting from a bearing that is the damage's own, so zones do not all
    lean the same way) that clear(x, y) accepts and that is SNAG_GAP from every site in others and every snag so far.
    Zones with no such place get none. Returns [(x, y)]."""
    out = []
    ranked = sorted(range(len(damage)), key=lambda i: (-damage[i][3], i))[:SNAG_ZONES]
    for i in ranked:
        x, y, _radius, _weight = damage[i]
        start = (i * 2.399963) % (2.0 * math.pi)   # the golden angle
        found = None
        for ring in (SNAG_RING[0], (SNAG_RING[0] + SNAG_RING[1]) / 2.0, SNAG_RING[1]):
            for k in range(SNAG_ANGLES):
                a = start + 2.0 * math.pi * k / SNAG_ANGLES
                sx, sy = x + ring * math.cos(a), y + ring * math.sin(a)
                if not clear(sx, sy):
                    continue
                if any(math.hypot(sx - ox, sy - oy) < SNAG_GAP for ox, oy in [*others, *out]):
                    continue
                found = (sx, sy)
                break
            if found:
                break
        if found:
            out.append(found)
    return out


def plan(sites, snags=()):
    """sites: [(kind, x, y)] with kind "row" or "clump"; snags: [(x, y)]. Returns [(variant, x, y, scale, yaw_deg)], in
    the order given, snags last. Deterministic."""
    rng = random.Random(SEED)
    out = []
    for kind, x, y in sites:
        if kind not in MIXES:
            raise TreePlanError(f"site kind {kind!r}: expected one of {', '.join(sorted(MIXES))}")
        variant = pick(MIXES[kind], rng.random())
        out.append((variant, x, y, rng.uniform(*SCALE[kind]), rng.uniform(0.0, 360.0)))
    for x, y in snags:
        out.append((SNAG, x, y, rng.uniform(*SCALE["snag"]), rng.uniform(0.0, 360.0)))
    return out
