"""Look-dev mock-up scene for Contention (#36).

Builds a street corner from an anonymous terrain extract (tools/terrain/osm_extract.py output)
with a procedural building kit, CC0 Poly Haven materials and props, posed placeholder soldiers,
and renders it in one of several moods. Everything is generated from the extract + a seed, so a
render can be reproduced exactly; no third-party binaries live in git.

    blender -b -P tools/lookdev/build_scene.py -- \
        --extract build/terrain/sochaczew.json --centre 800,700 --half 150 \
        --assets D:/Tools/lookdev --staging tools/lookdev/staging_sochaczew.json \
        --mood overcast --shot rts --out build/lookdev/overcast_rts.png

Coordinates: extract metres, x east, y north; Blender x east, y north, z up (no flips).
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# --------------------------------------------------------------------------- args / setup


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", required=True)
    ap.add_argument("--centre", default="0,0")
    ap.add_argument("--half", type=float, default=150.0)
    ap.add_argument("--assets", required=True)
    ap.add_argument("--staging", default="")
    ap.add_argument("--mood", default="overcast")
    ap.add_argument("--shot", default="rts")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--save-blend", default="")
    # CPU by default: on the home server's 2080 Ti (Blender 5.3, driver 610.88) Cycles faults in volume
    # shading on both CUDA and OptiX (illegal address, nvlddmkm 13/153 driver resets), and a run of those
    # preceded a hard reset of the server on 2026-12-06. Pass --device CUDA only for volume-free scenes.
    ap.add_argument("--device", default="CPU", type=str.upper, choices=("CPU", "CUDA", "OPTIX"),
                    help="CPU (default) | CUDA | OPTIX")
    return ap.parse_args(argv)


A = parse_args()
ASSETS = pathlib.Path(A.assets)
RNG = random.Random(A.seed)
CX, CY = (float(v) for v in A.centre.split(","))
HALF = A.half

bpy.ops.wm.read_factory_settings(use_empty=True)
SCENE = bpy.context.scene
ROOT = SCENE.collection


def coll(name):
    c = bpy.data.collections.new(name)
    ROOT.children.link(c)
    return c


C_PROTO = coll("protos")
C_GROUND = coll("ground")
C_BUILD = coll("buildings")
C_DETAIL = coll("detail")
C_UNITS = coll("units")
C_FX = coll("fx")

# --------------------------------------------------------------------------- moods

MOODS = {
    "overcast": dict(hdri="kloppenheim_07", hdri_strength=1.0, sun=None, fog=0.0022, fog_col=(0.78, 0.8, 0.82),
                     wet=0.25, lit=0.0, lamps=False, fires=1, smoke=2),
    # golden: the haze box is 120 m tall, so a low sun crosses ~120/sin(el) m of it; at 6 deg and 0.003 that
    # left 3% of the sun. 9 deg + 0.0009 keeps about half, which still reads as hazy low light.
    "golden": dict(hdri=None, sky=(9.0, 235.0), sun=(9.0, 235.0, 4.5, (1.0, 0.72, 0.45)), hdri_strength=0.35,
                   fog=0.0009, fog_col=(1.0, 0.86, 0.7), fog_aniso=0.6, wet=0.0, lit=0.0, lamps=False, fires=1, smoke=3),
    "dusk_fire": dict(hdri="the_sky_is_on_fire", hdri_strength=0.35, sun=None, fog=0.0035, fog_col=(0.9, 0.7, 0.6),
                      wet=0.1, lit=0.08, lamps=False, fires=3, smoke=4),
    # HDRIs differ a lot in absolute level (horizontal irradiance at strength 1: kloppenheim 1.03,
    # sky_is_on_fire 2.48, puresky 4.67, misty_pines 8.04). Rain at 0.16 = ~0.75, darker than overcast.
    "rain": dict(hdri="overcast_soil_puresky", hdri_strength=0.16, sun=None, fog=0.0045, fog_col=(0.7, 0.75, 0.8),
                 wet=1.0, lit=0.05, lamps=False, fires=1, smoke=2),
    "night": dict(hdri="misty_pines", hdri_strength=0.015, sun=(25.0, 140.0, 0.04, (0.6, 0.7, 1.0)), fog=0.003,
                  fog_col=(0.6, 0.65, 0.8), wet=0.4, lit=0.22, lamps=True, fires=2, smoke=2, flare=True),
}
M = MOODS[A.mood]

# --------------------------------------------------------------------------- data


def load_extract():
    d = json.load(open(A.extract, encoding="utf-8"))
    out = []
    lim = HALF + 25
    for f in d["features"]:
        pts = [(x - CX, y - CY) for x, y in f["pts"]]
        if any(abs(x) < lim and abs(y) < lim for x, y in pts):
            g = dict(f)
            g["pts"] = pts
            out.append(g)
    return out


FEAT = load_extract()
LAYER = {}
for _f in FEAT:
    LAYER.setdefault(_f["layer"], []).append(_f)
STAGE = json.load(open(A.staging, encoding="utf-8")) if A.staging else {}

# --------------------------------------------------------------------------- node helpers


def sock(node, ident, out=False):
    for s in node.outputs if out else node.inputs:
        if s.identifier == ident or s.name == ident:
            return s
    raise KeyError(f"{node.bl_idname}: {ident}")


def feed(nt, socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        nt.links.new(value, socket)
    else:
        socket.default_value = value


def mix(nt, blend, fac, a, b):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend
    feed(nt, sock(m, "Factor_Float"), fac)
    feed(nt, sock(m, "A_Color"), a)
    feed(nt, sock(m, "B_Color"), b)
    return sock(m, "Result_Color", out=True)


def math_node(nt, op, a, b=0.0, clamp=False):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    feed(nt, m.inputs[0], a)
    feed(nt, m.inputs[1], b)
    return m.outputs[0]


def map_range(nt, v, a, b, c=0.0, d=1.0):
    m = nt.nodes.new("ShaderNodeMapRange")
    feed(nt, m.inputs["Value"], v)
    m.inputs["From Min"].default_value = a
    m.inputs["From Max"].default_value = b
    m.inputs["To Min"].default_value = c
    m.inputs["To Max"].default_value = d
    m.clamp = True
    return m.outputs["Result"]


def noise(nt, vec, scale, detail=4.0, stretch=(1, 1, 1)):
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nt.links.new(vec, mp.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    nt.links.new(mp.outputs[0], n.inputs["Vector"])
    return n.outputs["Fac"]


def tex_size(name):
    info = ASSETS / "tex" / name / "info.json"
    try:
        dims = json.loads(info.read_text(encoding="utf-8")).get("dimensions")
        return max(0.5, dims[0] / 1000.0)
    except (OSError, ValueError, TypeError, IndexError):
        return 2.0


MATS: dict[str, bpy.types.Material] = {}


def new_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    MATS[name] = mat
    return mat, nt, bsdf


def pbr(name, tex, tint=(1, 1, 1), tint_amt=0.0, rough=(0.55, 0.95), grime=0.0, streaks=0.0, dirt=0.0,
        wet=0.0, puddles=0.0, coord="Object", scale=None, rand_tint=0.0, metallic=0.0, markings=False):
    """Tileable PBR material with box projection plus procedural weathering layers."""
    if name in MATS:
        return MATS[name]
    mat, nt, bsdf = new_mat(name)
    N = nt.nodes
    tc = N.new("ShaderNodeTexCoord")
    vec = tc.outputs["UV" if coord == "UV" else "Object"]
    size = scale or tex_size(tex)
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    nt.links.new(vec, mp.inputs["Vector"])

    def img(kind, colour):
        p = ASSETS / "tex" / tex / f"{kind}.jpg"
        if not p.exists():
            return None
        n = N.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(p), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        if coord != "UV":
            n.projection = "BOX"
            n.projection_blend = 0.3
        nt.links.new(mp.outputs[0], n.inputs["Vector"])
        return n

    d = img("diff", True)
    col = d.outputs["Color"] if d else (0.5, 0.5, 0.5, 1)
    if tint_amt:
        col = mix(nt, "MULTIPLY", tint_amt, col, (*tint, 1))
    if rand_tint:
        oi = N.new("ShaderNodeObjectInfo")
        ramp = N.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        palette = [(0.82, 0.74, 0.6), (0.7, 0.72, 0.66), (0.78, 0.66, 0.52), (0.62, 0.64, 0.66), (0.8, 0.78, 0.72)]
        cr.interpolation = "CONSTANT"
        cr.elements[0].color = (*palette[0], 1)
        cr.elements[1].position = 0.999
        cr.elements[1].color = (*palette[-1], 1)
        for i, c in enumerate(palette[1:-1], 1):
            e = cr.elements.new(i / len(palette))
            e.color = (*c, 1)
        nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])
        col = mix(nt, "MULTIPLY", rand_tint, col, ramp.outputs["Color"])
    obj = tc.outputs["Object"]
    if grime:
        ao = N.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = 1.2
        col = mix(nt, "MULTIPLY", grime, col, ao.outputs["AO"])
    if dirt:
        sep = N.new("ShaderNodeSeparateXYZ")
        nt.links.new(obj, sep.inputs[0])
        low = map_range(nt, sep.outputs["Z"], 0.0, 1.6, 1.0, 0.0)
        nz = noise(nt, obj, 1.5)
        fac = math_node(nt, "MULTIPLY", low, map_range(nt, nz, 0.3, 0.7, 0.4, 1.0))
        col = mix(nt, "MIX", math_node(nt, "MULTIPLY", fac, dirt), col, (0.11, 0.095, 0.075, 1))
    if streaks:
        st = noise(nt, obj, 2.5, 3.0, stretch=(1.0, 1.0, 0.12))
        fac = map_range(nt, st, 0.48, 0.68, 0.0, streaks)
        col = mix(nt, "MULTIPLY", fac, col, (0.45, 0.43, 0.4, 1))
    if markings:
        # dashed white centre line on UV (u along road, v across in metres)
        sep = N.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["UV"], sep.inputs[0])
        line = map_range(nt, math_node(nt, "ABSOLUTE", sep.outputs["Y"]), 0.06, 0.08, 1.0, 0.0)
        dash = map_range(nt, math_node(nt, "PINGPONG", sep.outputs["X"], 3.0), 1.4, 1.5, 1.0, 0.0)
        wear = map_range(nt, noise(nt, obj, 3.0), 0.35, 0.6, 0.2, 0.85)
        fac = math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", line, dash), wear)
        col = mix(nt, "MIX", fac, col, (0.75, 0.75, 0.72, 1))
    r = img("rough", False)
    rough_s = map_range(nt, r.outputs["Color"], 0, 1, *rough) if r else rough[1]
    if wet or puddles:
        wetf = wet
        if puddles:
            pn = noise(nt, obj, 0.12, 2.0)
            # ~12% cover: mirror-smooth puddles at grazing angles reflect the whole sky, so wide cover
            # reads as snow, not rain
            pud = map_range(nt, pn, 0.63, 0.67, 0.0, puddles)
            wetf = math_node(nt, "MAXIMUM", pud, wet * 0.6)
        col = mix(nt, "MULTIPLY", math_node(nt, "MULTIPLY", wetf, 0.55), col, (0.35, 0.35, 0.35, 1))
        rough_s = mix_float(nt, wetf, rough_s, 0.04)
    feed(nt, bsdf.inputs["Base Color"], col)
    feed(nt, bsdf.inputs["Roughness"], rough_s)
    bsdf.inputs["Metallic"].default_value = metallic
    nrm = img("nor", False)
    if nrm:
        nm = N.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.8
        nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mix_float(nt, fac, a, b):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "FLOAT"
    feed(nt, sock(m, "Factor_Float"), fac)
    feed(nt, sock(m, "A_Float"), a)
    feed(nt, sock(m, "B_Float"), b)
    return sock(m, "Result_Float", out=True)


def flat(name, color, rough=0.6, metallic=0.0, emit=None, emit_strength=0.0, alpha=None, rand_hue=None):
    if name in MATS:
        return MATS[name]
    mat, nt, bsdf = new_mat(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    if rand_hue:
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        els = ramp.color_ramp.elements
        els[0].color = (*rand_hue[0], 1)
        els[1].position = 0.999
        els[1].color = (*rand_hue[-1], 1)
        for i, c in enumerate(rand_hue[1:-1], 1):
            els.new(i / len(rand_hue)).color = (*c, 1)
        nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    if alpha is not None:
        bsdf.inputs["Alpha"].default_value = alpha
    return mat


def glass_mat():
    """Dark window glass; a random share of instances glow warm (lit rooms) when M['lit'] > 0."""
    if "glass" in MATS:
        return MATS["glass"]
    mat, nt, bsdf = new_mat("glass")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.025, 0.03, 1)
    bsdf.inputs["Roughness"].default_value = 0.08
    bsdf.inputs["Specular IOR Level"].default_value = 0.8
    if M.get("lit"):
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        on = math_node(nt, "GREATER_THAN", oi.outputs["Random"], 1.0 - M["lit"])
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.62, 0.32, 1)
        nt.links.new(math_node(nt, "MULTIPLY", on, 6.0), bsdf.inputs["Emission Strength"])
    return mat


# --------------------------------------------------------------------------- geometry helpers


def mesh_obj(name, verts, faces, mats, mat_idx=None, collection=None, uvs=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if mat_idx:
        me.polygons.foreach_set("material_index", mat_idx)
    if uvs is not None:
        uv = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                uv.data[li].uv = uvs[me.loops[li].vertex_index]
    if smooth:
        me.shade_smooth()
    me.update()
    ob = bpy.data.objects.new(name, me)
    (collection or C_DETAIL).objects.link(ob)
    return ob


def seg_len(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def offsets(pts):
    """Unit left-normals per vertex with miter scaling (clamped)."""
    out = []
    n = len(pts)
    for i in range(n):
        dirs = []
        if i > 0:
            dirs.append(Vector((pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])).normalized())
        if i < n - 1:
            dirs.append(Vector((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])).normalized())
        t = sum(dirs, Vector((0, 0))).normalized() if dirs else Vector((1, 0))
        if t.length == 0:
            t = dirs[0]
        nrm = Vector((-t.y, t.x))
        miter = 1.0
        if len(dirs) == 2:
            miter = min(2.0, 1.0 / max(0.3, dirs[0].dot(t)))
        out.append(nrm * miter)
    return out


def strip(name, pts, a, b, z0, z1, mat, collection=None):
    """Prism along a polyline between signed offsets a<b (left positive), from z0 to z1. UV = (along, across)."""
    if len(pts) < 2:
        return None
    nr = offsets(pts)
    verts, uvs, faces = [], [], []
    acc = 0.0
    for i, (p, n) in enumerate(zip(pts, nr)):
        if i:
            acc += math.dist(pts[i - 1], p)
        for off in (a, b):
            for z in (z1, z0):
                verts.append((p[0] + n.x * off, p[1] + n.y * off, z))
                uvs.append((acc, off if z == z1 else off + (z1 - z0)))
    for i in range(len(pts) - 1):
        k, j = 4 * i, 4 * (i + 1)
        # vertex order per station: a-top, a-bot, b-top, b-bot
        # counter-clockwise seen from outside, so normals face out
        faces.append((k + 0, j + 0, j + 2, k + 2))      # top
        faces.append((k + 1, k + 3, j + 3, j + 1))      # bottom
        faces.append((j + 2, j + 3, k + 3, k + 2))      # side b (left)
        faces.append((k + 1, j + 1, j + 0, k + 0))      # side a (right)
    return mesh_obj(name, verts, faces, [mat], collection=collection, uvs=uvs)


def wall_strip(name, pts, h, thick, mat, z0=0.0):
    return strip(name, pts, -thick / 2, thick / 2, z0, z0 + h, mat)


def poly_area(pts):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def clean_ring(pts):
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    out = []
    for p in pts:
        if not out or math.dist(out[-1], p) > 0.05:
            out.append(tuple(p))
    if len(out) > 2 and math.dist(out[0], out[-1]) < 0.05:
        out.pop()
    if len(out) >= 3 and poly_area(out) < 0:
        out.reverse()
    return out


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def obb(points):
    """Minimum-area oriented box: (cx, cy, angle, length, width) with length >= width."""
    h = hull(points)
    best = None
    for a, b in zip(h, h[1:] + h[:1]):
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        c, s = math.cos(-ang), math.sin(-ang)
        xs = [p[0] * c - p[1] * s for p in h]
        ys = [p[0] * s + p[1] * c for p in h]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if best is None or area < best[0]:
            mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
            cxr, cyr = mx * math.cos(ang) - my * math.sin(ang), mx * math.sin(ang) + my * math.cos(ang)
            best = (area, cxr, cyr, ang, max(xs) - min(xs), max(ys) - min(ys))
    _, cx, cy, ang, L, W = best
    if W > L:
        ang += math.pi / 2
        L, W = W, L
    return cx, cy, ang, L, W


# --------------------------------------------------------------------------- instancing


def instancer(name, proto, items, collection=None):
    """One mesh of points + Geometry Nodes instancing `proto` at each (x, y, z, rot_z, scale)."""
    if not items:
        return None
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, z) for x, y, z, _r, _s in items], [], [])
    rot = me.attributes.new("rot", "FLOAT", "POINT")
    scl = me.attributes.new("scl", "FLOAT", "POINT")
    rot.data.foreach_set("value", [r for *_x, r, _s in items])
    scl.data.foreach_set("value", [s for *_x, s in items])
    ob = bpy.data.objects.new(name, me)
    (collection or C_DETAIL).objects.link(ob)
    ng = bpy.data.node_groups.new(name + "_gn", "GeometryNodeTree")
    if hasattr(ng, "is_modifier"):
        ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    oi = N.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto
    oi.transform_space = "ORIGINAL"
    if "As Instance" in oi.inputs:
        oi.inputs["As Instance"].default_value = True
    iop = N.new("GeometryNodeInstanceOnPoints")
    ra = N.new("GeometryNodeInputNamedAttribute")
    ra.data_type = "FLOAT"
    ra.inputs["Name"].default_value = "rot"
    sa = N.new("GeometryNodeInputNamedAttribute")
    sa.data_type = "FLOAT"
    sa.inputs["Name"].default_value = "scl"
    cx = N.new("ShaderNodeCombineXYZ")
    L.new(ra.outputs["Attribute"], cx.inputs["Z"])
    rot_in = iop.inputs["Rotation"]
    try:
        e2r = N.new("FunctionNodeEulerToRotation")
        L.new(cx.outputs[0], e2r.inputs[0])
        L.new(e2r.outputs[0], rot_in)
    except RuntimeError:
        L.new(cx.outputs[0], rot_in)
    L.new(gi.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(sa.outputs["Attribute"], iop.inputs["Scale"])
    L.new(iop.outputs["Instances"], go.inputs[0])
    mod = ob.modifiers.new("inst", "NODES")
    mod.node_group = ng
    return ob


def stash(ob):
    """Move a prototype out of sight; instancers use its original (local) geometry."""
    for c in ob.users_collection:
        c.objects.unlink(ob)
    C_PROTO.objects.link(ob)
    ob.location = (0, 0, -2000)
    return ob


class Builder:
    """Accumulates boxes / cylinders into one bmesh with material indices."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats: list = []

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _tag(self, before, mat):
        mi = self._mi(mat)
        for f in self.bm.faces:
            if f.index == -1 or f not in before:
                f.material_index = mi

    def box(self, mat, centre, size, rot=None, along=None):
        before = set(self.bm.faces)
        m = Matrix.Translation(centre)
        if along is not None:
            m = m @ Vector((0, 0, 1)).rotation_difference(along.normalized()).to_matrix().to_4x4()
        elif isinstance(rot, tuple):
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        elif rot is not None:
            m = m @ Matrix.Rotation(rot, 4, "Z")
        m = m @ Matrix.Diagonal((*size, 1))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._tag(before, mat)

    def cyl(self, mat, a, b, r, seg=8, r2=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        if d.length < 1e-4:
            return
        before = set(self.bm.faces)
        m = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                              depth=d.length, matrix=m)
        self._tag(before, mat)

    def sphere(self, mat, c, r, scale=(1, 1, 1), seg=10):
        before = set(self.bm.faces)
        m = Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1))
        bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=max(4, seg // 2), radius=r, matrix=m)
        self._tag(before, mat)

    def quad(self, mat, pts):
        before = set(self.bm.faces)
        vs = [self.bm.verts.new(p) for p in pts]
        self.bm.faces.new(vs)
        self._tag(before, mat)

    def finish(self, name, collection=None, smooth=False):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        if smooth:
            me.shade_smooth()
        ob = bpy.data.objects.new(name, me)
        (collection or C_DETAIL).objects.link(ob)
        return ob


def import_gltf(name, height=None, length=None, pick_tallest=False):
    """Import a Poly Haven glTF, join it into one mesh (or keep only the tallest piece of a
    modular set), base-centre it, scale to a target size."""
    folder = ASSETS / "models" / name
    files = list(folder.glob("*.gltf"))
    if not files:
        print(f"[lookdev] missing model {name}")
        return None
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=str(files[0]))
    except RuntimeError as exc:
        print(f"[lookdev] could not import {name}: {exc}")
        return None
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    for o in meshes:
        o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
    if pick_tallest:
        meshes = [max(meshes, key=lambda o: max(v.co.z for v in o.data.vertices) - min(v.co.z for v in o.data.vertices))]
    ob = meshes[0]
    if len(meshes) > 1:
        with bpy.context.temp_override(active_object=ob, selected_editable_objects=meshes, selected_objects=meshes):
            bpy.ops.object.join()
    keep = ob.name
    for nm in [o.name for o in bpy.data.objects if o.name != keep]:
        o = bpy.data.objects.get(nm)
        if o is not None and o not in before:
            bpy.data.objects.remove(o, do_unlink=True)
    ob = bpy.data.objects[keep]
    vs = [v.co for v in ob.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mxv = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    ob.data.transform(Matrix.Translation((-(mn.x + mxv.x) / 2, -(mn.y + mxv.y) / 2, -mn.z)))
    s = 1.0
    if height:
        s = height / max(1e-3, mxv.z - mn.z)
    elif length:
        s = length / max(1e-3, max(mxv.x - mn.x, mxv.y - mn.y))
    ob.data.transform(Matrix.Diagonal((s, s, s, 1)))
    ob.name = "proto_" + name
    return stash(ob)


# --------------------------------------------------------------------------- materials

MAT = {}


def init_materials():
    w = M["wet"]
    MAT["ground"] = ground_mat(w)
    MAT["grass"] = pbr("grass", "forrest_ground_01", tint=(0.75, 0.8, 0.6), tint_amt=1.0, rough=(0.8, 1.0))
    MAT["asphalt"] = pbr("asphalt", "asphalt_02", rough=(0.55, 0.95), wet=w, puddles=w, dirt=0.0)
    MAT["asphalt_main"] = pbr("asphalt_main", "asphalt_02", rough=(0.55, 0.95), wet=w, puddles=w, coord="UV",
                              scale=4.0, markings=True)
    MAT["asphalt_old"] = pbr("asphalt_old", "asphalt_04", rough=(0.6, 1.0), wet=w, puddles=w * 1.2)
    MAT["paving"] = pbr("paving", "concrete_floor_worn_001", rough=(0.6, 0.95), wet=w * 0.8, puddles=w * 0.5)
    MAT["kerb"] = pbr("kerb", "concrete_wall_003", tint=(0.8, 0.8, 0.8), tint_amt=1.0)
    MAT["path"] = pbr("path", "gravel_concrete_03", rough=(0.7, 1.0), wet=w * 0.7)
    MAT["plaster"] = pbr("plaster", "painted_plaster_wall", grime=1.0, streaks=0.8, dirt=0.9, rand_tint=1.0,
                         wet=w * 0.3)
    MAT["plaster_rough"] = pbr("plaster_rough", "white_rough_plaster", grime=1.0, streaks=0.9, dirt=1.0,
                               rand_tint=1.0, wet=w * 0.3)
    MAT["plaster_grey"] = pbr("plaster_grey", "grey_plaster", grime=1.0, streaks=1.0, dirt=1.0, wet=w * 0.3)
    MAT["panel"] = pbr("panel", "concrete_wall_003", tint=(0.85, 0.83, 0.78), tint_amt=1.0, grime=1.0, streaks=1.0,
                       dirt=0.8, rand_tint=0.6, wet=w * 0.3)
    MAT["brick"] = pbr("brick", "red_brick_03", grime=0.8, streaks=0.6, dirt=0.8, wet=w * 0.3)
    MAT["brick_factory"] = pbr("brick_factory", "factory_brick", grime=0.8, streaks=0.8, dirt=0.8)
    MAT["concrete"] = pbr("concrete", "cracked_concrete_wall", grime=0.8, streaks=0.8, dirt=0.8, wet=w * 0.3)
    MAT["roof_clay"] = pbr("roof_clay", "clay_roof_tiles_02", grime=0.7, streaks=0.4, wet=w * 0.5)
    MAT["roof_red"] = pbr("roof_red", "roof_tiles_14", grime=0.7, streaks=0.4, wet=w * 0.5)
    MAT["roof_grey"] = pbr("roof_grey", "grey_roof_tiles_02", grime=0.7, streaks=0.4, wet=w * 0.5)
    MAT["roof_flat"] = pbr("roof_flat", "bitumen", rough=(0.6, 0.95), wet=w, puddles=w)
    MAT["roof_tin"] = pbr("roof_tin", "corrugated_iron_02", metallic=0.3, grime=0.5, streaks=0.5, wet=w * 0.5)
    MAT["shutter"] = pbr("shutter", "rusted_shutter", metallic=0.4, grime=0.6, dirt=0.6)
    MAT["metal_rust"] = pbr("metal_rust", "rusty_metal_sheet", metallic=0.5)
    MAT["planks"] = pbr("planks", "weathered_planks", grime=0.5)
    MAT["frame"] = flat("frame", (0.62, 0.6, 0.56), rough=0.5)
    MAT["frame_dark"] = flat("frame_dark", (0.12, 0.1, 0.08), rough=0.5)
    MAT["glass"] = glass_mat()
    MAT["sill"] = flat("sill", (0.42, 0.41, 0.4), rough=0.8)
    MAT["door"] = flat("door", (0.2, 0.15, 0.11), rough=0.6, rand_hue=[(0.2, 0.15, 0.11), (0.12, 0.16, 0.14),
                                                                       (0.3, 0.28, 0.25), (0.1, 0.1, 0.12)])
    MAT["railing"] = flat("railing", (0.16, 0.16, 0.15), rough=0.5, metallic=0.6)
    MAT["balcony"] = pbr("balcony", "concrete_wall_003", grime=1.0, streaks=1.0, dirt=0.5)
    MAT["hedge"] = flat("hedge", (0.05, 0.08, 0.035), rough=0.9)
    MAT["sign"] = flat("sign", (0.35, 0.33, 0.3), rough=0.7, rand_hue=[(0.42, 0.18, 0.12), (0.18, 0.25, 0.3),
                                                                       (0.35, 0.33, 0.25), (0.22, 0.3, 0.2)])
    MAT["car"] = flat("car", (0.4, 0.4, 0.4), rough=0.35, metallic=0.4,
                      rand_hue=[(0.32, 0.31, 0.3), (0.12, 0.13, 0.15), (0.35, 0.1, 0.08), (0.45, 0.44, 0.42),
                                (0.1, 0.18, 0.25), (0.2, 0.22, 0.12), (0.55, 0.55, 0.53)])
    MAT["car_burnt"] = flat("car_burnt", (0.05, 0.045, 0.04), rough=0.9, metallic=0.3)
    MAT["tyre"] = flat("tyre", (0.03, 0.03, 0.03), rough=0.8)
    MAT["camo"] = camo_mat()
    MAT["kit"] = flat("kit", (0.12, 0.13, 0.09), rough=0.85)
    MAT["skin"] = flat("skin", (0.42, 0.3, 0.24), rough=0.6)
    MAT["gun"] = flat("gun", (0.03, 0.03, 0.03), rough=0.5, metallic=0.5)
    MAT["rubble"] = pbr("rubble", "cracked_concrete_wall", grime=1.0, dirt=0.6, rand_tint=0.6)
    MAT["rubble_brick"] = pbr("rubble_brick", "red_brick_03", grime=1.0, rand_tint=0.4)
    MAT["wire"] = flat("wire", (0.02, 0.02, 0.02), rough=0.6)
    MAT["interior"] = flat("interior", (0.06, 0.055, 0.05), rough=0.9)
    MAT["scorch"] = flat("scorch", (0.02, 0.018, 0.016), rough=0.95)


def ground_mat(w):
    """Unkempt grass with worn mud patches (gardens, verges, waste ground)."""
    grass = pbr("ground_grass", "forrest_ground_01", tint=(0.62, 0.7, 0.42), tint_amt=1.0, rough=(0.8, 1.0))
    mud = pbr("ground_mud", "brown_mud_leaves_01", rough=(0.7, 1.0), wet=w * 0.5, puddles=w * 0.8)
    mat, nt, _bsdf = new_mat("ground")
    nt.nodes.remove(_bsdf)
    out = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    fac = map_range(nt, noise(nt, tc.outputs["Object"], 0.05, 5.0), 0.5, 0.62, 0.0, 1.0)
    # mix the two materials' closures (their node trees are copied in)
    sg = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fac, sg.inputs["Fac"])
    for i, sub in ((1, grass), (2, mud)):
        nested = _clone_tree(sub, nt)
        nt.links.new(nested, sg.inputs[i])
    nt.links.new(sg.outputs[0], out.inputs["Surface"])
    return mat


