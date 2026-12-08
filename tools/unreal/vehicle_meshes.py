"""Slice vehicle models (#360, ADR-0010 Track A): one scripted base mesh per family (MBT, tracked IFV, 8x8 APC, 4x4 light
tactical vehicle), with each faction's details and paint, built in Blender and exported as FBX for
tools/unreal/setup_units.py (CLAUDE.md rule 5: assets made by script, never committed; ADR-0009).

Run with Blender 5.x (headless, a few seconds):
    blender -b -P tools/unreal/vehicle_meshes.py -- --out Saved/Units

Fictional shapes only (ADR-0008): proportions follow the vehicle classes in data/units.csv (reference_class), never a
real design's outline. Faction details (docs/design/factions.md, data/factions.json art.vehicle_paint):
  ADC  flat tan, angular turrets with bustles, low-contrast dark chevrons, small blue ID panels
  EDP  four-tone khaki/olive/brown camouflage (M_Unit's camo, alpha 1), rounded low turrets, explosive-reactive armour
       blocks, slat cages on the hull rear and an improvised top cage on the tank, red hull stripes
Every mesh is +X forward, +Z up, metres, origin on the ground under the hull's centre. Turrets are separate meshes with
their origin on the turret ring; vehicles.json gives each ring's place on the hull (setup_units.py makes it the hull's
"Turret" socket). Colours are baked into vertex colours (sRGB) with alpha 1 = faction camo, like soldier_meshes.py; one
material slot; UVs box-projected in metres.
Outputs: <out>/<unit id>_hull.fbx, <unit id>_turret.fbx, vehicles.json (triangle counts, ring offsets).
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

UNITS = {  # data/units.csv id -> (family, faction); the slice roster (docs/design/slice.md 2.1)
    "adc_mbt": ("mbt", "adc"), "edp_mbt": ("mbt", "edp"),
    "adc_ifv": ("ifv", "adc"), "edp_ifv": ("ifv", "edp"),
    "adc_apc": ("apc", "adc"), "edp_apc": ("apc", "edp"),
    "adc_ltv": ("ltv", "adc"), "edp_ltv": ("ltv", "edp"),
}

STYLE = {
    "adc": dict(paint="#6E6248", camo=False, mark="#2A2A24", id="#2F6FD0", turret="angular", era=False, slat=False),
    "edp": dict(paint="#FFFFFF", camo=True, mark="#C23A2E", id="#C23A2E", turret="round", era=True, slat=True),
}
RUBBER = "#1C1C1A"
TRACK = "#2B2A27"
METAL = "#3A3B38"
GLASS = "#1A2026"


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--units", default=",".join(UNITS))
    return ap.parse_args(argv)


def lin(hexcol: str) -> tuple:
    h = hexcol.lstrip("#")
    s = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in s)


# ---------------------------------------------------------------------------------------------------- building blocks
class Kit:
    """Collects parts for one mesh; each part is an object with a per-corner colour, joined at the end."""

    def __init__(self, style: dict):
        self.style = style
        self.parts = []

    def colour(self, kind: str) -> tuple:
        s = self.style
        if kind == "paint":
            return (*lin(s["paint"]), 1.0 if s["camo"] else 0.0)
        table = {"rubber": RUBBER, "track": TRACK, "metal": METAL, "glass": GLASS, "mark": s["mark"], "id": s["id"]}
        if kind == "dark":  # paint in shadowed places (hatches' rims, grilles): plain dark olive, never camo
            return (*lin("#3E3B2E"), 0.0)
        return (*lin(table[kind]), 0.0)

    def add(self, bm: bmesh.types.BMesh, kind: str, name="part"):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        c = self.colour(kind)
        for i in range(len(attr.data)):
            attr.data[i].color = c
        self.parts.append(ob)
        return ob

    def box(self, size, at, kind="paint", rot=(0.0, 0.0, 0.0), taper=(1.0, 1.0), bevel=0.0):
        """Box of size (x, y, z) centred at `at`; taper scales the top face (x, y) for sloped sides."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            if v.co.z > 0:
                v.co.x *= taper[0]
                v.co.y *= taper[1]
            v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        if bevel:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
        m = Matrix.Translation(at) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") \
            @ Matrix.Rotation(rot[0], 4, "X")
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
        return self.add(bm, kind)

    def cyl(self, r, depth, at, axis="Y", kind="rubber", segs=12, r2=None):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2,
                              depth=depth)
        rot = {"X": Matrix.Rotation(math.radians(90), 4, "Y"), "Y": Matrix.Rotation(math.radians(90), 4, "X"),
               "Z": Matrix.Identity(4)}[axis]
        bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ rot, verts=bm.verts)
        return self.add(bm, kind)

    def prism(self, profile, width, y=0.0, kind="paint"):
        """Side profile [(x, z), ...] (counter-clockwise seen from +Y) extruded across `width`, centred on y."""
        bm = bmesh.new()
        a = [bm.verts.new((x, y - width / 2, z)) for x, z in profile]
        b = [bm.verts.new((x, y + width / 2, z)) for x, z in profile]
        bm.faces.new(a[::-1])
        bm.faces.new(b)
        n = len(profile)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, kind)

    def plan(self, outline, z0, z1, kind="paint", top_scale=1.0):
        """Plan outline [(x, y), ...] extruded from z0 to z1, the top shrunk by top_scale about its centre."""
        bm = bmesh.new()
        cx = sum(p[0] for p in outline) / len(outline)
        cy = sum(p[1] for p in outline) / len(outline)
        lo = [bm.verts.new((x, y, z0)) for x, y in outline]
        hi = [bm.verts.new((cx + (x - cx) * top_scale, cy + (y - cy) * top_scale, z1)) for x, y in outline]
        bm.faces.new(lo[::-1])
        bm.faces.new(hi)
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, kind)

    def dome(self, rx, ry, rz, at, kind="paint", segs=20):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=1.0)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
        for v in bm.verts:
            v.co = Vector((v.co.x * rx + at[0], v.co.y * ry + at[1], v.co.z * rz + at[2]))
        bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if e.is_boundary])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, kind)

    def finish(self, name: str):
        bpy.ops.object.select_all(action="DESELECT")
        for o in self.parts:
            o.select_set(True)
        bpy.context.view_layer.objects.active = self.parts[0]
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = name
        ob.data.materials.clear()
        ob.data.materials.append(bpy.data.materials.get("unit") or bpy.data.materials.new("unit"))
        box_uvs(ob)
        col = ob.data.color_attributes["Col"]
        ob.data.color_attributes.active_color = col
        self.parts = []
        return ob


