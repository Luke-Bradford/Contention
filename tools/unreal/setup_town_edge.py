"""Build the TownEdge look-dev level (#719) by script (CLAUDE.md rule 5): the town-edge target frame rebuilt object for object, rough pass.

Run headless from the repo root (the plan comes first: `python tools/unreal/town_edge_register.py write`):
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_town_edge.py" -unattended

Reads tools/unreal/town_edge_plan.json (the object register, with positions in metres and colours sampled from the target) and builds
/Game/Maps/TownEdge: no sim, no gameplay. One actor per register entry, labelled and tagged `reg:<id>` so `Contention.IdCapture` and
tools/art/match_report.py can find it. Everything is a simple dimensioned stand-in built here from the plan (flat colour from a
parent material, no surface detail): walls, hip and gable roofs, a tower and spire, crown proxies made of blobs (with holes), boxes for
vehicles, ground polygons with real grades (kerbs 0.15 m, tram reservation 0.06 m, ballast bank 0.6 m, church steps).
Creates under /Game (Content/ is Perforce, never git): /Game/TownEdge/M_TownFlat (+ one instance per colour) and /Game/TownEdge/Meshes/*.
The level belongs to this script: every run removes all its actors and respawns them. Same plan, same level (seeded by id).
"""
import json
import math
import os
import re
import sys
import zlib

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402
import scene_light  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "town_edge_plan.json")
DIR = "/Game/TownEdge"
MESH_DIR = DIR + "/Meshes"
MAP_PATH = "/Game/Maps/TownEdge"
ALBEDO_GAIN = 1.06     # the target's colours are lit values: albedo = lit sample x this (a calibration: with this rig the open grey card reads about 0.94 of its albedo, run_cards.ps1)
SKY = 4.8              # sky light intensity of the lowsun rig (its own value is 3.0): softer shadows as in the target; the grey-card ratio is in cards.txt of the evidence (gate 2.5-4)

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary

# --------------------------------------------------------------------------------------------------------------------
# Small geometry kit (sim metres, x east, y north, z up; converted to engine centimetres at the end)


def v3(a, b, c):
    return (float(a), float(b), float(c))


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def newell(poly):
    n = [0.0, 0.0, 0.0]
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return tuple(n)


def oriented(poly, inside):
    """The polygon with the vertex order that makes its normal point away from the point `inside` (a solid's interior)."""
    n = newell(poly)
    c = tuple(sum(p[k] for p in poly) / len(poly) for k in range(3))
    return poly if dot(n, sub(c, inside)) >= 0 else list(reversed(poly))


class Solid:
    """Faces of a closed solid, oriented outward from `inside`."""

    def __init__(self, inside):
        self.inside = inside
        self.faces = []

    def face(self, *pts):
        self.faces.append(oriented([v3(*p) for p in pts], self.inside))

    def quad(self, a, b, c, d):
        self.face(a, b, c, d)


def ear_clip(pts2):
    """Triangles (index triples) of a simple polygon in 2D."""
    n = len(pts2)
    idx = list(range(n))
    area = sum(pts2[i][0] * pts2[(i + 1) % n][1] - pts2[(i + 1) % n][0] * pts2[i][1] for i in range(n))
    if area < 0:
        idx.reverse()
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            pa, pb, pc = pts2[a], pts2[b], pts2[c]
            if (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) <= 1e-9:
                continue
            ok = True
            for j in idx:
                if j in (a, b, c):
                    continue
                p = pts2[j]
                d1 = (pb[0] - pa[0]) * (p[1] - pa[1]) - (pb[1] - pa[1]) * (p[0] - pa[0])
                d2 = (pc[0] - pb[0]) * (p[1] - pb[1]) - (pc[1] - pb[1]) * (p[0] - pb[0])
                d3 = (pa[0] - pc[0]) * (p[1] - pc[1]) - (pa[1] - pc[1]) * (p[0] - pc[0])
                if d1 >= -1e-9 and d2 >= -1e-9 and d3 >= -1e-9:
                    ok = False
                    break
            if ok:
                tris.append((a, b, c))
                idx.pop(k)
                break
        else:
            break  # degenerate input: finish with a fan
    if len(idx) >= 3:
        for k in range(1, len(idx) - 1):
            tris.append((idx[0], idx[k], idx[k + 1]))
    return tris


def flat_polygon(xy, z, up=True):
    """Triangles of a horizontal polygon at height z facing up (or down)."""
    tris = ear_clip([(p[0], p[1]) for p in xy])
    out = []
    for a, b, c in tris:
        t = [(xy[a][0], xy[a][1], z), (xy[b][0], xy[b][1], z), (xy[c][0], xy[c][1], z)]
        n = newell(t)
        if (n[2] > 0) != up:
            t.reverse()
        out.append(t)
    return out


def prism(xy, z0, z1):
    """A closed prism over a simple polygon: top, bottom and side faces."""
    faces = flat_polygon(xy, z1, True) + flat_polygon(xy, z0, False)
    cx = sum(p[0] for p in xy) / len(xy)
    cy = sum(p[1] for p in xy) / len(xy)
    for i in range(len(xy)):
        a, b = xy[i], xy[(i + 1) % len(xy)]
        s = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
        faces.append(oriented(s, (cx, cy, (z0 + z1) / 2)))
    return faces


def strip(left, right, z):
    """A ribbon between two polylines of equal length, top face up."""
    out = []
    for i in range(len(left) - 1):
        q = [(left[i][0], left[i][1], z), (left[i + 1][0], left[i + 1][1], z), (right[i + 1][0], right[i + 1][1], z), (right[i][0], right[i][1], z)]
        if newell(q)[2] < 0:
            q.reverse()
        out.append(q)
    return out


def wall_strip(line, z0, z1, away):
    """A vertical ribbon along a polyline, facing the side `away` points to (+1 right of travel, -1 left)."""
    out = []
    for i in range(len(line) - 1):
        a, b = line[i], line[i + 1]
        q = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
        d = (b[0] - a[0], b[1] - a[1])
        outward = (d[1] * away, -d[0] * away)
        n = newell(q)
        if n[0] * outward[0] + n[1] * outward[1] < 0:
            q.reverse()
        out.append(q)
    return out