def _clone_tree(src, nt):
    """Copy a material's node tree into nt; return its BSDF output socket."""
    mapping = {}
    for n in src.node_tree.nodes:
        if n.bl_idname == "ShaderNodeOutputMaterial":
            continue
        c = nt.nodes.new(n.bl_idname)
        for attr in ("data_type", "blend_type", "operation", "projection", "projection_blend", "image",
                     "use_clamp", "clamp", "interpolation"):
            if hasattr(n, attr):
                try:
                    setattr(c, attr, getattr(n, attr))
                except (AttributeError, TypeError):
                    pass
        if n.bl_idname == "ShaderNodeValToRGB":
            cr, sr = c.color_ramp, n.color_ramp
            cr.interpolation = sr.interpolation
            while len(cr.elements) < len(sr.elements):
                cr.elements.new(0.5)
            for e, s in zip(cr.elements, sr.elements):
                e.position, e.color = s.position, s.color
        for si, so in zip(n.inputs, c.inputs):
            if hasattr(si, "default_value") and not si.is_linked:
                try:
                    so.default_value = si.default_value
                except (AttributeError, TypeError, ValueError):
                    pass
        mapping[n.name] = c
    bsdf_out = None
    for l in src.node_tree.links:
        if l.to_node.bl_idname == "ShaderNodeOutputMaterial":
            bsdf_out = mapping[l.from_node.name].outputs[l.from_socket.identifier]
            continue
        fo = [s for s in mapping[l.from_node.name].outputs if s.identifier == l.from_socket.identifier][0]
        ti = [s for s in mapping[l.to_node.name].inputs if s.identifier == l.to_socket.identifier][0]
        nt.links.new(fo, ti)
    return bsdf_out


