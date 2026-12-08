"""Slice vehicle models, pass 2 (#379; pass 1 was #360, ADR-0010 Track A): one scripted base mesh per family (MBT,
tracked IFV, 8x8 APC, 4x4 light tactical vehicle), with each faction's details and paint, built in Blender and exported
as FBX for tools/unreal/setup_units.py (CLAUDE.md rule 5: assets made by script, never committed; ADR-0009).

Run with Blender 5.x (headless, under a minute, CPU only):
    blender -b -P tools/unreal/vehicle_meshes.py -- --out Saved/Units

Fictional shapes only (ADR-0008): proportions follow the vehicle classes in data/units.csv (reference_class), never a
real design's outline. Faction details (docs/design/factions.md, data/factions.json art.vehicle_paint):
  ADC  flat tan, angular turrets with bustle baskets, low-contrast dark chevrons, small blue ID panels
  EDP  four-tone khaki/olive/brown camouflage (the camo texture, vertex alpha 1), rounded low turrets, explosive-reactive
       armour blocks, slat cages on the hull rear and an improvised top cage on the tank, red hull stripes
Pass 2 adds: bevelled edges with weighted normals (flat faces stay flat, edges catch the light), running gear (road
wheels with hubs, sprockets with teeth, idlers, return rollers, a track loop of links; tyres with hubs), hatches,
periscopes and sight glass, lights, tow hooks and cables, antennas, stowage (jerrycans, tarp rolls, boxes, baskets).

Every mesh is +X forward, +Z up, metres, origin on the ground under the hull's centre. Turrets are separate meshes with
their origin on the turret ring; vehicles.json gives each ring's place on the hull (setup_units.py makes it the hull's
"Turret" socket). One material slot (M_Vehicle, setup_units.py). Per-vertex data the material reads:
  colour (sRGB)  the part's paint; alpha 1 = faction camo
  UV0  box-projected, metres (camo, grime and dust textures tile over it)
  UV1  (ambient occlusion 0 dark..1 open, baked here by ray casts incl. the ground; edge convexity 0..1 for paint wear)
  UV2  (pivot x, pivot z) in metres: a wheel's axle or the gun's trunnion (for tracks: the axle height, top run vs bottom)
  UV3  (spin, surface): spin > 0 = wheel radius (the material turns it by the distance travelled), spin < 0 = the gun
       (pitched by GunPitch); surface 0 paint, 1 rubber, 2 track, 3 glass, 4 bare metal, 5 cloth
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
from mathutils.bvhtree import BVHTree

UNITS = {  # data/units.csv id -> (family, faction); the slice roster (docs/design/slice.md 2.1)
    "adc_mbt": ("mbt", "adc"), "edp_mbt": ("mbt", "edp"),
    "adc_ifv": ("ifv", "adc"), "edp_ifv": ("ifv", "edp"),
    "adc_apc": ("apc", "adc"), "edp_apc": ("apc", "edp"),
    "adc_ltv": ("ltv", "adc"), "edp_ltv": ("ltv", "edp"),
}

# paint: the camo-able colour (EDP: white, so the camo texture shows as is); solid: the plain paint for wheels, hubs and
# parts that never carry camo.
STYLE = {
    "adc": dict(paint="#6E6248", camo=False, solid="#6A5E45", mark="#2A2A24", id="#2F6FD0"),
    "edp": dict(paint="#FFFFFF", camo=True, solid="#585A3D", mark="#C23A2E", id="#C23A2E"),
}
COLOURS = {"rubber": "#1A1A18", "track": "#3A3631", "metal": "#2E2F2D", "glass": "#10181C", "dark": "#3A3829",
           "cloth": "#5B5738", "canvas": "#6F6648", "lens": "#9A9C90", "soot": "#171614", "jerry": "#4A4E31",
           "red": "#6A1A14"}
SURFACE = {"paint": 0, "solid": 0, "dark": 0, "mark": 0, "id": 0, "soot": 0, "jerry": 0, "red": 3, "rubber": 1,
           "track": 2, "glass": 3, "lens": 3, "metal": 4, "cloth": 5, "canvas": 5}
SMOOTH_DEG = 50.0      # edges bending less than this are shaded smooth (bevel chamfers, cylinder sides)
AO_RAYS = 24
AO_REACH = 1.4         # metres
GUN = -1.0             # spin value that marks the gun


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


def rot_matrix(rot) -> Matrix:
    return Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[0], 4, "X")


# ---------------------------------------------------------------------------------------------------- building blocks
class Kit:
    """Collects parts for one mesh; each part is an object with a per-corner colour and per-point animation data,
    joined at the end."""

    def __init__(self, style: dict):
        self.style = style
        self.parts = []
        self.anim = None  # (spin, pivot x, pivot z) given to every part added while set (see spinning())

    def colour(self, kind: str) -> tuple:
        s = self.style
        if kind == "paint":
            return (*lin(s["paint"]), 1.0 if s["camo"] else 0.0)
        if kind in ("solid", "mark", "id"):
            return (*lin(s[kind]), 0.0)
        return (*lin(COLOURS[kind]), 0.0)

    def add(self, bm: bmesh.types.BMesh, kind: str, bevel=0.0, bevel_deg=30.0, name="part"):
        if bevel > 0:
            edges = [e for e in bm.edges if e.is_manifold and math.degrees(e.calc_face_angle(0.0)) > bevel_deg]
            if edges:
                bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type="OFFSET", segments=1, profile=0.5,
                                affect="EDGES", clamp_overlap=True)
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = e.is_manifold and math.degrees(e.calc_face_angle(math.pi)) < SMOOTH_DEG
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        c = self.colour(kind)
        for i in range(len(attr.data)):
            attr.data[i].color = c
        spin, px, pz = self.anim or (0.0, 0.0, 0.0)
        for key, value in (("a_spin", spin), ("a_px", px), ("a_pz", pz), ("a_surf", float(SURFACE[kind]))):
            a = me.attributes.new(key, "FLOAT", "POINT")
            for d in a.data:
                d.value = value
        self.parts.append(ob)
        return ob

    def spinning(self, spin, px, pz):
        """Context for parts that turn about an axle (spin = radius) or with the gun (spin = GUN)."""
        kit = self

        class _Ctx:
            def __enter__(self):
                kit.anim = (spin, px, pz)

            def __exit__(self, *exc):
                kit.anim = None
        return _Ctx()

    def box(self, size, at, kind="paint", rot=(0.0, 0.0, 0.0), taper=(1.0, 1.0), bevel=None):
        """Box of size (x, y, z) centred at `at`; taper scales the top face (x, y) for sloped sides. Bevel defaults
        to a fraction of the smallest side (capped at 4 cm)."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            if v.co.z > 0:
                v.co.x *= taper[0]
                v.co.y *= taper[1]
            v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ rot_matrix(rot), verts=bm.verts)
        if bevel is None:
            bevel = min(0.04, 0.12 * min(size))
        return self.add(bm, kind, bevel)

    def cyl(self, r, depth, at, axis="Y", kind="rubber", segs=12, r2=None, bevel=None, rot=None):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2,
                              depth=depth)
        m = {"X": Matrix.Rotation(math.radians(90), 4, "Y"), "Y": Matrix.Rotation(math.radians(90), 4, "X"),
             "Z": Matrix.Identity(4)}[axis]
        if rot is not None:
            m = rot_matrix(rot) @ m
        bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ m, verts=bm.verts)
        if bevel is None:
            bevel = min(0.03, 0.15 * min(r, depth))
        return self.add(bm, kind, bevel, bevel_deg=60.0)

    def prism(self, profile, width, y=0.0, kind="paint", bevel=0.05):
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
        return self.add(bm, kind, bevel, bevel_deg=12.0)

    def plan(self, outline, z0, z1, kind="paint", top_scale=1.0, bevel=0.05):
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
        return self.add(bm, kind, bevel, bevel_deg=12.0)

    def dome(self, rx, ry, rz, at, kind="paint", segs=24):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=1.0)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
        for v in bm.verts:
            v.co = Vector((v.co.x * rx + at[0], v.co.y * ry + at[1], v.co.z * rz + at[2]))
        bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if e.is_boundary])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, kind, 0.03, bevel_deg=60.0)

    def bar(self, p0, p1, r, kind="dark", segs=6):
        """A rod from p0 to p1 (rails, antennas, cables, cage tubes)."""
        a, b = Vector(p0), Vector(p1)
        d = b - a
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=d.length)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4(), verts=bm.verts)
        return self.add(bm, kind, 0.0)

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
        # Weighted normals: big faces keep their own normal, the bevel chamfers blend between them.
        wn = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        wn.weight = 50
        wn.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=wn.name)
        bake_uvs(ob)
        col = ob.data.color_attributes["Col"]
        ob.data.color_attributes.active_color = col
        self.parts = []
        return ob


