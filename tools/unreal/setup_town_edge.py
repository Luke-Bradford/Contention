"""Build the TownEdge look-dev level (#719, #729, #731) by script (CLAUDE.md rule 5): the town-edge target frame rebuilt object for object.

Run headless from the repo root (the plan and the ground maps come first):
  python tools/unreal/town_edge_register.py write
  python tools/unreal/town_edge_ground.py write
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_town_edge.py" -unattended

Reads tools/unreal/town_edge_plan.json (the object register, with positions in metres and colours sampled from the target) and builds
/Game/Maps/TownEdge: no sim, no gameplay. One actor per register entry, labelled and tagged `reg:<id>` so `Contention.IdCapture` and
tools/art/match_report.py can find it. Pass 3 (#731) makes real form and real ground:
  ground     one splat plane (town_edge_surfaces.M_TownSplat: seven CC0 sets blended by the masks of town_edge_ground.py, soft patch edges, large-scale
             variation); asphalt, walks, the tram verge, the cobbled square and the ballast bank are textured sets with kerbs and rails on them. The
             register's open-ground patches (yard, gardens, far field) stay in the level for the id capture and are hidden in the beauty frame.
  buildings  walls with recessed openings in rows (panel_quads), string courses, gable ends, chimneys, shopfronts in 7-11 m bays, church portal,
             lancet windows and a belfry; surfaces are the #705 sets (LimeRender, FiredBrick, ClayTile, ProfileSheet) through M_TownSurf with the
             target's colour as the tint. The far blocks use a window-banding facade texture. Crowns are still stand-in blobs (clumps, size spread).
  dressing   poles and wires, lamps, benches, fences, rails and sleepers, the yard's stacks (line_props): untagged, so the id capture hides them.
  light      the lowsun rig from the sun direction measured in the target's shadows (town_edge_sun.py) and a shadowless fill (FILL).
Creates under /Game (Content/ is Perforce, never git): /Game/TownEdge/M_TownFlat, M_TownSurf, M_TownSplat (+ instances), Tex/*, Meshes/*.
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
import town_edge_surfaces as SF  # noqa: E402
from town_edge_tables import AVENUE_MATERIALS, GROUND_MATERIALS, PALETTES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "town_edge_plan.json")
DIR = "/Game/TownEdge"
MESH_DIR = DIR + "/Meshes"
MAP_PATH = "/Game/Maps/TownEdge"
ALBEDO_GAIN = 1.06     # the target's colours are lit values: albedo = lit sample x this (a calibration: with this rig the open grey card reads about 0.94 of its albedo, run_cards.ps1)
SKY = 5.8              # sky light intensity of the lowsun rig (its own value is 3.0): the target's shade is mid-bright; the grey-card ratio is in cards.txt of the evidence (gate 2.5-4)
SUN_SOURCE_ANGLE = 2.5  # degrees: soft edges (the rig's own is 0.7)
# A shadowless fill light (#731). The target's shadow lines put the sun to the east-north-east (tools/unreal/town_edge_sun.py), yet its camera-facing
# walls are lit and the brightness bands only match a sun behind the camera: the picture does not agree with itself. The sun is set from the
# shadows (the ruling); the fill carries what the walls show: a second directional light from the south-east, no shadows, 45% of the sun's lux.
FILL = {"lux": 36000.0, "pitch": -35.0, "yaw": -125.0, "colour": (1.0, 0.94, 0.86)}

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
CAL = {"grass": (104, 100, 54), "asphalt": (100, 98, 98), "tram": (92, 92, 54), "walk": (132, 122, 112), "cobble": (122, 112, 102), "yard_concrete": (122, 104, 88),
       "ballast": (112, 96, 82), "garden": (96, 84, 52), "soil": (82, 62, 46), "path": (128, 108, 84), "field": (150, 128, 84), "tree_belt": (84, 86, 60),
       "paint": (214, 210, 200), "rail": (60, 56, 54), "kerb": (150, 146, 140)}
# Crowns: tone -> sRGB of the leaf colour when the sampled one is not usable (conifers and bare crowns), and a crown shape.
TONES = {"conifer": (46, 66, 40), "bare": (104, 88, 70), "dark": (66, 74, 44), "red": (150, 64, 40), "ochre": (176, 134, 48), "gold": (196, 160, 52)}




def check_materials(objects):
    """Every ground, avenue and canopy entry names a material or tone this builder has a flat colour for: a plan the builder cannot colour fails
    here, before the level is touched, with the id of the entry."""
    for o in objects:
        if o["kind"] == "ground" and o["material"] not in GROUND_MATERIALS:
            raise RuntimeError(f"ground {o['id']}: material '{o['material']}' has no flat colour (one of {sorted(GROUND_MATERIALS)})")
        if o["kind"] == "avenue_part" and o["material"] not in AVENUE_MATERIALS:
            raise RuntimeError(f"avenue part {o['id']}: material '{o['material']}' has no flat colour (one of {sorted(AVENUE_MATERIALS)})")
        if o["kind"] == "canopy_group" and o.get("tone") not in PALETTES:
            raise RuntimeError(f"canopy group {o['id']}: tone '{o.get('tone')}' has no palette (one of {sorted(PALETTES)})")


def build_parent():
    path = f"{DIR}/M_TownFlat"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_TownFlat", DIR, unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, two_sided=True, used_with_nanite=True)
    col = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, 0)
    level_rig.setp(col, parameter_name="Color", default_value=unreal.LinearColor(0.2, 0.2, 0.2, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
    level_rig.setp(rough, r=0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


class Surf:
    """The scene's textured surfaces (town_edge_surfaces.py): the master, the sets and one instance per set and tint, with the calibration
    (tint = the target's lit colour as albedo / the set's mean) applied in one place."""
    WALL = {"plaster": "LimeRender", "ochre": "LimeRender", "green_grey": "LimeRender", "concrete": "LimeRender", "brick": "FiredBrick", "timber": "ProfileSheet",
            "zinc": "ProfileSheet", "glass": "LimeRender"}
    ROOF = {"tile": "ClayTile", "slate": "ClayTile", "zinc": "ProfileSheet", "bitumen": "LimeRender", "glass": "LimeRender"}
    # CC0 sets (ambientCG ids in town_edge_ground.SETS) and the metres one tile covers
    GROUND_TILE = {"grass": 3.0, "asphalt": 2.4, "walk": 3.0, "cobble": 2.4, "ballast": 2.0}

    def __init__(self):
        SF.import_common()
        self.cc0 = {k: SF.cc0_set(k) for k in ("grass", "litter", "soil", "gravel", "stubble", "path", "mud", "cobble", "asphalt", "walk", "ballast")}
        self.r21 = {k: SF.r21(k) for k in ("LimeRender", "FiredBrick", "ClayTile", "ProfileSheet")}
        self.facade_tex = (SF.import_texture(os.path.join(SF.GROUND_OUT, "facade.png"), "T_TownFacade_BC", "colour"),
                           SF.import_texture(os.path.join(SF.GROUND_OUT, "flat_n.png"), "T_TownFlat_N", "normal"))
        self.master = SF.build_surface_master(self.cc0["grass"])
        self.splat_master = SF.build_splat_master(self.cc0)

    def wall(self, kind, srgb, lift=1.0, rough=0.9):
        st = self.WALL[kind]
        t = SF.tint_for("r21_" + st, [min(255, c * lift) for c in srgb])
        return SF.surf_instance(self.master, "W_" + st, self.r21[st], 4.0, t, rough=rough, vary=0.14)

    def roof(self, kind, srgb, rough=0.75, lift=1.0):
        """`lift` < 1 where the sampled slope was lit more than the horizontal ground the calibration assumes (the church's pale slate)."""
        st = self.ROOF[kind]
        t = SF.tint_for("r21_" + st, [c * lift for c in srgb])
        return SF.surf_instance(self.master, "R_" + st, self.r21[st], 4.0, t, rough=rough, vary=0.16)

    def ground(self, key, srgb, rough=0.9, vary=0.18):
        t = SF.tint_for(key, srgb)
        return SF.surf_instance(self.master, "G_" + key, self.cc0[key], self.GROUND_TILE[key], t, rough=rough, vary=vary)

    def facade(self, srgb):
        t = SF.tint_for("facade", srgb)
        return SF.surf_instance(self.master, "F", self.facade_tex, 12.0, t, rough=0.85, vary=0.10)

    def splat(self, targets):
        """The open ground: one instance of M_TownSplat with a tint per class (calibrated against the target colours in `targets`)."""
        path = f"{SF.DIR}/MI/MIS_Ground"
        if eal.does_asset_exist(path):
            eal.delete_asset(path)
        mic = assets.create_asset("MIS_Ground", f"{SF.DIR}/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mic.set_editor_property("parent", self.splat_master)
        for key, srgb in targets.items():
            base = "grass" if key == "dry" else key
            t = SF.tint_for(base, srgb)
            mel.set_material_instance_vector_parameter_value(mic, "Tint_" + key, unreal.LinearColor(*t, 1.0))
        mel.update_material_instance(mic)
        eal.save_loaded_asset(mic)
        return mic


# Lit values of the open ground classes read from the target's clean patches (sRGB), calibrated through the set means (Surf.splat)
SPLAT_TARGET = {"grass": (104, 100, 56), "dry": (130, 112, 66), "litter": (122, 96, 56), "soil": (86, 66, 48), "gravel": (128, 114, 100), "stubble": (150, 128, 84),
                "path": (130, 110, 86), "mud": (92, 78, 58)}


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
    convention (ContentionCoords). One material group per slot; one UV per vertex, in metres in the face's own plane (face_uv). Faces are fans of
    convex polygons."""
    os.makedirs(OBJ_DIR, exist_ok=True)
    path = os.path.normpath(os.path.join(OBJ_DIR, f"{name}.obj"))
    lines = [f"o {name}"]
    n = 0
    for slot, polys in slots.items():
        lines.append(f"usemtl {slot}")
        for poly in polys:
            if len(poly) < 3:
                continue
            base = n
            nrm = newell(poly)
            for p in poly:
                lines.append(f"v {p[0] * 100.0:.2f} {p[1] * 100.0:.2f} {p[2] * 100.0:.2f}")
                u, v = face_uv(p, nrm)
                lines.append(f"vt {u:.4f} {v:.4f}")
                n += 1
            for k in range(1, len(poly) - 1):
                lines.append(f"f {base + 1}/{base + 1} {base + k + 1}/{base + k + 1} {base + k + 2}/{base + k + 2}")
    with open(path, "w", encoding="ascii") as f:
        f.write("\n".join(lines) + "\n")
    return path


def face_uv(p, nrm):
    """UV in metres from a face's own plane: u along the horizontal tangent (x for a floor, along the wall for a wall), v up the slope (the
    ground's y for a floor, height for a wall, up-slope for a roof). One rule for every face, so a set's scale is the same on every surface."""
    ln = math.sqrt(dot(nrm, nrm)) or 1.0
    n = (nrm[0] / ln, nrm[1] / ln, nrm[2] / ln)
    if abs(n[2]) > 0.98:
        t = (1.0, 0.0, 0.0)
    else:
        t = cross((0.0, 0.0, 1.0), n)
        lt = math.hypot(t[0], t[1]) or 1.0
        t = (t[0] / lt, t[1] / lt, 0.0)
    s = cross(n, t)
    return dot(p, t), dot(p, s)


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
    S = ctx["S"]
    if kind == "building":
        return building(o, ctx, S)
    if kind == "shop":
        return shop_row(o, ctx, S)
    if kind == "spire":
        tower = ctx["by_id"][o["tower"]]
        fr = Frame(tower["quad_world"])
        top = tower["eave"] + 0.45
        r = min(fr.lu, fr.lw) / 2 * 1.0
        # a tall octagonal spire (eight slate faces), the foot a little wider than the tower's roof, so the tower reads with a spire and not a cone
        return {"roof": cylinder(fr.centre[0], fr.centre[1], top, top + o["height"], r * 1.08, 0.0, 8)}, [S.roof("slate", o["roof_srgb"], rough=0.55)]
    if kind == "stack":
        bx, by = o["base_world"]
        h = o["height"]
        # the chimney only: the plume is cosmetic dressing and is built by line_props (an untagged actor), so the register object is the chimney's own shape
        return {"wall": cylinder(bx, by, 0.0, h, o["diameter"] / 2 + 0.15, o["diameter"] / 2 - 0.1, 10)}, [mat(o["srgb"])]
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
            mats.append(ctx["S"].ground("grass", (98, 94, 52)))
        return slots, mats
    if kind == "person":
        bx, by = o["base_world"]
        body = cylinder(bx, by, 0.0, 1.5, 0.34, 0.3, 8) + blob(bx, by, 1.62, 0.13, 0.13, 0.15, 6, 4)
        return {"body": body}, [mat(o["srgb"])]
    if kind == "vehicle":
        return vehicle(o, mat)
    if kind == "avenue_part":
        return avenue_part(o, mat, ctx)
    if kind == "rail":
        return rail_bank(o, mat, ctx)
    if kind == "mass":
        return mass(o, mat, ctx)
    if kind == "canopy_group":
        return canopy_group(o, mat, ctx)
    if kind == "ground":
        return ground_poly(o, mat, ctx)
    raise RuntimeError(f"no builder for kind {kind} (object {oid})")


# --------------------------------------------------------------------------------------------------------------------
# Building form (#731): walls with real openings. An opening is a recess: a dark back face 0.28 m behind the wall plane and four reveals, so the
# wall's own light and shadow draw the window at this camera (distance-read.md: 1 m and larger openings are geometry, not texture).

OPEN_DEPTH = 0.28


def panel_quads(P0, d, out, L, z0, z1, openings):
    """The wall plane of one side as quads with holes. P0 start point (x, y), d unit direction along the side, out unit outward normal, L length,
    z0..z1 height range, openings [(s0, s1, oz0, oz1)]. Returns (wall quads at the plane, [back quad, reveals] per opening as a flat list)."""
    def pt(s, z, dep=0.0):
        return (P0[0] + d[0] * s - out[0] * dep, P0[1] + d[1] * s - out[1] * dep, z)
    zs = sorted({z0, z1} | {o[2] for o in openings} | {o[3] for o in openings})
    wall = []
    for za, zb in zip(zs, zs[1:]):
        if zb - za < 1e-4:
            continue
        cover = sorted((o for o in openings if o[2] <= za + 1e-6 and o[3] >= zb - 1e-6), key=lambda o: o[0])
        pos = 0.0
        for o in cover:
            if o[0] > pos + 1e-4:
                wall.append([pt(pos, za), pt(o[0], za), pt(o[0], zb), pt(pos, zb)])
            pos = max(pos, o[1])
        if pos < L - 1e-4:
            wall.append([pt(pos, za), pt(L, za), pt(L, zb), pt(pos, zb)])
    holes = []
    for s0, s1, oz0, oz1 in openings:
        holes.append([pt(s0, oz0, OPEN_DEPTH), pt(s1, oz0, OPEN_DEPTH), pt(s1, oz1, OPEN_DEPTH), pt(s0, oz1, OPEN_DEPTH)])          # the back of the recess
        holes.append([pt(s0, oz0), pt(s0, oz0, OPEN_DEPTH), pt(s0, oz1, OPEN_DEPTH), pt(s0, oz1)])                                      # left reveal
        holes.append([pt(s1, oz0), pt(s1, oz0, OPEN_DEPTH), pt(s1, oz1, OPEN_DEPTH), pt(s1, oz1)])                                      # right
        holes.append([pt(s0, oz1), pt(s1, oz1), pt(s1, oz1, OPEN_DEPTH), pt(s0, oz1, OPEN_DEPTH)])                                      # lintel soffit
        holes.append([pt(s0, oz0), pt(s1, oz0), pt(s1, oz0, OPEN_DEPTH), pt(s0, oz0, OPEN_DEPTH)])                                      # sill
    return wall, holes


def sides_of(fr):
    """The four sides of an oriented rectangle: (P0, d, out, L, name) with name 'u+', 'w+', 'u-', 'w-' for the side on that end of the frame."""
    hu, hw = fr.lu / 2, fr.lw / 2
    cs = [fr.p(-hu, -hw, 0), fr.p(hu, -hw, 0), fr.p(hu, hw, 0), fr.p(-hu, hw, 0)]
    names = ["w-", "u+", "w+", "u-"]
    out = []
    for k in range(4):
        a, b = cs[k], cs[(k + 1) % 4]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        o = (mid[0] - fr.centre[0], mid[1] - fr.centre[1])
        ol = math.hypot(*o)
        out.append(((a[0], a[1]), d, (o[0] / ol, o[1] / ol), L, names[k]))
    return out


def window_rows(L, eave, floors, rng, door_bay=None, w=1.05, h=1.45, sill=0.95, pitch=3.1):
    """Openings [(s0, s1, z0, z1)] of a wall: floors rows of windows on a regular bay grid; `door_bay` (an index) makes the ground-floor bay a door."""
    n = max(0, int(round((L - 1.4) / pitch)))
    fh = eave / floors
    ops = []
    for i in range(floors):
        for j in range(n):
            c = (j + 0.5) * L / n
            if i == 0 and door_bay is not None and j == door_bay:
                ops.append((c - 0.55, c + 0.55, 0.0, 2.15))
            else:
                z0 = i * fh + sill + (0.08 if i == 0 else 0.0)
                ops.append((c - w / 2, c + w / 2, z0, z0 + h))
    return ops


DARK_ROOM, SKY_GLASS = (62, 66, 72), (116, 126, 138)       # lit values of a window pane in the target: a mid grey-blue, never black (mid p5 of the target is 0.03)


def box_walls(fr, z0, z1, rng, ops_for, sky_share=0.28):
    """The four walls of a box with openings: ops_for(name, L, out) -> [(s0, s1, oz0, oz1)] per side. Returns slots wall, open_a (dark rooms),
    open_b (sky in the glass; `sky_share` of the openings)."""
    slots = {"wall": [], "open_a": [], "open_b": []}
    for P0, d, out, L, name in sides_of(fr):
        ops = ops_for(name, L, out)
        wall, holes = panel_quads(P0, d, out, L, z0, z1, ops)
        slots["wall"] += wall
        for k in range(0, len(holes), 5):
            slots["open_b" if rng.random() < sky_share else "open_a"] += holes[k:k + 5]
    return slots


def string_courses(fr, eave, floors):
    """A pale band 0.24 m tall standing 6 cm off the wall at each floor line (not at the ground or the eave)."""
    out = []
    fh = eave / floors
    for P0, d, o, L, _n in sides_of(fr):
        for i in range(1, floors):
            out += wall_strip_quad(P0, d, o, L, i * fh - 0.12, i * fh + 0.12, 0.06)
    return out


def wall_strip_quad(P0, d, out, L, z0, z1, proud):
    """A thin band standing `proud` m off a wall (a string course): front face and top and bottom returns."""
    a = (P0[0] + out[0] * proud, P0[1] + out[1] * proud)
    b = (P0[0] + d[0] * L + out[0] * proud, P0[1] + d[1] * L + out[1] * proud)
    p0 = (P0[0], P0[1])
    p1 = (P0[0] + d[0] * L, P0[1] + d[1] * L)
    return [[(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
            [(p0[0], p0[1], z1), (p1[0], p1[1], z1), (b[0], b[1], z1), (a[0], a[1], z1)]]


def split_gable(faces):
    """A roof's faces into (pitched faces, vertical gable ends): the ends are wall, not roof."""
    roof, ends = [], []
    for f in faces:
        n = newell(f)
        ln = math.sqrt(dot(n, n)) or 1.0
        (ends if abs(n[2]) / ln < 0.2 else roof).append(f)
    return roof, ends


def lighter(rgb, k=1.12):
    return tuple(min(255, int(c * k)) for c in rgb)


def finish_slots(slots, mats_for, ctx):
    """Drop the empty slots and return (slots, materials) in the same order. `mats_for` maps slot name -> material."""
    names = [k for k, v in slots.items() if v]
    return {k: slots[k] for k in names}, [mats_for[k] for k in names]


def building(o, ctx, S):
    oid, fr = o["id"], Frame(o["quad_world"])
    eave, ridge = o["eave"], o["ridge"]
    rng = rng_for(oid)
    flat = lambda srgb: material_for(ctx["parent"], albedo(srgb))
    m = {"wall": S.wall(o["wall"], o["wall_srgb"]), "roof": S.roof(o["roof_material"], o["roof_srgb"], lift=0.8 if oid == "church_nave" else 1.0), "open_a": flat(DARK_ROOM), "open_b": flat(SKY_GLASS),
         "band": S.wall(o["wall"], o["wall_srgb"], 1.15), "chimney": S.wall("brick", (150, 88, 66))}
    if oid == "church_tower":
        return church_tower(o, ctx, S, fr, rng, m)
    if oid == "church_nave":
        return church_nave(o, ctx, S, fr, rng, m)
    if o["roof"] == "flat" and o["storeys"] >= 3:
        # a block of flats seen from far: plain box, the window banding is the facade texture
        slots = {"wall": box_faces(fr, fr.lu / 2, fr.lw / 2, 0.0, eave), "roof": roof_faces(fr, "flat", eave, ridge)}
        m["wall"] = S.facade(o["wall_srgb"])
        return finish_slots(slots, m, ctx)
    floors = max(1, int(round(eave / 3.0))) if eave >= 4.2 else 1
    if oid.startswith("hall"):
        pitch = 9.0

        def ops(name, L, out):
            n = max(1, int(round(L / pitch)))
            res = []
            for j in range(n):          # tall sliding doors at the foot, a row of high windows under the eave
                c = (j + 0.5) * L / n
                res.append((c - 1.5, c + 1.5, 0.0, 3.3))
                res.append((c - 3.0, c - 1.9, eave - 1.7, eave - 0.6))
                res.append((c + 1.9, c + 3.0, eave - 1.7, eave - 0.6))
            return res if out[1] < 0.4 or name in ("u-", "w-") else []
        slots = box_walls(fr, 0.0, eave, rng, ops, 0.2)
    elif eave < 3.8:
        def ops(name, L, out):      # a shed: one door on the side that faces the camera
            return [(L / 2 - 0.5, L / 2 + 0.5, 0.0, min(1.95, eave - 0.25))] if out[1] < -0.3 and L > 1.8 else []
        slots = box_walls(fr, 0.0, eave, rng, ops, 0.0)
    else:
        long_axis = "w" if fr.lu >= fr.lw else "u"

        def ops(name, L, out):
            n_bays = max(0, int(round((L - 1.4) / 3.1)))
            door = n_bays // 2 if (name[0] == long_axis and out[1] < -0.2 and n_bays > 0) else None
            return window_rows(L, eave, floors, rng, door_bay=door)
        slots = box_walls(fr, 0.0, eave, rng, ops)
        slots["band"] = string_courses(fr, eave, floors)
    roof, ends = split_gable(roof_faces(fr, o["roof"], eave, ridge, along=o.get("ridge_along", "long")))
    slots["wall"] += ends
    slots["roof"] = roof
    if o["roof"] in ("hip", "gable") and o["storeys"] >= 2:
        slots["chimney"] = chimney_faces(fr, eave, ridge, o.get("ridge_along", "long"), rng)
    return finish_slots(slots, m, ctx)


def church_nave(o, ctx, S, fr, rng, m):
    eave, ridge = o["eave"], o["ridge"]

    def ops(name, L, out):
        if name == "w-":            # the facade: portal and a round window above it (the facade is the short side, and has the steps)
            return [(L / 2 - 1.2, L / 2 + 1.2, 0.0, 3.9), (L / 2 - 0.85, L / 2 + 0.85, 6.3, 8.0)]
        if name == "w+":
            return []
        n = max(1, int(round((L - 3.0) / 4.3)))
        return [((j + 0.5) * L / n - 0.6, (j + 0.5) * L / n + 0.6, 2.7, 6.9) for j in range(n)]       # tall lancet windows, one per bay
    slots = box_walls(fr, 0.0, eave, rng, ops, 0.4)
    roof, ends = split_gable(roof_faces(fr, "gable", eave, ridge, 0.4, o.get("ridge_along", "long")))
    slots["wall"] += ends + steps_faces(fr)
    slots["roof"] = roof
    m["roof"] = S.roof("slate", o["roof_srgb"], rough=0.55, lift=0.7)       # the sampled slope is lit more than the horizontal ground the calibration assumes
    return finish_slots(slots, m, ctx)


def church_tower(o, ctx, S, fr, rng, m):
    eave = o["eave"]
    z_foot = ctx["by_id"]["church_nave"]["eave"] - 1.0

    def ops(name, L, out):
        # belfry: two tall louvred openings per side near the top, a small window below them, and a clock-sized dark disc (a square) in the middle
        belfry = [(L * 0.28 - 0.6, L * 0.28 + 0.6, eave - 5.6, eave - 1.9), (L * 0.72 - 0.6, L * 0.72 + 0.6, eave - 5.6, eave - 1.9)]
        return belfry + [(L / 2 - 0.4, L / 2 + 0.4, z_foot + 3.0, z_foot + 4.3)]
    slots = box_walls(fr, z_foot, eave, rng, ops, 0.5)
    slots["roof"] = roof_faces(fr, "flat", eave, o["ridge"])
    slots["band"] = []
    for P0, d, out, L, _n in sides_of(fr):
        slots["band"] += wall_strip_quad(P0, d, out, L, eave - 0.9, eave - 0.6, 0.1)
    m["roof"] = S.roof("slate", o["roof_srgb"], rough=0.55)
    return finish_slots(slots, m, ctx)


def shop_row(o, ctx, S):
    """A shopfront run (#731): bays of 7-11 m along the frontage, each its own height, colour and low pitched roof, dark shopfront openings on the
    ground floor under a fascia band, upper windows where the bay is two storeys. The row faces the square."""
    f0, f1 = o["front"]
    d = (f1[0] - f0[0], f1[1] - f0[1])
    length = math.hypot(*d)
    u = (d[0] / length, d[1] / length)
    n = (-u[1], u[0])
    if n[1] < 0:
        n = (-n[0], -n[1])
    depth = o["depth"]
    rng = rng_for(o["id"])
    flat = lambda srgb: material_for(ctx["parent"], albedo(srgb))
    bays = max(1, int(round(length / 9.5)))
    slots, mats = {"open_a": [], "open_b": [], "band": [], "roof": []}, {"open_a": flat(DARK_ROOM), "open_b": flat(SKY_GLASS), "roof": S.roof("zinc", o["roof_srgb"])}
    mats["band"] = S.wall("plaster", lighter(o["wall_srgb"], 0.85))
    for k in range(bays):
        a, b = k / bays, (k + 1) / bays
        p0 = (f0[0] + d[0] * a, f0[1] + d[1] * a)
        p1 = (f0[0] + d[0] * b, f0[1] + d[1] * b)
        h = o["height"] + rng.uniform(-0.7, 0.9)
        quad = [p0, p1, (p1[0] + n[0] * depth, p1[1] + n[1] * depth), (p0[0] + n[0] * depth, p0[1] + n[1] * depth)]
        fr = Frame(quad)
        base = rng.choice([(206, 188, 156), (186, 182, 172), (198, 176, 136), (190, 180, 150), (176, 160, 136), (170, 150, 122)])
        tint = [min(255, int(c * rng.uniform(0.9, 1.08))) for c in base]
        key = f"wall_{k}"
        mats[key] = S.wall("plaster", tint)

        def ops(name, L, out, h=h):
            if out[0] * n[0] + out[1] * n[1] > -0.5:        # only the frontage, the side that faces the square (away from the depth direction n)
                return []
            res = [(0.7, L - 0.7, 0.35, 2.85)]                               # the shopfront: one wide dark opening
            if h > 5.2:
                for j in range(max(1, int(L // 2.8))):
                    c = (j + 0.5) * L / max(1, int(L // 2.8))
                    res.append((c - 0.55, c + 0.55, 3.6, 5.0))
            return res
        w = box_walls(fr, 0.0, h, rng, ops, 0.3)
        slots[key] = w["wall"]
        slots["open_a"] += w["open_a"]
        slots["open_b"] += w["open_b"]
        for P0, dd, out, L, name in sides_of(fr):
            if out[0] * n[0] + out[1] * n[1] < -0.5:
                slots["band"] += wall_strip_quad(P0, dd, out, L, 2.95, 3.55, 0.18)
        roof, ends = split_gable(roof_faces(fr, "gable", h, h + 1.5, 0.3, "long" if fr.lu >= fr.lw else "short"))
        slots[key] += ends
        slots["roof"] += roof
    return finish_slots(slots, mats, ctx)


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


def avenue_part(o, mat, ctx):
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
    S = ctx["S"]
    top = {"asphalt": lambda: S.ground("asphalt", CAL["asphalt"]), "walk": lambda: S.ground("walk", CAL["walk"]), "tram": lambda: S.ground("grass", CAL["tram"], vary=0.3)}[material]()
    mats = [top, S.ground("walk", CAL["kerb"])]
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


def rail_bank(o, mat, ctx):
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
    return {"bank": faces}, [ctx["S"].ground("ballast", CAL["ballast"])]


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
    S = ctx["S"]
    mats = [S.ground("cobble", CAL["cobble"], rough=0.8, vary=0.26) if material == "cobble" else mat(CAL[{"garden": "grass"}.get(material, material)])]
    if material == "cobble":
        # a kerb band round the square: a raised pale strip 0.45 m wide and 0.15 m proud of the setts, with its face
        cx = sum(p[0] for p in xy) / len(xy)
        cy = sum(p[1] for p in xy) / len(xy)
        top, side = [], []
        for i in range(len(xy)):
            a, b = xy[i], xy[(i + 1) % len(xy)]
            ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            nx, ny = -(b[1] - a[1]) / ln, (b[0] - a[0]) / ln
            if nx * (cx - a[0]) + ny * (cy - a[1]) < 0:
                nx, ny = -nx, -ny
            q = [(a[0], a[1], z + 0.15), (b[0], b[1], z + 0.15), (b[0] + nx * 0.45, b[1] + ny * 0.45, z + 0.15), (a[0] + nx * 0.45, a[1] + ny * 0.45, z + 0.15)]
            if newell(q)[2] < 0:
                q.reverse()
            top.append(q)
            side.append([(a[0], a[1], z), (b[0], b[1], z), (b[0], b[1], z + 0.15), (a[0], a[1], z + 0.15)])
        slots["kerb"] = top
        slots["kerb_face"] = side
        mats += [S.ground("walk", CAL["kerb"]), S.ground("walk", CAL["kerb"], rough=0.9)]
    if o["id"] == "zebra":
        # the crossing: asphalt under ten white bars across the carriageways (the registered quad's long sides are the bars' direction)
        mats = [S.ground("asphalt", CAL["asphalt"])]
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
    for g, top, w_px in columns(o, cam, rng, (14, 30), (-10, 0)):
        dist = math.dist((g[0], g[1]), (cam.CAMERA["x"], cam.CAMERA["y"]))
        width = max(8.0, w_px * dist / cam.f)
        h = max(3.0, min(60.0, height_for_v(cam, g[0], g[1], top)))
        width = max(width, h * 1.5)       # a treeline is broad lobes, not spikes
        faces += blob(g[0], g[1] + width * 0.3, 0.0, width * 0.7, width * 0.5, h, 8, 4)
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
                if rng.random() < 0.6:
                    ang = math.radians(rng.choice([-6, 84, -6, 84, 14, 104]))
                    u = (math.cos(ang), math.sin(ang))
                    w = (-u[1], u[0])
                    lu, lw = rng.uniform(6.5, 9.5), rng.uniform(5.0, 6.5)
                    quad = [(px - u[0] * lu / 2 - w[0] * lw / 2, py - u[1] * lu / 2 - w[1] * lw / 2), (px + u[0] * lu / 2 - w[0] * lw / 2, py + u[1] * lu / 2 - w[1] * lw / 2),
                            (px + u[0] * lu / 2 + w[0] * lw / 2, py + u[1] * lu / 2 + w[1] * lw / 2), (px - u[0] * lu / 2 + w[0] * lw / 2, py - u[1] * lu / 2 + w[1] * lw / 2)]
                    fr = Frame(quad)
                    walls += box_faces(fr, fr.lu / 2, fr.lw / 2, 0.0, height * 0.6)
                    colour = rng.choice([(150, 84, 62), (158, 90, 66), (128, 70, 52), (140, 96, 70), (120, 66, 50), (118, 106, 98), (102, 92, 88)])
                    roofs.setdefault(colour, []).extend(roof_faces(fr, "gable", height * 0.6, height, 0.2))
                    n += 1
                else:
                    trees += crown_faces(rng, px, py, 2.0, rng.uniform(8, 13), rng.uniform(6, 10), 4, 0.7)
            y += spacing
        x += spacing
    if n == 0:
        px, py = sum(xs) / len(xs), sum(ys) / len(ys)
        fr = Frame([(px - 5, py - 3.5), (px + 5, py - 3.5), (px + 5, py + 3.5), (px - 5, py + 3.5)])
        walls += box_faces(fr, 5, 3.5, 0.0, height * 0.6)
        roofs.setdefault((150, 84, 62), []).extend(roof_faces(fr, "gable", height * 0.6, height, 0.2))
    return walls, roofs, trees


def scatter_houses(o, mat, ctx, spacing=17.0, cap=1500):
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


def poly_area(xy):
    return sum(xy[i][0] * xy[(i + 1) % len(xy)][1] - xy[(i + 1) % len(xy)][0] * xy[i][1] for i in range(len(xy))) / 2.0


def scatter_points(rng, xy, n, spacing, keep_out):
    """n points inside a polygon, out of the keep-out polygons: in clumps (about half of them gather round a few centres) with a minimum gap of a
    third of the spacing, so a group has thickets and clearings and no rows."""
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    centres = []
    for _ in range(200):
        c = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        if inside_poly(c, xy):
            centres.append(c)
        if len(centres) >= max(2, n // 7):
            break
    pts = []
    for _ in range(n * 12):
        if len(pts) >= n:
            break
        if centres and rng.random() < 0.55:
            c = rng.choice(centres)
            p = (rng.gauss(c[0], spacing * 1.5), rng.gauss(c[1], spacing * 1.5))
        else:
            p = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        if not inside_poly(p, xy) or any(inside_poly(p, k) for k in keep_out):
            continue
        if any(math.hypot(p[0] - q[0], p[1] - q[1]) < spacing * 0.34 for q in pts):
            continue
        pts.append(p)
    return pts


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
    p_fill = o.get("density", 0.7) * (1.1 if scrub else 0.6)
    n_target = min(cap, int(abs(poly_area(xy)) / (spacing * spacing) * p_fill))
    for px, py in scatter_points(rng, xy, n_target, spacing, keep_out):
        if scrub:
            h, w = rng.uniform(1.6, 3.6), rng.uniform(2.4, 4.2)
            if rng.random() < 0.15:
                h, w = rng.uniform(5.5, 8.5), rng.uniform(4.0, 6.0)
        elif o["tone"] == "far":
            h, w = rng.uniform(9, 14), rng.uniform(18, 30)
        elif o["tone"] == "ochre":
            h, w = rng.uniform(4.5, 7.5), rng.uniform(3.5, 6.0)
        else:
            h, w = rng.lognormvariate(math.log(8.5), 0.3), rng.lognormvariate(math.log(7.0), 0.3)       # a size spread, not one tree repeated
        tone = pal[rng.randrange(len(pal))]
        f = by_tone.setdefault(tone, [])
        if h > 7.5 and not far and rng.random() < 0.18:
            f += conifer_faces(px, py, 0.4, h * 1.1, w * 0.7)
        else:
            f += crown_faces(rng, px, py, h * 0.3 if not far else 0.0, h, w, 4, 0.7)
            if not far:
                f += cylinder(px, py, 0.0, h * 0.4, 0.12 + 0.02 * w, 0.08, 5)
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
        return scatter_houses(o, mat, ctx)
    cam = ctx["cam"]
    faces_w = []
    fwd = (-math.sin(math.radians(cam.CAMERA["yaw_toward_minus_x"])), math.cos(math.radians(cam.CAMERA["yaw_toward_minus_x"])))
    right = (fwd[1], -fwd[0])
    for g, top, w_px in columns(o, cam, rng, (26, 78), (3, 12)):
        width = w_px * 0.92 * math.dist((g[0], g[1]), (cam.CAMERA["x"], cam.CAMERA["y"])) / cam.f
        depth = 16.0
        rear = (g[0] + fwd[0] * depth, g[1] + fwd[1] * depth)
        h = max(6.0, min(60.0, height_for_v(cam, rear[0], rear[1], top) * rng.uniform(0.82, 1.02)))
        quad = [(g[0] - right[0] * width / 2, g[1] - right[1] * width / 2), (g[0] + right[0] * width / 2, g[1] + right[1] * width / 2),
                (rear[0] + right[0] * width / 2, rear[1] + right[1] * width / 2), (rear[0] - right[0] * width / 2, rear[1] - right[1] * width / 2)]
        fr = Frame(quad)
        faces_w += box_faces(fr, fr.lu / 2, fr.lw / 2, 0.0, h)
    return {"wall": faces_w}, [ctx["S"].facade(o["srgb"])]


# --------------------------------------------------------------------------------------------------------------------
# Linear props, the rail line, the yard (#731): simple self-built pieces (rule #720), placed from the plan's lines. Not register objects: no tag,
# so the id capture hides them (the match report scores the register, not the dressing).


def seg_box(a, b, width, z0, z1):
    """A box along the segment a-b (x, y), `width` m wide, from z0 to z1."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2, dx / ln * width / 2
    quad = [(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)]
    fr = Frame(quad)
    return box_faces(fr, fr.lu / 2, fr.lw / 2, z0, z1)


def polyline_at(pts, step):
    """Points every `step` metres along a polyline, each with the unit tangent."""
    out = []
    to_next = 0.0
    for a, b in zip(pts, pts[1:]):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        if ln < 1e-6:
            continue
        t = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
        d = to_next
        while d <= ln:
            out.append(((a[0] + t[0] * d, a[1] + t[1] * d), t))
            d += step
        to_next = d - ln
    return out


def offset_line(pts, d):
    out = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        t = (b[0] - a[0], b[1] - a[1])
        ln = math.hypot(*t) or 1.0
        out.append((p[0] - t[1] / ln * d, p[1] + t[0] / ln * d))
    return out


def decimate(pts, step):
    """Polyline points about `step` m apart (the avenue's own sections are 3 m)."""
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= step:
            out.append(p)
    return out


def wire_faces(a, b, z, sag, width=0.1):
    """A catenary-ish wire between two points at height z: 4 straight pieces, the middle lower by `sag` (a ribbon `width` m wide)."""
    faces = []
    prev = None
    for k in range(5):
        t = k / 4.0
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z - sag * 4 * t * (1 - t))
        if prev is not None:
            q = [(prev[0], prev[1], prev[2]), (p[0], p[1], p[2]), (p[0], p[1], p[2] + width), (prev[0], prev[1], prev[2] + width)]
            faces.append(q)
        prev = p
    return faces


def line_props(ctx, plan_objects):
    """Returns [(name, slots, materials)]: tram poles and wires, street lamps, square lamps and benches, fences, the rail and sleepers, yard stacks."""
    by = ctx["by_id"]
    cam = ctx["cam"]
    flat = lambda srgb: material_for(ctx["parent"], albedo(srgb))
    out = []
    tram = by["avenue_tram"]["world"]
    n = len(tram) // 2
    mid = [((tram[i][0] + tram[2 * n - 1 - i][0]) / 2, (tram[i][1] + tram[2 * n - 1 - i][1]) / 2) for i in range(n)]
    mid = [p for p in mid if -45 <= p[1] <= 1100]
    # tram poles on both sides of the reservation, every 34 m, 8.5 m high, a cross-arm; two contact wires over the two tracks; far poles are thicker so they read
    poles, arms, wires = [], [], []
    spans = polyline_at(mid, 34.0)
    left_pts, right_pts = [], []
    for (p, t) in spans:
        w = (-t[1], t[0])
        for side in (-1, 1):
            c = (p[0] + w[0] * 3.9 * side, p[1] + w[1] * 3.9 * side)
            dist = math.dist(c, (cam.CAMERA["x"], cam.CAMERA["y"]))
            r = 0.1 + dist * 0.0002
            poles += cylinder(c[0], c[1], 0.0, 8.5, r, r * 0.8, 5)
            arms += seg_box((c[0], c[1]), (c[0] - w[0] * 3.1 * side, c[1] - w[1] * 3.1 * side), 0.08 + dist * 0.0002, 7.9, 8.05)
        for off in (-2.0, 2.0):
            (left_pts if off < 0 else right_pts).append((p[0] + w[0] * off, p[1] + w[1] * off))
    for pts in (left_pts, right_pts):
        for a, b in zip(pts, pts[1:]):
            wires += wire_faces(a, b, 6.2, 0.45, 0.04 + math.dist(a, (cam.CAMERA["x"], cam.CAMERA["y"])) * 0.00012)
    out.append(("prop_tram_line", {"poles": poles, "arms": arms, "wires": wires}, [flat((70, 66, 62)), flat((60, 58, 56)), flat((38, 36, 36))]))
    # street lamps on the outer edge of both walks, every 42 m, offset half a span from the tram poles, 7 m with a short arm over the carriageway
    lamps, heads = [], []
    for key, side in (("avenue_walk_l", -1), ("avenue_walk_r", 1)):
        pts = by[key]["world"]
        m = len(pts) // 2
        edge = (pts[:m] if side < 0 else pts[m:][::-1])
        edge = [p for p in edge if -45 <= p[1] <= 700]
        for (p, t) in polyline_at(edge, 42.0):
            w = (-t[1], t[0])
            q = (p[0] + w[0] * 0.6 * side, p[1] + w[1] * 0.6 * side)
            lamps += cylinder(q[0], q[1], 0.0, 7.0, 0.1, 0.07, 5)
            e = (q[0] - w[0] * 1.6 * side, q[1] - w[1] * 1.6 * side)
            heads += seg_box((q[0], q[1]), e, 0.12, 6.9, 7.0) + seg_box((e[0] - 0.4 * t[0], e[1] - 0.4 * t[1]), (e[0] + 0.4 * t[0], e[1] + 0.4 * t[1]), 0.3, 6.8, 6.95)
    out.append(("prop_street_lamps", {"poles": lamps, "heads": heads}, [flat((58, 56, 54)), flat((200, 196, 170))]))
    # the square: six lamps (bases read off the target, back-projected), benches beside the tree islands
    sq_lamps, sq_heads = [], []
    for u, v in ((900, 584), (1165, 580), (1048, 526), (1307, 482), (1180, 421), (914, 446)):
        g = cam.to_ground(u, v, 0.0)
        sq_lamps += cylinder(g[0], g[1], 0.0, 4.4, 0.09, 0.06, 5)
        sq_heads += blob(g[0], g[1], 4.7, 0.42, 0.42, 0.35, 6, 3)
    benches = []
    for oid, o in by.items():
        if oid.startswith("t_sq_"):
            bx, by_ = o["base_world"]
            for dx, dy in ((-3.0, 0.0), (3.0, 0.4)):
                benches += seg_box((bx + dx - 0.9, by_ + dy), (bx + dx + 0.9, by_ + dy), 0.5, 0.0, 0.5)
    out.append(("prop_square_furniture", {"lamps": sq_lamps, "heads": sq_heads, "benches": benches}, [flat((50, 48, 46)), flat((220, 210, 180)), flat((96, 66, 40))]))
    # fences: concrete panels 2.2 m along the yard's street side (a polyline read off the target), timber fences round the garden plots
    conc = []
    px = [(30, 570), (120, 532), (200, 498), (320, 432)]
    gp = [cam.to_ground(u, v, 0.0)[:2] for u, v in px]
    for a, b in zip(gp, gp[1:]):
        conc += seg_box(a, b, 0.12, 0.0, 2.2)
    for (p, t) in polyline_at(gp, 2.5):
        conc += seg_box((p[0] - t[0] * 0.15, p[1] - t[1] * 0.15), (p[0] + t[0] * 0.15, p[1] + t[1] * 0.15), 0.3, 0.0, 2.35)
    timber = []
    for oid in ("garden_beds_r",):
        poly = [(q[0], q[1]) for q in by[oid]["world"]]
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            if math.hypot(b[0] - a[0], b[1] - a[1]) < 3.0:
                continue
            timber += seg_box(a, b, 0.06, 0.0, 1.35)
    out.append(("prop_fences", {"concrete": conc, "timber": timber}, [flat((158, 154, 146)), flat((128, 100, 70))]))
    # the chimney's plume, drifting to the left of the picture as in the target: grey blobs growing with height
    stack = by["stack"]
    sx, sy = stack["base_world"]
    plume = []
    for k in range(4):
        plume += blob(sx - 2.2 * (k + 1), sy + 0.4 * k, stack["height"] + 1.2 + 1.3 * k, 0.9 + 0.5 * k, 0.9 + 0.5 * k, 0.8 + 0.4 * k, 7, 4)
    out.append(("prop_plume", {"plume": plume}, [flat((150, 148, 146))]))
    # the rail: two rails (1.435 m gauge, 0.14 m) and sleepers every 1.5 m along the ballast's centre line
    centre = by["rail_line"]["centre"]
    rails, sleepers = [], []
    for off in (-0.72, 0.72):
        line = offset_line(centre, off)
        for a, b in zip(line, line[1:]):
            rails += seg_box(a, b, 0.14, 0.58, 0.72)
    for (p, t) in polyline_at(centre, 1.5):
        w = (-t[1], t[0])
        sleepers += seg_box((p[0] - w[0] * 1.3, p[1] - w[1] * 1.3), (p[0] + w[0] * 1.3, p[1] + w[1] * 1.3), 0.26, 0.58, 0.66)
    out.append(("prop_rail", {"rails": rails, "sleepers": sleepers}, [flat((66, 60, 58)), flat((82, 68, 56))]))
    # the yard's stacks: pallets, crates and a few containers scattered over the yard polygon, out of the buildings' footprints and the shed row
    yard = [(q[0], q[1]) for q in by["yard"]["world"]]
    keep = [[(q[0], q[1]) for q in o["quad_world"]] for o in by.values() if o["kind"] == "building" and o["tier"] != "far"]
    rng = rng_for("yard_stacks")
    crates, pallets, boxes = [], [], []
    xs, ys = [q[0] for q in yard], [q[1] for q in yard]
    tries = 0
    placed = 0
    while placed < 46 and tries < 2000:
        tries += 1
        x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
        if not inside_poly((x, y), yard) or any(inside_poly((x + dx, y + dy), k) for k in keep for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3))):
            continue
        ang = math.radians(rng.choice([-8, 82, 12, 100]))
        u = (math.cos(ang), math.sin(ang))
        w_ = (-u[1], u[0])
        kind = rng.random()
        if kind < 0.2:
            lu, lw, h = 6.0, 2.4, 2.6
            target = boxes
        elif kind < 0.6:
            lu, lw, h = rng.uniform(1.2, 2.4), 1.2, rng.uniform(0.8, 1.7)
            target = pallets
        else:
            lu, lw, h = rng.uniform(1.0, 1.8), rng.uniform(1.0, 1.4), rng.uniform(0.7, 1.4)
            target = crates
        quad = [(x - u[0] * lu / 2 - w_[0] * lw / 2, y - u[1] * lu / 2 - w_[1] * lw / 2), (x + u[0] * lu / 2 - w_[0] * lw / 2, y + u[1] * lu / 2 - w_[1] * lw / 2),
                (x + u[0] * lu / 2 + w_[0] * lw / 2, y + u[1] * lu / 2 + w_[1] * lw / 2), (x - u[0] * lu / 2 + w_[0] * lw / 2, y - u[1] * lu / 2 + w_[1] * lw / 2)]
        fr = Frame(quad)
        target += box_faces(fr, fr.lu / 2, fr.lw / 2, 0.05, 0.05 + h)
        placed += 1
    out.append(("prop_yard", {"pallets": pallets, "crates": crates, "containers": boxes}, [flat((172, 156, 128)), flat((132, 116, 98)), flat((112, 70, 52))]))
    return out


# --------------------------------------------------------------------------------------------------------------------


def main():
    plan = json.load(open(PLAN, encoding="utf-8"))
    objects = plan["objects"]
    ids = [o["id"] for o in objects]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"[A-Za-z0-9_]+", i) for i in ids) or "ground_base" in ids or any(i.startswith("prop_") for i in ids):
        raise RuntimeError("the plan's ids must be unique names of letters, digits and underscores (they become asset names; ground_base and prop_* are the builder's own)")
    check_materials(objects)
    # Everything that can fail is made before the level is emptied: plan checks, material instances, the meshes and their import.
    parent = build_parent()
    surf = Surf()
    reg = Cam(plan)
    ctx = {"by_id": {o["id"]: o for o in objects}, "cam": reg, "S": surf, "parent": parent}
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
    built = [("ground_base", {"top": flat_polygon([(-6000, -6000), (6000, -6000), (6000, 6000), (-6000, 6000)], 0.0, True)},
              ["top"], [surf.splat(SPLAT_TARGET)], None)]
    for o in objects:
        slots, mats = build_object(o, parent, ctx)
        keep = [i for i, (_k, v) in enumerate(slots.items()) if v]
        names = list(slots.keys())
        if not keep:
            raise RuntimeError(f"object {o['id']} built no faces")
        built.append((o["id"], {names[i]: slots[names[i]] for i in keep}, [names[i] for i in keep], [mats[i] for i in keep], o["id"]))
    for name, slots, mats in line_props(ctx, objects):
        keep = [i for i, (_k, v) in enumerate(slots.items()) if v]
        names = list(slots.keys())
        built.append((name, {names[i]: slots[names[i]] for i in keep}, [names[i] for i in keep], [mats[i] for i in keep], None))
    meshes = import_objs([write_obj(name, slots) for name, slots, _n, _m, _t in built])
    triangles = sum(sm.get_static_mesh_description(0).get_triangle_count() for sm in meshes.values())   # read before the level is touched

    level_rig.open_empty_level(MAP_PATH)
    scene_light.ensure_lights(level_rig.OVERCAST)
    scene_light.apply_preset("lowsun", sun=80000, pitch=-27, yaw=152, ev=14.2, angle=SUN_SOURCE_ANGLE, sky=SKY)
    if os.environ.get("TOWN_EDGE_FILL", "1") != "0":      # TOWN_EDGE_FILL=0 builds the level with the sun and the sky only (the grey-card gate's own reading)
        fill = level_rig.spawn(unreal.DirectionalLight, (0, 0, 50000), (0, FILL["pitch"], FILL["yaw"]))      # after the sun: the rig drives the first directional light
        fill.set_actor_label("TownFill")
        level_rig.setp(fill.get_component_by_class(unreal.DirectionalLightComponent), intensity=FILL["lux"], light_color=level_rig.colour(FILL["colour"]),
                       mobility=unreal.ComponentMobility.MOVABLE, cast_shadows=False, atmosphere_sun_light=False, light_source_angle=3.0)
    count = 0
    # the register's open-ground patches (yard, gardens, the far field) are in the id capture and not in the beauty frame: the splat plane draws them,
    # with soft edges and no polygon outline (Contention.IdCapture shows hidden components for the id frame)
    hidden = {o["id"] for o in objects if o["kind"] == "ground" and o["material"] in ("yard_concrete", "garden", "field")}
    for name, _slots, names, mats, tag in built:
        actor = spawn_mesh(name, meshes[name], names, mats)
        if name in hidden:
            actor.static_mesh_component.set_editor_property("hidden_in_game", True)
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


if os.environ.get("TOWN_EDGE_NO_MAIN") != "1":       # the unit tests (test_town_edge_form.py) import the geometry without an engine
    main()