def camo_mat():
    """Muted, low-contrast woodland-ish pattern: reads as uniform at RTS range, pattern up close."""
    mat, nt, bsdf = new_mat("camo")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = noise(nt, tc.outputs["Object"], 9.0, 2.0)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].color = (0.11, 0.12, 0.08, 1)
    cr.elements[1].position = 0.62
    cr.elements[1].color = (0.2, 0.19, 0.13, 1)
    cr.elements.new(0.45).color = (0.15, 0.16, 0.1, 1)
    nt.links.new(n, ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    return mat


# --------------------------------------------------------------------------- prototypes (building kit)

P = {}


def proto_window(name, w=1.2, h=1.45, shop=False):
    b = Builder()
    fm = MAT["frame_dark"] if shop else MAT["frame"]
    t = 0.07
    d = 0.09
    # frame (x = depth outward, y = width, z = height); origin at sill centre on the wall plane
    b.box(fm, (d / 2, 0, h - t / 2), (d, w, t))
    b.box(fm, (d / 2, 0, t / 2), (d, w, t))
    b.box(fm, (d / 2, -w / 2 + t / 2, h / 2), (d, t, h))
    b.box(fm, (d / 2, w / 2 - t / 2, h / 2), (d, t, h))
    if not shop:
        b.box(fm, (d / 2, 0, h / 2), (d * 0.8, 0.05, h - 2 * t))
        b.box(fm, (d / 2, 0, h * 0.68), (d * 0.8, w - 2 * t, 0.04))
    b.box(MAT["glass"], (0.03, 0, h / 2), (0.01, w - 2 * t + 0.01, h - 2 * t + 0.01))
    if not shop:
        b.box(MAT["sill"], (0.09, 0, -0.03), (0.2, w + 0.16, 0.06))
        b.box(MAT["sill"], (0.04, 0, h + 0.06), (0.08, w + 0.2, 0.12))  # lintel band
    else:
        b.box(MAT["sign"], (0.06, 0, h + 0.35), (0.1, w + 0.2, 0.5))     # blank fascia, no text (ADR-0008)
    return stash(b.finish(name))


def proto_door():
    b = Builder()
    w, h = 1.0, 2.1
    b.box(MAT["frame"], (0.05, 0, h + 0.05), (0.1, w + 0.2, 0.1))
    b.box(MAT["frame"], (0.05, -w / 2 - 0.05, h / 2), (0.1, 0.1, h))
    b.box(MAT["frame"], (0.05, w / 2 + 0.05, h / 2), (0.1, 0.1, h))
    b.box(MAT["door"], (0.02, 0, h / 2), (0.04, w, h))
    b.box(MAT["sill"], (0.35, 0, 0.08), (0.7, w + 0.6, 0.16))   # step
    b.box(MAT["frame_dark"], (0.6, 0, h + 0.25), (1.0, w + 0.5, 0.06))  # small canopy
    return stash(b.finish("proto_door"))


def proto_garage_door():
    b = Builder()
    b.box(MAT["shutter"], (0.03, 0, 1.05), (0.06, 2.4, 2.1))
    b.box(MAT["sill"], (0.05, 0, 2.17), (0.1, 2.6, 0.14))
    return stash(b.finish("proto_garage_door"))


def proto_balcony():
    b = Builder()
    w, dpt = 2.6, 1.1
    b.box(MAT["balcony"], (dpt / 2, 0, 0), (dpt, w, 0.16))
    b.box(MAT["balcony"], (dpt - 0.03, 0, 0.55), (0.06, w, 0.9))      # solid front (panel-block style)
    b.box(MAT["railing"], (dpt / 2, -w / 2 + 0.02, 0.55), (dpt, 0.04, 0.9))
    b.box(MAT["railing"], (dpt / 2, w / 2 - 0.02, 0.55), (dpt, 0.04, 0.9))
    return stash(b.finish("proto_balcony"))


def proto_dish():
    b = Builder()
    b.sphere(MAT["sill"], (0.25, 0, 0), 0.32, scale=(0.25, 1, 1), seg=12)
    b.cyl(MAT["railing"], (0.0, 0, 0), (0.25, 0, 0), 0.02)
    return stash(b.finish("proto_dish"))


def proto_chimney():
    b = Builder()
    b.box(MAT["brick"], (0, 0, 0.9), (0.5, 0.6, 1.8))
    b.box(MAT["sill"], (0, 0, 1.83), (0.62, 0.72, 0.08))
    return stash(b.finish("proto_chimney"))


def proto_car():
    b = Builder()
    L, W = 4.1, 1.72
    b.box(MAT["car"], (0, 0, 0.62), (L, W, 0.62))
    b.box(MAT["car"], (-0.25, 0, 1.12), (2.2, W - 0.12, 0.5))
    b.box(MAT["glass"], (-0.25, 0, 1.12), (2.25, W - 0.1, 0.42))
    for x in (-1.3, 1.3):
        for y in (-0.78, 0.78):
            b.cyl(MAT["tyre"], (x, y - 0.1, 0.32), (x, y + 0.1, 0.32), 0.32, seg=12)
    b.box(MAT["frame_dark"], (L / 2, 0, 0.5), (0.06, W - 0.1, 0.18))
    b.box(MAT["frame_dark"], (-L / 2, 0, 0.5), (0.06, W - 0.1, 0.18))
    return stash(b.finish("proto_car"))


def proto_burnt_car():
    b = Builder()
    L, W = 4.1, 1.72
    b.box(MAT["car_burnt"], (0, 0, 0.45), (L, W, 0.55))
    b.box(MAT["car_burnt"], (-0.25, 0, 0.95), (2.2, W - 0.12, 0.45))
    b.box(MAT["interior"], (-0.25, 0, 1.0), (2.25, W - 0.09, 0.32))
    for x in (-1.3, 1.3):
        for y in (-0.8, 0.8):
            b.cyl(MAT["metal_rust"], (x, y - 0.08, 0.22), (x, y + 0.08, 0.22), 0.25, seg=10)
    return stash(b.finish("proto_burnt_car"))


def proto_post(h=1.6):
    b = Builder()
    b.box(MAT["railing"], (0, 0, h / 2), (0.06, 0.06, h))
    return stash(b.finish(f"proto_post_{h}"))


# soldier poses: joint positions (x forward, y left, z up), metres
POSES = {
    "stand_aim": dict(
        footL=(0.15, 0.14, 0.05), footR=(-0.22, -0.13, 0.05), kneeL=(0.12, 0.13, 0.5), kneeR=(-0.13, -0.12, 0.5),
        hipL=(0.0, 0.1, 0.95), hipR=(0.0, -0.1, 0.95), chest=(0.08, 0.0, 1.38), neck=(0.1, 0.0, 1.53),
        head=(0.15, 0.0, 1.66), shL=(0.1, 0.19, 1.44), shR=(0.06, -0.19, 1.44), elL=(0.38, 0.1, 1.25),
        haL=(0.58, 0.0, 1.38), elR=(0.12, -0.33, 1.3), haR=(0.3, -0.12, 1.38),
        butt=(0.06, -0.15, 1.44), muzzle=(1.02, -0.05, 1.5)),
    "kneel_aim": dict(
        footL=(0.42, 0.14, 0.05), footR=(-0.45, -0.12, 0.06), kneeL=(0.42, 0.14, 0.5), kneeR=(0.05, -0.12, 0.09),
        hipL=(0.0, 0.1, 0.6), hipR=(0.0, -0.1, 0.6), chest=(0.12, 0.0, 1.02), neck=(0.15, 0.0, 1.17),
        head=(0.2, 0.0, 1.3), shL=(0.14, 0.19, 1.08), shR=(0.1, -0.19, 1.08), elL=(0.42, 0.13, 0.84),
        haL=(0.62, 0.0, 1.0), elR=(0.14, -0.32, 0.93), haR=(0.34, -0.12, 1.01),
        butt=(0.1, -0.15, 1.08), muzzle=(1.05, -0.05, 1.13)),
    "move": dict(
        footL=(0.36, 0.13, 0.06), footR=(-0.38, -0.13, 0.18), kneeL=(0.4, 0.13, 0.46), kneeR=(-0.05, -0.13, 0.45),
        hipL=(0.0, 0.1, 0.84), hipR=(0.0, -0.1, 0.84), chest=(0.24, 0.0, 1.22), neck=(0.3, 0.0, 1.36),
        head=(0.36, 0.0, 1.47), shL=(0.26, 0.19, 1.29), shR=(0.22, -0.19, 1.29), elL=(0.48, 0.14, 1.04),
        haL=(0.62, 0.02, 1.1), elR=(0.18, -0.3, 1.08), haR=(0.38, -0.12, 1.14),
        butt=(0.24, -0.15, 1.2), muzzle=(1.0, 0.02, 0.98)),
    "prone": dict(
        footL=(-1.25, 0.25, 0.08), footR=(-1.25, -0.25, 0.08), kneeL=(-0.8, 0.2, 0.1), kneeR=(-0.8, -0.2, 0.1),
        hipL=(-0.35, 0.1, 0.16), hipR=(-0.35, -0.1, 0.16), chest=(0.15, 0.0, 0.22), neck=(0.3, 0.0, 0.3),
        head=(0.42, 0.0, 0.36), shL=(0.2, 0.2, 0.25), shR=(0.2, -0.2, 0.25), elL=(0.5, 0.25, 0.08),
        haL=(0.75, 0.03, 0.25), elR=(0.4, -0.3, 0.08), haR=(0.5, -0.1, 0.27),
        butt=(0.24, -0.14, 0.28), muzzle=(1.25, -0.02, 0.32)),
}


def proto_soldier(pose):
    J = {k: Vector(v) for k, v in POSES[pose].items()}
    b = Builder()
    cm, kit, skin, gun = MAT["camo"], MAT["kit"], MAT["skin"], MAT["gun"]
    pelvis = (J["hipL"] + J["hipR"]) / 2
    for s in "LR":
        b.cyl(cm, J["hip" + s], J["knee" + s], 0.085)
        b.cyl(cm, J["knee" + s], J["foot" + s] + Vector((0, 0, 0.06)), 0.068)
        b.sphere(cm, J["knee" + s], 0.075, seg=8)
        boot_dir = Vector((0.12, 0, 0)) if pose != "prone" else Vector((0, 0, -0.05))
        b.box(kit, J["foot" + s] + boot_dir * 0.5, (0.28, 0.11, 0.11))
        b.cyl(cm, J["sh" + s], J["el" + s], 0.06)
        b.cyl(cm, J["el" + s], J["ha" + s], 0.05)
        b.sphere(skin, J["ha" + s], 0.045, seg=6)
    spine = J["chest"] - pelvis
    b.box(cm, (pelvis + J["chest"]) / 2, (0.36, 0.26, spine.length + 0.12), along=spine)
    # plate carrier + pouches + small pack
    b.box(kit, (pelvis + J["chest"] * 2) / 3 + Vector((0.03, 0, 0)), (0.4, 0.32, spine.length * 0.75), along=spine)
    b.box(kit, pelvis.lerp(J["chest"], 0.35) + Vector((0.16, 0, 0)), (0.14, 0.3, 0.16), along=spine)
    b.box(kit, pelvis.lerp(J["chest"], 0.6) + Vector((-0.2, 0, 0)), (0.16, 0.28, 0.34), along=spine)
    b.cyl(cm, J["chest"], J["neck"], 0.06)
    b.sphere(skin, J["head"], 0.105, scale=(1, 0.9, 1.1), seg=10)
    b.sphere(kit, J["head"] + Vector((-0.01, 0, 0.04)), 0.135, scale=(1.05, 1.0, 0.82), seg=12)   # helmet
    b.cyl(gun, J["butt"], J["muzzle"], 0.026, seg=6)
    m = J["butt"].lerp(J["muzzle"], 0.35)
    b.box(gun, m + Vector((0, 0, -0.08)), (0.07, 0.035, 0.16))                                     # magazine
    b.box(gun, J["butt"].lerp(J["muzzle"], 0.45) + Vector((0, 0, 0.05)), (0.12, 0.03, 0.05))      # optic
    return stash(b.finish("proto_soldier_" + pose, smooth=False))


def init_protos():
    P["window"] = proto_window("proto_window")
    P["window_small"] = proto_window("proto_window_small", w=0.9, h=1.2)
    P["window_wide"] = proto_window("proto_window_wide", w=1.8, h=1.45)
    P["shop"] = proto_window("proto_shop", w=2.4, h=2.2, shop=True)
    P["door"] = proto_door()
    P["garage_door"] = proto_garage_door()
    P["balcony"] = proto_balcony()
    P["dish"] = proto_dish()
    P["chimney"] = proto_chimney()
    P["car"] = proto_car()
    P["burnt_car"] = proto_burnt_car()
    P["post"] = proto_post(1.6)
    for pose in POSES:
        P["sold_" + pose] = proto_soldier(pose)
    P["lamp"] = import_gltf("street_lamp_01", height=7.5)
    P["pole"] = import_gltf("modular_electricity_poles", height=9.0, pick_tallest=True)
    P["tree"] = import_gltf("tree_small_02", height=9.0)
    P["fir"] = import_gltf("fir_tree_01", height=12.0)
    P["shrub"] = import_gltf("shrub_sorrel_01", height=1.3)
    P["bin"] = import_gltf("metal_trash_can", height=1.0)
    P["barrel"] = import_gltf("Barrel_01", height=0.9)
    P["tyre"] = import_gltf("old_tyre", length=0.7)
    P["box"] = import_gltf("cardboard_box_01", length=0.5)
    P["aircon"] = import_gltf("exterior_aircon_unit", length=0.85)
    P["utility"] = import_gltf("utility_box_02", height=1.3)


# --------------------------------------------------------------------------- roads


ROAD_MAT = {"road_main": "asphalt_main", "road_local": "asphalt", "road_service": "asphalt_old", "path": "path"}
PAVED = ("road_main", "road_local")
SEGS: list[tuple] = []   # (ax, ay, bx, by, half_width) carriageway segments for clearance tests


def build_seg_index():
    for layer in ("road_main", "road_local", "road_service"):
        for f in LAYER.get(layer, []):
            if f.get("under"):
                continue
            w = f.get("width_m", 6.0)
            for a, b in zip(f["pts"], f["pts"][1:]):
                SEGS.append((a[0], a[1], b[0], b[1], w / 2))


def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def on_carriageway(x, y, pad=0.0, skip=None):
    for s in SEGS:
        if s is skip:
            continue
        if dist_seg(x, y, *s[:4]) < s[4] + pad:
            return True
    return False


def resample(pts, step):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        n = max(1, int(L / step))
        for i in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n))
    return out