def blob(cx, cy, cz, rx, ry, rz, segs=8, rings=5):
    """A low-poly ellipsoid (UV sphere), faces oriented outward."""
    faces = []
    pts = []
    for r in range(rings + 1):
        phi = math.pi * r / rings
        ring = []
        for s in range(segs):
            th = 2 * math.pi * s / segs
            ring.append((cx + rx * math.sin(phi) * math.cos(th), cy + ry * math.sin(phi) * math.sin(th), cz + rz * math.cos(phi)))
        pts.append(ring)
    c = (cx, cy, cz)
    for r in range(rings):
        for s in range(segs):
            a, b = pts[r][s], pts[r][(s + 1) % segs]
            d, e = pts[r + 1][s], pts[r + 1][(s + 1) % segs]
            for tri in (([a, b, e], [a, e, d]) if 0 < r < rings - 1 else (([a, e, d],) if r == 0 else ([a, b, d],))):
                faces.append(oriented(list(tri), c))
    return faces


def cylinder(cx, cy, z0, z1, r0, r1=None, segs=8):
    r1 = r0 if r1 is None else r1
    faces, ring0, ring1 = [], [], []
    for s in range(segs):
        th = 2 * math.pi * s / segs
        ring0.append((cx + r0 * math.cos(th), cy + r0 * math.sin(th), z0))
        ring1.append((cx + r1 * math.cos(th), cy + r1 * math.sin(th), z1))
    inside = (cx, cy, (z0 + z1) / 2)
    for s in range(segs):
        t = (s + 1) % segs
        faces.append(oriented([ring0[s], ring0[t], ring1[t], ring1[s]], inside))
    if r1 > 0.001:
        faces.append(oriented(ring1, inside))
    faces.append(oriented(ring0, inside))
    return faces


class Frame:
    """An oriented rectangle on the ground: centre, unit axes u (along side AB) and w (along side BC), half sizes."""

    def __init__(self, quad):
        a, b, c, _d = [tuple(p) for p in quad]
        self.centre = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        ab = (b[0] - a[0], b[1] - a[1])
        bc = (c[0] - b[0], c[1] - b[1])
        self.lu, self.lw = math.hypot(*ab), math.hypot(*bc)
        self.u = (ab[0] / self.lu, ab[1] / self.lu)
        self.w = (bc[0] / self.lw, bc[1] / self.lw)

    def p(self, su, sw, z):
        """Point at su metres along u and sw along w from the centre."""
        return (self.centre[0] + self.u[0] * su + self.w[0] * sw, self.centre[1] + self.u[1] * su + self.w[1] * sw, z)


def box_faces(fr, hu, hw, z0, z1):
    s = Solid((fr.centre[0], fr.centre[1], (z0 + z1) / 2))
    c = [fr.p(-hu, -hw, z0), fr.p(hu, -hw, z0), fr.p(hu, hw, z0), fr.p(-hu, hw, z0)]
    t = [fr.p(-hu, -hw, z1), fr.p(hu, -hw, z1), fr.p(hu, hw, z1), fr.p(-hu, hw, z1)]
    s.quad(*c)
    s.quad(*t)
    for i in range(4):
        j = (i + 1) % 4
        s.quad(c[i], c[j], t[j], t[i])
    return s.faces


def roof_faces(fr, kind, eave, ridge, overhang=0.35, along="long"):
    """Roof of an oriented rectangle: gable or hip over eave height `eave`, ridge at `ridge`; flat is a slab with a parapet."""
    hu, hw = fr.lu / 2, fr.lw / 2
    long_u = fr.lu >= fr.lw if along == "long" else fr.lu < fr.lw
    s = Solid((fr.centre[0], fr.centre[1], eave - 0.5))
    if kind == "flat":
        top = eave + 0.45
        return box_faces(fr, hu + 0.1, hw + 0.1, eave, top)
    # ridge axis: unit vectors (r along the ridge, c across), half lengths
    if long_u:
        hr, hc = hu, hw
        pt = lambda r, c, z: fr.p(r, c, z)
    else:
        hr, hc = hw, hu
        pt = lambda r, c, z: fr.p(c, r, z)
    ov = overhang
    e = [pt(-hr - 0.2, -hc - ov, eave), pt(hr + 0.2, -hc - ov, eave), pt(hr + 0.2, hc + ov, eave), pt(-hr - 0.2, hc + ov, eave)]
    if kind == "gable":
        r0, r1 = pt(-hr - 0.2, 0, ridge), pt(hr + 0.2, 0, ridge)
        s.quad(e[0], e[1], r1, r0)
        s.quad(e[3], e[2], r1, r0)
        s.face(pt(-hr, -hc, eave), pt(-hr, hc, eave), pt(-hr, 0, ridge))
        s.face(pt(hr, -hc, eave), pt(hr, hc, eave), pt(hr, 0, ridge))
        s.face(*e)
        return s.faces
    # hip
    ridge_half = max(hr - hc, 0.0)
    r0, r1 = pt(-ridge_half, 0, ridge), pt(ridge_half, 0, ridge)
    e = [pt(-hr - ov, -hc - ov, eave), pt(hr + ov, -hc - ov, eave), pt(hr + ov, hc + ov, eave), pt(-hr - ov, hc + ov, eave)]
    s.face(e[0], e[1], r1, r0)
    s.face(e[3], e[2], r1, r0)
    s.face(e[0], e[3], r0)
    s.face(e[1], e[2], r1)
    s.face(*e)
    return s.faces


# --------------------------------------------------------------------------------------------------------------------
# Engine side: materials, meshes, actors


def srgb_to_linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def albedo(srgb):
    lin = [srgb_to_linear(c) * ALBEDO_GAIN for c in srgb]
    return [min(0.8, max(0.03, v)) for v in lin]


# Flat colours (sRGB, lit values as the target shows them, read patch by patch from the target's clean areas and kept neutral where the
# light adds a warm cast), one per ground class: the ground split of #729 (grass, dirt yard, garden soil, path, cobble, asphalt, verge, ballast).
CAL = {"grass": (104, 100, 54), "asphalt": (100, 98, 98), "tram": (92, 92, 54), "walk": (132, 122, 112), "cobble": (152, 134, 118), "yard_concrete": (122, 104, 88),
       "ballast": (112, 96, 82), "garden": (96, 84, 52), "soil": (82, 62, 46), "path": (128, 108, 84), "field": (150, 128, 84), "tree_belt": (84, 86, 60),
       "paint": (214, 210, 200), "rail": (60, 56, 54), "kerb": (150, 146, 140)}
# Crowns: tone -> sRGB of the leaf colour when the sampled one is not usable (conifers and bare crowns), and a crown shape.
TONES = {"conifer": (46, 66, 40), "bare": (104, 88, 70), "dark": (66, 74, 44), "red": (150, 64, 40), "ochre": (176, 134, 48), "gold": (196, 160, 52)}


