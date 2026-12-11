"""Plant geometry for the autumn tree set (#733): pure Python and numpy, no Blender, so it is unit-tested (test_tree_gen.py).

A plant is grown from a seed by space colonisation (the skeleton), thickened by the pipe model, and dressed with leaf cards:

  - attractors are scattered in a crown volume (a union of ellipsoids, with holes carved out of it so the sky and the ground show through);
  - nodes grow towards the attractors that are nearest to them, one step at a time; an attractor inside the kill distance of a node is
    consumed; the result is a branching skeleton whose crown follows the volume;
  - radius by the pipe model r_parent^2 = sum(r_child^2) from a thin tip radius, so the trunk is as thick as the crown asks;
  - tapered prisms along every branch (the first orders; twigs under a few millimetres are left to the leaf cards);
  - leaf cards (quads carrying the atlas spray of leaf_atlas.py) at the thin tips and along thin branches, with a random orientation biased
    outward, a darkening towards the crown's inside in the vertex colour (the shading of a mass of leaves) and a size and tint jitter.

A mesh is {"bark": Slot, "leaf": Slot}: Slot holds `verts` (x, y, z metres, Z up), `faces` (index tuples), `uvs` (one per vertex) and
`colors` (one RGB per vertex, linear, 0..1). Same seed, same mesh. `lod` 1 keeps the limbs only and fewer, larger cards.
"""
from __future__ import annotations

import dataclasses
import math
import random

import numpy as np

ATLAS_TILES = {0: (0.0, 0.5), 1: (0.5, 0.5), 2: (0.0, 0.0), 3: (0.5, 0.0)}   # tile -> (u0, v0) of its lower-left corner; tile 0 is the atlas's top-left


@dataclasses.dataclass
class Slot:
    verts: list = dataclasses.field(default_factory=list)
    faces: list = dataclasses.field(default_factory=list)
    uvs: list = dataclasses.field(default_factory=list)
    colors: list = dataclasses.field(default_factory=list)

    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)


@dataclasses.dataclass
class Params:
    height: float
    volumes: list                  # [(centre xyz, radii xyz)] the crown envelope in metres
    stems: list                    # [(base xyz, top xyz)] the initial trunk chains; growth starts at their tops
    n_attractors: int = 380
    step: float = 0.45
    influence: float = 3.2
    kill: float = 0.9
    r_tip: float = 0.012
    card: float = 1.1              # card edge length, metres
    holes: int = 3
    hole_r: float = 1.4
    tropism: float = 0.10
    leaf_tile_pool: tuple = (0, 1, 2)
    leaf_site_radius: float = 0.05  # branches thinner than this carry leaf sites
    cards_per_site: float = 1.0
    leaf_min_q: float = 0.0        # sites inside this share of the crown's radius carry no leaves: the branches show through the crown
    max_nodes: int = 1400
    sides: int = 5


def _unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-9)


def _in_volumes(pts, volumes):
    inside = np.zeros(len(pts), bool)
    for c, r in volumes:
        q = (pts - np.array(c)) / np.array(r)
        inside |= (q * q).sum(1) <= 1.0
    return inside


def scatter_attractors(rng: np.random.Generator, p: Params) -> np.ndarray:
    lo = np.min([np.array(c) - np.array(r) for c, r in p.volumes], axis=0)
    hi = np.max([np.array(c) + np.array(r) for c, r in p.volumes], axis=0)
    out = np.empty((0, 3))
    while len(out) < p.n_attractors:
        cand = rng.uniform(lo, hi, size=(p.n_attractors * 3, 3))
        out = np.vstack([out, cand[_in_volumes(cand, p.volumes)]])
    out = out[: p.n_attractors]
    for _ in range(p.holes):                  # carve holes: the sky and the ground show through an airy crown
        c = out[rng.integers(len(out))]
        r = p.hole_r * rng.uniform(0.6, 1.2)
        out = out[np.linalg.norm(out - c, axis=1) > r]
    return out