def offset_line(pts, off):
    nr = offsets(pts)
    return [(p[0] + n.x * off, p[1] + n.y * off) for p, n in zip(pts, nr)]


def runs_off_road(pts, own_half, pad):
    """Split a (pavement) line into runs that do not cross another carriageway."""
    runs, cur = [], []
    for p in pts:
        bad = False
        for s in SEGS:
            d = dist_seg(p[0], p[1], *s[:4])
            if d < s[4] + pad and abs(d - own_half) > 0.5 and d < own_half:
                bad = True
                break
            if d < s[4] - 0.2:
                bad = True
                break
        if bad:
            if len(cur) > 1:
                runs.append(cur)
            cur = []
        else:
            cur.append(p)
    if len(cur) > 1:
        runs.append(cur)
    return runs


def build_roads():
    build_seg_index()
    n = 0
    for layer in ("road_main", "road_local", "road_service", "path"):
        for f in LAYER.get(layer, []):
            if f.get("under") or len(f["pts"]) < 2:
                continue
            w = f.get("width_m", 6.0)
            z = {"road_main": 0.04, "road_local": 0.035, "road_service": 0.03, "path": 0.025}[layer]
            strip(f"road_{n}", f["pts"], -w / 2, w / 2, -0.2, z, MAT[ROAD_MAT[layer]], C_GROUND)
            n += 1
            if layer in PAVED:
                fine = resample(f["pts"], 1.0)
                for side in (1, -1):
                    line = offset_line(fine, side * (w / 2 + 1.2))
                    for run in runs_off_road(line, w / 2 + 1.2, 0.3):
                        strip(f"pave_{n}", run, -1.1, 1.1, -0.2, 0.15, MAT["paving"], C_GROUND)
                        kerb = offset_line(run, -side * 1.15)
                        strip(f"kerb_{n}", kerb, -0.08, 0.08, -0.2, 0.16, MAT["kerb"], C_GROUND)
                        n += 1
    for f in LAYER.get("parking", []):
        ring = clean_ring(f["pts"]) if f.get("closed") else None
        if ring and len(ring) >= 3:
            mesh_obj(f"park_{n}", [(x, y, 0.03) for x, y in ring], [list(range(len(ring)))], [MAT["asphalt_old"]],
                     collection=C_GROUND)
            n += 1


