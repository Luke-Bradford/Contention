"""Dress MPFB soldier bodies in faction uniform and scripted kit, then render a look-dev sheet (#43, ADR-0010 A).

Run inside Blender 5.x with MPFB and the MakeHuman system asset pack installed:
    blender -b -P tools/art/soldier/soldier.py -- --out build/art/soldier --camo build/art/camo
        [--factions atlantic,sable] [--seed 7] [--ground D:/Tools/cc0/ambientcg/Ground054] [--samples 64]

Per faction (data/factions.json): an MPFB body (body.py), the CC0 MakeHuman field-jacket suit retextured with the
faction camouflage from tools/art/camo.py, recoloured boots, and kit built from primitives here: helmet (high-cut,
full-cut, steel or bump), plate carrier or vest with pouches, belt, knee pads, rifle, optional pack and radio,
and the faction's ID marking (tape, patches, armband) in its id_colour. Gear is parented to skeleton bones, so the
FBX export is a rigged character. Outputs <out>/soldier_<faction>.fbx, soldier_<faction>.png (close) and
soldiers_lineup.png. Deterministic for a seed. Nothing here writes asset files into the repo (ADR-0009).

Kit shapes are a look-dev prototype: silhouettes, proportions and colour blocking to judge the six factions side by
side. Production meshes replace them per ADR-0010.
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
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import body as bodylib  # noqa: E402  (same folder; Blender does not add it to sys.path)

REPO = pathlib.Path(__file__).resolve().parents[3]
SUIT = "male_casualsuit05"   # field jacket over shirt and trousers: the closest CC0 cut to a combat uniform
BOOTS = "shoes03"            # high black boots

# Kit per faction. Colours come from the faction palette where the doctrine names one; "camo" means the
# faction's camouflage texture. Pure art direction: no gameplay values here (those live in data/*.csv).
KIT = {
    "atlantic": dict(helmet="highcut", helmet_col="#8A7A5C", nvg=True, headset=True, vest="carrier",
                     vest_col="#8A7A5C", pouch_col="#8A7A5C", rifle="carbine", rifle_col="#7A6A4E",
                     boots="#7D6A4F", knees=True, pack=False, mark="patch"),
    "continental": dict(helmet="fullcut", helmet_col="camo", nvg=False, headset=False, vest="carrier",
                        vest_col="#3E4A32", pouch_col="#3E4A32", rifle="carbine_grip", rifle_col="#1E1F1D",
                        boots="#1C1C1A", knees=True, pack=False, mark="chevron"),
    "northern": dict(helmet="steel", helmet_col="#4A5040", nvg=False, headset=False, vest="heavy",
                     vest_col="camo", pouch_col="#5B6352", rifle="ak", rifle_col="#1E1F1D",
                     boots="#1C1C1A", knees=False, pack=False, mark="limbtape"),
    "meridian": dict(helmet="highcut", helmet_col="#4F5B4D", nvg=True, headset=True, vest="light",
                     vest_col="#4F5B4D", pouch_col="#38433F", rifle="bullpup", rifle_col="#2A2E2A",
                     boots="#3A352C", knees=True, pack=True, mark="band"),
    "valdorian": dict(helmet="fullcut", helmet_col="#5E6247", nvg=False, headset=False, vest="carrier",
                      vest_col="#4B5136", pouch_col="#8A7A5C", rifle="ak", rifle_col="#1E1F1D",
                      boots="#1C1C1A", knees=False, pack=False, mark="armtape"),
    "sable": dict(helmet="bump", helmet_col="#1E1F1D", nvg=False, headset=True, vest="slick",
                  vest_col="#1E1F1D", pouch_col="#2A2B28", rifle="carbine_supp", rifle_col="#1E1F1D",
                  boots="#2A2622", knees=True, pack=False, mark="armband", uniform="#3A3C38"),
}


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--camo", required=True, help="folder with <faction>_camo.png from tools/art/camo.py")
    ap.add_argument("--factions", default=",".join(KIT))
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--ground", default="", help="ambientCG material folder for the ground plane (optional)")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--debug-views", action="store_true")
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------------------------------- materials
def rgb(hexcol: str) -> tuple:
    h = hexcol.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, 1.0)


def _principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def fabric_bump(nt, bsdf, scale=900.0, strength=0.25):
    """Cordura-like weave: two fine wave textures crossed, into the normal."""
    w1 = nt.nodes.new("ShaderNodeTexWave"); w1.inputs["Scale"].default_value = scale
    w2 = nt.nodes.new("ShaderNodeTexWave"); w2.inputs["Scale"].default_value = scale; w2.bands_direction = "Y"
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(w1.outputs["Fac"], add.inputs[0]); nt.links.new(w2.outputs["Fac"], add.inputs[1])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.0005
    nt.links.new(add.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def mat_solid(name: str, col: str, rough=0.85, metal=0.0, fabric=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _principled(m)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    # break up flat colour with low-frequency dirt/fade, which is what makes kit read as worn rather than plastic
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 18.0
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.82, 1.12
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs[6].default_value = rgb(col)
    nt.links.new(ramp.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    if fabric:
        fabric_bump(nt, b)
    return m


def camo_image(path: pathlib.Path):
    img = bpy.data.images.load(str(path), check_existing=True)
    return img


def molle(m, rows=0.038, strength=0.6):
    """MOLLE/PALS webbing relief: 25 mm bands every 38 mm, bar-tacked every 38 mm, in object space."""
    nt = m.node_tree
    b = _principled(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs[0])
    zr = nt.nodes.new("ShaderNodeMath"); zr.operation = "PINGPONG"; zr.inputs[1].default_value = rows / 2
    nt.links.new(sep.outputs["Z"], zr.inputs[0])
    band = nt.nodes.new("ShaderNodeMath"); band.operation = "GREATER_THAN"; band.inputs[1].default_value = rows * 0.17
    nt.links.new(zr.outputs[0], band.inputs[0])
    xr = nt.nodes.new("ShaderNodeMath"); xr.operation = "PINGPONG"; xr.inputs[1].default_value = rows / 2
    nt.links.new(sep.outputs["X"], xr.inputs[0])
    tack = nt.nodes.new("ShaderNodeMath"); tack.operation = "GREATER_THAN"; tack.inputs[1].default_value = rows * 0.03
    nt.links.new(xr.outputs[0], tack.inputs[0])
    h = nt.nodes.new("ShaderNodeMath"); h.operation = "MULTIPLY"
    nt.links.new(band.outputs[0], h.inputs[0]); nt.links.new(tack.outputs[0], h.inputs[1])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.002
    old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].links else None
    nt.links.new(h.outputs[0], bump.inputs["Height"])
    if old is not None:
        nt.links.new(old, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_camo_object(name: str, camo: pathlib.Path, scale=6.0):
    """Camo on unskinned kit (helmet cover, vest): box projection in object space, so no UVs are needed."""
    m = mat_solid(name, "#FFFFFF")
    nt = m.node_tree
    b = _principled(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = camo_image(camo)
    tex.projection = "BOX"; tex.projection_blend = 0.3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs[0], tex.inputs["Vector"])
    mul = next(n for n in nt.nodes if n.type == "MIX")
    nt.links.new(tex.outputs["Color"], mul.inputs[6])
    b.inputs["Roughness"].default_value = 0.88
    return m


def retexture_clothes(obj, camo: pathlib.Path | None, solid: str | None, uv_scale: float):
    """Keep the CC0 garment's folds and seams (its diffuse luminance and normal map), replace its colour with
    the faction camo (UV-mapped, so it survives skinning and export) or a solid colour."""
    for slot in obj.material_slots:
        m = slot.material
        if m is None or not m.use_nodes:
            continue
        nt = m.node_tree
        b = _principled(m)
        src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
        if camo is not None:
            uv = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1)
            tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = camo_image(camo)
            nt.links.new(uv.outputs["UV"], mp.inputs["Vector"]); nt.links.new(mp.outputs[0], tex.inputs["Vector"])
            colour = tex.outputs["Color"]
        else:
            c = nt.nodes.new("ShaderNodeRGB"); c.outputs[0].default_value = rgb(solid)
            colour = c.outputs[0]
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        nt.links.new(colour, mul.inputs[6])
        if src is not None:  # shading from the original texture: 0.55..1.25 around its mean
            bw = nt.nodes.new("ShaderNodeRGBToBW")
            rng = nt.nodes.new("ShaderNodeMapRange")
            rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.0, 0.7
            rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 0.55, 1.25
            nt.links.new(src, bw.inputs[0]); nt.links.new(bw.outputs[0], rng.inputs["Value"])
            nt.links.new(rng.outputs[0], mul.inputs[7])
        else:
            mul.inputs[7].default_value = (1, 1, 1, 1)
        nt.links.new(mul.outputs[2], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.9


def recolour(obj, col: str, rough=0.6):
    retexture_clothes(obj, None, col, 1.0)  # once: it already walks every slot
    for slot in obj.material_slots:
        if slot.material is not None and slot.material.use_nodes:
            _principled(slot.material).inputs["Roughness"].default_value = rough


# ---------------------------------------------------------------------------------------------------- geometry
def link(name: str, me, mats: list):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    return ob


def finish(ob, bevel=0.004, smooth_angle=40, subsurf=0, solidify=0.0):
    if solidify:
        s = ob.modifiers.new("solid", "SOLIDIFY"); s.thickness = solidify; s.offset = 1.0
    if bevel:
        bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = bevel; bv.segments = 2; bv.limit_method = "ANGLE"
    if subsurf:
        ss = ob.modifiers.new("sub", "SUBSURF"); ss.levels = ss.render_levels = subsurf
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.set_sharp_from_angle(angle=math.radians(smooth_angle))
    return ob


def bm_box(bm, size, m: Matrix, mat_index=0, curve=0.0, cuts=0):
    """Box of `size` centred at the origin of matrix `m`. `curve` bends it around Z (y += curve * x^2)."""
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if cuts:  # only used on a fresh bmesh holding just this box
        edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 1e-6]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
        verts = list(bm.verts)
    for v in verts:
        v.co.y += curve * v.co.x ** 2
        v.co = m @ v.co
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_index


def bm_cyl(bm, r, depth, m: Matrix, segs=12, mat_index=0):
    """Cylinder along local Y (so a gun barrel follows the gun's Y axis)."""
    rot = Matrix.Rotation(math.radians(90), 4, "X")
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=depth,
                                matrix=m @ rot)
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mat_index