def grow(rng: np.random.Generator, p: Params):
    """The skeleton: (positions Nx3, parent indices N, radius N). Node 0.. are the stems' chains, then the colonisation."""
    pos, parent = [], []
    tops = []
    for base, top in p.stems:
        base, top = np.array(base, float), np.array(top, float)
        n = max(2, int(np.linalg.norm(top - base) / p.step))
        prev = -1
        for i in range(n + 1):
            f = i / n
            wob = np.array([math.sin(f * 3.1 + base[0]) * 0.05, math.cos(f * 2.3 + base[1]) * 0.05, 0.0]) * (1.0 - f * 0.3)
            pos.append(base + (top - base) * f + wob)
            parent.append(prev)
            prev = len(pos) - 1
        tops.append(prev)
    att = scatter_attractors(rng, p)
    for _ in range(200):
        if len(att) == 0 or len(pos) >= p.max_nodes:
            break
        P = np.array(pos)
        d = np.linalg.norm(att[:, None, :] - P[None, :, :], axis=2)
        nearest = d.argmin(1)
        dmin = d.min(1)
        use = dmin < p.influence
        acc = np.zeros_like(P)
        cnt = np.zeros(len(P))
        for a, n_i in zip(att[use], nearest[use]):
            v = a - P[n_i]
            acc[n_i] += v / max(np.linalg.norm(v), 1e-9)
            cnt[n_i] += 1
        grown = 0
        for i in np.nonzero(cnt)[0]:
            dirv = acc[i] / cnt[i]
            dirv = dirv / max(np.linalg.norm(dirv), 1e-9) + np.array([0, 0, p.tropism]) + rng.normal(0, 0.06, 3)
            dirv = dirv / max(np.linalg.norm(dirv), 1e-9)
            pos.append(P[i] + dirv * p.step)
            parent.append(int(i))
            grown += 1
            if len(pos) >= p.max_nodes:
                break
        if grown == 0:
            break
        P = np.array(pos)
        d = np.linalg.norm(att[:, None, :] - P[None, :, :], axis=2)
        att = att[d.min(1) >= p.kill]
    pos = np.array(pos)
    parent = np.array(parent)
    radius = np.zeros(len(pos))
    has_child = np.zeros(len(pos), bool)
    has_child[parent[parent >= 0]] = True
    radius[~has_child] = p.r_tip
    for i in range(len(pos) - 1, -1, -1):          # children are created after their parents
        if has_child[i]:
            radius[i] = math.sqrt(radius[i])
        if parent[i] >= 0:
            radius[parent[i]] += radius[i] ** 2
    return pos, parent, radius


def _frame(axis):
    axis = axis / max(np.linalg.norm(axis), 1e-9)
    helper = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.95 else np.array([1.0, 0.0, 0.0])
    u = np.cross(axis, helper)
    u /= np.linalg.norm(u)
    return u, np.cross(axis, u)


def add_branch(slot: Slot, a, b, ra, rb, sides, seed_phase=0.0):
    """A tapered prism from a (radius ra) to b (radius rb)."""
    u, v = _frame(b - a)
    base = len(slot.verts)
    for end, r, vv in ((a, ra, 0.0), (b, rb, 1.0)):
        for k in range(sides):
            ang = 2 * math.pi * k / sides + seed_phase
            slot.verts.append(tuple(end + (u * math.cos(ang) + v * math.sin(ang)) * r))
            slot.uvs.append((k / sides, vv * np.linalg.norm(b - a)))
            slot.colors.append((1.0, 1.0, 1.0))
    for k in range(sides):
        k2 = (k + 1) % sides
        slot.faces.append((base + k, base + k2, base + sides + k2, base + sides + k))