def build_ground():
    s = HALF + 60
    mesh_obj("ground", [(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [(0, 1, 2, 3)], [MAT["ground"]],
             collection=C_GROUND)
    for i, f in enumerate(LAYER.get("green", []) + LAYER.get("zone", [])):
        ring = clean_ring(f["pts"]) if f.get("closed") else None
        if ring and len(ring) >= 3 and f["layer"] == "green":
            mesh_obj(f"green_{i}", [(x, y, 0.01) for x, y in ring], [list(range(len(ring)))], [MAT["grass"]],
                     collection=C_GROUND)


# --------------------------------------------------------------------------- buildings

HOUSE = ("house", "detached", "residential", "semidetached_house", "terrace", "bungalow")
GARAGE = ("garage", "garages", "carport", "shed")
SHOP = ("retail", "commercial", "kiosk", "supermarket")
BIG = ("industrial", "warehouse", "service", "farm_auxiliary", "office", "school", "public")

INST = {k: [] for k in ("window", "window_small", "window_wide", "shop", "door", "garage_door", "balcony",
                        "dish", "chimney", "aircon", "bin", "barrel", "tyre", "box", "car", "burnt_car",
                        "lamp", "pole", "tree", "fir", "shrub", "utility", "post")}
BUILDINGS = []   # (ring, height, kind) for clearance


def near_road_edge(ring):
    """Index of the edge whose midpoint is closest to a carriageway (front of the building)."""
    best, bi = 1e9, 0
    for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        d = min((dist_seg(mx, my, *s[:4]) - s[4] for s in SEGS), default=1e9)
        if d < best:
            best, bi = d, i
    return bi, best


def classify_building(f, ring):
    kind = f["kind"]
    area = poly_area(ring)
    levels = f.get("levels")
    if kind in GARAGE or (kind in ("yes", "other") and area < 30):
        return "garage", 1, 2.6
    if kind == "apartments" or (kind in ("yes", "residential") and area > 380 and (levels or 3) >= 3):
        return "apartments", levels or RNG.choice((4, 5, 5, 4, 10 if area > 900 else 5)), 2.85
    if kind in SHOP:
        return "shop", levels or (1 if area < 150 else 2), 3.4
    if kind in BIG or area > 600:
        return "big", levels or 1, 5.0 if (levels or 1) == 1 else 3.3
    return "house", levels or (1 if area < 70 else 2), 2.9


def build_buildings():
    damaged = STAGE.get("damaged", [])
    for i, f in enumerate(LAYER.get("building", [])):
        if not f.get("closed"):
            continue
        ring = clean_ring(f["pts"])
        if len(ring) < 3 or abs(poly_area(ring)) < 6:
            continue
        cx = sum(p[0] for p in ring) / len(ring)
        cy = sum(p[1] for p in ring) / len(ring)
        if abs(cx) > HALF + 15 or abs(cy) > HALF + 15:
            continue
        cls, levels, sh = classify_building(f, ring)
        H = levels * sh + (0.4 if cls != "garage" else 0.0)
        r = RNG.random()
        if cls == "house":
            wall = MAT["plaster_rough"] if r < 0.45 else MAT["plaster"] if r < 0.8 else MAT["brick"]
        elif cls == "apartments":
            wall = MAT["panel"] if r < 0.6 else MAT["plaster_grey"]
        elif cls == "garage":
            wall = MAT["plaster_grey"] if r < 0.6 else MAT["brick"]
        elif cls == "shop":
            wall = MAT["plaster"] if r < 0.6 else MAT["plaster_grey"]
        else:
            wall = MAT["brick_factory"] if r < 0.5 else MAT["concrete"]
        dmg = next((d for d in damaged if math.dist((cx, cy), d["at"]) < 12), None)
        roof_kind = add_roof_and_walls(f"bld_{i}", ring, H, cls, wall, dmg)
        BUILDINGS.append((ring, H, cls))
        add_openings(ring, levels, sh, cls, roof_kind)


def add_roof_and_walls(name, ring, H, cls, wall, dmg):
    n = len(ring)
    verts = [(x, y, -0.3) for x, y in ring] + [(x, y, H) for x, y in ring]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    area = poly_area(ring)
    cx, cy, ang, L, W = obb(ring)
    fill = area / max(1e-3, L * W)
    pitched = cls == "house" and fill > 0.6 and W < 16
    roof_mat = MAT["roof_flat"] if cls in ("apartments", "big", "shop") else MAT["roof_tin"] if cls == "garage" else None
    mats = [wall, roof_mat or MAT["roof_flat"]]
    idx = [0] * len(faces)
    idx[1] = 1   # top cap
    ob = mesh_obj(name, verts, faces, mats, mat_idx=idx, collection=C_BUILD)
    if dmg:
        breach(ob, dmg)
    roof_kind = "flat"
    if pitched:
        roof_kind = "hip" if L / W < 1.35 else "gable"
        pitched_roof(name + "_roof", cx, cy, ang, L, W, H, roof_kind, wall)
    return roof_kind


def pitched_roof(name, cx, cy, ang, L, W, H, kind, wall):
    ov = 0.45
    pitch = math.radians(24 if kind == "hip" else 40)
    a, b = L / 2 + ov, W / 2 + ov
    rise = (W / 2) * math.tan(pitch)
    eave = H - ov * math.tan(pitch)
    ridge = H + rise
    c, s = math.cos(ang), math.sin(ang)

    def T(u, v, z):
        return (cx + u * c - v * s, cy + u * s + v * c, z)
    rm = RNG.choice([MAT["roof_clay"], MAT["roof_red"], MAT["roof_grey"], MAT["roof_clay"]])
    if kind == "hip":
        r = max(0.0, a - b)
        verts = [T(-a, -b, eave), T(a, -b, eave), T(a, b, eave), T(-a, b, eave), T(-r, 0, ridge), T(r, 0, ridge)]
        faces = [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)]
        ob = mesh_obj(name, verts, faces, [rm], collection=C_BUILD)
    else:
        g = L / 2
        verts = [T(-a, -b, eave), T(a, -b, eave), T(a, b, eave), T(-a, b, eave), T(-a, 0, ridge), T(a, 0, ridge),
                 T(-g, -W / 2, H), T(-g, W / 2, H), T(-g, 0, ridge), T(g, -W / 2, H), T(g, W / 2, H), T(g, 0, ridge)]
        faces = [(0, 1, 5, 4), (2, 3, 4, 5), (8, 7, 6), (10, 11, 9)]
        ob = mesh_obj(name, verts, faces, [rm, wall], mat_idx=[0, 0, 1, 1], collection=C_BUILD)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.14
    if RNG.random() < 0.8:
        u = RNG.uniform(-L / 4, L / 4)
        INST["chimney"].append((*T(u, RNG.uniform(-W / 4, W / 4), 0)[:2], ridge - rise * 0.35, ang, 1.0))


def add_openings(ring, levels, sh, cls, roof_kind):
    n = len(ring)
    front, _ = near_road_edge(ring)
    edges = list(zip(ring, ring[1:] + ring[:1]))
    lens = [math.dist(a, b) for a, b in edges]
    long_edges = sorted(range(n), key=lambda i: -lens[i])[:2]
    door_done = False
    for ei, (a, b) in enumerate(edges):
        L = lens[ei]
        if L < 1.6:
            continue
        ex, ey = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        ox, oy = ey, -ex                      # outward normal for a CCW ring
        rot = math.atan2(oy, ox)

        def at(t, z, push=0.0):
            return (a[0] + ex * t + ox * push, a[1] + ey * t + oy * push, z, rot, 1.0)
        if cls == "garage":
            if ei == front or (ei in long_edges and L > 5.5 and ei == long_edges[0]):
                k = max(1, int(L / 3.0))
                for j in range(k):
                    INST["garage_door"].append(at((j + 0.5) * L / k, 0.0))
            continue
        spacing = {"apartments": 2.7, "house": 3.1, "shop": 3.0, "big": 4.5}[cls]
        k = int((L - 0.8) / spacing)
        if k < 1:
            if L > 2.4 and cls == "house":
                k = 1
            else:
                continue
        ts = [(L - (k - 1) * spacing) / 2 + j * spacing for j in range(k)]
        door_slot = len(ts) // 2 if (ei == front and not door_done) else -1
        for lv in range(levels):
            z0 = lv * sh + 0.4
            for j, t in enumerate(ts):
                if lv == 0 and j == door_slot:
                    INST["door"].append(at(t, 0.15 if cls != "apartments" else 0.0))
                    door_done = True
                    continue
                if lv == 0 and cls == "shop" and ei == front:
                    INST["shop"].append(at(t, 0.35))
                    continue
                if cls == "big":
                    INST["window_wide"].append(at(t, z0 + 1.6 if sh > 4 else z0 + 0.9))
                    continue
                kind = "window_small" if (cls == "house" and lv == 0 and RNG.random() < 0.15) else "window"
                INST[kind].append(at(t, z0 + 0.9))
                if cls == "apartments" and lv >= 1 and ei in long_edges and j % 2 == 0 and ei != front:
                    INST["balcony"].append(at(t + spacing / 2 if j + 1 < len(ts) else t, z0))
                if RNG.random() < (0.05 if cls == "apartments" else 0.02):
                    INST["dish"].append(at(t + 0.95, z0 + 1.9))
                if RNG.random() < 0.03:
                    INST["aircon"].append(at(t + 1.0, z0 + 0.4, 0.05))
        # clutter at the base: bins, boxes, tyres, barrels (dirt collects at walls)
        for _ in range(int(L / 9)):
            if RNG.random() < 0.35:
                t = RNG.uniform(0.6, L - 0.6)
                what = RNG.choice(["bin", "bin", "box", "tyre", "barrel"])
                x, y, z, r, s = at(t, 0.0, 0.6)
                INST[what].append((x, y, 0.0, r + RNG.uniform(-0.4, 0.4), RNG.uniform(0.85, 1.1)))


def breach(ob, d):
    """Blow a hole in a wall: boolean out a rough sphere, then pile rubble outward from it."""
    x, y = d["at"]
    r = d.get("r", 4.0)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=(x, y, d.get("z", r * 0.6)))
    cutter = bpy.context.active_object
    for c in cutter.users_collection:
        c.objects.unlink(cutter)
    C_PROTO.objects.link(cutter)
    disp = cutter.modifiers.new("rough", "DISPLACE")
    tx = bpy.data.textures.new("breach_noise", "CLOUDS")
    tx.noise_scale = 1.2
    disp.texture = tx
    disp.strength = 1.4
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    sol = ob.modifiers.new("shell", "SOLIDIFY")
    sol.thickness = 0.35
    sol.offset = -1
    boo = ob.modifiers.new("breach", "BOOLEAN")
    boo.object = cutter
    boo.operation = "DIFFERENCE"
    boo.solver = "EXACT"
    rubble_pile(x, y, d.get("dir", 0.0), r * 1.6, d.get("h", 1.6), d.get("n", 420))