def box(name, size, loc, mat, rot=(0, 0, 0), curve=0.0, bevel=0.004):
    bm = bmesh.new()
    bm_box(bm, size, Matrix(), curve=curve, cuts=8 if curve else 0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(name, me, [mat])
    ob.location = loc
    ob.rotation_euler = rot
    return finish(ob, bevel=bevel)


def band(name, frame: Matrix, ax, ay, h, thick, mat, a0=0.0, a1=2 * math.pi, segs=64):
    """Strip around an ellipse (radii ax, ay) in the local XY plane of `frame`, height h along local Z.
    Angle 0 is local -Y (the front of the body)."""
    bm = bmesh.new()
    closed = abs(a1 - a0 - 2 * math.pi) < 1e-6
    n = segs if closed else segs + 1
    rings = []
    for z in (-h / 2, h / 2):
        ring = []
        for i in range(n):
            a = a0 + (a1 - a0) * i / segs
            ring.append(bm.verts.new(frame @ Vector((ax * math.sin(a), -ay * math.cos(a), z))))
        rings.append(ring)
    for i in range(segs if closed else segs):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(name, me, [mat])
    return finish(ob, bevel=0.0, solidify=thick)


def strap(name, pts, width, thick, mat, steps=10):
    """Webbing strap through `pts` (a smooth Catmull-Rom path, mostly in a YZ plane), `width` along X."""
    path = []
    ext = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(steps):
            t = s / steps
            path.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                               + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    path.append(pts[-1])
    bm = bmesh.new()
    half = Vector((width / 2, 0, 0))
    rows = [(bm.verts.new(p - half), bm.verts.new(p + half)) for p in path]
    for (a0, b0), (a1, b1) in zip(rows, rows[1:]):
        bm.faces.new((a0, b0, b1, a1))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(name, me, [mat])
    return finish(ob, bevel=0.0, solidify=thick)


# ---------------------------------------------------------------------------------------------------- body fit
class Fit:
    """Measurements of the dressed body in rest pose, so kit sits on the body whatever its build."""

    def __init__(self, meshes, rig):
        dg = bpy.context.evaluated_depsgraph_get()
        self.v = []
        for ob in meshes:
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            self.v += [ob.matrix_world @ v.co for v in me.vertices]
            ev.to_mesh_clear()
        self.rig = rig
        self.bone = {b.name: (rig.matrix_world @ b.head_local, rig.matrix_world @ b.tail_local) for b in rig.data.bones}

    def slab(self, z0, z1, xmax=0.25):
        """Ellipse around the torso between heights z0..z1 (arms excluded by |x| < xmax)."""
        pts = [p for p in self.v if z0 <= p.z <= z1 and abs(p.x) < xmax]
        ys = [p.y for p in pts]
        xs = [abs(p.x) for p in pts]
        y0, y1 = min(ys), max(ys)
        return (y0 + y1) / 2, max(xs), (y1 - y0) / 2, y0, y1

    def head(self):
        neck = self.bone["head"][0]
        pts = [p for p in self.v if p.z > neck.z + 0.02 and abs(p.x) < 0.14 and abs(p.y - neck.y) < 0.16]
        xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
        return Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(zs))), \
            (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2

    def limb_radius(self, bone, t=0.5, slab=0.03):
        h, tl = self.bone[bone]
        axis = (tl - h).normalized()
        c = h.lerp(tl, t)
        d = [((p - c) - axis * (p - c).dot(axis)).length for p in self.v if abs((p - c).dot(axis)) < slab]
        # nearest cluster only: the torso or the other limb can lie in the same slab further out
        d = sorted(x for x in d if x < 0.11)
        if not d:
            return 0.06, c, axis
        keep = [d[0]]
        for x in d[1:]:
            if x - keep[-1] > 0.012:  # a gap means the next surface belongs to something else
                break
            keep.append(x)
        return keep[int(len(keep) * 0.95)], c, axis

    def front_at(self, x, z, dx=0.05, dz=0.03):
        ys = [p.y for p in self.v if abs(p.x - x) < dx and abs(p.z - z) < dz]
        return min(ys) if ys else 0.0


def outward(axis: Vector, side: int) -> Vector:
    """Unit vector perpendicular to a limb axis, pointing away from the body on `side` (+1 left, -1 right)."""
    n = axis.cross(Vector((0, 1, 0))).normalized()
    return n if n.x * side > 0 else -n


def frame_along(c: Vector, axis: Vector) -> Matrix:
    """Matrix with origin c and local Z along `axis`."""
    z = axis.normalized()
    x = Vector((0, 0, 1)).cross(z)
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = c
    return m


# ---------------------------------------------------------------------------------------------------- kit
def helmet(fit: Fit, k: dict, mats: dict) -> list:
    top, hx, hy = fit.head()
    style = k["helmet"]
    clear = {"steel": 0.026, "fullcut": 0.024, "highcut": 0.02, "bump": 0.016}[style]
    rx, ry = hx + clear, hy + clear
    rz = 0.16
    c = Vector((top.x, top.y, top.z + clear - rz))
    # rim height above c: front (brow) / back (nape) / extra cut-away at the ears for high-cut shapes
    front, back, ears = {"steel": (0.035, -0.055, 0.0), "fullcut": (0.045, -0.05, 0.0),
                         "highcut": (0.05, -0.03, 0.055), "bump": (0.055, -0.02, 0.06)}[style]
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
    drop = []
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y) or 1.0
        fy, fx = -v.co.y / r, abs(v.co.x) / r  # 1 at front / 1 at the sides
        rim = back + (front - back) * (fy + 1) / 2 + ears * max(0.0, fx - 0.35) ** 1.5
        if v.co.z < rim:
            drop.append(v)
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    if style == "steel":
        for v in bm.verts:
            if v.co.z < 0.0:
                f = 1 + 0.18 * (-v.co.z / 0.06)
                v.co.x *= f; v.co.y *= f
    me = bpy.data.meshes.new("helmet"); bm.to_mesh(me); bm.free()
    shell = link("helmet", me, [mats["helmet"]])
    shell.location = c
    finish(shell, bevel=0.0, subsurf=1, solidify=0.012)
    out = [shell]
    if k["nvg"]:
        out.append(box("nvg_shroud", (0.05, 0.02, 0.04), c + Vector((0, -ry * 0.93, rz * 0.45)),
                       mats["metal"], rot=(math.radians(-25), 0, 0)))
        out.append(box("counterweight", (0.09, 0.03, 0.06), c + Vector((0, ry * 0.97, rz * 0.25)),
                       mats["pouch"], rot=(math.radians(20), 0, 0)))
    if style in ("highcut", "bump"):
        for s in (-1, 1):
            out.append(box(f"rail_{s}", (0.012, 0.11, 0.02), c + Vector((s * (rx + 0.004), 0.0, 0.035)),
                           mats["metal"]))
    if k["headset"]:
        for s in (-1, 1):
            bm = bmesh.new()
            bm_cyl(bm, 0.042, 0.035, Matrix.Rotation(math.radians(90), 4, "Z"))
            me = bpy.data.meshes.new("ear"); bm.to_mesh(me); bm.free()
            cup = link(f"earcup_{s}", me, [mats["metal"]])
            cup.location = Vector((s * (hx + 0.025), top.y + 0.005, top.z - 0.115))
            finish(cup, bevel=0.006)
            out.append(cup)
    if k.get("cover_band", True) and style in ("fullcut", "steel"):
        out.append(band("helmet_band", Matrix.Translation(c + Vector((0, 0, 0.045))), rx + 0.003, ry + 0.003,
                        0.022, 0.004, mats["pouch"]))
    return out


