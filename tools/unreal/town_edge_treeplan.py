"""Which tree stands where in TownEdge (#733): pure Python (no engine, no numpy), tested by test_town_edge_treeplan.py.

The tree set is tools/art/vegetation/autumn_set.py's (set.json lists each mesh with its crown box). This module turns the plan's register into
instances: {"mesh", "state", "x", "y", "yaw", "scale": (sx, sy, sz)} in sim metres, seeded by object id (same plan, same trees).

  register tree   one real tree of the right size (the crown's width and height read from the target), leaf state (from the tone and the sampled
                  crown colour) and openness (a bare crown gets a bare mesh), the shape whose proportions are nearest the crown's
  canopy group    a clumped scatter over the group's ground polygon: shapes, sizes and leaf states from the group's tone, no row of clones
  plants          shrubs, hedges and scrub (plant_*): hedge runs along a line, shrubs in a plot
"""
import math

SHAPES = range(6)
# leaf state -> mesh state: green and gold crowns are in full leaf, rust crowns are thinning, a bare crown shows its branches
MESH_STATE = {"green": "full", "gold": "full", "rust": "thin", "bare": "bare", "dry": "thin", "conifer": "full"}
STATE_WEIGHTS = {
    "ochre": {"gold": 0.4, "rust": 0.14, "green": 0.1, "dry": 0.2, "bare": 0.16},
    "red": {"rust": 0.7, "gold": 0.3},
    "dark": {"green": 0.35, "gold": 0.3, "dry": 0.35},
    "mixed": {"gold": 0.34, "rust": 0.14, "green": 0.12, "dry": 0.2, "bare": 0.2},
    "scrub": {"dry": 0.5, "gold": 0.2, "bare": 0.3},
    "far": {"green": 0.5, "dry": 0.5},
}
HI_RADIUS_MATCH_M = 125.0         # trees nearer than this to the match eye, or ...
HI_RADIUS_SQUARE_M = 95.0         # ... to the square (the 40 m view), get the full mesh; the rest the low one
SQUARE_CENTRE = (45.0, 70.0)


def mesh_name(kind, shape, state, lod):
    suffix = "_lo" if lod else ""
    if kind == "tree":
        return f"tree_s{shape}_{MESH_STATE[state]}{suffix}"
    if kind == "conifer":
        return f"conifer_c{shape}{suffix}"
    return f"plant_{shape}_{'bare' if state == 'bare' else 'full'}{suffix}"


def pick_weighted(rng, weights):
    total = sum(weights.values())
    t = rng.random() * total
    for k in sorted(weights):
        t -= weights[k]
        if t <= 0:
            return k
    return sorted(weights)[-1]


def state_from_colour(tone, crown_srgb):
    """The leaf state of a register tree: the tone when it names one, else the hue of the sampled crown (rust when red leads, green when green leads)."""
    if tone == "bare":
        return "bare"
    if tone == "red":
        return "rust"
    if tone == "dark":
        return "green"
    r, g, _b = crown_srgb
    ratio = r / max(g, 1)
    if ratio >= 1.45:
        return "rust"
    if ratio <= 1.06:
        return "green"
    return "gold"


def crown_dims(entries):
    """{shape: (crown width, crown height, total height)} of the broadleaf full-leaf meshes."""
    out = {}
    for s in SHAPES:
        e = entries[f"tree_s{s}_full"]
        out[s] = (e["crown_width_m"], e["crown_z1"] - e["crown_z0"], e["height_m"], e["crown_z0"])
    return out


def pick_shape(rng, dims, width, height):
    """A shape whose width to crown-height ratio is near the register crown's (a tall narrow crown gets a column, a wide low one a spreading tree)."""
    aspect = width / max(height, 0.5)
    weights = {}
    for s, (w, h, _t, _z0) in dims.items():
        weights[s] = math.exp(-(math.log((w / h) / aspect) ** 2) / 0.45)
    return pick_weighted(rng, weights)


