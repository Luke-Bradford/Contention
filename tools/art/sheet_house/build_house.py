"""Sheet-method house, built in Blender (#743, #744, #746): image-model orthographic sheets on correct-form geometry, one glTF out.

  blender -b -P tools/art/sheet_house/build_house.py -- <spec.json> <gen dir> <out.glb> [preview.png]

The form comes from the spec (a register entry, see specs/*.json): a rectangle L (along the ridge) by W, wall height `eave`, a roof
rising to `ridge` above the ground, hipped at both ends with the same pitch all round (`"ends": "hip"`, the default) or gabled
(`"ends": "gable"`: the end sheet then holds the wall and its triangle), an eave overhang `oh`. Canonical frame: x along the ridge, the long wall
(sheet `long`) at -y, the end walls (sheet `end`) at +-x, ground at z = 0, centred on the footprint. The placement script turns it.
Surfaces are four sheets from <gen>/<id>/<sheet>/<sheet>.png (prep_sheets.py makes their openings first). Relief is NOT geometry: wall and
roof relief live in normal maps (tools/unreal/sheet_house_maps.py). Real geometry is the eave overhang, fascia, gutter and soffit, window
recesses and sills, the plinth step, chimneys, and ridge and hip tiles each a little off line. Budget 8,000 triangles at LOD0.
Roof planes are planar-mapped in metres (u along the eave, v up the slope) onto the roof sheet, which is mirrored where a plane is larger.
Everything is deterministic: a smooth wobble (walls lean, eave and ridge wander) and seeded tile jitter, no random per-vertex noise.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SPEC_PATH, GEN, OUT_GLB = argv[0], argv[1], argv[2]
PREVIEW = argv[3] if len(argv) > 3 else None
with open(SPEC_PATH, encoding="utf-8") as f:
    SPEC = json.load(f)
ID = SPEC["id"]
L, W, EAVE, RIDGE, OH = SPEC["L"], SPEC["W"], SPEC["eave"], SPEC["ridge"], SPEC["oh_eave"]
ENDS = SPEC.get("ends", "hip")
HX, HY = L / 2, W / 2
RISE = RIDGE - EAVE
TAN = RISE / HY                       # one pitch all round: the hip ends rise as steeply as the long slopes
RX = max(0.0, HX - HY) if ENDS == "hip" else HX      # half length of the ridge (to the wall plane: the verge overhang is on top)
OHV = SPEC.get("oh_verge", 0.35)
rng = random.Random(746 + sum(map(ord, ID)))
with open(os.path.join(GEN, ID, "openings.json"), encoding="utf-8") as f:
    OPEN = json.load(f)
for _key in ("plinth", "long", "end") + (("gable",) if ENDS == "gable" else ()):
    if _key not in OPEN:
        raise SystemExit(f"{ID}: openings.json has no {_key!r}: run prep_sheets.py with this spec first")
PLINTH_V = OPEN["plinth"]
GABLE = OPEN.get("gable")             # gable ends: {"plinth", "v_eave", "v_apex"} as shares of the end sheet's height

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def sheet(name):
    return os.path.join(GEN, ID, name, name + ".png")


def image_mat(name, extension="EXTEND"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(sheet(name))
    tex.extension = extension
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    return m


def flat_mat(name, rgb, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def new_obj(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def add_box(bm, centre, size, quat=None):
    """A box of size (x, y, z) centred on `centre`, turned by `quat`; 12 triangles."""
    r = bmesh.ops.create_cube(bm, size=1.0)
    verts = r["verts"]
    m = Matrix.Translation(centre) @ (quat.to_matrix().to_4x4() if quat else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.transform(bm, matrix=m, verts=verts)
    bmesh.ops.triangulate(bm, faces=list({f for v in verts for f in v.link_faces}))


def roof_z(x, y):
    """Roof surface height of the hip roof over the walls (no overhang)."""
    return EAVE + TAN * (HY - abs(y) if ENDS == "gable" else min(HY - abs(y), HX - abs(x)))


def wobble(p):
    """The house is not ruler-straight: a smooth function of position, so every mesh shares each corner's move. Walls lean a little,
    corners and the eave line wander by a few cm, the ridge rises and dips."""
    x, y, z = p
    h = z / EAVE
    dx = 0.030 * math.sin(0.55 * y + 1.3) * h + 0.012 * math.sin(1.9 * z + 0.7) + 0.022 * h * h
    dy = 0.026 * math.sin(0.43 * x + 0.4) * h + 0.010 * math.sin(2.3 * z + 1.9) - 0.018 * h
    dz = 0.045 * math.sin(0.62 * x + 2.1) * (0.4 + 0.6 * h) + 0.020 * math.sin(1.7 * y + 0.5)
    return (x + dx, y + dy, z + dz)


def grid_wall(name, origin, udir, length, normal, mat, rects, recess=0.13, proud=0.05, vtop=1.0, plinth_v=None):
    """A wall as a grid cut on the opening rectangles: openings set back, the plinth set forward, reveals closed. UV = the sheet."""
    plinth_v = PLINTH_V if plinth_v is None else plinth_v
    us = sorted({0.0, 1.0, *[r[0] for r in rects], *[r[2] for r in rects]})
    vs = sorted({0.0, vtop, plinth_v, *[r[1] for r in rects], *[min(vtop, r[3]) for r in rects]})
    vs = [v for v in vs if v <= vtop]

    def depth(u, v):
        for r in rects:
            if r[0] <= u <= r[2] and r[1] <= v <= r[3]:
                return -recess
        return proud if v < plinth_v else 0.0
    O, U, N, Z = Vector(origin), Vector(udir).normalized(), Vector(normal).normalized(), Vector((0, 0, 1))

    def P(u, v, d):
        return O + U * (u * length) + Z * (v / vtop * EAVE) + N * d
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()

    def face(pts, uvs):
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        for lp, t in zip(f.loops, uvs):
            lp[uvl].uv = t
    D = {}
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            u0, u1, v0, v1 = us[i], us[i + 1], vs[j], vs[j + 1]
            d = D[i, j] = depth((u0 + u1) / 2, (v0 + v1) / 2)
            face([P(u0, v0, d), P(u1, v0, d), P(u1, v1, d), P(u0, v1, d)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    for (i, j), d in D.items():
        u0, u1, v0, v1 = us[i], us[i + 1], vs[j], vs[j + 1]
        if (i + 1, j) in D and D[i + 1, j] != d:
            e = D[i + 1, j]
            face([P(u1, v0, d), P(u1, v0, e), P(u1, v1, e), P(u1, v1, d)], [(u1, v0), (u1, v0), (u1, v1), (u1, v1)])
        if (i, j + 1) in D and D[i, j + 1] != d:
            e = D[i, j + 1]
            face([P(u0, v1, d), P(u1, v1, d), P(u1, v1, e), P(u0, v1, e)], [(u0, v1), (u1, v1), (u1, v1), (u0, v1)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_obj(name, bm, mat)


def sills(mat):
    """A projecting stone sill under every window (a shadow band); doors get none."""
    bm = bmesh.new()
    walls = [("long", (-HX, -HY, 0), (1, 0, 0), L, (0, -1, 0)), ("long", (HX, HY, 0), (-1, 0, 0), L, (0, 1, 0)),
             ("end", (HX, -HY, 0), (0, 1, 0), W, (1, 0, 0)), ("end", (-HX, HY, 0), (0, -1, 0), W, (-1, 0, 0))]
    for sheet_name, O, U, length, N in walls:
        O, U, N = Vector(O), Vector(U), Vector(N)
        vt = GABLE["v_eave"] if (sheet_name == "end" and GABLE) else 1.0
        for u0, v0, u1, v1 in OPEN[sheet_name]:
            if v1 > vt + 0.02:
                continue                                  # an opening in the gable triangle is drawn on the sheet only
            if v0 == 0.0:
                continue                                  # a door has no sill
            w = (u1 - u0) * length + 0.18
            c = O + U * ((u0 + u1) / 2 * length) + Vector((0, 0, v0 / vt * EAVE - 0.035)) + N * 0.02
            q = U.to_track_quat("X", "Z")
            add_box(bm, c, (w, 0.20, 0.07), q)
    return new_obj("sills", bm, mat)


def roof_plane(name, e0, e1, r1, r0, mat, u_axis, nu, nv):
    """A roof plane as a grid, corners e0, e1 on the eave and r1, r0 on the ridge. Planar UV in metres on the roof sheet. The eave row
    gets tile-end jitter and the whole plane a sag. A hip end has r0 == r1: its top row is one vertex."""
    sw, sh = SPEC["sheet_m"]["roof"]
    E0, E1, R1, R0 = map(Vector, (e0, e1, r1, r0))
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    cache = {}
    off = rng.uniform(0.0, 0.6)

    def vert(i, j):
        u, v = i / nu, j / nv
        p = (E0 * (1 - u) + E1 * u) * (1 - v) + (R0 * (1 - u) + R1 * u) * v
        span = 4 * u * (1 - u)
        p.z -= 0.060 * span * (0.5 + 0.5 * v) + 0.030 * span * (1 - v)                              # sag, deeper along the eave
        p.z += 0.014 * math.sin(u * 17.0 + v * 3.1) * (1 - 0.5 * v) + 0.010 * math.sin(v * 41.0 + u * 5.3)   # wavy courses
        if j == 0:                                                                                  # ragged tile ends at the eave
            h = random.Random(f"{ID}/{round(E0.x * 100)}/{round(E0.y * 100)}/{i}").uniform(-1, 1)
            p.z += 0.025 * h
        key = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
        if key not in cache:
            cache[key] = bm.verts.new(p)
        return cache[key], p

    def uv(p):
        along = p.x - min(E0.x, E1.x, R0.x, R1.x) if u_axis == "x" else p.y - min(E0.y, E1.y, R0.y, R1.y)
        # slope distance from the eave line: horizontal run to the eave line and the height above it
        run = (abs(p.y - E0.y) if u_axis == "x" else abs(p.x - E0.x))
        s = math.hypot(run, p.z - E0.z)
        return ((along / sw + off) % 2.0, (s / sh))
    for j in range(nv):
        for i in range(nu):
            vs = [vert(i, j), vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1)]
            uniq = []
            for v_, p in vs:
                if all(v_ is not u_[0] for u_ in uniq):
                    uniq.append((v_, p))
            if len(uniq) < 3:
                continue
            f = bm.faces.new([u_[0] for u_ in uniq])
            for lp, (v_, p) in zip(f.loops, uniq):
                a, b = uv(p)
                lp[uvl].uv = (a if a <= 1.0 else 2.0 - a, b if b <= 1.0 else 2.0 - b)      # mirrored where the plane is bigger than the sheet
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_obj(name, bm, mat)


def build():
    long_m, end_m, roof_m, chim_m = image_mat("long"), image_mat("end"), image_mat("roof"), image_mat("chimney")
    trim = {k: flat_mat(k, v, 0.5 if k in ("gutter", "pipe") else 0.85) for k, v in SPEC["trim"].items()}
    grid_wall("wall_front", (-HX, -HY, 0), (1, 0, 0), L, (0, -1, 0), long_m, OPEN["long"])
    grid_wall("wall_back", (HX, HY, 0), (-1, 0, 0), L, (0, 1, 0), long_m, OPEN["long"])
    vt = GABLE["v_eave"] if GABLE else 1.0
    gp = GABLE["plinth"] if GABLE else PLINTH_V
    grid_wall("wall_e", (HX, -HY, 0), (0, 1, 0), W, (1, 0, 0), end_m, OPEN["end"], vtop=vt, plinth_v=gp)
    grid_wall("wall_w", (-HX, HY, 0), (0, -1, 0), W, (-1, 0, 0), end_m, OPEN["end"], vtop=vt, plinth_v=gp)
    sills(flat_mat("sill", (0.30, 0.29, 0.27), 0.9))
    ex, ey, ez = HX + (OHV if ENDS == "gable" else OH), HY + OH, EAVE - TAN * OH
    sides = ((0, -1, 2 * ex, True), (0, 1, 2 * ex, True))
    if ENDS == "gable":
        # two planes; each end wall gets its triangle from the same sheet; verge boards run up the gable edges
        roof_plane("roof_f", (-ex, -ey, ez), (ex, -ey, ez), (ex, 0, RIDGE), (-ex, 0, RIDGE), roof_m, "x", 24, 8)
        roof_plane("roof_b", (ex, ey, ez), (-ex, ey, ez), (-ex, 0, RIDGE), (ex, 0, RIDGE), roof_m, "x", 24, 8)
        bg_ = bmesh.new()
        uvl = bg_.loops.layers.uv.new()
        bv = bmesh.new()
        for sx in (1, -1):
            f = bg_.faces.new([bg_.verts.new((sx * HX, -HY * sx, EAVE)), bg_.verts.new((sx * HX, HY * sx, EAVE)), bg_.verts.new((sx * HX, 0, RIDGE))])
            for lp, t in zip(f.loops, [(0, vt), (1, vt), (0.5, GABLE["v_apex"])]):
                lp[uvl].uv = t
            for sy in (-1, 1):
                lo = Vector((sx * ex, sy * ey, ez))
                hi = Vector((sx * ex, 0, RIDGE))
                m = (lo + hi) / 2 + Vector((0, 0, -0.13))
                add_box(bv, m, (0.05, (hi - lo).length, 0.30), (hi - lo).to_track_quat("Y", "Z"))
        bmesh.ops.recalc_face_normals(bg_, faces=bg_.faces)
        new_obj("gable_tri", bg_, end_m)
        new_obj("verge", bv, trim["fascia"])
    else:
        # roof planes: front (-y), back (+y), east (+x), west (-x); the hip ends meet the ridge ends in a point (or a short ridge)
        roof_plane("roof_f", (-ex, -ey, ez), (ex, -ey, ez), (RX, 0, RIDGE), (-RX, 0, RIDGE), roof_m, "x", 24, 7)
        roof_plane("roof_b", (ex, ey, ez), (-ex, ey, ez), (-RX, 0, RIDGE), (RX, 0, RIDGE), roof_m, "x", 24, 7)
        roof_plane("roof_e", (ex, ey, ez), (ex, -ey, ez), (RX, 0, RIDGE), (RX, 0, RIDGE), roof_m, "y", 20, 7)
        roof_plane("roof_w", (-ex, -ey, ez), (-ex, ey, ez), (-RX, 0, RIDGE), (-RX, 0, RIDGE), roof_m, "y", 20, 7)
        sides += ((1, 0, 2 * ey, False), (-1, 0, 2 * ey, False))
    # eave trim: fascia board, gutter, soffit (all four sides of a hip roof, the two long sides of a gable roof)
    bf, bg, bs = bmesh.new(), bmesh.new(), bmesh.new()
    for sx, sy, ln, horiz in sides:
        cx, cy = (0, sy * (ey - 0.03)) if horiz else (sx * (ex - 0.03), 0)
        size = (ln, 0.05, 0.30) if horiz else (0.05, ln, 0.30)
        add_box(bf, Vector((cx, cy, ez - 0.14)), size)
        gx, gy = (0, sy * (ey + 0.05)) if horiz else (sx * (ex + 0.05), 0)
        add_box(bg, Vector((gx, gy, ez - 0.20)), (ln, 0.14, 0.11) if horiz else (0.14, ln, 0.11))
        sx_, sy_ = (0, sy * (HY + OH / 2)) if horiz else (sx * (HX + OH / 2), 0)
        add_box(bs, Vector((sx_, sy_, ez - 0.02)), (ln, OH, 0.03) if horiz else (OH, ln, 0.03))
    new_obj("fascia", bf, trim["fascia"])
    new_obj("gutter", bg, trim["gutter"])
    new_obj("soffit", bs, trim["fascia"])
    # ridge and hip tiles: half-round boxes, each a little off line and height
    bt = bmesh.new()
    lines = [(Vector((-(RX + (OHV if ENDS == "gable" else 0)), 0, RIDGE)), Vector((RX + (OHV if ENDS == "gable" else 0), 0, RIDGE)))] if RX > 0.3 or ENDS == "gable" else []
    for sx in (-1, 1) if ENDS == "hip" else ():
        for sy in (-1, 1):
            lines.append((Vector((sx * RX, 0, RIDGE)), Vector((sx * ex, sy * ey, ez))))
    for a, b in lines:
        n = max(1, int(round((b - a).length / 0.45)))
        d = (b - a).normalized()
        q = d.to_track_quat("X", "Z")
        for i in range(n):
            c = a + (b - a) * ((i + 0.5) / n) + Vector((0, 0, 0.07))
            c += Vector((rng.uniform(-0.012, 0.012), rng.uniform(-0.015, 0.015), rng.uniform(-0.012, 0.018)))
            jq = q @ Matrix.Rotation(math.radians(rng.uniform(-2.5, 2.5)), 4, "Y").to_quaternion() @ Matrix.Rotation(math.radians(rng.uniform(-2, 2)), 4, "X").to_quaternion()
            add_box(bt, c, ((b - a).length / n * 1.04, 0.26, 0.14), jq)
    new_obj("ridge", bt, trim["ridge"])
    # chimneys: four textured faces and a cap slab; the base sinks into the roof
    bc = bmesh.new()
    uvl = bc.loops.layers.uv.new()
    bcap = bmesh.new()
    for cx, cy, top, sx_, sy_ in SPEC["chimneys"]:
        zr = roof_z(cx, cy)
        z0, z1 = zr - 0.6, zr + top
        for ax, ay, bx, by in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            f = bc.faces.new([bc.verts.new((cx + ax * sx_ / 2, cy + ay * sy_ / 2, z0)), bc.verts.new((cx + bx * sx_ / 2, cy + by * sy_ / 2, z0)),
                              bc.verts.new((cx + bx * sx_ / 2, cy + by * sy_ / 2, z1)), bc.verts.new((cx + ax * sx_ / 2, cy + ay * sy_ / 2, z1))])
            for lp, t in zip(f.loops, [(0, 0.05), (1, 0.05), (1, 1), (0, 1)]):
                lp[uvl].uv = t
        add_box(bcap, Vector((cx, cy, z1 + 0.02)), (sx_ + 0.10, sy_ + 0.10, 0.09))
    bmesh.ops.triangulate(bc, faces=bc.faces)
    new_obj("chimney", bc, chim_m)
    new_obj("cap", bcap, trim["cap"])
    # downpipes on two corners
    bp = bmesh.new()
    for sx, sy in ((1, -1), (-1, 1)):
        add_box(bp, Vector((sx * (HX - 0.12), sy * (HY + 0.10), (EAVE - 0.3) / 2)), (0.11, 0.11, EAVE - 0.3))
    new_obj("pipe", bp, trim["pipe"])


build()
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    for v in o.data.vertices:
        v.co = Vector(wobble(v.co))
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = bpy.data.objects["wall_front"]
bpy.ops.object.join()
bpy.context.object.name = ID
mesh = bpy.context.object.data
mesh.calc_loop_triangles()
print("HOUSE triangles", len(mesh.loop_triangles), "materials", [m.name for m in mesh.materials])
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_apply=True, use_selection=True, export_yup=True)
if PREVIEW:
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x, scene.render.resolution_y = 1100, 750
    cam = bpy.data.cameras.new("c")
    cam.lens = 45
    co = bpy.data.objects.new("c", cam)
    scene.collection.objects.link(co)
    co.location = Vector((-26, -34, 17))
    co.rotation_euler = (Vector((0, 0, 4.5)) - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co
    scene.render.filepath = PREVIEW
    bpy.ops.render.render(write_still=True)