# ---------------------------------------------------------------------------------------------------- per-vertex data
def hemisphere(n: int) -> list:
    """Fixed cosine-weighted directions about +Z (a Fibonacci spiral): the same rays every run."""
    out = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        r = math.sqrt((i + 0.5) / n)
        a = i * golden
        out.append(Vector((r * math.cos(a), r * math.sin(a), math.sqrt(max(0.0, 1 - r * r)))))
    return out


def vertex_ao(me) -> list:
    """Ambient occlusion per vertex: the share of AO_RAYS hemisphere rays that escape the mesh and the ground plane."""
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons],
                                epsilon=0.0)
    dirs = hemisphere(AO_RAYS)
    out = []
    for v in me.vertices:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
        frame = Vector((0, 0, 1)).rotation_difference(n).to_matrix()
        origin = v.co + n * 0.012
        open_rays = 0
        for d0 in dirs:
            d = frame @ d0
            if d.z < -1e-4 and -origin.z / d.z < AO_REACH:
                continue  # hits the ground
            hit = tree.ray_cast(origin, d, AO_REACH)
            if hit[0] is None:
                open_rays += 1
        out.append(open_rays / AO_RAYS)
    return out


def vertex_edges(me) -> list:
    """Edge convexity per vertex: 1 on a sharp outside corner, ~0.5 on a bevel chamfer, 0 on flat or inside corners.
    Cylinder sides (finely faceted, smooth) do not count."""
    bm = bmesh.new()
    bm.from_mesh(me)
    out = [0.0] * len(bm.verts)
    for e in bm.edges:
        if not e.is_manifold or not e.is_convex:
            continue
        deg = math.degrees(e.calc_face_angle(0.0))
        if deg < 38.0:
            continue
        value = min(1.0, deg / 90.0)
        for v in e.verts:
            out[v.index] = max(out[v.index], value)
    bm.free()
    return out