def rubble_pile(x, y, direction, radius, height, count, crater=False):
    """Debris spill. Mostly brick-to-fist sized chunks with a few leaning wall pieces, all tilted, so
    it reads as broken material and not as stacked paving. crater=True: asphalt and soil ejecta,
    thrown all round (direction ignored) and thinning outward."""
    b = Builder()
    # Seeded from --seed plus the pile's position, so --seed changes the rubble and two piles never
    # share a sequence (a string seed is hashed with SHA-512 by random.Random: stable across runs).
    rng = random.Random(f"rubble:{A.seed}:{x:.3f}:{y:.3f}")
    spread = math.pi if crater else 1.4
    for _ in range(int(count * 2.5)):
        ang = direction + rng.uniform(-spread, spread)
        rr = radius * (rng.random() ** (0.8 if crater else 0.5))
        px, py = x + math.cos(ang) * rr, y + math.sin(ang) * rr
        top = max(0.04, height * (1 - rr / radius) ** 1.3)
        pz = rng.uniform(0, top)
        r = rng.random()
        if r < 0.62:
            s, tilt = (0.22, 0.11, 0.08), 0.7      # brick / fist sized
        elif r < 0.92:
            s, tilt = (0.42, 0.3, 0.22), 0.9       # chunk
        else:
            s, tilt = (0.95, 0.55, 0.14), 1.2      # broken slab, often leaning
        if crater:
            s = (s[0] * 0.7, s[1] * 0.7, s[2] * 0.8)
        k = rng.uniform(0.55, 1.35)
        if crater:
            mat = MAT["asphalt_old"] if rng.random() < 0.55 else MAT["scorch"] if rng.random() < 0.4 else MAT["rubble"]
        else:
            mat = MAT["rubble_brick"] if rng.random() < 0.35 else MAT["rubble"]
        rot = (rng.uniform(-tilt, tilt) * 0.6, rng.uniform(-tilt, tilt), rng.uniform(0, math.pi))
        b.box(mat, (px, py, pz + s[2] * k * 0.3), (s[0] * k, s[1] * k, s[2] * k), rot=rot)
    return b.finish("rubble", collection=C_DETAIL)


# --------------------------------------------------------------------------- street furniture, vegetation, barriers


def clear_of_buildings(x, y, pad=0.5):
    for ring, _h, _c in BUILDINGS:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        if min(xs) - pad <= x <= max(xs) + pad and min(ys) - pad <= y <= max(ys) + pad:
            if point_in(x, y, ring) or min(dist_seg(x, y, *a, *b) for a, b in zip(ring, ring[1:] + ring[:1])) < pad:
                return False
    return True


def point_in(x, y, ring):
    inside = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            inside = not inside
    return inside


def build_street_furniture():
    for layer, lamp_every, car_every in (("road_main", 28, 9), ("road_local", 32, 12)):
        for f in LAYER.get(layer, []):
            if f.get("under"):
                continue
            w = f.get("width_m", 6.0)
            pts = f["pts"]
            L = seg_len(pts)
            fine = resample(pts, 1.0)
            nr = offsets(fine)
            acc = 0.0
            next_lamp = RNG.uniform(5, lamp_every)
            next_pole = RNG.uniform(5, 36)
            next_car = RNG.uniform(3, car_every)
            for i in range(1, len(fine)):
                acc += math.dist(fine[i - 1], fine[i])
                p, n = fine[i], nr[i]
                dx, dy = fine[i][0] - fine[i - 1][0], fine[i][1] - fine[i - 1][1]
                heading = math.atan2(dy, dx)
                if acc >= next_lamp:
                    next_lamp += lamp_every
                    q = (p[0] + n.x * (w / 2 + 0.5), p[1] + n.y * (w / 2 + 0.5))
                    if clear_of_buildings(*q) and not on_carriageway(*q, pad=0.2):
                        INST["lamp"].append((q[0], q[1], 0.15, heading - math.pi / 2, 1.0))
                if layer == "road_local" and acc >= next_pole:
                    next_pole += 36
                    q = (p[0] - n.x * (w / 2 + 1.6), p[1] - n.y * (w / 2 + 1.6))
                    if clear_of_buildings(*q) and not on_carriageway(*q, pad=0.2):
                        INST["pole"].append((q[0], q[1], 0.0, heading, 1.0))
                if acc >= next_car:
                    next_car += car_every + RNG.uniform(0, car_every)
                    side = RNG.choice((1, -1))
                    q = (p[0] + n.x * side * (w / 2 - 1.0), p[1] + n.y * side * (w / 2 - 1.0))
                    if acc > 8 and L - acc > 8 and clear_of_buildings(*q, pad=1.5) and not junction(q, f):
                        INST["car"].append((q[0], q[1], 0.04, heading + RNG.uniform(-0.05, 0.05) +
                                            (math.pi if RNG.random() < 0.5 else 0), 1.0))
    # power lines between successive poles along each local road (sagging catenary)
    wires()