def vest(fit: Fit, k: dict, mats: dict) -> list:
    chest = fit.slab(1.18, 1.38)
    waist = fit.slab(1.05, 1.18)
    cy, ax, ay, yf, yb = chest
    out = []
    style = k["vest"]
    t = {"heavy": 0.05, "carrier": 0.035, "light": 0.025, "slick": 0.03}[style]
    w, h = {"heavy": (0.36, 0.40), "carrier": (0.28, 0.33), "light": (0.27, 0.30), "slick": (0.26, 0.30)}[style]
    zc = 1.29 if style != "heavy" else 1.25
    gap = 0.012
    front_y = yf - gap - t / 2
    back_y = yb + gap + t / 2
    out.append(box("plate_front", (w, t, h), (0, front_y, zc), mats["vest"], curve=1.6))
    out.append(box("plate_back", (w, t, h + 0.03), (0, back_y, zc + 0.01), mats["vest"], curve=-1.6))
    # cummerbund around the waist/ribs
    wcy, wax, way, _, _ = waist
    out.append(band("cummerbund", Matrix.Translation((0, wcy, 1.13 if style != "heavy" else 1.10)),
                    wax + 0.012, way + 0.008, 0.17 if style != "slick" else 0.12, 0.012, mats["vest"]))
    # shoulder straps over the clavicles
    for s in (-1, 1):
        sx = s * 0.10
        top_z = fit.bone["clavicle_l"][0].z + 0.04  # top of the trapezius, over the jacket
        pts = [Vector((sx, front_y, zc + h / 2 - 0.02)), Vector((sx * 1.05, cy - ay * 0.6, top_z + 0.012)),
               Vector((sx * 1.05, cy + ay * 0.6, top_z + 0.012)), Vector((sx, back_y, zc + h / 2 - 0.01))]
        out.append(strap(f"shoulder_{s}", pts, 0.055, 0.01, mats["vest"]))
    if style == "heavy":  # collar and groin protection
        out.append(band("collar", Matrix.Translation((0, cy + 0.01, 1.47)), ax * 0.62, ay + 0.02, 0.06, 0.03,
                        mats["vest"], a0=math.radians(-120), a1=math.radians(120)))
        out.append(box("groin", (0.18, t, 0.12), (0, front_y + 0.01, zc - h / 2 - 0.05), mats["vest"],
                       curve=1.2))
    # pouches on the front: three magazine pouches, admin pouch above
    face = front_y - t / 2
    n_mag = 3 if style != "slick" else 2
    for i in range(n_mag):
        x = (i - (n_mag - 1) / 2) * 0.075
        yy = face - 0.03 + 1.6 * x * x
        out.append(box(f"mag_pouch_{i}", (0.068, 0.055, 0.13), (x, yy, zc - 0.07), mats["pouch"]))
        out.append(box(f"mag_flap_{i}", (0.072, 0.06, 0.03), (x, yy - 0.002, zc - 0.002), mats["pouch"]))
    if style != "slick":
        out.append(box("admin", (0.2, 0.025, 0.09), (0, face - 0.015, zc + 0.10), mats["pouch"], curve=1.6))
    # side pouches on the cummerbund: radio (left), medical (right)
    out.append(box("radio", (0.05, 0.07, 0.14), (wax + 0.05, wcy + 0.02, 1.16), mats["pouch"]))
    bm = bmesh.new()
    bm_cyl(bm, 0.004, 0.32, Matrix.Rotation(math.radians(-90), 4, "X"), segs=6)
    me = bpy.data.meshes.new("antenna"); bm.to_mesh(me); bm.free()
    ant = link("antenna", me, [mats["metal"]]); ant.location = (wax + 0.06, wcy + 0.04, 1.39)
    out.append(ant)
    out.append(box("ifak", (0.06, 0.12, 0.1), (-(wax + 0.05), wcy + 0.03, 1.13), mats["pouch"]))
    # belt with dump pouch and holster-like block
    bcy, bax, bay, _, _ = fit.slab(0.93, 1.0)
    out.append(band("belt", Matrix.Translation((0, bcy, 0.97)), bax + 0.01, bay + 0.008, 0.055, 0.012,
                    mats["pouch"]))
    out.append(box("dump", (0.08, 0.06, 0.12), (-(bax + 0.01), bcy + 0.06, 0.92), mats["pouch"]))
    if k["pack"]:
        out.append(box("pack", (0.30, 0.17, 0.42), (0, back_y + t / 2 + 0.09, zc - 0.02), mats["pouch"]))
        out.append(box("pack_lid", (0.31, 0.18, 0.06), (0, back_y + t / 2 + 0.09, zc + 0.20), mats["vest"]))
        out.append(box("tablet", (0.17, 0.012, 0.12), (0, face - 0.06, zc + 0.20), mats["metal"],
                       rot=(math.radians(-50), 0, 0)))
    return out