def bake_uvs(ob) -> None:
    """UV0 box-projected in metres; UV1 (AO, edge); UV2 (pivot x, z); UV3 (spin, surface). See the module notes."""
    me = ob.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="AOEdge")
    uv2 = me.uv_layers.new(name="Pivot")
    uv3 = me.uv_layers.new(name="Anim")
    ao = vertex_ao(me)
    edge = vertex_edges(me)
    spin, px, pz, surf = (me.attributes[k].data for k in ("a_spin", "a_px", "a_pz", "a_surf"))
    for poly in me.polygons:
        ax = max(range(3), key=lambda i: abs(poly.normal[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][ax]
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            co = me.vertices[vi].co
            uv0.data[li].uv = (co[u], co[v])
            uv1.data[li].uv = (ao[vi], edge[vi])
            uv2.data[li].uv = (px[vi].value, pz[vi].value)
            uv3.data[li].uv = (spin[vi].value, surf[vi].value)
    for k in ("a_spin", "a_px", "a_pz", "a_surf"):
        me.attributes.remove(me.attributes[k])


# ---------------------------------------------------------------------------------------------------- details
def road_wheel(k: Kit, x, y, zc, r, w, dual=True):
    """A road wheel turning about (x, zc): rubber tyre(s), painted disc, hub and bolts."""
    with k.spinning(r, x, zc):
        if dual:
            for s in (-1, 1):
                k.cyl(r, w * 0.4, (x, y + s * w * 0.27, zc), "Y", "rubber", segs=18)
                k.cyl(r * 0.78, w * 0.42, (x, y + s * w * 0.27, zc), "Y", "solid", segs=18)
        else:
            k.cyl(r, w, (x, y, zc), "Y", "rubber", segs=18)
            k.cyl(r * 0.78, w + 0.02, (x, y, zc), "Y", "solid", segs=18)
        k.cyl(r * 0.3, w + 0.08, (x, y, zc), "Y", "dark", segs=10)
        for i in range(6):
            a = i * math.pi / 3
            for s in (-1, 1):
                k.box((0.04, 0.03, 0.04), (x + r * 0.42 * math.cos(a), y + s * (w / 2 + 0.02),
                                           zc + r * 0.42 * math.sin(a)), "metal", bevel=0.006)


def sprocket(k: Kit, x, y, zc, r, w, teeth=12):
    with k.spinning(r, x, zc):
        k.cyl(r * 0.88, w * 0.6, (x, y, zc), "Y", "solid", segs=20)
        k.cyl(r * 0.35, w + 0.06, (x, y, zc), "Y", "dark", segs=10)
        for i in range(teeth):
            a = 2 * math.pi * i / teeth
            k.box((0.09, w * 0.5, 0.12), (x + r * 0.93 * math.cos(a), y, zc + r * 0.93 * math.sin(a)), "metal",
                  rot=(0, -a + math.pi / 2, 0), bevel=0.01)


def tyre(k: Kit, x, y, zc, r, w, side):
    """A road tyre with a painted rim, hub and bolts, turning about (x, zc); side -1/+1 puts the rim's face outward."""
    with k.spinning(r, x, zc):
        k.cyl(r, w, (x, y, zc), "Y", "rubber", segs=20, bevel=0.06)
        for i in range(10):  # chunky tread blocks round the tyre
            a = 2 * math.pi * i / 10
            k.box((0.1, w * 0.9, 0.035), (x + (r + 0.005) * math.cos(a), y, zc + (r + 0.005) * math.sin(a)),
                  "rubber", rot=(0, -a + math.pi / 2, 0), bevel=0.008)
        k.cyl(r * 0.62, 0.04, (x, y + side * (w / 2 - 0.01), zc), "Y", "solid", segs=16)
        k.cyl(r * 0.22, 0.08, (x, y + side * (w / 2 + 0.02), zc), "Y", "dark", segs=10)
        for i in range(8):
            a = i * math.pi / 4
            k.box((0.035, 0.03, 0.035), (x + r * 0.38 * math.cos(a), y + side * (w / 2 + 0.015),
                                         zc + r * 0.38 * math.sin(a)), "metal", bevel=0.005)


def track_loop(k: Kit, y, w, pts, pivot_z):
    """The track as a loop of link plates along the polygon pts [(x, z), ...] (the belt's centre line)."""
    with k.spinning(0.0, 0.0, pivot_z):
        n = len(pts)
        for i in range(n):
            (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
            dx, dz = x1 - x0, z1 - z0
            length = math.hypot(dx, dz)
            if length < 1e-3:
                continue
            k.box((length + 0.03, w, 0.08), ((x0 + x1) / 2, y, (z0 + z1) / 2), "track",
                  rot=(0, -math.atan2(dz, dx), 0), bevel=0.012)


def arc(cx, cz, r, a0, a1, steps):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]


def running_gear(k: Kit, L, W, tw, n, r, rollers=3, dual=True):
    """Tracks for a tracked hull: n road wheels a side, drive sprocket at the rear, idler at the front, return rollers,
    and the track loop round them all. Returns the height of the top run."""
    zc = r + 0.08
    span = L - 2.1
    xs = [-span / 2 + span * i / (n - 1) for i in range(n)]
    sx, sz, sr = -L / 2 + 0.42, zc + 0.28, r * 0.9      # sprocket (rear)
    ix, iz, ir = L / 2 - 0.45, zc + 0.22, r * 0.82      # idler (front)
    top = zc + r + 0.2
    rr = 0.1
    for s in (-1, 1):
        y = s * (W / 2 - tw / 2)
        for x in xs:
            road_wheel(k, x, y, zc, r, tw - 0.04, dual)
        sprocket(k, sx, y, sz, sr, tw)
        road_wheel(k, ix, y, iz, ir, tw - 0.04, dual)
        for i in range(rollers):
            x = -span / 2 + 0.6 + (span - 1.2) * i / max(rollers - 1, 1)
            road_wheel(k, x, y, top - 0.04 - rr, rr, tw * 0.5, dual=False)
        t = 0.04
        belt = [(xs[-1], t), (xs[0], t)]
        belt += arc(sx, sz, sr + t, 250, 90, 6)
        belt += arc(ix, iz, ir + t, 90, -80, 6)
        track_loop(k, y, tw, belt, zc + 0.15)
        # suspension arms behind each road wheel
        for x in xs:
            k.box((0.5, 0.1, 0.12), (x + 0.18, s * (W / 2 - tw - 0.06), zc + 0.08), "dark", rot=(0, -0.3, 0))
    return top + 0.04


def hatch(k: Kit, x, y, z, r=0.34, open_deg=0.0):
    k.cyl(r + 0.06, 0.06, (x, y, z + 0.03), "Z", "dark", segs=16)          # ring
    k.cyl(r, 0.07, (x, y, z + 0.08), "Z", "paint", segs=16, bevel=0.02)  # lid
    k.box((0.22, 0.03, 0.03), (x, y, z + 0.13), "metal", bevel=0.006)    # handle
    k.box((0.08, r * 0.9, 0.05), (x - r - 0.02, y, z + 0.07), "dark")     # hinge


def periscopes(k: Kit, x, y, z, count, yaw=0.0, spread=0.32):
    for i in range(count):
        a = yaw + (i - (count - 1) / 2) * spread
        px, py = x + 0.06 * math.cos(a), y + 0.06 * math.sin(a)
        k.box((0.14, 0.2, 0.1), (px, py, z + 0.05), "dark", rot=(0, 0, a), bevel=0.012)
        k.box((0.02, 0.16, 0.06), (px + 0.075 * math.cos(a), py + 0.075 * math.sin(a), z + 0.06), "glass",
              rot=(0, 0, a), bevel=0.004)


def sight(k: Kit, x, y, z, size=(0.4, 0.32, 0.3), yaw=0.0):
    """An optic head: armoured box with a glass window facing forward and a shutter above it."""
    sx, sy, sz = size
    k.box(size, (x, y, z + sz / 2), "paint", rot=(0, 0, yaw), bevel=0.025)
    k.box((0.02, sy * 0.75, sz * 0.45), (x + sx / 2 + 0.005, y, z + sz * 0.48), "glass", rot=(0, 0, yaw), bevel=0.004)
    k.box((0.12, sy * 0.9, 0.03), (x + sx / 2 - 0.02, y, z + sz + 0.01), "dark", bevel=0.008)


def headlight(k: Kit, x, y, z):
    k.box((0.12, 0.22, 0.14), (x, y, z), "dark", bevel=0.015)
    k.cyl(0.05, 0.04, (x + 0.07, y, z), "X", "lens", segs=10, bevel=0.005)
    k.bar((x + 0.12, y - 0.13, z - 0.08), (x + 0.12, y - 0.13, z + 0.1), 0.012, "dark")
    k.bar((x + 0.12, y + 0.13, z - 0.08), (x + 0.12, y + 0.13, z + 0.1), 0.012, "dark")
    k.bar((x + 0.12, y - 0.13, z + 0.1), (x + 0.12, y + 0.13, z + 0.1), 0.012, "dark")


def tow_hooks(k: Kit, x, z, half):
    for s in (-1, 1):
        k.box((0.16, 0.1, 0.14), (x, s * half, z), "dark", bevel=0.02)
        k.cyl(0.06, 0.14, (x + (0.05 if x > 0 else -0.05), s * half, z - 0.02), "Y", "metal", segs=8, r2=0.06)


def antenna(k: Kit, x, y, z, h=2.4):
    k.cyl(0.05, 0.12, (x, y, z + 0.06), "Z", "dark", segs=8)
    k.bar((x, y, z + 0.12), (x - 0.25, y, z + h), 0.008, "metal", segs=4)


def jerrycan(k: Kit, x, y, z, yaw=0.0):
    k.box((0.17, 0.35, 0.47), (x, y, z + 0.235), "jerry", rot=(0, 0, yaw), bevel=0.02)
    k.box((0.08, 0.14, 0.04), (x, y, z + 0.49), "jerry", rot=(0, 0, yaw), bevel=0.01)


def tarp_roll(k: Kit, x, y, z, length, r=0.16, axis="Y", kind="canvas"):
    k.cyl(r, length, (x, y, z + r), axis, kind, segs=12, bevel=0.03)
    for t in (-0.3, 0.3):
        off = (0, t * length, 0) if axis == "Y" else (t * length, 0, 0)
        k.cyl(r + 0.012, 0.05, (x + off[0], y + off[1], z + r), axis, "dark", segs=12, bevel=0.0)


def cable(k: Kit, x0, x1, y, z):
    """A tow cable along the hull side with its eyes."""
    k.bar((x0, y, z), (x1, y, z), 0.025, "metal", segs=6)
    k.bar((x0, y, z + 0.06), (x1, y, z + 0.06), 0.025, "metal", segs=6)
    for x in (x0, x1):
        k.cyl(0.06, 0.03, (x, y, z + 0.03), "Y", "metal", segs=8, bevel=0.0)


def grille(k: Kit, x, y, z, length, width, slats=8):
    k.box((length + 0.08, width + 0.08, 0.06), (x, y, z), "dark", bevel=0.015)
    for i in range(slats):
        k.box((length / slats * 0.55, width, 0.05), (x - length / 2 + (i + 0.5) * length / slats, y, z + 0.04),
              "dark", bevel=0.008)


def smoke_launchers(k: Kit, x, y, z, count=4, yaw=0.0, kind="paint"):
    k.box((0.3, 0.12 * count + 0.06, 0.12), (x, y, z), kind, rot=(0, 0, yaw), bevel=0.015)
    for i in range(count):
        off = (i - (count - 1) / 2) * 0.12
        k.cyl(0.05, 0.3, (x + 0.12 * math.cos(yaw) - off * math.sin(yaw), y + 0.12 * math.sin(yaw) + off * math.cos(yaw),
                          z + 0.1), "X", "dark", segs=8, rot=(0, math.radians(-25), yaw), bevel=0.008)


def machine_gun(k: Kit, x, y, z, length=1.1, yaw=0.0):
    c, s = math.cos(yaw), math.sin(yaw)
    k.box((0.42, 0.12, 0.14), (x, y, z), "metal", rot=(0, 0, yaw), bevel=0.012)
    k.cyl(0.022, length, (x + c * (0.21 + length / 2), y + s * (0.21 + length / 2), z + 0.02), "X", "metal",
          segs=6, rot=(0, 0, yaw), bevel=0.0)
    k.box((0.2, 0.12, 0.14), (x - 0.02 * c - 0.14 * s, y - 0.02 * s + 0.14 * c, z - 0.02), "jerry",
          rot=(0, 0, yaw), bevel=0.01)


def barrel(k: Kit, x0, z, length, r, muzzle_r, fume_at=0.5, sleeves=3):
    """A gun barrel along +X from x0: tapered tube, thermal sleeve bands, fume extractor, muzzle."""
    k.cyl(r, length, (x0 + length / 2, 0, z), "X", "paint", segs=14, r2=r * 0.85, bevel=0.0)
    for i in range(sleeves):
        k.cyl(r * 1.08, 0.05, (x0 + length * (0.15 + 0.22 * i), 0, z), "X", "dark", segs=14, bevel=0.0)
    if fume_at:
        k.cyl(r * 1.35, length * 0.12, (x0 + length * fume_at, 0, z), "X", "paint", segs=14, bevel=0.02)
    k.cyl(muzzle_r, 0.25, (x0 + length + 0.1, 0, z), "X", "metal", segs=14, bevel=0.01)


def side_skirts(k: Kit, L, W, z0, z1, panels=5, kind="paint", x0=None):
    x0 = -L / 2 + 0.5 if x0 is None else x0
    x1 = L / 2 - 0.4
    seg = (x1 - x0) / panels
    for s in (-1, 1):
        for i in range(panels):
            k.box((seg - 0.03, 0.07, z1 - z0), (x0 + seg * (i + 0.5), s * (W / 2 + 0.02), (z0 + z1) / 2), kind,
                  bevel=0.02)
            for bx in (-0.35, 0.35):  # bolts
                k.box((0.035, 0.02, 0.035), (x0 + seg * (i + 0.5) + bx * seg, s * (W / 2 + 0.06), z1 - 0.07),
                      "dark", bevel=0.005)
        k.box((x1 - x0, 0.03, 0.1), ((x0 + x1) / 2, s * (W / 2 + 0.02), z0 - 0.05), "rubber", bevel=0.01)


def slat(k: Kit, x0, x1, z0, z1, width):
    """Bar armour panels standing off the hull sides and rear (EDP)."""
    n = max(2, int((x1 - x0) / 0.22))
    for s in (-1, 1):
        y = s * (width / 2 + 0.25)
        for i in range(n + 1):
            k.box((0.035, 0.035, z1 - z0), (x0 + (x1 - x0) * i / n, y, (z0 + z1) / 2), "dark", bevel=0.006)
        for z in (z0, z1):
            k.box((x1 - x0, 0.05, 0.05), ((x0 + x1) / 2, y, z), "dark", bevel=0.008)
        for x in (x0 + 0.1, x1 - 0.1):  # brackets back to the hull
            k.box((0.05, 0.28, 0.05), (x, s * (width / 2 + 0.12), z1 - 0.1), "dark", bevel=0.008)
    m = int(width / 0.22)
    for i in range(m + 1):  # rear
        k.box((0.035, 0.035, z1 - z0), (x0 - 0.25, -width / 2 + width * i / m, (z0 + z1) / 2), "dark", bevel=0.006)
    for z in (z0, z1):
        k.box((0.05, width + 0.5, 0.05), (x0 - 0.25, 0, z), "dark", bevel=0.008)


def stripes(k: Kit, x, z, width, h=0.12, count=1):
    """ID stripes painted round the hull (EDP red bands)."""
    for i in range(count):
        for s in (-1, 1):
            k.box((h, 0.01, 0.5), (x + i * 0.3, s * (width / 2 + 0.005), z), "mark", bevel=0.0)
        k.box((h, width, 0.01), (x + i * 0.3, 0, z + 0.26), "mark", bevel=0.0)


def chevron(k: Kit, x, y, z):
    """ADC's low-contrast dark chevron, painted on a side."""
    for s in (-1, 1):
        k.box((0.28, 0.008, 0.07), (x, y, z + s * 0.06), "mark", rot=(0, math.radians(s * 25), 0), bevel=0.0)


def id_panel(k: Kit, x, y, z, size=0.22):
    k.box((size, 0.012, size), (x, y, z), "id", bevel=0.0)


def era_bricks(k: Kit, x0, x1, y, z, rows=1, tilt=0.0, side=1):
    n = int((x1 - x0) / 0.38)
    for j in range(rows):
        for i in range(n):
            k.box((0.34, 0.1, 0.26), (x0 + 0.19 + i * 0.38, y, z - j * 0.28), "paint",
                  rot=(side * tilt, 0, 0), bevel=0.015)


# ---------------------------------------------------------------------------------------------------- families
def mbt(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W, H = 7.6, 3.6, 1.75
    tw = 0.62
    running_gear(hull, L, W, tw, 7 if fid == "adc" else 6, 0.36, rollers=3 if fid == "adc" else 0)
    body_w = W - 1.24
    # hull: sloped glacis, flat deck, rear plate (lower hull between the tracks, upper hull over them)
    hull.prism([(-L / 2 + 0.15, 0.45), (L / 2 - 0.4, 0.45), (L / 2 - 0.05, 1.0), (L / 2 - 1.6, H),
                (-L / 2 + 0.1, H), (-L / 2, H - 0.2)], body_w, 0)
    hull.prism([(-L / 2 + 0.05, 1.02), (L / 2 - 0.25, 1.02), (L / 2 - 0.55, 1.2), (-L / 2 + 0.05, 1.2)], W, 0,
               bevel=0.03)  # sponsons / fenders over the tracks
    side_skirts(hull, L, W, 0.62, 1.12, panels=5 if fid == "adc" else 6)
    for s in (-1, 1):  # front mudguards and rear flaps
        hull.box((0.5, tw, 0.04), (L / 2 - 0.3, s * (W / 2 - tw / 2), 1.0), "paint", rot=(0, math.radians(15), 0))
        hull.box((0.04, tw, 0.35), (-L / 2 + 0.05, s * (W / 2 - tw / 2), 0.82), "rubber")
    # driver's station on the glacis top
    hatch(hull, L / 2 - 1.75, 0.0, H, r=0.3)
    periscopes(hull, L / 2 - 1.45, 0.0, H, 3, 0.0, 0.32)
    for s in (-1, 1):
        headlight(hull, L / 2 - 0.35, s * (W / 2 - 0.35), 1.3)
    tow_hooks(hull, L / 2 - 0.3, 0.55, 0.7)
    tow_hooks(hull, -L / 2 + 0.02, 0.75, 0.7)
    # engine deck: grilles, exhausts, stowage boxes, cable
    grille(hull, -L / 2 + 1.0, -0.55, H + 0.02, 1.2, 0.8)
    grille(hull, -L / 2 + 1.0, 0.55, H + 0.02, 1.2, 0.8)
    grille(hull, -L / 2 + 2.4, 0.0, H + 0.02, 0.8, 1.6, slats=6)
    for s in (-1, 1):
        hull.box((1.4, 0.45, 0.4), (-L / 2 + 1.2, s * (W / 2 - 0.3), 1.42), "paint")   # fender stowage boxes
        hull.box((1.4, 0.04, 0.02), (-L / 2 + 1.2, s * (W / 2 - 0.07), 1.55), "dark")  # lid seam
        cable(hull, -L / 2 + 2.2, L / 2 - 2.2, s * (body_w / 2 + 0.02), 1.5)
    hull.box((0.08, 1.4, 0.35), (-L / 2 - 0.02, 0.0, 1.35), "soot")  # exhaust louvre on the rear plate
    hull.box((0.1, 0.2, 0.25), (-L / 2 - 0.03, 0.9, 1.5), "dark")    # infantry telephone box
    for s in (-1, 1):
        hull.box((0.05, 0.12, 0.08), (-L / 2 - 0.04, s * 1.3, 1.6), "red")   # tail lights
    ring = (0.25, 0.0, H)
    if fid == "adc":
        # angular wedge turret with a long bustle and a stowage basket
        out = [(2.0, 0.0), (1.45, 1.6), (-1.5, 1.72), (-2.6, 1.42), (-2.6, -1.42), (-1.5, -1.72), (1.45, -1.6)]
        tur.plan(out, 0.0, 0.8, "paint", top_scale=0.93)
        tur.box((0.9, 1.1, 0.5), (1.75, 0.0, 0.42), "paint", bevel=0.04)  # mantlet block
        with tur.spinning(GUN, 2.0, 0.42):
            tur.box((0.5, 0.55, 0.5), (2.25, 0.0, 0.42), "paint", bevel=0.04)   # gun shield
            barrel(tur, 2.4, 0.42, 5.0, 0.11, 0.13, fume_at=0.48)
            tur.box((0.12, 0.08, 0.08), (7.2, 0.0, 0.57), "dark")              # muzzle reference sensor
        # commander's cupola with independent sight; gunner's sight; loader's hatch and MG
        tur.cyl(0.42, 0.18, (-0.6, -0.75, 0.89), "Z", "paint", segs=18, bevel=0.03)
        hatch(tur, -0.65, -0.75, 0.97, r=0.3)
        periscopes(tur, -0.6, -0.75, 0.9, 5, 0.0, 0.45)
        sight(tur, -0.1, -1.15, 0.8, (0.45, 0.4, 0.42))
        sight(tur, 0.75, 0.75, 0.8, (0.55, 0.42, 0.32))
        hatch(tur, -0.6, 0.75, 0.8, r=0.3)
        machine_gun(tur, -0.4, 0.75, 1.05, 1.0)
        tur.bar((-1.9, 0.0, 0.8), (-1.9, 0.0, 1.3), 0.02, "metal")            # crosswind sensor mast
        tur.box((0.08, 0.08, 0.06), (-1.9, 0.0, 1.33), "dark")
        for s in (-1, 1):
            smoke_launchers(tur, 1.0, s * 1.55, 0.72, 4, s * math.radians(30))
            id_panel(tur, -1.0, s * 1.73, 0.45)
            antenna(tur, -2.3, s * 1.1, 0.8, 2.6)
        # bustle basket: frame of rails with tarp rolls, jerrycans and boxes in it
        for z in (0.45, 0.85):
            tur.bar((-2.62, -1.45, z), (-3.2, -1.45, z), 0.02)
            tur.bar((-2.62, 1.45, z), (-3.2, 1.45, z), 0.02)
            tur.bar((-3.2, -1.45, z), (-3.2, 1.45, z), 0.02)
        for x in (-2.62, -3.2):
            for s in (-1, 1):
                tur.bar((x, s * 1.45, 0.25), (x, s * 1.45, 0.85), 0.02)
        tur.box((0.58, 2.9, 0.04), (-2.91, 0, 0.27), "dark", bevel=0.005)
        tarp_roll(tur, -2.95, -0.5, 0.29, 1.6)
        tarp_roll(tur, -2.95, 0.9, 0.29, 0.9, kind="cloth")
        for i, y in enumerate((0.75, 1.15)):
            jerrycan(tur, -2.9, y - 0.1, 0.59, 0.0)
        tur.box((0.45, 0.6, 0.3), (-2.9, -1.1, 0.59 + 0.15), "dark")
        chevron(hull, 0.3, -(W / 2 + 0.06), 0.9)
        chevron(hull, 0.3, (W / 2 + 0.06), 0.9)
    else:
        # low rounded turret, ERA blocks on the front arc, improvised top cage
        tur.dome(1.8, 1.65, 0.66, (0, 0, 0.06), "paint")
        tur.cyl(1.65, 0.14, (0, 0, 0.07), "Z", "paint", segs=28, bevel=0.03)
        for i in range(-4, 5):
            a = math.radians(i * 12)
            if i == 0:
                continue
            tur.box((0.4, 0.34, 0.2), (1.45 * math.cos(a), 1.35 * math.sin(a), 0.44), "paint",
                    rot=(0, math.radians(-25), a), bevel=0.015)
        tur.box((0.7, 0.9, 0.42), (1.55, 0, 0.38), "paint", bevel=0.05)  # mantlet
        with tur.spinning(GUN, 1.6, 0.38):
            barrel(tur, 1.85, 0.38, 5.3, 0.12, 0.13, fume_at=0.42)
        hatch(tur, -0.25, -0.65, 0.6, r=0.32)
        machine_gun(tur, -0.25, -0.65, 0.88, 1.0, math.radians(10))
        hatch(tur, -0.3, 0.6, 0.6, r=0.3)
        sight(tur, 0.5, -0.85, 0.5, (0.5, 0.35, 0.35))
        tur.box((0.3, 0.4, 0.3), (0.55, 0.95, 0.55), "paint")                  # searchlight
        tur.cyl(0.14, 0.04, (0.71, 0.95, 0.55), "X", "lens", segs=12)
        for s in (-1, 1):
            smoke_launchers(tur, 0.7, s * 1.35, 0.55, 4, s * math.radians(40))
            for x in (-1.0, 1.0):  # cope cage posts and frame
                tur.bar((x, s * 1.1, 0.4), (x, s * 1.15, 1.45), 0.03)
            tur.bar((-1.0, s * 1.15, 1.42), (1.0, s * 1.15, 1.42), 0.03)
        for x in (-1.0, -0.33, 0.33, 1.0):
            tur.bar((x, -1.15, 1.42), (x, 1.15, 1.42), 0.03)
        for y in (-0.6, 0.0, 0.6):
            tur.bar((-1.0, y, 1.42), (1.0, y, 1.42), 0.015)
        antenna(tur, -1.2, 0.6, 0.45, 2.4)
        tur.cyl(0.11, 1.4, (-1.75, 0.0, 0.4), "Y", "paint", segs=10)           # snorkel tube on the turret rear
        tarp_roll(tur, -1.5, 0.0, 0.45, 1.2, kind="cloth", r=0.13)
        era_bricks(hull, L / 2 - 1.55, L / 2 - 0.25, 0, 1.55, rows=2)          # glacis ERA (flat on the slope)
        for i in range(4):  # spare track links on the glacis edge
            hull.box((0.16, 0.55, 0.06), (L / 2 - 0.35, -1.0 + i * 0.66, 1.08), "track", bevel=0.01)
        for s in (-1, 1):  # fuel drums on the rear
            hull.cyl(0.3, 1.0, (-L / 2 - 0.05, s * 0.6, 1.45), "Y", "solid", segs=14)
        stripes(hull, -L / 2 + 2.0, 1.25, W)
        slat(hull, -L / 2 + 0.3, -L / 2 + 1.6, 1.0, 1.7, body_w + 0.6)
    return hull.finish(f"{fid}_mbt_hull"), tur.finish(f"{fid}_mbt_turret"), ring


def ifv(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W = 6.9, 3.3
    H = 2.1 if fid == "adc" else 1.85
    tw = 0.5
    running_gear(hull, L, W, tw, 6, 0.33, rollers=3 if fid == "adc" else 3, dual=fid == "adc")
    body_w = W - 0.9
    if fid == "adc":  # tall boxy hull, steep glacis, rear ramp
        prof = [(-L / 2, 0.4), (L / 2 - 0.4, 0.4), (L / 2, 1.0), (L / 2 - 1.0, H), (-L / 2, H)]
    else:  # low, sharp nose
        prof = [(-L / 2, 0.4), (L / 2 - 1.2, 0.35), (L / 2 + 0.2, 0.9), (L / 2 - 1.6, H), (-L / 2, H)]
    hull.prism(prof, body_w, 0)
    hull.prism([(-L / 2 + 0.05, 0.95), (L / 2 - 0.3, 0.95), (L / 2 - 0.55, 1.08), (-L / 2 + 0.05, 1.08)], W, 0,
               bevel=0.025)
    side_skirts(hull, L, W, 0.55, 1.02, panels=5)
    # rear ramp with a door and hinges, vision blocks along the troop compartment
    hull.box((0.1, body_w - 0.3, H - 0.65), (-L / 2 - 0.04, 0, H / 2 + 0.22), "paint", bevel=0.03)
    hull.box((0.06, 0.7, 1.0), (-L / 2 - 0.1, 0.35, 0.95), "paint", bevel=0.02)
    hull.box((0.04, 0.05, 0.12), (-L / 2 - 0.14, 0.1, 1.0), "metal")
    for z in (0.7, H - 0.3):
        hull.cyl(0.05, body_w - 0.4, (-L / 2 - 0.08, 0, z if z < 1 else 0.5), "Y", "dark", segs=8)
    for s in (-1, 1):
        for i in range(3):
            hull.box((0.18, 0.04, 0.1), (-L / 2 + 0.8 + i * 0.6, s * (body_w / 2 + 0.02), H - 0.25), "glass",
                     bevel=0.005)
        headlight(hull, L / 2 - 0.45, s * (W / 2 - 0.35), 1.15)
        hull.box((1.2, 0.4, 0.35), (-L / 2 + 1.0, s * (W / 2 - 0.25), 1.27), "paint")  # fender boxes
        hull.box((0.05, 0.18, 0.08), (-L / 2 - 0.05, s * 1.1, H - 0.2), "red")
        cable(hull, -0.8, 1.2, s * (body_w / 2 + 0.03), 1.25)
    hatch(hull, L / 2 - 1.3 if fid == "adc" else L / 2 - 1.75, 0.75, H, r=0.28)
    periscopes(hull, L / 2 - 1.0 if fid == "adc" else L / 2 - 1.45, 0.75, H, 3)
    for x in (-L / 2 + 0.7, -L / 2 + 1.6):  # troop roof hatches
        hatch(hull, x, -0.5, H, r=0.3)
        hatch(hull, x, 0.5, H, r=0.3)
    grille(hull, L / 2 - 2.1 if fid == "adc" else L / 2 - 2.4, -0.6, H + 0.01, 0.8, 0.7, slats=6)
    tow_hooks(hull, L / 2 - (0.3 if fid == "adc" else 0.55), 0.6, 0.65)
    antenna(hull, -L / 2 + 0.3, 1.0, H, 2.4)
    ring = (0.0, -0.2, H)
    out = [(0.9, 0.0), (0.6, 0.85), (-0.9, 0.85), (-1.0, 0.0), (-0.9, -0.85), (0.6, -0.85)]
    th = 0.62 if fid == "adc" else 0.5
    tur.plan(out, 0.0, th, "paint", top_scale=0.85)
    tur.box((0.4, 0.55, 0.36), (0.95, 0, 0.32), "paint", bevel=0.03)   # mantlet
    with tur.spinning(GUN, 1.0, 0.32):
        barrel(tur, 1.15, 0.32, 2.6, 0.055, 0.075, fume_at=0, sleeves=2)
        tur.cyl(0.025, 0.7, (1.45, 0.2, 0.3), "X", "metal", segs=6, bevel=0.0)  # coaxial MG
    sight(tur, -0.25, 0.45, th, (0.4, 0.32, 0.3))
    sight(tur, -0.55, -0.35, th, (0.32, 0.3, 0.35))
    hatch(tur, -0.4, 0.0 if fid == "edp" else -0.35, th, r=0.26)
    for s in (-1, 1):
        smoke_launchers(tur, 0.35, s * 0.8, th - 0.12, 3, s * math.radians(35))
    antenna(tur, -0.85, 0.55, th, 2.0)
    if fid == "adc":
        tur.box((1.3, 0.38, 0.42), (-0.1, -1.08, 0.45), "paint", bevel=0.03)  # ATGM box on the left
        tur.box((0.02, 0.26, 0.26), (0.56, -1.08, 0.45), "dark")
        for s in (-1, 1):
            id_panel(tur, -0.5, s * 0.9, 0.3)
        chevron(hull, 0.6, -(W / 2 + 0.06), 0.8)
        chevron(hull, 0.6, (W / 2 + 0.06), 0.8)
    else:
        tur.cyl(0.09, 1.3, (-0.2, 0.0, th + 0.25), "X", "paint", segs=10)  # ATGM tube on the roof
        tur.box((0.2, 0.1, 0.2), (-0.2, 0.0, th + 0.1), "dark")
        era_bricks(hull, L / 2 - 1.45, L / 2 - 0.1, 0, 1.35, rows=1)
        stripes(hull, -L / 2 + 1.8, 1.2, W)
        slat(hull, -L / 2 + 0.3, -L / 2 + 1.3, 0.95, 1.7, body_w + 0.5)
    return hull.finish(f"{fid}_ifv_hull"), tur.finish(f"{fid}_ifv_turret"), ring


def apc(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W, H = 7.9, 2.9, 2.25
    r = 0.55
    axles = [2.5, 1.15, -0.95, -2.3]
    for x in axles:
        for s in (-1, 1):
            tyre(hull, x, s * (W / 2 - 0.21), r, r, 0.42, s)
    nose = 1.4 if fid == "edp" else 0.9
    prof = [(-L / 2, 0.55), (L / 2 - nose, 0.45), (L / 2, 1.35), (L / 2 - 1.5, H), (-L / 2, H)]
    hull.prism(prof, W - 0.45, 0)
    for s in (-1, 1):  # sloped upper sides with bolt-on armour panels
        hull.box((L - 1.6, 0.25, 0.7), (-0.5, s * (W / 2 - 0.2), H - 0.35), "paint",
                 rot=(s * math.radians(-12), 0, 0), bevel=0.04)
        for i in range(5):
            hull.box((1.18, 0.06, 0.5), (-3.3 + 1.25 * i + 0.6, s * (W / 2 - 0.02), H - 0.4), "paint",
                     rot=(s * math.radians(-12), 0, 0), bevel=0.02)
        for x in axles:  # wheel arches
            hull.box((1.35, 0.32, 0.1), (x, s * (W / 2 - 0.12), 1.2), "paint", bevel=0.03)
            hull.box((0.08, 0.32, 0.28), (x - 0.68, s * (W / 2 - 0.12), 1.08), "paint", bevel=0.02)
            hull.box((0.08, 0.32, 0.28), (x + 0.68, s * (W / 2 - 0.12), 1.08), "paint", bevel=0.02)
        hull.box((1.0, 0.03, 0.18), (1.85, s * (W / 2 + 0.05), 1.0), "dark")  # step
        hull.box((0.7, 0.12, 0.9), (-0.1, s * (W / 2 - 0.05), 1.6), "paint", bevel=0.03)  # side hatch
        hull.box((0.05, 0.1, 0.12), (0.2, s * (W / 2 + 0.02), 1.6), "metal")
        headlight(hull, L / 2 - 0.55, s * (W / 2 - 0.4), 1.55)
        hull.box((0.05, 0.18, 0.08), (-L / 2 - 0.03, s * 1.05, 1.95), "red")
        jerrycan(hull, -L / 2 + 0.2, s * 1.15, H, math.pi / 2)

    hull.box((0.12, 1.4, 1.5), (-L / 2 - 0.04, 0, 1.3), "paint", bevel=0.03)  # rear door
    for z in (0.75, 1.85):
        hull.box((0.1, 0.12, 0.14), (-L / 2 - 0.1, -0.62, z), "dark")
    hull.box((0.05, 0.3, 0.05), (-L / 2 - 0.12, 0.45, 1.3), "metal")
    # driver's station: hatch, periscopes, armoured windscreen
    hatch(hull, L / 2 - 1.85, 0.7, H, r=0.28)
    periscopes(hull, L / 2 - 1.55, 0.7, H, 3)
    hull.box((0.35, 0.9, 0.12), (L / 2 - 1.55, 0.7, H - 0.12), "glass", rot=(0, math.radians(-35), 0), bevel=0.01)
    hatch(hull, -0.8, -0.6, H, r=0.32)
    hatch(hull, -2.2, 0.0, H, r=0.32)
    grille(hull, L / 2 - 2.6, -0.55, H + 0.01, 1.0, 0.9, slats=7)
    hull.box((0.5, 0.06, 0.3), (L / 2 - 2.4, -(W / 2 - 0.02), 1.95), "soot")  # exhaust
    tow_hooks(hull, L / 2 - nose * 0.62, 0.75, 0.75)
    antenna(hull, -L / 2 + 0.4, -1.1, H, 2.6)
    antenna(hull, -L / 2 + 0.4, 1.1, H, 2.0)
    tarp_roll(hull, -2.9, 0.0, H, 1.6, kind="cloth")
    ring = (0.6, 0.0, H)
    tur.cyl(0.55, 0.14, (0, 0, 0.07), "Z", "paint", segs=20)  # remote weapon station
    tur.box((0.7, 0.55, 0.42), (0, 0, 0.35), "paint", taper=(0.85, 0.9), bevel=0.04)
    with tur.spinning(GUN, 0.3, 0.4):
        tur.cyl(0.04, 1.6, (0.35 + 0.8, -0.12, 0.4), "X", "metal", segs=8, bevel=0.0)  # 12.7 mm
        tur.cyl(0.06, 0.25, (2.05, -0.12, 0.4), "X", "metal", segs=8)
        tur.box((0.3, 0.1, 0.2), (0.3, -0.38, 0.4), "jerry")
    sight(tur, 0.1, 0.32, 0.42, (0.32, 0.26, 0.26))
    smoke_launchers(tur, -0.1, 0.0, 0.62, 4, math.pi)
    if fid == "adc":
        for s in (-1, 1):
            id_panel(hull, -1.6, s * (W / 2 + 0.02), 1.75)
        chevron(hull, 0.2, -(W / 2 + 0.02), 1.55)
    else:
        stripes(hull, -L / 2 + 2.6, 1.55, W)
        slat(hull, -L / 2 + 0.3, -L / 2 + 2.0, 1.25, 2.05, W - 0.2)
    return hull.finish(f"{fid}_apc_hull"), tur.finish(f"{fid}_apc_turret"), ring


def ltv(fid: str, st: dict):
    hull, tur = Kit(st), Kit(st)
    L, W, H = 5.1, 2.3, 1.95
    r = 0.48
    for x in (1.55, -1.45):
        for s in (-1, 1):
            tyre(hull, x, s * (W / 2 - 0.18), r, r, 0.36, s)
    hull.prism([(-L / 2, 0.55), (L / 2 - 0.2, 0.55), (L / 2, 1.0), (L / 2 - 1.3, 1.25), (-L / 2, 1.25)], W - 0.1, 0)
    cab = [(-1.0, 1.25), (0.95, 1.25), (0.55, H), (-1.4, H)] if fid == "adc" else \
        [(-0.9, 1.25), (1.0, 1.25), (0.45, H), (-1.2, H)]
    hull.prism(cab, W - 0.3, 0, bevel=0.06)
    hull.box((0.05, W - 0.55, 0.42), (0.76 if fid == "adc" else 0.74, 0, 1.6), "glass",
             rot=(0, math.radians(-35), 0), bevel=0.01)  # windscreen
    hull.box((0.06, 0.08, 0.5), (0.76 if fid == "adc" else 0.74, 0, 1.6), "paint",
             rot=(0, math.radians(-35), 0))           # windscreen centre post
    for s in (-1, 1):
        for x0 in (0.2, -0.75):  # side windows, door seams, handles
            hull.box((0.7, 0.03, 0.36), (x0, s * (W / 2 - 0.13), 1.65), "glass", bevel=0.006)
            hull.box((0.02, 0.02, 0.6), (x0 + 0.42, s * (W / 2 - 0.14), 1.45), "dark", bevel=0.0)
            hull.box((0.12, 0.03, 0.03), (x0 - 0.15, s * (W / 2 - 0.13), 1.4), "metal", bevel=0.0)
        for x in (1.55, -1.45):
            hull.box((1.15, 0.3, 0.08), (x, s * (W / 2 - 0.05), 1.06), "paint", bevel=0.02)  # wheel arches
            hull.box((0.06, 0.28, 0.25), (x - 0.58, s * (W / 2 - 0.05), 0.95), "paint", bevel=0.01)
        hull.box((0.1, 0.12, 0.08), (0.75, s * (W / 2 + 0.05), 1.55), "dark")                 # mirror
        hull.bar((0.75, s * (W / 2 - 0.1), 1.5), (0.75, s * (W / 2 + 0.03), 1.55), 0.012)
        headlight(hull, L / 2 - 0.12, s * (W / 2 - 0.3), 0.92)
        hull.box((0.05, 0.12, 0.08), (-L / 2 - 0.02, s * (W / 2 - 0.2), 1.0), "red")
        hull.box((1.2, 0.06, 0.35), (-1.85, s * (W / 2 - 0.08), 1.43), "paint", bevel=0.015)  # bed sides
    hull.box((1.2, W - 0.2, 0.06), (-1.85, 0, 1.28), "dark")  # cargo bed
    hull.box((0.08, W - 0.2, 0.35), (-L / 2 + 0.02, 0, 1.43), "paint")
    tarp_roll(hull, -1.7, 0.0, 1.31, 1.4, kind="cloth", r=0.14)
    jerrycan(hull, -2.2, 0.6, 1.31)
    jerrycan(hull, -2.2, 0.2, 1.31)
    hull.cyl(r, 0.3, (-L / 2 - 0.15, 0.0, 1.0), "X", "rubber", segs=18, bevel=0.05)  # spare wheel (does not turn)
    hull.cyl(r * 0.6, 0.32, (-L / 2 - 0.15, 0.0, 1.0), "X", "solid", segs=14)
    # front: grille, bumper, winch
    for i in range(6):  # grille slats
        hull.box((0.06, 0.06, 0.3), (L / 2 - 0.06, -0.5 + i * 0.2, 0.82), "dark", bevel=0.0)
    hull.box((0.18, W - 0.1, 0.2), (L / 2 - 0.1, 0, 0.6), "dark", bevel=0.03)   # bumper
    hull.box((0.25, 0.5, 0.2), (L / 2 - 0.02, 0, 0.6), "metal", bevel=0.02)     # winch
    for s in (-1, 1):  # bonnet seams
        hull.box((1.2, 0.02, 0.012), (1.8, s * 0.75, 1.255), "dark", bevel=0.0)
    antenna(hull, -1.2, -0.9, H, 2.2)
    ring = (-0.4, 0.0, H)
    tur.cyl(0.5, 0.12, (0, 0, 0.06), "Z", "paint", segs=16)
    for s in (-1, 1):
        tur.box((0.6, 0.04, 0.45), (0.15, s * 0.45, 0.32), "paint", rot=(0, 0, s * math.radians(20)))  # gunner shield
    tur.box((0.08, 0.8, 0.5), (0.45, 0, 0.35), "paint")
    tur.box((0.03, 0.2, 0.12), (0.5, -0.2, 0.47), "glass")
    with tur.spinning(GUN, 0.1, 0.45):
        tur.cyl(0.035, 1.5, (0.3 + 0.75, 0, 0.45), "X", "metal", segs=8, bevel=0.0)  # 12.7 mm
        tur.cyl(0.055, 0.22, (1.9, 0, 0.45), "X", "metal", segs=8)
        tur.box((0.35, 0.12, 0.14), (0.05, 0, 0.45), "metal")
        tur.box((0.25, 0.1, 0.18), (0.05, -0.14, 0.4), "jerry")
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
                             colors_type="SRGB", mesh_smooth_type="OFF", bake_anim=False)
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