def junction(q, own):
    own_segs = {(a[0], a[1], b[0], b[1]) for a, b in zip(own["pts"], own["pts"][1:])}
    for s in SEGS:
        if s[:4] in own_segs:
            continue
        if dist_seg(q[0], q[1], *s[:4]) < s[4] + 6:
            return True
    return False


def wires():
    poles = INST["pole"]
    if len(poles) < 2:
        return
    b = Builder()
    used = set()
    for i, p in enumerate(poles):
        best, bj = 60.0, -1
        for j, q in enumerate(poles):
            if j != i and (j, i) not in used:
                d = math.dist(p[:2], q[:2])
                if 20 < d < best:
                    best, bj = d, j
        if bj < 0:
            continue
        used.add((i, bj))
        q = poles[bj]
        for off, h in ((-0.6, 8.4), (0.0, 8.7), (0.6, 8.4)):
            a = Vector((p[0], p[1], h))
            c = Vector((q[0], q[1], h))
            side = Vector((-(c - a).y, (c - a).x, 0)).normalized() * off
            prev = a + side
            for k in range(1, 9):
                t = k / 8
                pt = a.lerp(c, t) + side
                pt.z -= 0.8 * 4 * t * (1 - t)
                b.cyl(MAT["wire"], prev, pt, 0.012, seg=4)
                prev = pt
    b.finish("wires")


def build_barriers():
    for i, f in enumerate(LAYER.get("barrier", [])):
        pts = f["pts"]
        if len(pts) < 2:
            continue
        kind = f["kind"]
        if kind in ("wall", "retaining_wall", "city_wall"):
            wall_strip(f"wall_{i}", pts, 1.8, 0.2, MAT["concrete"])
        elif kind == "hedge":
            ob = wall_strip(f"hedge_{i}", pts, 1.5, 0.8, MAT["hedge"])
            if ob:
                ob.modifiers.new("sub", "SUBSURF").levels = 1
                disp = ob.modifiers.new("disp", "DISPLACE")
                tx = bpy.data.textures.new("hedge_noise", "CLOUDS")
                tx.noise_scale = 0.4
                disp.texture = tx
                disp.strength = 0.25
        else:
            # steel bar fence on posts: thin panel with procedural bars (alpha), posts every 2.5 m
            fence_panel(f"fence_{i}", pts)
            for p in resample(pts, 2.5):
                if clear_of_buildings(*p, pad=0.1):
                    INST["post"].append((p[0], p[1], 0.0, 0.0, 1.0))


def fence_mat():
    if "fence" in MATS:
        return MATS["fence"]
    mat, nt, bsdf = new_mat("fence")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs[0])
    bars = map_range(nt, math_node(nt, "PINGPONG", sep.outputs["X"], 0.06), 0.012, 0.02, 1.0, 0.0)
    rails = map_range(nt, math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", sep.outputs["Y"], 1.35)), 0.03, 0.04,
                      1.0, 0.0)
    rails2 = map_range(nt, math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", sep.outputs["Y"], 0.15)), 0.03, 0.04,
                       1.0, 0.0)
    alpha = math_node(nt, "MAXIMUM", bars, math_node(nt, "MAXIMUM", rails, rails2))
    nt.links.new(alpha, bsdf.inputs["Alpha"])
    bsdf.inputs["Base Color"].default_value = (0.1, 0.1, 0.095, 1)
    bsdf.inputs["Metallic"].default_value = 0.6
    bsdf.inputs["Roughness"].default_value = 0.55
    return mat


def fence_panel(name, pts):
    verts, faces, uvs = [], [], []
    acc = 0.0
    for i, p in enumerate(pts):
        if i:
            acc += math.dist(pts[i - 1], p)
        verts += [(p[0], p[1], 0.0), (p[0], p[1], 1.5)]
        uvs += [(acc, 0.0), (acc, 1.5)]
    for i in range(len(pts) - 1):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    mesh_obj(name, verts, faces, [fence_mat()], uvs=uvs)


def build_vegetation():
    trees = [f for f in LAYER.get("tree", [])]
    RNG.shuffle(trees)
    for f in trees[:260]:
        x, y = f["pts"][0]
        if abs(x) > HALF + 20 or abs(y) > HALF + 20:
            continue
        if not clear_of_buildings(x, y, pad=1.5) or on_carriageway(x, y, pad=0.5):
            continue
        kind = "fir" if f["kind"] == "needleleaved" else "tree"
        INST[kind].append((x, y, 0.0, RNG.uniform(0, 6.28), RNG.uniform(0.7, 1.3)))
    for f in LAYER.get("wood", []):
        ring = clean_ring(f["pts"]) if f.get("closed") else None
        if not ring or len(ring) < 3:
            continue
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        for _ in range(int(min(150, abs(poly_area(ring)) / 45))):
            x, y = RNG.uniform(min(xs), max(xs)), RNG.uniform(min(ys), max(ys))
            if point_in(x, y, ring) and abs(x) < HALF + 30 and abs(y) < HALF + 30 and clear_of_buildings(x, y, 2):
                INST["tree" if RNG.random() < 0.6 else "fir"].append((x, y, 0, RNG.uniform(0, 6.28),
                                                                      RNG.uniform(0.8, 1.4)))
    # shrubs along fences and building corners
    for f in LAYER.get("barrier", [])[:400]:
        for p in resample(f["pts"], 4.0):
            if RNG.random() < 0.25 and clear_of_buildings(*p, pad=0.6) and not on_carriageway(*p, pad=0.5):
                INST["shrub"].append((p[0] + RNG.uniform(-0.6, 0.6), p[1] + RNG.uniform(-0.6, 0.6), 0,
                                      RNG.uniform(0, 6.28), RNG.uniform(0.7, 1.4)))


# --------------------------------------------------------------------------- staging: units, fx


def build_units():
    for u in STAGE.get("units", []):
        pose = u.get("pose", "stand_aim")
        INST.setdefault("sold_" + pose, []).append((u["at"][0], u["at"][1], 0.15 if u.get("pavement") else 0.04,
                                                    math.radians(u.get("heading", 0.0)), 1.0))
    for c in STAGE.get("burnt_cars", []):
        INST["burnt_car"].append((c["at"][0], c["at"][1], 0.04, math.radians(c.get("heading", 0)), 1.0))
        scorch(c["at"], 3.5)
    for c in STAGE.get("craters", []):
        scorch(c["at"], c.get("r", 2.5))
        rubble_pile(c["at"][0], c["at"][1], 0.0, c.get("r", 2.5) * 1.8, 0.18, 70, crater=True)


def scorch(at, r):
    n = 24
    verts = [(at[0], at[1], 0.06)] + [(at[0] + math.cos(2 * math.pi * k / n) * r * RNG.uniform(0.7, 1.2),
                                       at[1] + math.sin(2 * math.pi * k / n) * r * RNG.uniform(0.7, 1.2), 0.06)
                                      for k in range(n)]
    faces = [(0, k + 1, (k + 1) % n + 1) for k in range(n)]
    mesh_obj("scorch", verts, faces, [MAT["scorch"]], collection=C_FX)


def smoke_mat(dense, dark, r, h, drift, width):
    """Billowing column, built in metres. Generated coords (0..1 over the box) are scaled back to
    metres so the plume can lean with `drift` and widen with height; noise uses world position at
    two scales (big billows, small breakup). Object coords would be the unscaled -0.5..0.5 cube,
    which made one huge noise cell over the whole column: a straight, solid pillar."""
    k = len(bpy.data.materials)
    mat, nt, bsdf = new_mat(f"smoke_{k}")
    nt.nodes.remove(bsdf)
    out = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    xm = math_node(nt, "MULTIPLY", sep.outputs["X"], width)        # metres from the box's -x side
    ym = math_node(nt, "MULTIPLY", sep.outputs["Y"], 2 * r)
    t = sep.outputs["Z"]                                            # 0 at the ground, 1 at the top
    # centre line leans downwind (+x for drift > 0) and accelerates with height
    c0 = r if drift >= 0 else width - r
    lean = math_node(nt, "MULTIPLY", math_node(nt, "POWER", t, 1.6), drift)
    cx = math_node(nt, "ADD", lean, c0)
    dx = math_node(nt, "SUBTRACT", xm, cx)
    dy = math_node(nt, "SUBTRACT", ym, r)
    rad = math_node(nt, "SQRT", math_node(nt, "ADD", math_node(nt, "MULTIPLY", dx, dx), math_node(nt, "MULTIPLY", dy, dy)))
    # radius: tight at the source, opening out (0.25 r -> r)
    rz = math_node(nt, "ADD", math_node(nt, "MULTIPLY", math_node(nt, "POWER", t, 0.6), 0.75 * r), 0.25 * r)
    big = noise(nt, geo.outputs["Position"], 0.12, 3.0)
    small = noise(nt, geo.outputs["Position"], 0.6, 2.0)
    # wobble the edge with the big noise so the silhouette billows
    wob = math_node(nt, "MULTIPLY", rz, map_range(nt, big, 0.3, 0.7, 0.6, 1.25))
    edge = map_range(nt, math_node(nt, "DIVIDE", rad, wob), 0.35, 1.0, 1.0, 0.0)
    fade = map_range(nt, t, 0.45, 1.0, 1.0, 0.0)
    puff = math_node(nt, "MULTIPLY", map_range(nt, big, 0.38, 0.62, 0.15, 1.0), map_range(nt, small, 0.3, 0.7, 0.55, 1.0))
    shape = math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", edge, fade), puff)
    nt.links.new(math_node(nt, "MULTIPLY", shape, dense), vol.inputs["Density"])
    vol.inputs["Color"].default_value = (dark, dark, dark * 0.96, 1)
    vol.inputs["Anisotropy"].default_value = 0.25
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return mat