def knee_pads(fit: Fit, mats: dict) -> list:
    out = []
    for side in ("l", "r"):
        knee = fit.bone[f"calf_{side}"][0]
        y = fit.front_at(knee.x, knee.z)
        out.append(box(f"knee_{side}", (0.10, 0.035, 0.13), (knee.x, y - 0.012, knee.z + 0.01), mats["pouch"],
                       curve=3.0))
    return out


def marking(fit: Fit, k: dict, mats: dict, helm: list) -> list:
    """ID marking in id_colour: the at-a-glance friend/foe read the game's camera depends on."""
    out = []
    kind = k["mark"]
    shell = helm[0]
    top, hx, hy = fit.head()

    def limb_tape(bone, t=0.5, h=0.05, name="tape"):
        r, c, axis = fit.limb_radius(bone, t)
        return band(name, frame_along(c, axis), r + 0.006, r + 0.006, h, 0.004, mats["id"])

    if kind == "patch":
        out.append(box("id_patch_helmet", (0.05, 0.005, 0.05), shell.location + Vector((0, hy + 0.028, 0.06)),
                       mats["id"], rot=(math.radians(-20), 0, 0), bevel=0.001))
        r, c, axis = fit.limb_radius("upperarm_r", 0.3)
        f = frame_along(c, axis)
        f.translation = c + outward(axis, -1) * (r + 0.004)
        p = box("id_patch_arm", (0.006, 0.05, 0.05), (0, 0, 0), mats["id"], bevel=0.001)
        p.matrix_world = f
        out.append(p)
    elif kind == "chevron":
        for s in (-1, 1):
            out.append(box(f"chev_{s}", (0.07, 0.006, 0.018), shell.location + Vector((s * 0.025, -hy - 0.03, 0.08)),
                           mats["id"], rot=(math.radians(25), s * math.radians(35), 0), bevel=0.001))
            out.append(box(f"chevb_{s}", (0.07, 0.006, 0.018), shell.location + Vector((s * 0.025, hy + 0.03, 0.08)),
                           mats["id"], rot=(math.radians(-25), -s * math.radians(35), 0), bevel=0.001))
    elif kind == "limbtape":
        for b in ("upperarm_l", "upperarm_r"):
            out.append(limb_tape(b, 0.55, name=f"tape_{b}"))
        for b in ("thigh_l", "thigh_r"):
            out.append(limb_tape(b, 0.45, name=f"tape_{b}"))
    elif kind == "band":
        out.append(band("id_helmet_band", Matrix.Translation(shell.location + Vector((0, 0, 0.06))),
                        hx + 0.026, hy + 0.026, 0.03, 0.004, mats["id"]))
        out.append(limb_tape("upperarm_l", 0.5, 0.06, "id_arm"))
    elif kind == "armtape":
        for b in ("upperarm_l", "upperarm_r"):
            out.append(limb_tape(b, 0.5, name=f"tape_{b}"))
        out.append(band("id_helmet_band", Matrix.Translation(shell.location + Vector((0, 0, 0.05))),
                        hx + 0.028, hy + 0.028, 0.025, 0.004, mats["id"]))
    elif kind == "armband":
        out.append(limb_tape("upperarm_l", 0.45, 0.08, "armband"))
        r, c, axis = fit.limb_radius("upperarm_l", 0.45)
        n = outward(axis, 1)
        d = box("diamond", (0.004, 0.035, 0.035), (0, 0, 0), mats["metal"], bevel=0.0)
        m = Matrix((n, axis.cross(n), axis)).transposed().to_4x4() @ Matrix.Rotation(math.radians(45), 4, "X")
        m.translation = c + n * (r + 0.012)
        d.matrix_world = m
        out.append(d)
    return out