GROUND_MATERIALS = {"cobble", "paint", "yard_concrete", "garden", "field", "tree_belt", "garden_roofs"}
AVENUE_MATERIALS = {"asphalt", "tram", "walk"}


def check_materials(objects):
    """Every ground, avenue and canopy entry names a material or tone this builder has a flat colour for: a plan the builder cannot colour fails
    here, before the level is touched, with the id of the entry."""
    for o in objects:
        if o["kind"] == "ground" and o["material"] not in GROUND_MATERIALS:
            raise RuntimeError(f"ground {o['id']}: material '{o['material']}' has no flat colour (one of {sorted(GROUND_MATERIALS)})")
        if o["kind"] == "avenue_part" and o["material"] not in AVENUE_MATERIALS:
            raise RuntimeError(f"avenue part {o['id']}: material '{o['material']}' has no flat colour (one of {sorted(AVENUE_MATERIALS)})")
        if o["kind"] == "canopy_group" and o.get("tone") not in PALETTES_KEYS:
            raise RuntimeError(f"canopy group {o['id']}: tone '{o.get('tone')}' has no palette (one of {sorted(PALETTES_KEYS)})")


PALETTES_KEYS = ("scrub", "mixed", "ochre", "far")


def build_parent():
    path = f"{DIR}/M_TownFlat"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_TownFlat", DIR, unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, two_sided=True)
    col = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, 0)
    level_rig.setp(col, parameter_name="Color", default_value=unreal.LinearColor(0.2, 0.2, 0.2, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
    level_rig.setp(rough, r=0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


_mics = {}


def material_for(parent, rgb_linear):
    key = tuple(round(v, 3) for v in rgb_linear)
    if key in _mics:
        return _mics[key]
    name = "MI_" + "_".join(f"{int(v * 1000):03d}" for v in key)
    path = f"{DIR}/MI/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mic = assets.create_asset(name, f"{DIR}/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mic.set_editor_property("parent", parent)
    mel.set_material_instance_vector_parameter_value(mic, "Color", unreal.LinearColor(*key, 1.0))
    mel.update_material_instance(mic)
    eal.save_loaded_asset(mic)
    _mics[key] = mic
    return mic


OBJ_DIR = os.path.join(os.path.dirname(HERE), "..", "Saved", "TownEdge", "obj")


def write_obj(name, slots):
    """One OBJ per object, in sim centimetres: the engine's OBJ import maps (x, y, z) to (x, -y, z), which is the project's sim-to-world
    convention (ContentionCoords). One material group per slot; one UV (the stand-ins are flat colour). Faces are fans of convex polygons."""
    os.makedirs(OBJ_DIR, exist_ok=True)
    path = os.path.normpath(os.path.join(OBJ_DIR, f"{name}.obj"))
    lines = [f"o {name}", "vt 0 0"]
    n = 0
    for slot, polys in slots.items():
        lines.append(f"usemtl {slot}")
        for poly in polys:
            if len(poly) < 3:
                continue
            base = n
            for p in poly:
                lines.append(f"v {p[0] * 100.0:.2f} {p[1] * 100.0:.2f} {p[2] * 100.0:.2f}")
                n += 1
            for k in range(1, len(poly) - 1):
                lines.append(f"f {base + 1}/1 {base + k + 1}/1 {base + k + 2}/1")
    with open(path, "w", encoding="ascii") as f:
        f.write("\n".join(lines) + "\n")
    return path


def import_objs(paths):
    """Import every OBJ in one batch into MESH_DIR (replacing earlier ones); returns {name: StaticMesh}."""
    tasks = []
    for path in paths:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", path)
        t.set_editor_property("destination_path", MESH_DIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        t.set_editor_property("replace_existing", True)
        tasks.append(t)
    assets.import_asset_tasks(tasks)
    out = {}
    for path, t in zip(paths, tasks):
        name = os.path.splitext(os.path.basename(path))[0]
        sm = unreal.load_asset(f"{MESH_DIR}/{name}")
        if sm is None:
            raise RuntimeError(f"import of {path} produced no static mesh")
        out[name] = sm
    return out


def spawn_mesh(obj_id, sm, slot_names, materials, label=None):
    actor = level_rig.spawn(unreal.StaticMeshActor, (0, 0, 0))
    actor.set_actor_label(label or obj_id)
    smc = actor.static_mesh_component
    smc.set_static_mesh(sm)
    names = [str(sl.get_editor_property("material_slot_name")) for sl in sm.get_editor_property("static_materials")]
    for slot, m in zip(slot_names, materials):
        smc.set_material(names.index(slot), m)
    smc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    actor.set_editor_property("tags", [unreal.Name(f"reg:{obj_id}")])
    return actor


def rng_for(obj_id):
    import random
    return random.Random(zlib.crc32(obj_id.encode()))


def inside_poly(pt, poly):
    x, y = pt
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def crown_faces(rng, cx, cy, z0, z1, width, blobs=5, fill=0.7):
    """A crown proxy: overlapping ellipsoids filling the register's crown ellipse (width, z0 to z1); the gaps between them are the holes.
    The lobes are spread over the crown's footprint, tall crowns get tall lobes, so no two crowns are the same ball. `fill` (0..1) is the leaf
    cover the register reads: a bare crown gets fewer, smaller lobes."""
    h = z1 - z0
    faces = blob(cx, cy, z0 + h * 0.5, width * 0.40, width * 0.40, h * 0.46, 8, 5)     # the body of the crown, filling the registered ellipse
    for k in range(blobs):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.0, 0.30) * width * (0.5 + fill * 0.5)
        ox, oy = math.cos(a) * rr, math.sin(a) * rr
        oz = h * (0.25 + 0.55 * (k + 0.5) / blobs) + rng.uniform(-0.08, 0.08) * h
        r = rng.uniform(0.32, 0.44) * width * (0.75 + 0.25 * fill)
        faces += blob(cx + ox, cy + oy, z0 + oz, r, r * rng.uniform(0.85, 1.1), max(h * rng.uniform(0.22, 0.32), r * 0.7), 7, 4)
    return faces


def conifer_faces(cx, cy, z0, z1, width):
    """A conifer: three stacked cones, widest at the bottom."""
    faces = []
    h = z1 - z0
    for f0, f1, w in (((0.0, 0.55, 0.5), (0.3, 0.8, 0.38), (0.55, 1.0, 0.24))):
        faces += cylinder(cx, cy, z0 + h * f0, z0 + h * f1, width * w, 0.0, 8)
    return faces


# --------------------------------------------------------------------------------------------------------------------
# One builder per kind. Each returns (slots, materials-in-slot-order) or builds its own actors.


def build_object(o, parent, ctx):
    kind = o["kind"]
    oid = o["id"]
    mat = lambda srgb: material_for(parent, albedo(srgb))
    if kind == "building":
        fr = Frame(o["quad_world"])
        z_foot = 0.0
        if oid == "church_tower":
            # the tower stands in the facade: it starts a metre below the nave's eave, so its lower part is the nave's own wall and only the part above is the tower
            z_foot = ctx["by_id"]["church_nave"]["eave"] - 1.0
        eave, ridge = o["eave"], o["ridge"]
        walls = box_faces(fr, fr.lu / 2, fr.lw / 2, z_foot, eave)
        roof = roof_faces(fr, o["roof"], eave, ridge, along=o.get("ridge_along", "long"))
        slots = {"wall": walls, "roof": roof}
        if o["roof"] in ("hip", "gable") and o["storeys"] >= 2 and oid != "church_nave":
            slots["chimney"] = chimney_faces(fr, eave, ridge, o.get("ridge_along", "long"), rng_for(oid))
        if oid == "church_nave":
            slots["wall"] = slots["wall"] + steps_faces(fr)
        mats = [mat(o["wall_srgb"]), mat(o["roof_srgb"])]
        if "chimney" in slots:
            mats.append(mat([128, 70, 52]))
        return slots, mats
    if kind == "shop":
        f0, f1 = o["front"]
        d = (f1[0] - f0[0], f1[1] - f0[1])
        length = math.hypot(*d)
        u = (d[0] / length, d[1] / length)
        n = (-u[1], u[0])       # to the left of the frontage line: away from the square
        if n[1] < 0:
            n = (-n[0], -n[1])
        depth = o["depth"]
        quad = [f0, f1, (f1[0] + n[0] * depth, f1[1] + n[1] * depth), (f0[0] + n[0] * depth, f0[1] + n[1] * depth)]
        fr = Frame(quad)
        h = o["height"]
        # a low gable parallel to the frontage (ridge along the long side), so the bays step down the row with a pitched roof each
        return {"wall": box_faces(fr, fr.lu / 2, fr.lw / 2, 0.0, h), "roof": roof_faces(fr, "gable", h, h + 1.6, 0.25, "long" if fr.lu >= fr.lw else "short")}, \
            [mat(o["wall_srgb"]), mat(o["roof_srgb"])]
    if kind == "spire":
        tower = ctx["by_id"][o["tower"]]
        fr = Frame(tower["quad_world"])
        top = tower["eave"] + 0.45
        r = min(fr.lu, fr.lw) / 2 * 1.0
        return {"roof": cylinder(fr.centre[0], fr.centre[1], top, top + o["height"], r * 1.08, 0.0, 8)}, [mat(o["roof_srgb"])]
    if kind == "stack":
        bx, by = o["base_world"]
        h = o["height"]
        plume = []
        for k in range(4):      # cosmetic smoke, drifting to the left of the picture (the target shows it blown to image left)
            plume += blob(bx - 2.2 * (k + 1), by + 0.4 * k, h + 1.2 + 1.3 * k, 0.9 + 0.5 * k, 0.9 + 0.5 * k, 0.8 + 0.4 * k, 7, 4)
        return {"wall": cylinder(bx, by, 0.0, h, o["diameter"] / 2 + 0.15, o["diameter"] / 2 - 0.1, 10), "plume": plume}, [mat(o["srgb"]), mat([150, 148, 146])]
    if kind == "tree":
        rng = rng_for(oid)
        bx, by = o["base_world"]
        cw, z0, z1 = o["crown_width_m"], o["crown_z0"], o["crown_z1"]
        trunk = cylinder(bx, by, 0.0, z0 + (z1 - z0) * 0.5, 0.18 + 0.01 * cw, 0.1, 6)
        if o.get("tone") == "conifer":
            crown = conifer_faces(bx, by, z0 * 0.4, z1, cw)
            colour = TONES["conifer"]
        else:
            crown = crown_faces(rng, bx, by, z0, z1, cw, blobs=5 if o.get("tone") == "bare" else 8, fill=o.get("leaf", 0.6))
            colour = TONES["bare"] if o.get("tone") == "bare" else o["crown_srgb"]
        slots = {"trunk": trunk, "crown": crown}
        mats = [mat([70, 55, 40]), mat(colour)]
        if oid.startswith("t_sq_"):
            island = prism([(bx - 2.5, by - 2.5), (bx + 2.5, by - 2.5), (bx + 2.5, by + 2.5), (bx - 2.5, by + 2.5)], 0.0, 0.25)
            slots["island"] = island
            mats.append(mat([95, 85, 55]))
        return slots, mats
    if kind == "person":
        bx, by = o["base_world"]
        body = cylinder(bx, by, 0.0, 1.5, 0.34, 0.3, 8) + blob(bx, by, 1.62, 0.13, 0.13, 0.15, 6, 4)
        return {"body": body}, [mat(o["srgb"])]
    if kind == "vehicle":
        return vehicle(o, mat)
    if kind == "avenue_part":
        return avenue_part(o, mat)
    if kind == "rail":
        return rail_bank(o, mat)
    if kind == "mass":
        return mass(o, mat, ctx)
    if kind == "canopy_group":
        return canopy_group(o, mat, ctx)
    if kind == "ground":
        return ground_poly(o, mat, ctx)
    raise RuntimeError(f"no builder for kind {kind} (object {oid})")


def chimney_faces(fr, eave, ridge, along, rng):
    """Two brick stacks on the ridge, 0.7 m square, a third of the way in from each end."""
    long_u = fr.lu >= fr.lw if along == "long" else fr.lu < fr.lw
    half = (fr.lu if long_u else fr.lw) / 2
    out = []
    for sgn in (-1, 1):
        k = sgn * half * rng.uniform(0.45, 0.6)
        c = fr.p(k, 0.0, 0.0) if long_u else fr.p(0.0, k, 0.0)
        quad = [(c[0] - 0.35, c[1] - 0.35), (c[0] + 0.35, c[1] - 0.35), (c[0] + 0.35, c[1] + 0.35), (c[0] - 0.35, c[1] + 0.35)]
        out += box_faces(Frame(quad), 0.35, 0.35, ridge - 0.6, ridge + 1.4)
    return out


def steps_faces(fr):
    """Five broad steps (0.15 m rise) in front of the church facade, which is the short side AB of the footprint (the plan's base order),
    at the -w end of the frame; the nave's base is read with its long side BC, so the long axis is w."""
    if fr.lw < fr.lu:
        raise RuntimeError("church_nave: the facade (side AB) must be the short side")
    faces = []
    for k in range(5):
        depth = 0.5 * (5 - k)
        c = fr.p(0.0, -(fr.lw / 2 + depth / 2), 0.0)
        quad = [(c[0] - fr.u[0] * 2 - fr.w[0] * depth / 2, c[1] - fr.u[1] * 2 - fr.w[1] * depth / 2),
                (c[0] + fr.u[0] * 2 - fr.w[0] * depth / 2, c[1] + fr.u[1] * 2 - fr.w[1] * depth / 2),
                (c[0] + fr.u[0] * 2 + fr.w[0] * depth / 2, c[1] + fr.u[1] * 2 + fr.w[1] * depth / 2),
                (c[0] - fr.u[0] * 2 + fr.w[0] * depth / 2, c[1] - fr.u[1] * 2 + fr.w[1] * depth / 2)]
        faces += box_faces(Frame(quad), 2.0, depth / 2, 0.0, 0.15 * (5 - k))
    return faces


def vehicle(o, mat):
    bx, by = o["base_world"]
    kind = o["vehicle"]
    away = o["facing"] == "away"
    # along the avenue (about +Y, turned 6 degrees toward -X)
    ang = math.radians(90.0 + 6.0)
    fx, fy = math.cos(ang), math.sin(ang)
    if not away:
        fx, fy = -fx, -fy
    wx, wy = -fy, fx
    def fr_at(forward, length, width):
        cx, cy = bx + fx * forward, by + fy * forward
        return Frame([(cx - fx * length / 2 - wx * width / 2, cy - fy * length / 2 - wy * width / 2), (cx + fx * length / 2 - wx * width / 2, cy + fy * length / 2 - wy * width / 2),
                      (cx + fx * length / 2 + wx * width / 2, cy + fy * length / 2 + wy * width / 2), (cx - fx * length / 2 + wx * width / 2, cy - fy * length / 2 + wy * width / 2)])
    body_c = mat(o["srgb"])
    if kind == "truck":
        # cab in front, a canvas-covered body behind: 6.4 x 2.3 x 3.0 m overall
        cab = fr_at(2.1, 2.0, 2.3)
        load = fr_at(-1.2, 4.3, 2.3)
        slots = {"body": box_faces(cab, 1.0, 1.15, 0.5, 2.6) + box_faces(load, 2.15, 1.15, 0.6, 3.1)}
        return slots, [body_c]
    fr = fr_at(0.0, 4.3, 1.75)
    cab = fr_at(-0.2, 2.2, 1.6)
    return {"body": box_faces(fr, 2.15, 0.875, 0.25, 0.95) + box_faces(cab, 1.1, 0.8, 0.95, 1.45)}, [body_c]


def avenue_part(o, mat):
    pts = o["world"]
    n = len(pts) // 2
    left, right = pts[:n], pts[n:][::-1]
    material = o["material"]
    heights = {"walk": 0.16, "asphalt": 0.02, "tram": 0.06}
    if material not in heights:
        raise RuntimeError(f"avenue part {o['id']}: unknown material {material} (one of {sorted(heights)})")
    z = heights[material]
    faces = strip(left, right, z)
    marks, rails = [], []
    nL = len(left)
    if material == "asphalt":
        # lane marks: a dashed line between the two lanes (3 m dashes every 9 m, 0.12 m wide), and the carriageway edge lines
        for i in range(nL - 1):
            seg0 = ((left[i][0] + right[i][0]) / 2, (left[i][1] + right[i][1]) / 2)
            seg1 = ((left[i + 1][0] + right[i + 1][0]) / 2, (left[i + 1][1] + right[i + 1][1]) / 2)
            d = (seg1[0] - seg0[0], seg1[1] - seg0[1])
            length = math.hypot(*d)
            if length < 1e-6:
                continue
            u = (d[0] / length, d[1] / length)
            w = (-u[1], u[0])
            if i % 3 == 0:      # the sections are 3 m long: one dash in three
                quad = [(seg0[0] - w[0] * 0.07, seg0[1] - w[1] * 0.07), (seg1[0] - w[0] * 0.07, seg1[1] - w[1] * 0.07),
                        (seg1[0] + w[0] * 0.07, seg1[1] + w[1] * 0.07), (seg0[0] + w[0] * 0.07, seg0[1] + w[1] * 0.07)]
                marks.append([(q[0], q[1], z + 0.02) for q in quad])
    if material == "tram":
        for off in (-2.75, -1.25, 1.25, 2.75):       # two tracks, 1.5 m gauge, centres 4 m apart: four rails, 0.15 m wide
            for i in range(nL - 1):
                m0 = ((left[i][0] + right[i][0]) / 2, (left[i][1] + right[i][1]) / 2)
                m1 = ((left[i + 1][0] + right[i + 1][0]) / 2, (left[i + 1][1] + right[i + 1][1]) / 2)
                d = (m1[0] - m0[0], m1[1] - m0[1])
                length = math.hypot(*d) or 1.0
                w = (-d[1] / length, d[0] / length)
                quad = [(m0[0] + w[0] * (off - 0.08), m0[1] + w[1] * (off - 0.08), z + 0.03), (m1[0] + w[0] * (off - 0.08), m1[1] + w[1] * (off - 0.08), z + 0.03),
                        (m1[0] + w[0] * (off + 0.08), m1[1] + w[1] * (off + 0.08), z + 0.03), (m0[0] + w[0] * (off + 0.08), m0[1] + w[1] * (off + 0.08), z + 0.03)]
                if newell(quad)[2] < 0:
                    quad.reverse()
                rails.append(quad)
    # kerb faces down to the carriageway level on both sides of a raised part
    low = 0.0
    side = wall_strip([(p[0], p[1]) for p in left], low, z, -1) + wall_strip([(p[0], p[1]) for p in right], low, z, 1)
    slots = {"top": faces, "side": side}
    mats = [mat(CAL[{"asphalt": "asphalt", "tram": "tram", "walk": "walk"}[material]]), mat(CAL["kerb"])]
    for k in marks:
        if newell(k)[2] < 0:
            k.reverse()
    if marks:
        slots["marks"] = marks
        mats.append(mat(CAL["paint"]))
    if rails:
        slots["rails"] = rails
        mats.append(mat(CAL["rail"]))
    return slots, mats


def rail_bank(o, mat):
    centre = o["centre"]
    # trapezoid: 3.6 m on top, 6 m at the foot, 0.6 m high
    def offset(d):
        out = []
        for i, p in enumerate(centre):
            a = centre[max(0, i - 1)]
            b = centre[min(len(centre) - 1, i + 1)]
            t = (b[0] - a[0], b[1] - a[1])
            l = math.hypot(*t) or 1.0
            out.append((p[0] + t[1] / l * d, p[1] - t[0] / l * d))
        return out
    foot_l, top_l, top_r, foot_r = offset(-3.0), offset(-1.8), offset(1.8), offset(3.0)
    faces = strip(top_l, top_r, 0.6)
    for a, b, za, zb, sgn in ((foot_l, top_l, 0.0, 0.6, -1), (top_r, foot_r, 0.6, 0.0, 1)):
        for i in range(len(a) - 1):
            q = [(a[i][0], a[i][1], za), (a[i + 1][0], a[i + 1][1], za), (b[i + 1][0], b[i + 1][1], zb), (b[i][0], b[i][1], zb)]
            if newell(q)[2] < 0:
                q.reverse()
            faces.append(q)
    return {"bank": faces}, [mat(CAL["ballast"])]


def ground_poly(o, mat, ctx):
    if o.get("material") == "garden_roofs":
        return scatter_houses(o, mat, ctx)
    xy = [(p[0], p[1]) for p in o["world"]]
    far = o["tier"] == "far"
    material = o["material"]
    z = {"cobble": 0.05, "paint": 0.05, "yard_concrete": 0.03, "garden": 0.03, "field": 0.5 if far else 0.03, "tree_belt": 0.2}.get(material, 0.03)
    if far:
        z = 0.5 + 0.1 * (len(o["id"]) % 5)
    if material == "tree_belt":       # a hedge row of low overlapping lobes along the belt, not a flat plate
        return {"crown": belt_faces(o, xy, ctx["cam"])}, [mat(CAL["tree_belt"])]
    slots = {"top": flat_polygon(xy, z, True)}
    mats = [mat(CAL[{"garden": "grass"}.get(material, material)])]
    if o["id"] == "zebra":
        # the crossing: asphalt under ten white bars across the carriageways (the registered quad's long sides are the bars' direction)
        mats = [mat(CAL["asphalt"])]
        p0, p1, p2, p3 = xy[:4]
        bars = []
        for k in range(10):
            f0, f1 = (k + 0.15) / 10.0, (k + 0.65) / 10.0
            lerp = lambda a_, b_, t: (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t)
            bars += flat_polygon([lerp(p0, p1, f0), lerp(p0, p1, f1), lerp(p3, p2, f1), lerp(p3, p2, f0)], z + 0.02, True)
        slots["bars"] = bars
        mats.append(mat(CAL["paint"]))
    if o["id"] == "garden_beds_r":
        # worked beds (dark soil rows) laid inside the registered ground, the grass between
        beds = []
        lo_x, hi_x = min(p[0] for p in xy), max(p[0] for p in xy)
        lo_y, hi_y = min(p[1] for p in xy), max(p[1] for p in xy)
        rng = rng_for(o["id"])
        n = 0
        y = lo_y + 4.0
        while y < hi_y - 4.0 and n < 40:
            x = lo_x + 3.0
            while x < hi_x - 3.0 and n < 40:
                if all(inside_poly((x + dx, y + dy), xy) for dx, dy in ((0, 0), (6, 0), (0, 2.4), (6, 2.4))) and rng.random() < 0.35:
                    quad = [(x, y), (x + 6.0, y), (x + 6.0, y + 2.4), (x, y + 2.4)]
                    beds += flat_polygon(quad, 0.05, True)
                    n += 1
                x += 8.0
            y += 5.0
        slots["beds"] = beds
        mats.append(mat(CAL["soil"]))
    return slots, mats


def columns(o, cam, rng, w_px=(40, 80), gap_px=(0, 6)):
    """Chunks of the registered outline taken by image column: (ground point under the outline's bottom edge, top row, chunk width in px). A scene
    object built from them has the register's silhouette by construction, whatever the ground under it does."""
    outline = o["outline"]
    us = [p[0] for p in outline]
    u0, u1 = min(us), max(us)

    def col_range(u):
        vs = []
        for i in range(len(outline)):
            a, b = outline[i], outline[(i + 1) % len(outline)]
            if (a[0] - u) * (b[0] - u) <= 0 and a[0] != b[0]:
                vs.append(a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0]))
        return (min(vs), max(vs)) if vs else (None, None)
    out = []
    u = u0
    while u < u1 - 2:
        um = min(u1, u + rng.uniform(*w_px))
        top, bot = col_range((u + um) / 2)
        if top is not None and bot - top > 2:
            out.append((cam.to_ground((u + um) / 2, bot), top, um - u))
        u = um + rng.uniform(*gap_px)
    return out


def belt_faces(o, xy, cam):
    """A tree belt or the hills of the horizon: overlapping low lobes along the registered outline, each as tall as its column of the outline."""
    rng = rng_for(o["id"])
    faces = []
    for g, top, w_px in columns(o, cam, rng, (30, 60), (-8, 0)):
        dist = math.dist((g[0], g[1]), (cam.CAMERA["x"], cam.CAMERA["y"]))
        width = max(8.0, w_px * dist / cam.f)
        h = max(3.0, min(60.0, height_for_v(cam, g[0], g[1], top)))
        faces += blob(g[0], g[1] + width * 0.3, 0.0, width * 0.6, width * 0.5, h, 7, 4)
    return faces


def far_house_set(rng, xy, spacing, cap, height):
    """Small houses over a ground region on a jittered grid about `spacing` m apart (a third of the cells empty, where trees stand): 6-9 m by 5-6 m,
    gable roofs. Returns wall faces, roof faces per roof colour, and tree lobes."""
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    walls, roofs, trees = [], {}, []
    n = 0
    x = min(xs)
    while x < max(xs) and n < cap:
        y = min(ys)
        while y < max(ys) and n < cap:
            px, py = x + rng.uniform(-0.3, 0.3) * spacing, y + rng.uniform(-0.3, 0.3) * spacing
            if inside_poly((px, py), xy):
                if rng.random() < 0.55:
                    ang = math.radians(rng.choice([-6, 84, -6, 84, 14, 104]))
                    u = (math.cos(ang), math.sin(ang))
                    w = (-u[1], u[0])
                    lu, lw = rng.uniform(6.5, 9.5), rng.uniform(5.0, 6.5)
                    quad = [(px - u[0] * lu / 2 - w[0] * lw / 2, py - u[1] * lu / 2 - w[1] * lw / 2), (px + u[0] * lu / 2 - w[0] * lw / 2, py + u[1] * lu / 2 - w[1] * lw / 2),
                            (px + u[0] * lu / 2 + w[0] * lw / 2, py + u[1] * lu / 2 + w[1] * lw / 2), (px - u[0] * lu / 2 + w[0] * lw / 2, py - u[1] * lu / 2 + w[1] * lw / 2)]
                    fr = Frame(quad)
                    walls += box_faces(fr, fr.lu / 2, fr.lw / 2, 0.0, height * 0.6)
                    colour = rng.choice([(150, 84, 62), (120, 108, 100), (140, 96, 70), (170, 150, 120), (104, 96, 94)])
                    roofs.setdefault(colour, []).extend(roof_faces(fr, "gable", height * 0.6, height, 0.2))
                    n += 1
                else:
                    trees += crown_faces(rng, px, py, 2.0, rng.uniform(7, 11), rng.uniform(5, 8), 4, 0.7)
            y += spacing
        x += spacing
    if n == 0:
        px, py = sum(xs) / len(xs), sum(ys) / len(ys)
        fr = Frame([(px - 5, py - 3.5), (px + 5, py - 3.5), (px + 5, py + 3.5), (px - 5, py + 3.5)])
        walls += box_faces(fr, 5, 3.5, 0.0, height * 0.6)
        roofs.setdefault((150, 84, 62), []).extend(roof_faces(fr, "gable", height * 0.6, height, 0.2))
    return walls, roofs, trees


def scatter_houses(o, mat, ctx, spacing=26.0, cap=900):
    rng = rng_for(o["id"])
    xy = [(p[0], p[1]) for p in o["world"]]
    wall, roofs, trees = far_house_set(rng, xy, spacing, cap, 7.0)
    slots = {"wall": wall}
    mats = [mat([200, 176, 138])]
    for i, (colour, faces) in enumerate(roofs.items()):
        slots[f"roof_{i}"] = faces
        mats.append(mat(colour))
    if trees:
        slots["trees"] = trees
        mats.append(mat((120, 104, 50)))
    return slots, mats


def exclusions(ctx):
    """Ground polygons trees must stay out of: the avenue, the rail formation (5 m each side), the squares, every building footprint."""
    out = []
    for o in ctx["by_id"].values():
        if o["kind"] in ("avenue_part", "rail"):
            out.append([(p[0], p[1]) for p in o["world"]])
        elif o["kind"] == "building" and o["tier"] != "far":
            out.append([(p[0], p[1]) for p in o["quad_world"]])
        elif o["id"] in ("square", "zebra"):
            out.append([(p[0], p[1]) for p in o["world"]])
    return out


# Leaf palettes for tree groups and the cap on how many lobes one group may add (the scene stays light).
PALETTES = {"scrub": [(120, 98, 52), (150, 120, 56), (100, 92, 54), (172, 138, 60)], "mixed": [(176, 134, 48), (96, 104, 56), (150, 70, 40), (196, 160, 52), (70, 86, 48)],
            "ochre": [(176, 134, 48), (196, 160, 52), (150, 100, 40)], "far": [(96, 96, 70)]}


def canopy_group(o, mat, ctx):
    """A group of crowns from the register's outline and density: varied size, shape and colour, kept out of the avenue, the rail formation and the
    buildings, so the rail corridor and the fence stay visible. Crowns of one group are not one repeated ball: widths, heights and tones vary."""
    rng = rng_for(o["id"])
    xy = [(p[0], p[1]) for p in o["world"]]
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    far = o["tier"] == "far"
    scrub = o["tone"] == "scrub"
    keep_out = exclusions(ctx)
    spacing = {"scrub": 4.6, "mixed": 13.0, "ochre": 8.0, "far": 30.0}.get(o["tone"], 8.0)
    pal = PALETTES.get(o["tone"], PALETTES["mixed"])
    by_tone = {}
    cap = 500
    n = 0
    x = min(xs)
    while x < max(xs) and n < cap:
        y = min(ys)
        while y < max(ys) and n < cap:
            if rng.random() < o.get("density", 0.7) * (1.1 if scrub else 0.6):
                px, py = x + rng.uniform(-0.4, 0.4) * spacing, y + rng.uniform(-0.4, 0.4) * spacing
                if inside_poly((px, py), xy) and not any(inside_poly((px, py), k) for k in keep_out):
                    if scrub:
                        h, w = rng.uniform(1.6, 3.6), rng.uniform(2.4, 4.2)
                        if rng.random() < 0.15:
                            h, w = rng.uniform(5.5, 8.5), rng.uniform(4.0, 6.0)
                    elif o["tone"] == "far":
                        h, w = rng.uniform(9, 14), rng.uniform(18, 30)
                    elif o["tone"] == "ochre":
                        h, w = rng.uniform(4.5, 7.5), rng.uniform(3.5, 6.0)
                    else:
                        h, w = rng.uniform(7.0, 12.5), rng.uniform(5.5, 9.5)
                    tone = pal[rng.randrange(len(pal))]
                    f = by_tone.setdefault(tone, [])
                    if h > 7.5 and not far and rng.random() < 0.18:
                        f += conifer_faces(px, py, 0.4, h * 1.1, w * 0.7)
                    else:
                        f += crown_faces(rng, px, py, h * 0.3 if not far else 0.0, h, w, 4, 0.7)
                        if not far:
                            f += cylinder(px, py, 0.0, h * 0.4, 0.12 + 0.02 * w, 0.08, 5)
                    n += 1
            y += spacing
        x += spacing
    slots = {f"crown_{i}": faces for i, (_t, faces) in enumerate(by_tone.items())}
    mats = [mat(t) for t in by_tone]
    if not slots:
        slots, mats = {"crown": blob(sum(xs) / len(xs), sum(ys) / len(ys), 2.0, 2, 2, 2, 6, 3)}, [mat(pal[0])]
    return slots, mats


def mass(o, mat, ctx):
    """Far blocks and far houses. Houses: a dense set over the ground the outline stands on. Slabs: boxes standing in a row along the bottom edge of
    the registered outline, each as tall as the outline's top edge says at its column (so the silhouette is the register's by construction)."""
    rng = rng_for(o["id"])
    if o["mass"] == "houses":
        return scatter_houses(o, mat, ctx, spacing=26.0, cap=900)
    cam = ctx["cam"]
    faces_w = []
    fwd = (-math.sin(math.radians(cam.CAMERA["yaw_toward_minus_x"])), math.cos(math.radians(cam.CAMERA["yaw_toward_minus_x"])))
    right = (fwd[1], -fwd[0])
    for g, top, w_px in columns(o, cam, rng, (55, 110), (0, 8)):
        width = w_px * 0.92 * math.dist((g[0], g[1]), (cam.CAMERA["x"], cam.CAMERA["y"])) / cam.f
        depth = 16.0
        rear = (g[0] + fwd[0] * depth, g[1] + fwd[1] * depth)
        h = max(6.0, min(60.0, height_for_v(cam, rear[0], rear[1], top)))
        quad = [(g[0] - right[0] * width / 2, g[1] - right[1] * width / 2), (g[0] + right[0] * width / 2, g[1] + right[1] * width / 2),
                (rear[0] + right[0] * width / 2, rear[1] + right[1] * width / 2), (rear[0] - right[0] * width / 2, rear[1] - right[1] * width / 2)]
        fr = Frame(quad)
        faces_w += box_faces(fr, fr.lu / 2, fr.lw / 2, 0.0, h)
    return {"wall": faces_w}, [mat(o["srgb"])]


# --------------------------------------------------------------------------------------------------------------------


def main():
    plan = json.load(open(PLAN, encoding="utf-8"))
    objects = plan["objects"]
    ids = [o["id"] for o in objects]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"[A-Za-z0-9_]+", i) for i in ids) or "ground_base" in ids:
        raise RuntimeError("the plan's ids must be unique names of letters, digits and underscores (they become asset names)")
    check_materials(objects)
    # Everything that can fail is made before the level is emptied: plan checks, material instances, the meshes and their import.
    parent = build_parent()
    reg = Cam(plan)
    ctx = {"by_id": {o["id"]: o for o in objects}, "cam": reg}
    # Crown sizes are derived here, in place, before any builder runs (build_object reads crown_z0, crown_z1 and crown_width_m).
    for o in objects:
        if o["kind"] == "tree":
            bx, by = o["base_world"]
            cx, cy = o["crown_px"]
            rx = max(abs(p[0] - cx) for p in o["outline"])
            top_v = min(p[1] for p in o["outline"])
            bot_v = max(p[1] for p in o["outline"])
            o["crown_z1"] = height_for_v(reg, bx, by, top_v)
            o["crown_z0"] = max(1.5, height_for_v(reg, bx, by, bot_v))
            dist = math.dist((bx, by), (reg.CAMERA["x"], reg.CAMERA["y"]))
            o["crown_width_m"] = max(3.0, 2.0 * rx * dist / camera_f(reg))
            if o["crown_z1"] - o["crown_z0"] < 2.0:
                o["crown_z0"] = o["crown_z1"] - 2.0
    # the ground below everything: a big plane in the field tone (not a register object: hidden in the id capture, drawn in the beauty frame)
    built = [("ground_base", {"top": flat_polygon([(-6000, -6000), (6000, -6000), (6000, 6000), (-6000, 6000)], -0.3, True)},
              ["top"], [material_for(parent, albedo(CAL["grass"]))], None)]
    for o in objects:
        slots, mats = build_object(o, parent, ctx)
        keep = [i for i, (_k, v) in enumerate(slots.items()) if v]
        names = list(slots.keys())
        if not keep:
            raise RuntimeError(f"object {o['id']} built no faces")
        built.append((o["id"], {names[i]: slots[names[i]] for i in keep}, [names[i] for i in keep], [mats[i] for i in keep], o["id"]))
    meshes = import_objs([write_obj(name, slots) for name, slots, _n, _m, _t in built])
    triangles = sum(sm.get_static_mesh_description(0).get_triangle_count() for sm in meshes.values())   # read before the level is touched

    level_rig.open_empty_level(MAP_PATH)
    scene_light.ensure_lights(level_rig.OVERCAST)
    scene_light.apply_preset("lowsun", sun=80000, pitch=-36, yaw=-125, ev=14.2, angle=0.7, sky=SKY)
    count = 0
    for name, _slots, names, mats, tag in built:
        actor = spawn_mesh(name, meshes[name], names, mats)
        if tag is None:
            actor.set_editor_property("tags", [])
        else:
            count += 1
    placed = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
              if isinstance(a, unreal.StaticMeshActor) and any(str(t).startswith("reg:") for t in a.get_editor_property("tags"))]
    if count != len(objects) or len(placed) != len(objects):
        raise RuntimeError(f"expected {len(objects)} register actors, spawned {count}, found {len(placed)}")
    pos = reg.CAMERA
    level_rig.spawn(unreal.PlayerStart, (pos["x"] * 100.0, -pos["y"] * 100.0, 4900.0))
    level_rig.save_level(MAP_PATH)
    print("CONTENTION town edge ready:", MAP_PATH, count, "register objects,", triangles, "triangles")