def lod_for(x, y, eye):
    near_eye = math.hypot(x - eye[0], y - eye[1]) < HI_RADIUS_MATCH_M
    near_square = math.hypot(x - SQUARE_CENTRE[0], y - SQUARE_CENTRE[1]) < HI_RADIUS_SQUARE_M
    return 0 if (near_eye or near_square) else 1


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def sized(shape_dims, width, total_height, rng):
    """Scale (sx, sy, sz) that makes the shape's crown `width` wide and the whole tree `total_height` tall (it stands on the ground); the two scales are
    kept within a 0.7..1.45 ratio so a tree is not squashed."""
    w0, _h0, t0, _z0 = shape_dims
    kw, kh = width / w0, total_height / t0
    kh = clamp(kh, kw * 0.7, kw * 1.45)
    j = rng.uniform(0.96, 1.04)
    return (kw * j, kw * j, kh)


def register_tree(o, entries, dims, rng, eye, max_width):
    """One instance for a register tree `o` (crown_width_m, crown_z0, crown_z1 are derived by the builder from the outline)."""
    x, y = o["base_world"]
    width = min(o["crown_width_m"], max_width)
    height = max(o["crown_z1"] - o["crown_z0"], 2.0)
    lod = lod_for(x, y, eye)
    if o.get("tone") == "conifer":
        form = 0 if (o["crown_z1"] > 9.0 or rng.random() < 0.5) else 1
        e = entries[f"conifer_c{form}"]
        k = clamp(o["crown_z1"] / e["height_m"], 0.5, 1.8)
        return {"mesh": mesh_name("conifer", form, "conifer", lod), "state": "conifer", "x": x, "y": y, "yaw": rng.uniform(0, 360), "scale": (k, k, k)}
    state = state_from_colour(o.get("tone"), o["crown_srgb"])
    shape = pick_shape(rng, dims, width, height)
    sx, sy, sz = sized(dims[shape], width, o["crown_z1"], rng)
    return {"mesh": mesh_name("tree", shape, state, lod), "state": state, "x": x, "y": y, "z": 0.0, "yaw": rng.uniform(0, 360), "scale": (sx, sy, sz)}


def group_tree(rng, tone, x, y, h, w, dims, eye, entries, conifer_share=0.0):
    """One instance of a group's scatter: a tree `h` high with a crown `w` wide."""
    lod = lod_for(x, y, eye)
    if conifer_share and rng.random() < conifer_share:
        form = rng.randrange(2)
        e = entries[f"conifer_c{form}"]
        k = clamp(min(h / e["height_m"], w / e["crown_width_m"]), 0.4, 1.4)       # no wider than the crown cap
        return {"mesh": mesh_name("conifer", form, "conifer", lod), "state": "conifer", "x": x, "y": y, "yaw": rng.uniform(0, 360), "scale": (k, k, k)}
    state = pick_weighted(rng, STATE_WEIGHTS.get(tone, STATE_WEIGHTS["mixed"]))
    shape = pick_shape(rng, dims, w, max(h * 0.62, 1.5))
    sx, sy, sz = sized(dims[shape], w, h, rng)
    return {"mesh": mesh_name("tree", shape, state, lod), "state": state, "x": x, "y": y, "z": 0.0, "yaw": rng.uniform(0, 360), "scale": (sx, sy, sz)}


def plant_instance(rng, form, state, x, y, eye, k=None, yaw=None):
    """A shrub, hedge or scrub tuft (`form` is a plant_* name of set.json without its prefix and state)."""
    k = k if k is not None else rng.uniform(0.7, 1.4)
    return {"mesh": mesh_name("plant", form, state, lod_for(x, y, eye)), "state": state, "x": x, "y": y, "z": 0.0, "yaw": rng.uniform(0, 360) if yaw is None else yaw,
            "scale": (k, k, k * rng.uniform(0.85, 1.15))}