def rifle(kind: str, mats: dict):
    """Fictional rifles from primitives, built along local +Y (muzzle) with Z up. Material slots:
    0 furniture (faction colour), 1 dark metal, 2 wood."""
    bm = bmesh.new()
    T = Matrix.Translation

    def R(deg):
        return Matrix.Rotation(math.radians(deg), 4, "X")

    if kind.startswith("carbine"):
        bm_box(bm, (0.032, 0.26, 0.065), T((0, 0, 0)), 1)
        bm_box(bm, (0.022, 0.28, 0.012), T((0, 0.01, 0.038)), 1)
        bm_cyl(bm, 0.022, 0.30, T((0, 0.28, 0.012)), segs=8, mat_index=0)
        bm_cyl(bm, 0.008, 0.16, T((0, 0.50, 0.012)), mat_index=1)
        if kind == "carbine_supp":
            bm_cyl(bm, 0.018, 0.17, T((0, 0.62, 0.012)), segs=16, mat_index=1)
        else:
            bm_cyl(bm, 0.012, 0.05, T((0, 0.60, 0.012)), mat_index=1)
        bm_box(bm, (0.024, 0.065, 0.17), T((0, 0.06, -0.11)) @ R(14), 0)
        bm_box(bm, (0.028, 0.035, 0.10), T((0, -0.08, -0.075)) @ R(-20), 0)
        bm_cyl(bm, 0.015, 0.13, T((0, -0.19, 0.012)), mat_index=1)
        bm_box(bm, (0.04, 0.15, 0.075), T((0, -0.27, -0.005)), 0)
        bm_cyl(bm, 0.019, 0.10, T((0, -0.005, 0.078)), segs=16, mat_index=1)
        bm_box(bm, (0.02, 0.05, 0.022), T((0, -0.005, 0.054)), 1)
        if kind == "carbine_grip":
            bm_box(bm, (0.025, 0.03, 0.085), T((0, 0.32, -0.055)), 0)
    elif kind == "ak":
        bm_box(bm, (0.035, 0.30, 0.06), T((0, 0, 0)), 1)
        bm_box(bm, (0.045, 0.20, 0.052), T((0, 0.24, -0.002)), 2)
        bm_cyl(bm, 0.011, 0.20, T((0, 0.26, 0.04)), mat_index=2)
        bm_cyl(bm, 0.009, 0.24, T((0, 0.44, 0.0)), mat_index=1)
        bm_cyl(bm, 0.013, 0.06, T((0, 0.58, 0.0)), mat_index=1)
        bm_box(bm, (0.026, 0.07, 0.11), T((0, 0.08, -0.08)) @ R(10), 0)
        bm_box(bm, (0.026, 0.07, 0.10), T((0, 0.105, -0.17)) @ R(32), 0)
        bm_box(bm, (0.028, 0.035, 0.10), T((0, -0.10, -0.07)) @ R(-22), 0)
        bm_box(bm, (0.035, 0.24, 0.06), T((0, -0.27, -0.03)) @ R(8), 2)
        bm_box(bm, (0.006, 0.02, 0.03), T((0, 0.55, 0.03)), 1)
    else:  # bullpup
        bm_box(bm, (0.05, 0.50, 0.10), T((0, 0.0, -0.01)), 0)
        bm_box(bm, (0.03, 0.05, 0.11), T((0, 0.14, -0.10)) @ R(-15), 0)
        bm_box(bm, (0.024, 0.065, 0.15), T((0, -0.12, -0.12)) @ R(10), 1)
        bm_cyl(bm, 0.009, 0.14, T((0, 0.31, 0.02)), mat_index=1)
        bm_cyl(bm, 0.013, 0.05, T((0, 0.39, 0.02)), mat_index=1)
        bm_box(bm, (0.022, 0.26, 0.012), T((0, 0.06, 0.047)), 1)
        bm_box(bm, (0.04, 0.07, 0.05), T((0, 0.06, 0.08)), 1)
    me = bpy.data.meshes.new("rifle"); bm.to_mesh(me); bm.free()
    ob = link("rifle", me, [mats["rifle"], mats["metal"], mats["wood"]])
    return finish(ob, bevel=0.0025)