def add_card(slot: Slot, centre, normal, up_hint, size, tile, shade, tint):
    """One leaf card: a square of edge `size` centred on `centre`, facing `normal`, carrying atlas tile `tile`."""
    n = normal / max(np.linalg.norm(normal), 1e-9)
    u = np.cross(n, up_hint)
    if np.linalg.norm(u) < 1e-6:
        u = np.cross(n, np.array([1.0, 0, 0]))
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    u0, v0 = ATLAS_TILES[tile]
    base = len(slot.verts)
    for (su, sv), (cu, cv) in (((-1, -1), (0, 0)), ((1, -1), (1, 0)), ((1, 1), (1, 1)), ((-1, 1), (0, 1))):
        slot.verts.append(tuple(centre + (u * su + v * sv) * size / 2))
        slot.uvs.append((u0 + 0.5 * cu * 0.98 + 0.01, v0 + 0.5 * cv * 0.98 + 0.01))
        slot.colors.append((shade * tint[0], shade * tint[1], shade * tint[2]))
    slot.faces.append((base, base + 1, base + 2, base + 3))


def build_plant(p: Params, seed: int, density: float, lod: int = 0) -> dict:
    """Grow and dress one plant. `density` (0..1) is the share of leaf sites that carry cards: 1 in full leaf, 0.7 thinning, 0.1 near bare."""
    rng = np.random.default_rng(seed)
    pos, parent, radius = grow(rng, p)
    bark, leaf = Slot(), Slot()
    keep_r = 0.035 if lod else 0.0
    for i in range(len(pos)):
        if parent[i] < 0 or radius[i] < keep_r:
            continue
        sides = p.sides if radius[i] > 0.04 else 4
        if lod:
            sides = 4
        add_branch(bark, pos[parent[i]], pos[i], max(radius[parent[i]], radius[i]), radius[i], sides, float(i))
    centre = np.mean([np.array(c) for c, _ in p.volumes], axis=0)
    rad = np.max([np.array(r) for _, r in p.volumes], axis=0)
    has_child = np.zeros(len(pos), bool)
    has_child[parent[parent >= 0]] = True
    sites = [i for i in range(len(pos)) if (not has_child[i]) or radius[i] < p.leaf_site_radius]
    crng = random.Random(seed * 7 + 1)
    card = p.card * (1.6 if lod else 1.0)
    keep_share = density * (0.36 if lod else 1.0) * p.cards_per_site
    ph = [crng.uniform(0, 6.28) for _ in range(6)]
    for i in sites:
        # clumps: a slow wave over the crown decides where leaves gather, so the crown has bunches and gaps and not an even skin of cards
        x, y, z = pos[i]
        wave = math.sin(0.85 * x + ph[0]) * math.sin(0.78 * y + ph[1]) + math.sin(0.62 * z + ph[2] + 0.5 * x) * 0.6
        if density > 0.5 and wave < -0.55 - (density - 0.9) * 2.0:      # the thinner the crown (rust: leaves falling), the more of it is gap
            continue
        n_cards = int(keep_share) + (1 if crng.random() < keep_share - int(keep_share) else 0)
        for _ in range(n_cards):
            off = np.array([crng.gauss(0, 0.30), crng.gauss(0, 0.30), crng.gauss(0, 0.26)]) * p.step * 1.6
            at = pos[i] + off
            out = _unit(at - centre)
            rnd = _unit(np.array([crng.gauss(0, 1), crng.gauss(0, 1), crng.gauss(0, 1)]))
            nrm = _unit(out * 0.55 + rnd * 0.9)
            q = float(np.linalg.norm((at - centre) / rad))
            if q < p.leaf_min_q:
                continue
            shade = 0.68 + 0.32 * min(1.0, q) ** 0.8
            j = crng.uniform(0.9, 1.1)
            add_card(leaf, at, nrm, np.array([0.0, 0.0, 1.0]), card * crng.uniform(0.8, 1.3), crng.choice(p.leaf_tile_pool), shade, (j, j, j))
    return {"bark": bark, "leaf": leaf, "nodes": len(pos), "sites": len(sites)}