def fire_mat(strength):
    mat, nt, bsdf = new_mat(f"fire_{strength}")
    nt.nodes.remove(bsdf)
    out = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    n = noise(nt, tc.outputs["Object"], 2.5, 4.0, stretch=(1, 1, 0.5))
    low = map_range(nt, sep.outputs["Z"], 0.0, 0.9, 1.0, 0.0)
    f = math_node(nt, "MULTIPLY", low, map_range(nt, n, 0.45, 0.7, 0.0, 1.0))
    vol.inputs["Density"].default_value = 0.0
    nt.links.new(math_node(nt, "MULTIPLY", f, strength), vol.inputs["Emission Strength"])
    vol.inputs["Emission Color"].default_value = (1.0, 0.35, 0.08, 1)
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return mat


def build_fx():
    for k, s in enumerate(STAGE.get("smoke", [])[: M["smoke"]]):
        h = s.get("h", 30)
        r = s.get("r", 8)
        drift = s.get("drift", 0.0)
        width = r * 2 + abs(drift)
        # box runs from z=-1 (below the ground, never coplanar with it; see build_world) to h
        bpy.ops.mesh.primitive_cube_add(size=1, location=(s["at"][0] + drift / 2, s["at"][1], (h - 1) / 2))
        ob = bpy.context.active_object
        ob.scale = (width, r * 2, h + 1)
        ob.data.materials.append(smoke_mat(s.get("density", 0.6), s.get("dark", 0.08), r, h, drift, width))
        move_to(ob, C_FX)
    for k, f in enumerate(STAGE.get("fires", [])[: M["fires"]]):
        r = f.get("r", 1.5)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(f["at"][0], f["at"][1], f.get("z", 0) + r))
        ob = bpy.context.active_object
        ob.scale = (r * 2, r * 2, r * 2.4)
        ob.data.materials.append(fire_mat(f.get("strength", 4.5)))
        move_to(ob, C_FX)
        light = bpy.data.lights.new(f"firelight_{k}", "POINT")
        light.energy = f.get("light", 500)
        light.color = (1.0, 0.45, 0.15)
        light.shadow_soft_size = 1.0
        lo = bpy.data.objects.new(light.name, light)
        lo.location = (f["at"][0], f["at"][1], f.get("z", 0) + 1.5)
        C_FX.objects.link(lo)


def move_to(ob, c):
    for x in ob.users_collection:
        x.objects.unlink(ob)
    c.objects.link(ob)


def build_instances():
    for k, items in INST.items():
        if items and P.get(k) is not None:
            instancer("inst_" + k, P[k], items, C_UNITS if k.startswith("sold_") else C_DETAIL)


def build_lamp_lights():
    if not M.get("lamps"):
        return
    for i, (x, y, z, r, s) in enumerate(INST["lamp"]):
        li = bpy.data.lights.new(f"lamp_{i}", "SPOT")
        # E = P / (4 pi d^2) W/m2, x683 lm/W: 25 W gives ~28 lux under a 7 m lamp (real streets: 10-30 lux)
        li.energy = 25
        li.color = (1.0, 0.62, 0.3)
        li.spot_size = math.radians(120)
        li.spot_blend = 0.6
        li.shadow_soft_size = 0.15
        ob = bpy.data.objects.new(li.name, li)
        ob.location = (x + math.cos(r + math.pi / 2) * 1.6, y + math.sin(r + math.pi / 2) * 1.6, 7.1)
        C_FX.objects.link(ob)
    if M.get("flare"):
        li = bpy.data.lights.new("flare", "POINT")
        li.energy = 3600    # ~40 lux on the ground from 70 m: bright for night, far from daylight
        li.color = (0.85, 1.0, 0.85)
        li.shadow_soft_size = 0.3
        ob = bpy.data.objects.new("flare", li)
        fx, fy = STAGE.get("flare", [40, 40])
        ob.location = (fx, fy, 70)
        C_FX.objects.link(ob)


# --------------------------------------------------------------------------- world, camera, render


def build_world():
    w = bpy.data.worlds.new("world")
    SCENE.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    if M.get("hdri"):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(ASSETS / "hdri" / f"{M['hdri']}.hdr"))
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(M.get("hdri_rot", 0)))
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs[0], env.inputs["Vector"])
        nt.links.new(env.outputs[0], bg.inputs["Color"])
    elif M.get("sky"):
        sky = nt.nodes.new("ShaderNodeTexSky")
        for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        el, az = M["sky"]
        if hasattr(sky, "sun_elevation"):
            sky.sun_elevation = math.radians(el)
            sky.sun_rotation = math.radians(az)
        if hasattr(sky, "sun_disc"):
            sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = M.get("hdri_strength", 1.0)
    if M.get("fog") and A.shot != "plan":
        # Bounded haze box, not a world volume: an infinite world volume absorbs all sky light.
        s = HALF + 400
        # Bottom at z=-2, never on the ground plane: a volume boundary coplanar with a surface makes Cycles
        # misjudge inside/outside on ground hits (the grass rendered white under bright skies).
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 59))
        fog = bpy.context.active_object
        fog.name = "haze"
        fog.scale = (2 * s, 2 * s, 122)
        fm, fnt, fb = new_mat("haze")
        fnt.nodes.remove(fb)
        fout = [n for n in fnt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
        vs = fnt.nodes.new("ShaderNodeVolumeScatter")
        vs.inputs["Density"].default_value = M["fog"]
        vs.inputs["Color"].default_value = (*M.get("fog_col", (1, 1, 1)), 1)
        vs.inputs["Anisotropy"].default_value = M.get("fog_aniso", 0.3)
        fnt.links.new(vs.outputs[0], fout.inputs["Volume"])
        fog.data.materials.append(fm)
        move_to(fog, C_FX)
    if M.get("sun"):
        el, az, strength, col = M["sun"]
        sun = bpy.data.lights.new("sun", "SUN")
        sun.energy = strength
        sun.color = col
        sun.angle = math.radians(1.0)
        so = bpy.data.objects.new("sun", sun)
        so.rotation_euler = (math.radians(90 - el), 0, math.radians(az))
        ROOT.objects.link(so)


def build_camera():
    shot = STAGE.get("shots", {}).get(A.shot, {})
    tx, ty = shot.get("target", [0, 0])
    cam = bpy.data.cameras.new("cam")
    ob = bpy.data.objects.new("cam", cam)
    ROOT.objects.link(ob)
    SCENE.camera = ob
    if A.shot == "plan":
        cam.type = "ORTHO"
        cam.ortho_scale = 2 * HALF
        ob.location = (0, 0, 300)
        ob.rotation_euler = (0, 0, 0)
        cam.clip_end = 1000
        return
    pitch = math.radians(shot.get("pitch", 50))
    yaw = math.radians(shot.get("yaw", 30))
    dist = shot.get("dist", 140)
    cam.lens = shot.get("lens", 35)
    cam.clip_end = 3000
    tz = shot.get("tz", 1.0)
    ob.location = (tx - math.cos(yaw) * math.cos(pitch) * dist, ty - math.sin(yaw) * math.cos(pitch) * dist,
                   tz + math.sin(pitch) * dist)
    d = Vector((tx, ty, tz)) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if shot.get("dof"):
        cam.dof.use_dof = True
        cam.dof.focus_distance = d.length
        cam.dof.aperture_fstop = shot["dof"]


def setup_render():
    SCENE.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    # GPU is opt-in (see --device): OptiX and CUDA both fault on volumes on the 2080 Ti. A GPU backend
    # that is asked for but unavailable is an error, never a silent fallback.
    if A.device == "CPU":
        SCENE.cycles.device = "CPU"
    else:
        try:
            prefs.compute_device_type = A.device
        except TypeError as e:
            raise SystemExit(f"--device {A.device}: backend not available in this Blender build") from e
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == A.device]
        if not gpus:
            raise SystemExit(f"--device {A.device}: no {A.device} device found")
        for dev in prefs.devices:
            dev.use = dev.type == A.device
        SCENE.cycles.device = "GPU"
    SCENE.cycles.samples = A.samples
    SCENE.cycles.use_denoising = True
    SCENE.cycles.max_bounces = 6
    SCENE.cycles.volume_bounces = 1
    SCENE.cycles.caustics_reflective = False
    SCENE.cycles.caustics_refractive = False
    SCENE.cycles.volume_step_rate = 4.0
    SCENE.cycles.seed = A.seed
    w, h = (int(v) for v in A.res.split("x"))
    SCENE.render.resolution_x, SCENE.render.resolution_y = w, h
    SCENE.render.resolution_percentage = 100
    vs = SCENE.view_settings
    vs.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "AgX - Base Contrast", "Medium High Contrast"):
        try:
            vs.look = look
            break
        except TypeError:
            continue
    vs.exposure = STAGE.get("exposure", {}).get(A.mood, 0.0)
    SCENE.render.image_settings.file_format = "PNG"
    SCENE.render.filepath = str(pathlib.Path(A.out).resolve())


def plan_grid():
    """Top-down plan render: overlay a 10 m grid (50 m bold) so staging positions can be read off."""
    g = flat("grid", (1, 1, 1), emit=(1.0, 0.2, 0.2), emit_strength=3.0)
    gb = flat("grid_bold", (1, 1, 1), emit=(1.0, 1.0, 0.2), emit_strength=4.0)
    b = Builder()
    n = int(HALF // 10)
    for k in range(-n, n + 1):
        v = k * 10.0
        m = gb if k % 5 == 0 else g
        wdt = 0.5 if k % 5 == 0 else 0.15
        b.box(m, (v, 0, 40), (wdt, 2 * HALF, 0.05))
        b.box(m, (0, v, 40), (2 * HALF, wdt, 0.05))
    ob = b.finish("grid", collection=C_FX)
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission",
                 "visible_volume_scatter"):
        setattr(ob, attr, False)



def main():
    init_materials()
    init_protos()
    build_ground()
    build_roads()
    build_buildings()
    build_street_furniture()
    build_barriers()
    build_vegetation()
    build_units()
    build_instances()
    build_fx()
    build_lamp_lights()
    build_world()
    build_camera()
    setup_render()
    if A.shot == "plan":
        plan_grid()
    if A.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(pathlib.Path(A.save_blend).resolve()))
    counts = {k: len(v) for k, v in INST.items() if v}
    print("[lookdev] buildings", len(BUILDINGS), "instances", counts, flush=True)
    bpy.ops.render.render(write_still=True)
    print("[lookdev] wrote", A.out, flush=True)


main()