# per rifle family: butt (local y), firing-hand grip and support-hand points in rifle space
GRIPS = {
    "carbine": (-0.345, (0, -0.085, -0.07), (0, 0.27, -0.03)),
    "ak": (-0.39, (0, -0.105, -0.07), (0, 0.22, -0.035)),
    "bullpup": (-0.25, (0, 0.13, -0.085), (0, 0.27, -0.035)),
}


def grips(kind: str):
    return GRIPS["carbine" if kind.startswith("carbine") else kind]


def place_low_ready(gun, kind: str, fit: Fit):
    """Rifle shouldered on the right, muzzle angled down and forward (low ready). Returns grip points (world)."""
    _, _, _, yf, _ = fit.slab(1.18, 1.38)
    butt_y, grip, support = grips(kind)
    d = Vector((0.12, -1.0, -0.62)).normalized()
    up = Vector((0, 0, 1))
    zl = (up - d * up.dot(d)).normalized()
    xl = d.cross(zl)
    m = Matrix((xl, d, zl)).transposed().to_4x4()
    butt = Vector((-0.13, yf - 0.06, 1.36))  # right shoulder pocket, on the plate carrier
    m.translation = butt - d * butt_y
    gun.matrix_world = m
    return m @ Vector(grip), m @ Vector(support)