# --------------------------------------------------------------------------------------------------------------------
# The families. Heights are nominal (the level scales them 0.35x to 1.5x); every number is an estimate to be matched against the target crops.

def _trunk(h, zc, lean=(0.0, 0.0)):
    return [((0.0, 0.0, 0.0), (lean[0], lean[1], zc))]


def broadleaf_params(shape: int, state_bare: bool = False) -> Params:
    """Six crown shapes. Heights near 10-13 m. `state_bare` raises the attractor count: a bare crown shows its twig haze."""
    h = {0: 10.0, 1: 12.0, 2: 11.0, 3: 13.0, 4: 10.5, 5: 11.5}[shape]
    if shape == 0:     # round
        vol = [((0, 0, h * 0.60), (h * 0.36, h * 0.36, h * 0.34))]
        stems, hole, hr = _trunk(h, h * 0.26), 3, 1.5
    elif shape == 1:   # tall oval
        vol = [((0, 0, h * 0.60), (h * 0.22, h * 0.22, h * 0.38))]
        stems, hole, hr = _trunk(h, h * 0.20, (0.1, 0.0)), 2, 1.2
    elif shape == 2:   # wide spreading
        vol = [((0, 0, h * 0.58), (h * 0.47, h * 0.42, h * 0.28))]
        stems, hole, hr = _trunk(h, h * 0.22, (0.0, 0.15)), 4, 1.7
    elif shape == 3:   # columnar
        vol = [((0, 0, h * 0.58), (h * 0.13, h * 0.13, h * 0.43))]
        stems, hole, hr = _trunk(h, h * 0.18), 1, 0.9
    elif shape == 4:   # lobed, irregular
        vol = [((h * 0.12, 0, h * 0.62), (h * 0.22, h * 0.22, h * 0.22)), ((-h * 0.16, h * 0.08, h * 0.74), (h * 0.20, h * 0.20, h * 0.20)),
               ((h * 0.02, -h * 0.16, h * 0.52), (h * 0.18, h * 0.18, h * 0.17))]
        stems, hole, hr = _trunk(h, h * 0.26, (0.0, -0.15)), 3, 1.3
    else:              # vase: two lobes leaning out, a gap between
        vol = [((h * 0.19, 0, h * 0.68), (h * 0.19, h * 0.22, h * 0.26)), ((-h * 0.19, 0, h * 0.68), (h * 0.19, h * 0.22, h * 0.26))]
        stems, hole, hr = _trunk(h, h * 0.24), 2, 1.3
    s = h / 10.0
    return Params(height=h, volumes=vol, stems=stems, n_attractors=int((1500 if state_bare else 900) * (0.6 + 0.4 * s)), step=0.30 * s, influence=2.6 * s,
                  kill=0.55 * s, r_tip=0.016 * s, card=0.95 * s, holes=hole + 1, hole_r=hr * 1.1 * s, leaf_site_radius=0.075 * s, cards_per_site=3.0, leaf_min_q=0.48, max_nodes=2600)


def shrub_params(form: str) -> tuple[Params, float]:
    """Three shrub or hedge forms and the low scrub: (Params, nominal height)."""
    if form == "shrub_round":
        h = 1.7
        vol = [((0, 0, h * 0.55), (1.15, 1.15, h * 0.50))]
        roots = [((dx, dy, 0.0), (dx * 0.5, dy * 0.5, 0.35)) for dx, dy in ((0.0, 0.0), (0.4, 0.2), (-0.35, 0.25), (0.1, -0.4))]
    elif form == "shrub_tall":
        h = 2.8
        vol = [((0, 0, h * 0.55), (0.7, 0.7, h * 0.46))]
        roots = [((dx, dy, 0.0), (dx * 0.6, dy * 0.6, 0.5)) for dx, dy in ((0.0, 0.0), (0.25, 0.1), (-0.2, 0.2))]
    elif form == "hedge":
        h = 1.5
        vol = [((0, 0, h * 0.5), (1.5, 0.55, h * 0.5))]
        roots = [((x, 0.0, 0.0), (x, 0.0, 0.4)) for x in (-1.2, -0.6, 0.0, 0.6, 1.2)]
    else:                  # scrub: a low tangle
        h = 0.9
        vol = [((0, 0, h * 0.45), (0.75, 0.7, h * 0.45))]
        roots = [((dx, dy, 0.0), (dx * 0.6, dy * 0.6, 0.25)) for dx, dy in ((0.0, 0.0), (0.3, -0.1), (-0.2, 0.3))]
    return Params(height=h, volumes=vol, stems=roots, n_attractors=140, step=0.16, influence=0.9, kill=0.3, r_tip=0.006, card=0.48, holes=1, hole_r=0.25,
                  tropism=0.05, leaf_site_radius=0.03, cards_per_site=1.3, sides=4, max_nodes=500), h