class Cam:
    """The match camera of the plan (pure Python: the editor's Python has no numpy)."""

    def __init__(self, plan):
        c = plan["camera"]
        self.CAMERA, self.FRAME = c, plan["frame"]
        y, p = math.radians(c["yaw_toward_minus_x"]), math.radians(c["pitch_down"])
        d = (-math.sin(y), math.cos(y), 0.0)
        self.pos = (c["x"], c["y"], c["z"])
        self.fwd = (d[0] * math.cos(p), d[1] * math.cos(p), -math.sin(p))
        self.right = (d[1], -d[0], 0.0)
        self.up = cross(self.right, self.fwd)
        self.f = (self.FRAME[0] / 2) / math.tan(math.radians(c["hfov"]) / 2)

    def to_ground(self, u, v, z=0.0):
        """The point on the plane height z that the image point (u, v) shows."""
        ray = tuple(self.fwd[k] + self.right[k] * (u - self.FRAME[0] / 2) / self.f - self.up[k] * (v - self.FRAME[1] / 2) / self.f for k in range(3))
        t = (z - self.pos[2]) / ray[2]
        return tuple(self.pos[k] + ray[k] * t for k in range(3))

    def project(self, pt):
        v = sub(pt, self.pos)
        z = dot(v, self.fwd)
        return self.FRAME[0] / 2 + self.f * dot(v, self.right) / z, self.FRAME[1] / 2 - self.f * dot(v, self.up) / z


def camera_f(reg):
    return reg.f


def height_for_v(reg, bx, by, v_target):
    """Height above the ground point (bx, by) whose projection lands on image row v_target."""
    lo, hi = 0.0, 80.0
    for _ in range(40):
        mid = (lo + hi) / 2
        _u, v = reg.project((bx, by, mid))
        if v > v_target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


main()