def hold(rig, fid: str, grip_w: Vector, support_w: Vector):
    """IK both arms onto the rifle. Render pose only: main() calls this after the FBX export, so the export
    carries the rest pose and no constraints."""
    x = rig.location.x
    poles = {"r": Vector((x - 0.55, 0.25, 0.85)), "l": Vector((x + 0.6, 0.0, 0.8))}
    for side, target in (("r", grip_w), ("l", support_w)):
        t = bpy.data.objects.new(f"{fid}_ik_{side}", None); bpy.context.scene.collection.objects.link(t)
        t.location = target + Vector((0, 0.02, 0.03))  # wrist sits just above and behind the grip point
        p = bpy.data.objects.new(f"{fid}_pole_{side}", None); bpy.context.scene.collection.objects.link(p)
        p.location = poles[side]
        c = rig.pose.bones[f"lowerarm_{side}"].constraints.new("IK")
        c.target = t; c.pole_target = p; c.chain_count = 2; c.pole_angle = math.radians(-90)
    bpy.context.view_layer.update()


def parent_to_bone(ob, rig, bone: str):
    mw = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw


BONE_FOR = [("helmet", "head"), ("nvg", "head"), ("counterweight", "head"), ("rail", "head"), ("earcup", "head"), ("chev", "head"),
            ("id_patch_helmet", "head"), ("id_helmet", "head"), ("helmet_band", "head"),
            ("tape_upperarm_l", "upperarm_l"), ("tape_upperarm_r", "upperarm_r"), ("armband", "upperarm_l"),
            ("diamond", "upperarm_l"), ("id_arm", "upperarm_l"), ("id_patch_arm", "upperarm_r"),
            ("tape_thigh_l", "thigh_l"), ("tape_thigh_r", "thigh_r"), ("knee_l", "calf_l"), ("knee_r", "calf_r"),
            ("belt", "pelvis"), ("dump", "pelvis"), ("groin", "pelvis")]


def bone_for(name: str) -> str:
    return next((b for p, b in BONE_FOR if name.startswith(p)), "spine_03")


# ---------------------------------------------------------------------------------------------------- scene
def add_clothes(human_service, path: pathlib.Path, body):
    """Fit one MakeHuman clothes asset to the body and return its mesh object."""
    if not path.exists():
        raise SystemExit(f"missing clothes asset {path}: install the MakeHuman system asset pack in MPFB")
    before = set(bpy.context.scene.objects)
    human_service.add_mhclo_asset(str(path), body, asset_type="Clothes", subdiv_levels=0,
                                  material_type="GAMEENGINE")
    new = [o for o in set(bpy.context.scene.objects) - before if o.type == "MESH"]
    if len(new) != 1:
        raise SystemExit(f"expected one new mesh from {path.name}, got {sorted(o.name for o in new)}")
    return new[0]


def build_soldier(fid: str, faction: dict, a, rng: random.Random, camo_dir: pathlib.Path, x_off=0.0):
    k = KIT[fid]
    female = False  # the CC0 suit is cut for a male body; female soldiers wait for a fitted uniform
    macros = bodylib.soldier_macros(rng, female)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    body = HumanService.create_human(macro_detail_dict=macros, scale=0.1)
    rig = HumanService.add_builtin_rig(body, "game_engine")
    bodylib.dress_body(body, macros, female, rng)
    data = bodylib.mpfb_data()
    suit = add_clothes(HumanService, data / "clothes" / SUIT / f"{SUIT}.mhclo", body)
    boots = add_clothes(HumanService, data / "clothes" / BOOTS / f"{BOOTS}.mhclo", body)
    camo = camo_dir / f"{fid}_camo.png"
    if "uniform" in k:
        retexture_clothes(suit, None, k["uniform"], 1.0)
    else:
        retexture_clothes(suit, camo, None, 4.0)
    recolour(boots, k["boots"])

    art = faction["art"]
    mats = {
        "vest": mat_camo_object(f"{fid}_vest", camo) if k["vest_col"] == "camo" else mat_solid(f"{fid}_vest", k["vest_col"]),
        "pouch": molle(mat_solid(f"{fid}_pouch", k["pouch_col"]), strength=0.3),
        "helmet": mat_camo_object(f"{fid}_helmet", camo, 8.0) if k["helmet_col"] == "camo"
        else mat_solid(f"{fid}_helmet", k["helmet_col"], rough=0.7, fabric=False),
        "metal": mat_solid(f"{fid}_metal", "#1A1B1A", rough=0.45, metal=0.4, fabric=False),
        "rifle": mat_solid(f"{fid}_rifle", k["rifle_col"], rough=0.55, fabric=False),
        "wood": mat_solid(f"{fid}_wood", "#5A3A22", rough=0.5, fabric=False),
        "id": mat_solid(f"{fid}_id", art["id_colour"], rough=0.6),
    }
    molle(mats["vest"])
    fit = Fit([body, suit], rig)
    gear = []
    helm = helmet(fit, k, mats)
    gear += helm
    gear += vest(fit, k, mats)
    if k["knees"]:
        gear += knee_pads(fit, mats)
    gear += marking(fit, k, mats, helm)
    gun = rifle(k["rifle"], mats)
    grip_w, support_w = place_low_ready(gun, k["rifle"], fit)
    gear.append(gun)
    bpy.context.view_layer.update()  # matrix_world of freshly placed objects is stale until an update
    for g in gear:
        parent_to_bone(g, rig, bone_for(g.name))
    rig.location.x += x_off
    for g in gear:
        g.name = f"{fid}_{g.name}"
    shift = Vector((x_off, 0, 0))
    return rig, body, suit, boots, gear, (grip_w + shift, support_w + shift)