def box_uvs(ob) -> None:
    """UVs in metres, box-projected along each face's dominant axis (the camo tiles over them in Unreal)."""
    me = ob.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        ax = max(range(3), key=lambda i: abs(poly.normal[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][ax]
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[u], co[v])


# ---------------------------------------------------------------------------------------------------- running gear
def tracks(k: Kit, length, width, track_w, wheels, wheel_r, z_top):
    """Two tracks with road wheels, drive sprocket and idler; skirts over the top run."""
    for s in (-1, 1):
        y = s * (width / 2 - track_w / 2)
        prof = [(-length / 2, wheel_r * 0.9), (-length / 2 + 0.25, 0.05), (length / 2 - 0.25, 0.05),
                (length / 2, wheel_r * 0.9), (length / 2 - 0.2, z_top), (-length / 2 + 0.2, z_top)]
        k.prism(prof, track_w, y, "track")
        span = length - 1.0
        for i in range(wheels):
            x = -span / 2 + span * i / max(wheels - 1, 1)
            k.cyl(wheel_r, track_w + 0.04, (x, y, wheel_r + 0.02), "Y", "rubber", segs=10)


def wheels(k: Kit, xs, width, r, tyre_w=0.42):
    for x in xs:
        for s in (-1, 1):
            y = s * (width / 2 - tyre_w / 2)
            k.cyl(r, tyre_w, (x, y, r), "Y", "rubber", segs=14)
            k.cyl(r * 0.5, tyre_w + 0.02, (x, y, r), "Y", "dark", segs=8)


def slat(k: Kit, x0, x1, z0, z1, width):
    """Bar armour panels standing off the hull sides and rear (EDP)."""
    n = max(2, int((x1 - x0) / 0.22))
    for s in (-1, 1):
        y = s * (width / 2 + 0.25)
        for i in range(n + 1):
            k.box((0.035, 0.035, z1 - z0), (x0 + (x1 - x0) * i / n, y, (z0 + z1) / 2), "dark")
        for z in (z0, z1):
            k.box((x1 - x0, 0.05, 0.05), ((x0 + x1) / 2, y, z), "dark")
    for i in range(int(width / 0.22) + 1):  # rear
        k.box((0.035, 0.035, z1 - z0), (x0 - 0.25, -width / 2 + width * i / int(width / 0.22), (z0 + z1) / 2), "dark")


def stripes(k: Kit, x, z, width, h=0.12, count=1):
    """ID stripes painted round the hull (EDP red bands) or a dark chevron (ADC)."""
    for i in range(count):
        for s in (-1, 1):
            k.box((h, 0.01, 0.5), (x + i * 0.3, s * (width / 2 + 0.005), z), "mark")
        k.box((h, width, 0.01), (x + i * 0.3, 0, z + 0.26), "mark")


def id_panel(k: Kit, x, y, z, size=0.22):
    k.box((size, 0.01, size), (x, y, z), "id")


# ---------------------------------------------------------------------------------------------------- families
def mbt(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W, H = 7.6, 3.6, 1.75
    tracks(hull, L, W, 0.62, 7 if fid == "adc" else 6, 0.36, 1.05)
    body_w = W - 1.24
    # hull: sloped glacis, flat deck, rear plate
    hull.prism([(-L / 2 + 0.1, 0.45), (L / 2 - 0.3, 0.45), (L / 2, 1.05), (L / 2 - 1.5, H), (-L / 2 + 0.1, H)],
               body_w, 0)
    hull.box((L - 0.4, W, 0.06), (0.0, 0, 1.08), "paint")  # sponsons over the tracks
    for s in (-1, 1):  # side skirts
        hull.box((L - 0.8, 0.06, 0.55), (0.1, s * (W / 2 + 0.02), 0.85), "paint")
    hull.box((0.5, 0.8, 0.08), (L / 2 - 1.2, 0.0, H + 0.03), "dark")  # driver's hatch
    hull.box((1.6, 1.8, 0.1), (-L / 2 + 1.1, 0, H + 0.04), "dark")   # engine grille
    for s in (-1, 1):
        hull.box((0.5, 0.5, 0.3), (-L / 2 + 0.4, s * 1.2, H + 0.15), "paint")  # stowage boxes
    ring = (0.25, 0.0, H)
    if fid == "adc":
        # angular wedge turret with a long bustle
        out = [(2.0, 0.0), (1.4, 1.6), (-1.5, 1.7), (-2.6, 1.4), (-2.6, -1.4), (-1.5, -1.7), (1.4, -1.6)]
        tur.plan(out, 0.0, 0.78, "paint", top_scale=0.93)
        tur.box((0.5, 0.45, 0.35), (-0.6, -0.75, 0.95), "paint")    # commander's sight
        tur.box((0.35, 0.3, 0.25), (0.6, 0.75, 0.9), "dark")       # gunner's sight
        tur.box((1.0, 3.0, 0.4), (-2.2, 0, 0.45), "paint")         # bustle rack
        tur.cyl(0.11, 5.3, (2.0 + 2.6, 0, 0.42), "X", "paint", segs=10)  # 120 mm gun
        tur.cyl(0.2, 0.9, (2.0 + 0.4, 0, 0.42), "X", "paint", segs=10)   # mantlet sleeve
        tur.cyl(0.035, 1.0, (-0.6, 0.6, 1.15), "X", "metal", segs=6)     # roof MG
        for s in (-1, 1):
            tur.box((0.6, 0.12, 0.35), (1.1, s * 1.62, 0.5), "paint")    # smoke dischargers
            id_panel(tur, -1.0, s * 1.72, 0.45)
        hull.box((0.45, 0.01, 0.12), (0.3, -(W / 2 + 0.06), 1.0), "mark")  # low-contrast chevron on the skirt
        hull.box((0.45, 0.01, 0.12), (0.3, (W / 2 + 0.06), 1.0), "mark")
    else:
        # low rounded turret, ERA blocks on the front arc, improvised top cage
        tur.dome(1.75, 1.6, 0.62, (0, 0, 0.05), "paint")
        tur.cyl(1.6, 0.12, (0, 0, 0.06), "Z", "paint", segs=20)
        for i in range(-4, 5):
            a = math.radians(i * 12)
            tur.box((0.35, 0.32, 0.18), (1.45 * math.cos(a), 1.35 * math.sin(a), 0.42), "paint",
                    rot=(0, math.radians(-25), a))
        tur.cyl(0.12, 5.6, (1.6 + 2.6, 0, 0.38), "X", "paint", segs=10)  # 125 mm gun
        tur.cyl(0.035, 0.9, (-0.2, -0.7, 0.95), "X", "metal", segs=6)    # roof MG
        for s in (-1, 1):  # cope cage posts and frame
            for x in (-1.0, 1.0):
                tur.box((0.05, 0.05, 0.9), (x, s * 1.1, 0.95), "dark")
            tur.box((2.1, 0.05, 0.05), (0, s * 1.1, 1.4), "dark")
        for x in (-1.0, -0.33, 0.33, 1.0):
            tur.box((0.05, 2.25, 0.05), (x, 0, 1.4), "dark")
        stripes(hull, -L / 2 + 2.0, 1.25, W)
        slat(hull, -L / 2 + 0.3, -L / 2 + 1.6, 1.0, 1.7, body_w + 0.6)
    return hull.finish(f"{fid}_mbt_hull"), tur.finish(f"{fid}_mbt_turret"), ring


def ifv(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W = 6.9, 3.3
    H = 2.1 if fid == "adc" else 1.85
    tracks(hull, L, W, 0.5, 6, 0.33, 0.95)
    body_w = W - 0.9
    if fid == "adc":  # tall boxy hull, steep glacis, rear ramp
        prof = [(-L / 2, 0.4), (L / 2 - 0.4, 0.4), (L / 2, 1.0), (L / 2 - 1.0, H), (-L / 2, H)]
    else:  # low, sharp nose
        prof = [(-L / 2, 0.4), (L / 2 - 1.2, 0.35), (L / 2 + 0.2, 0.9), (L / 2 - 1.6, H), (-L / 2, H)]
    hull.prism(prof, body_w, 0)
    hull.box((L - 0.6, W, 0.06), (0.0, 0, 0.98), "paint")
    for s in (-1, 1):
        hull.box((L - 0.8, 0.06, 0.45), (0.0, s * (W / 2 + 0.02), 0.78), "paint")
    hull.box((0.12, body_w - 0.2, H - 0.6), (-L / 2 - 0.02, 0, H / 2 + 0.25), "dark")  # rear ramp
    hull.box((0.5, 0.7, 0.08), (L / 2 - 1.3, 0.8, H + 0.03), "dark")  # driver's hatch
    ring = (0.0, -0.2, H)
    out = [(0.9, 0.0), (0.6, 0.85), (-0.9, 0.85), (-1.0, 0.0), (-0.9, -0.85), (0.6, -0.85)]
    tur.plan(out, 0.0, 0.62 if fid == "adc" else 0.5, "paint", top_scale=0.85)
    tur.cyl(0.06, 2.9, (0.9 + 1.4, 0, 0.32), "X", "metal", segs=8)  # 30 mm autocannon
    tur.cyl(0.12, 0.5, (0.9 + 0.2, 0, 0.32), "X", "paint", segs=8)
    tur.box((0.3, 0.25, 0.25), (-0.3, 0.45, 0.75), "dark")  # sight
    if fid == "adc":
        tur.box((1.3, 0.35, 0.4), (-0.1, -1.05, 0.45), "paint")  # ATGM box on the left
        for s in (-1, 1):
            id_panel(tur, -0.5, s * 0.9, 0.3)
        hull.box((0.45, 0.01, 0.12), (0.6, -(W / 2 + 0.06), 0.9), "mark")
        hull.box((0.45, 0.01, 0.12), (0.6, (W / 2 + 0.06), 0.9), "mark")
    else:
        tur.cyl(0.09, 1.3, (-0.2, 0.0, 0.85), "X", "paint", segs=8)  # ATGM tube on the roof
        stripes(hull, -L / 2 + 1.8, 1.2, W)
        slat(hull, -L / 2 + 0.3, -L / 2 + 1.3, 0.95, 1.7, body_w + 0.5)
    return hull.finish(f"{fid}_ifv_hull"), tur.finish(f"{fid}_ifv_turret"), ring


def apc(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W, H = 7.9, 2.9, 2.25
    r = 0.55
    wheels(hull, [2.5, 1.15, -0.95, -2.3], W, r)
    nose = 1.4 if fid == "edp" else 0.9
    prof = [(-L / 2, 0.55), (L / 2 - nose, 0.45), (L / 2, 1.35), (L / 2 - 1.5, H), (-L / 2, H)]
    hull.prism(prof, W - 0.25, 0)
    for s in (-1, 1):  # sloped upper sides
        hull.box((L - 1.6, 0.25, 0.7), (-0.5, s * (W / 2 - 0.2), H - 0.35), "paint", rot=(s * math.radians(-12), 0, 0))
        for x in (2.5, 1.15, -0.95, -2.3):  # wheel arches
            hull.box((1.2, 0.3, 0.12), (x, s * (W / 2 - 0.1), 1.2), "paint")
    hull.box((0.12, 1.4, 1.4), (-L / 2 - 0.02, 0, 1.3), "dark")  # rear door
    hull.box((0.5, 0.6, 0.08), (L / 2 - 1.8, 0.7, H + 0.03), "dark")
    hull.box((0.35, 0.9, 0.12), (L / 2 - 1.55, 0.7, H - 0.15), "glass", rot=(0, math.radians(-35), 0))
    ring = (0.6, 0.0, H)
    tur.cyl(0.55, 0.12, (0, 0, 0.06), "Z", "paint", segs=14)  # remote weapon station
    tur.box((0.7, 0.55, 0.42), (0, 0, 0.35), "paint", taper=(0.85, 0.9))
    tur.cyl(0.04, 1.6, (0.35 + 0.8, -0.12, 0.4), "X", "metal", segs=6)  # 12.7 mm
    tur.box((0.25, 0.2, 0.2), (0.15, 0.3, 0.55), "glass")
    if fid == "adc":
        for s in (-1, 1):
            id_panel(hull, -1.6, s * (W / 2 + 0.01), 1.75)
        hull.box((0.45, 0.01, 0.12), (0.2, -(W / 2 + 0.01), 1.6), "mark")
    else:
        stripes(hull, -L / 2 + 2.6, 1.55, W)
        slat(hull, -L / 2 + 0.3, -L / 2 + 2.0, 1.25, 2.05, W - 0.2)
    return hull.finish(f"{fid}_apc_hull"), tur.finish(f"{fid}_apc_turret"), ring


def ltv(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W, H = 5.1, 2.3, 1.95
    r = 0.48
    wheels(hull, [1.55, -1.45], W, r, tyre_w=0.36)
    hull.prism([(-L / 2, 0.55), (L / 2 - 0.2, 0.55), (L / 2, 1.0), (L / 2 - 1.3, 1.25), (-L / 2, 1.25)], W - 0.1, 0)
    cab = [(-1.0, 1.25), (0.95, 1.25), (0.55, H), (-1.4, H)] if fid == "adc" else \
        [(-0.9, 1.25), (1.0, 1.25), (0.45, H), (-1.2, H)]
    hull.prism(cab, W - 0.3, 0)
    hull.box((0.05, W - 0.5, 0.45), (0.74, 0, 1.6), "glass", rot=(0, math.radians(-35), 0))  # windscreen
    for s in (-1, 1):
        hull.box((1.4, 0.03, 0.4), (-0.25, s * (W / 2 - 0.13), 1.62), "glass")  # side windows
        for x in (1.55, -1.45):
            hull.box((1.15, 0.25, 0.1), (x, s * (W / 2 - 0.05), 1.05), "paint")  # wheel arches
    hull.box((1.2, W - 0.2, 0.06), (-1.85, 0, 1.28), "dark")  # cargo bed
    hull.box((0.25, 1.4, 0.4), (L / 2 - 0.05, 0, 0.75), "dark")  # grille / bull bar
    ring = (-0.4, 0.0, H)
    tur.cyl(0.5, 0.1, (0, 0, 0.05), "Z", "paint", segs=12)
    for s in (-1, 1):
        tur.box((0.6, 0.04, 0.45), (0.15, s * 0.45, 0.32), "paint", rot=(0, 0, s * math.radians(20)))  # gunner shield
    tur.box((0.08, 0.8, 0.5), (0.45, 0, 0.35), "paint")
    tur.cyl(0.035, 1.5, (0.3 + 0.75, 0, 0.45), "X", "metal", segs=6)  # 12.7 mm
    tur.box((0.35, 0.12, 0.14), (0.05, 0, 0.45), "metal")
    if fid == "adc":
        for s in (-1, 1):
            id_panel(hull, -1.6, s * (W / 2 - 0.04), 1.0)
    else:
        stripes(hull, 1.4, 1.0, W - 0.08, count=1)
    return hull.finish(f"{fid}_ltv_hull"), tur.finish(f"{fid}_ltv_turret"), ring


FAMILIES = {"mbt": mbt, "ifv": ifv, "apc": apc, "ltv": ltv}


def export(ob, path: pathlib.Path) -> int:
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             colors_type="SRGB", mesh_smooth_type="FACE", bake_anim=False)
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def main() -> None:
    a = args()
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    records = {}
    for uid in [u for u in a.units.split(",") if u]:
        if uid not in UNITS:
            raise SystemExit(f"unknown vehicle unit {uid} (known: {', '.join(UNITS)})")
        family, fid = UNITS[uid]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        hull, turret, ring = FAMILIES[family](fid, STYLE[fid])
        records[uid] = {"family": family, "faction": fid, "ring_m": list(ring),
                        "hull_tris": export(hull, out / f"{uid}_hull.fbx"),
                        "turret_tris": export(turret, out / f"{uid}_turret.fbx")}
        print(f"[vehicle] {uid}: hull {records[uid]['hull_tris']} tris, turret {records[uid]['turret_tris']}", flush=True)
    (out / "vehicles.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