def conifer(seed: int, form: int, lod: int = 0) -> dict:
    """A conifer: a straight tapered trunk and tiers of drooping boughs (frond cards of atlas tile 3), the skirt wider at the foot."""
    rng = random.Random(seed)
    h = 15.0 if form == 0 else 11.0
    rmax = 2.1 if form == 0 else 3.0
    tiers = 10 if form == 0 else 8
    bark, leaf = Slot(), Slot()
    top = np.array([0.0, 0.0, h])
    for z0, z1, r0, r1 in ((0.0, h * 0.5, 0.22, 0.12), (h * 0.5, h, 0.12, 0.01)):
        add_branch(bark, np.array([0.0, 0.0, z0]), np.array([0.0, 0.0, z1]), r0, r1, 6)
    for t in range(tiers):
        f = (t + 0.5) / tiers
        z = h * (0.10 + 0.86 * f)
        radius = rmax * (1.0 - f) ** (0.85 if form == 0 else 0.75) + 0.25
        n = max(5, int(radius * (8.0 if lod == 0 else 4.5)))
        phase = rng.uniform(0, 2 * math.pi)
        for k in range(n):
            ang = phase + 2 * math.pi * (k + rng.uniform(-0.25, 0.25)) / n
            length = radius * rng.uniform(0.85, 1.15)
            width = length * rng.uniform(0.95, 1.15) * (1.3 if lod else 1.0)
            d = np.array([math.cos(ang), math.sin(ang), 0.0])
            side = np.array([-d[1], d[0], 0.0])
            droop = 0.22 + 0.2 * (1.0 - f)
            base = len(leaf.verts)
            shade_base = 0.5 + 0.5 * (1.0 - f * 0.4)
            for frac in (0.0, 0.5, 1.0):           # a strip of two quads from the trunk out to the bough's tip, drooping towards the tip
                centre = np.array([0.0, 0.0, z]) + d * (0.12 * length + 0.88 * length * frac) - np.array([0, 0, droop * length * frac * frac])
                v = 0.5 * (1.0 - (0.06 + 0.9 * frac))
                for sgn in (-1, 1):
                    leaf.verts.append(tuple(centre + side * sgn * width / 2))
                    leaf.uvs.append((0.75 + sgn * 0.245, v))
                    leaf.colors.append((shade_base, shade_base, shade_base))
            leaf.faces.append((base, base + 1, base + 3, base + 2))
            leaf.faces.append((base + 2, base + 3, base + 5, base + 4))
    return {"bark": bark, "leaf": leaf, "nodes": 0, "sites": 0}


def crown_box(p: Params) -> tuple[float, float, float]:
    """(crown width in metres, crown bottom z, crown top z) of a plant's envelope: what a placement needs to size it against a crown seen in a picture."""
    lo = [min(c[2] - r[2] for c, r in p.volumes)]
    hi = [max(c[2] + r[2] for c, r in p.volumes)]
    w = max(max(abs(c[0]) + r[0], abs(c[1]) + r[1]) for c, r in p.volumes) * 2.0
    return w, lo[0], hi[0]