def setup_scene(a):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"  # memory: GPU volumes crash the 2080 Ti driver; no volumes here but keep look-dev on CPU
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("sky"); sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    for attr, val in (("sun_elevation", math.radians(28)), ("sun_rotation", math.radians(215)),
                      ("air_density", 1.0), ("dust_density", 2.0)):
        if hasattr(sky, attr):
            setattr(sky, attr, val)
    bg = nt.nodes["Background"]; bg.inputs["Strength"].default_value = 0.35
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=300)
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("ground"); gm.use_nodes = True
    gnt = gm.node_tree; gb = _principled(gm)
    gdir = pathlib.Path(a.ground) if a.ground else None
    if gdir and gdir.is_dir():
        tc = gnt.nodes.new("ShaderNodeTexCoord")
        mp = gnt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (60, 60, 60)
        gnt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        for suffix, sock, cs in (("Color", "Base Color", "sRGB"), ("Roughness", "Roughness", "Non-Color")):
            f = next(gdir.glob(f"*_{suffix}.jpg"), None)
            if f:
                t = gnt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(f))
                t.image.colorspace_settings.name = cs
                gnt.links.new(mp.outputs[0], t.inputs["Vector"]); gnt.links.new(t.outputs["Color"], gb.inputs[sock])
        f = next(gdir.glob("*_NormalGL.jpg"), None)
        if f:
            t = gnt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(f))
            t.image.colorspace_settings.name = "Non-Color"
            nm = gnt.nodes.new("ShaderNodeNormalMap")
            gnt.links.new(mp.outputs[0], t.inputs["Vector"]); gnt.links.new(t.outputs["Color"], nm.inputs["Color"])
            gnt.links.new(nm.outputs[0], gb.inputs["Normal"])
    else:
        gb.inputs["Base Color"].default_value = rgb("#5B5446")
    ground.data.materials.append(gm)


def camera(name, loc, target, lens):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    return cam


def render(path: pathlib.Path, cam, w, h):
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    a = args()
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    camo_dir = pathlib.Path(a.camo).resolve()
    factions = {f["id"]: f for f in json.loads((REPO / "data" / "factions.json").read_text("utf-8"))["factions"]}
    ids = [f for f in a.factions.split(",") if f]
    for f in ids:
        if f not in KIT or f not in factions:
            raise SystemExit(f"unknown faction {f}")
        if not (camo_dir / f"{f}_camo.png").exists():
            raise SystemExit(f"missing {camo_dir / f'{f}_camo.png'}: run tools/art/camo.py first")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_scene(a)
    spacing = 1.3
    record = []
    for i, fid in enumerate(ids):
        rng = random.Random(f"{a.seed}:{fid}")
        x = (i - (len(ids) - 1) / 2) * spacing
        rig, body, suit, boots, gear, (grip_w, support_w) = build_soldier(fid, factions[fid], a, rng, camo_dir,
                                                                          x_off=x)
        record.append({"faction": fid, "x": x, "kit": KIT[fid], "gear": [g.name for g in gear]})
        bpy.ops.object.select_all(action="DESELECT")
        for o in dict.fromkeys([rig, body, suit, boots, *gear, *rig.children_recursive]):  # ordered, deduped
            o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(filepath=str(out / f"soldier_{fid}.fbx"), use_selection=True,
                                 add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_UNITS",
                                 use_mesh_modifiers=True)
        hold(rig, fid, grip_w, support_w)  # after export: the FBX keeps the rest pose, no constraints
    (out / "soldiers.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if a.no_render:
        return
    if a.debug_views:  # front and right side, for checking fit
        x = record[0]["x"]
        render(out / "debug_front.png", camera("cam_f", (x, -3.2, 1.0), (x, 0, 1.0), 50), 600, 900)
        render(out / "debug_side.png", camera("cam_s", (x - 3.2, 0, 1.0), (x, 0, 1.0), 50), 600, 900)
        return
    # close-up of each soldier, three-quarter view from the front left
    for r in record:
        cam = camera(f"cam_{r['faction']}", (r["x"] + 1.25, -2.6, 1.45), (r["x"], 0.0, 1.05), 50)
        render(out / f"soldier_{r['faction']}.png", cam, 900, 1200)
    span = spacing * len(ids)
    lineup = camera("cam_lineup", (1.5, -span * 1.05 - 1.5, 1.6), (0, 0, 0.95), 45)
    render(out / "soldiers_lineup.png", lineup, 2400, 1000)
    rts = camera("cam_rts", (span * 0.5 + 6, -span * 0.5 - 10, 14), (0, 0, 0.6), 50)
    render(out / "soldiers_rts.png", rts, 1600, 900)


if __name__ == "__main__":
    main()
