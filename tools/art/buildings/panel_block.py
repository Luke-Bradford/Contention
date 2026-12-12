"""Build a precast panel apartment block from a facade spec and its painted texture (#52, ADR-0010 hybrid).

Run inside Blender 5.x:
    blender -b -P tools/art/buildings/panel_block.py -- --spec D:/Contention/tools/gen/facades/panel9_layout.json
        --texture D:/Contention/tools/gen/facades/panel9_a.png --out build/art/buildings [--sections 2] [--state ruined]
        [--seed 3] [--preview]

The facade spec (tools/art/facade_spec.py) fixes every panel, opening and joint in metres. The geometry is
built from it, and the painted texture is mapped panel by panel onto the joints measured in the image
(tools/art/facade_grid.py), so the painted joints land exactly on the modelled ones even when the painting
drifts a few pixels. Long facades repeat the painted section; the back facade reuses it.

States: intact; damaged (shell holes through single panels opening into rooms, glazing blown out); or ruined
(a stepped corner collapse with exposed and pancaked floor slabs, plastered cross walls and a rubble mound).
Output: <out>/panel_block_<state>.fbx (block and, when ruined, its rubble) and, with --preview, a PNG.
Nothing here writes asset files into the repo (ADR-0009).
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
import numpy as np
from mathutils import Matrix, Vector

ART = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ART))
import facade_grid  # noqa: E402
from facade_spec import WINDOW, Facade  # noqa: E402

PLINTH = 0.9      # ground-floor plinth below the painted floors
PARAPET = 0.6     # roof parapet above the top joint
REVEAL = 0.18     # window recess depth
LOGGIA = 0.14     # loggia glazing recess behind the parapet panel
SLAB = 0.22       # floor slab thickness (seen where the block is broken open)
ROOM = 1.6        # how far behind a blown-out opening the room's back wall stands


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--texture", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sections", type=int, default=2)
    ap.add_argument("--depth", type=float, default=12.0)
    ap.add_argument("--state", choices=("intact", "damaged", "ruined"), default="intact")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--preview", action="store_true")
    return ap.parse_args(argv)


# ------------------------------------------------------------------------------------------------ texture map
def blender_rgb(path: pathlib.Path) -> np.ndarray:
    """Image as an (h, w, 3) array, top row first, read through Blender (its Python has numpy but not
    Pillow). 8-bit images come back with their sRGB-encoded values."""
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4)[::-1, :, :3].astype(np.float64)  # Blender stores the bottom row first


def blender_luminance(path: pathlib.Path) -> np.ndarray:
    """Like facade_grid.luminance."""
    return blender_rgb(path) @ np.array([0.2126, 0.7152, 0.0722])


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class TexMap:
    """Facade metres -> texture UV, piecewise linear between the joints actually painted in the image."""

    def __init__(self, spec: Facade, texture: pathlib.Path):
        lum = blender_luminance(texture)
        self.h_px, self.w_px = lum.shape
        sx = self.w_px / spec.width   # the painting may not be at the spec's px_per_m
        sy = self.h_px / spec.height
        want_x = [i * spec.bay_w for i in range(1, len(spec.bays))]
        want_z = [i * spec.floor_h for i in range(1, spec.floors)]
        res = facade_grid.check(lum, [x * sx for x in want_x], [spec.height * sy - z * sy for z in want_z],
                                tol=0.25 * spec.floor_h * sy)
        print(f"[block] painted joints vs spec: err_x {res['err_x']:.1f}px err_y {res['err_y']:.1f}px", flush=True)
        if not res["ok"]:
            raise SystemExit("painted facade does not match its spec; regenerate it")
        fx = [min(res["xs"], key=lambda f: abs(f - x * sx)) for x in want_x]
        fz = [min(res["ys"], key=lambda f: abs(f - (spec.height - z) * sy)) for z in want_z]
        self.xk = [0.0, *want_x, spec.width], [0.0, *fx, float(self.w_px)]
        self.zk = [0.0, *want_z, spec.height], [float(self.h_px), *fz, 0.0]

    @staticmethod
    def _lerp(v: float, keys: tuple[list[float], list[float]]) -> float:
        src, dst = keys
        v = min(max(v, src[0]), src[-1])
        for i in range(len(src) - 1):
            if v <= src[i + 1]:
                t = (v - src[i]) / (src[i + 1] - src[i])
                return dst[i] + t * (dst[i + 1] - dst[i])
        return dst[-1]

    def uv(self, x: float, z: float) -> tuple[float, float]:
        return self._lerp(x, self.xk) / self.w_px, 1.0 - self._lerp(z, self.zk) / self.h_px

    def wall_rgb(self, spec: Facade, texture: pathlib.Path) -> tuple[float, float, float]:
        """Median linear colour of the painted wall under the sills, so plain concrete (gables, broken
        structure) matches the painted panels."""
        rgb = blender_rgb(texture)
        samples = []
        for o in spec.openings():
            x0, x1 = o["bay"] * spec.bay_w + 0.2, (o["bay"] + 1) * spec.bay_w - 0.2
            z0, z1 = o["floor"] * spec.floor_h + 0.15, o["z0"] - 0.1
            if z1 - z0 < 0.1:
                continue
            (u0, v0), (u1, v1) = self.uv(x0, z1), self.uv(x1, z0)  # v counts up from the image bottom
            c0, c1 = int(u0 * self.w_px), int(u1 * self.w_px)
            r0, r1 = int((1 - v0) * self.h_px), int((1 - v1) * self.h_px)
            patch = rgb[r0:r1, c0:c1].reshape(-1, 3)
            if len(patch):
                samples.append(patch)
        if not samples:
            raise SystemExit(f"{texture}: no wall area under the sills to sample; check the spec against the image")
        med = np.median(np.concatenate(samples), axis=0)
        return tuple(float(v) for v in srgb_to_linear(med))


# ------------------------------------------------------------------------------------------------ materials
def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def facade_material(name: str, texture: pathlib.Path, glass: bool):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = principled(m)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(texture), check_existing=True)
    tex.interpolation = "Cubic"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    if glass:
        b.inputs["Roughness"].default_value = 0.12
        b.inputs["Specular IOR Level"].default_value = 0.8
    else:
        b.inputs["Roughness"].default_value = 0.9
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.004
        nt.links.new(tex.outputs["Color"], bw.inputs[0])
        nt.links.new(bw.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def concrete_material(name: str, rgb=(0.15, 0.15, 0.14), rough=0.92):
    """Plain cast concrete for slab edges, cross walls, gables and rubble cores, with mottling and pits."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = principled(m)
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.8, 1.1
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[6].default_value = (*rgb, 1.0)
    nt.links.new(ramp.outputs[0], mix.inputs[7])
    # rain streaks: noise stretched vertically darkens in long runs down the wall
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sq = nt.nodes.new("ShaderNodeMapping"); sq.inputs["Scale"].default_value = (0.8, 0.8, 0.06)
    nt.links.new(geo.outputs["Position"], sq.inputs["Vector"])
    streak = nt.nodes.new("ShaderNodeTexNoise"); streak.inputs["Scale"].default_value = 2.0
    nt.links.new(sq.outputs[0], streak.inputs["Vector"])
    srange = nt.nodes.new("ShaderNodeMapRange")
    srange.inputs["From Min"].default_value, srange.inputs["From Max"].default_value = 0.45, 0.7
    srange.inputs["To Min"].default_value, srange.inputs["To Max"].default_value = 1.0, 0.8
    nt.links.new(streak.outputs["Fac"], srange.inputs["Value"])
    # panel joints every 3.2 m x 2.7 m (gables, parapets): thin dark lines from a brick texture's mortar
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 3.2
    brick.inputs["Row Height"].default_value = 2.7
    brick.inputs["Mortar Size"].default_value = 0.03
    brick.inputs["Color1"].default_value = brick.inputs["Color2"].default_value = (1, 1, 1, 1)
    brick.inputs["Mortar"].default_value = (0.35, 0.35, 0.35, 1)
    bxz = nt.nodes.new("ShaderNodeCombineXYZ")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(sep.outputs["X"], add.inputs[0]); nt.links.new(sep.outputs["Y"], add.inputs[1])
    nt.links.new(add.outputs[0], bxz.inputs["X"]); nt.links.new(sep.outputs["Z"], bxz.inputs["Y"])
    nt.links.new(bxz.outputs[0], brick.inputs["Vector"])
    m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"
    m2.inputs["Factor"].default_value = 1.0
    nt.links.new(mix.outputs[2], m2.inputs[6]); nt.links.new(srange.outputs[0], m2.inputs[7])
    m3 = nt.nodes.new("ShaderNodeMix"); m3.data_type = "RGBA"; m3.blend_type = "MULTIPLY"
    m3.inputs["Factor"].default_value = 1.0
    # joints belong on walls only: fade them out on flat (roof, slab) faces by the normal's z
    nsep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Normal"], nsep.inputs[0])
    nabs = nt.nodes.new("ShaderNodeMath"); nabs.operation = "ABSOLUTE"; nt.links.new(nsep.outputs["Z"], nabs.inputs[0])
    jm = nt.nodes.new("ShaderNodeMix"); jm.data_type = "RGBA"
    nt.links.new(nabs.outputs[0], jm.inputs["Factor"])
    nt.links.new(brick.outputs["Color"], jm.inputs[6]); jm.inputs[7].default_value = (1, 1, 1, 1)
    nt.links.new(m2.outputs[2], m3.inputs[6]); nt.links.new(jm.outputs[2], m3.inputs[7])
    nt.links.new(m3.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    pits = nt.nodes.new("ShaderNodeTexVoronoi"); pits.inputs["Scale"].default_value = 60.0
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.3
    nt.links.new(pits.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def interior_material(name: str = "interior"):
    """Painted plaster of flats opened to the weather: a pale tint per room, water-stained and grimy."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = principled(m)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    # one colour per room: snap position to a bay x floor cell, then hash the cell
    room = nt.nodes.new("ShaderNodeMapping"); room.inputs["Scale"].default_value = (1 / 3.2, 1 / 6.0, 1 / 2.7)
    nt.links.new(geo.outputs["Position"], room.inputs["Vector"])
    snap = nt.nodes.new("ShaderNodeVectorMath"); snap.operation = "FLOOR"
    nt.links.new(room.outputs[0], snap.inputs[0])
    cells = nt.nodes.new("ShaderNodeTexWhiteNoise"); cells.noise_dimensions = "3D"
    nt.links.new(snap.outputs[0], cells.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].color = (0.40, 0.42, 0.37, 1); els[1].color = (0.42, 0.38, 0.33, 1)
    for pos, col in ((0.33, (0.36, 0.39, 0.40, 1)), (0.66, (0.45, 0.43, 0.40, 1))):
        e = els.new(pos); e.color = col
    ramp.color_ramp.interpolation = "CONSTANT"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(cells.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[0], ramp.inputs["Fac"])
    grime = nt.nodes.new("ShaderNodeTexNoise"); grime.inputs["Scale"].default_value = 1.5
    grime.inputs["Detail"].default_value = 10.0
    nt.links.new(geo.outputs["Position"], grime.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.45, 1.0
    nt.links.new(grime.outputs["Fac"], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mul.inputs[6]); nt.links.new(mr.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    return m


def materials(texture: pathlib.Path, wall_rgb=(0.15, 0.15, 0.14)) -> list:
    """Material slots in order: WALL, GLASS, CONCRETE, PLINTH_SLOT, INTERIOR, DEBRIS, REBAR."""
    return [facade_material("facade", texture, glass=False), facade_material("facade_glass", texture, glass=True),
            concrete_material("concrete", wall_rgb), concrete_material("plinth", (0.09, 0.085, 0.08)),
            interior_material(), concrete_material("debris", tuple(0.7 * v for v in wall_rgb)), rust_material()]


def rust_material(name: str = "rebar"):
    """Rusted reinforcing steel: dark orange-brown, rough, partly metallic."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (0.16, 0.07, 0.035, 1)
    b.inputs["Metallic"].default_value = 0.5
    b.inputs["Roughness"].default_value = 0.75
    return m


# ------------------------------------------------------------------------------------------------ geometry
class Builder:
    """Accumulates quads with UVs and material slots into one bmesh."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def quad(self, pts, uvs, slot: int):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = slot
        for loop, t in zip(f.loops, uvs):
            loop[self.uv].uv = t
        return f

    def box(self, lo, hi, slot: int, scale_uv=0.25):
        """Axis-aligned box with world-scale box-projected UVs (for concrete parts)."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        faces = [
            ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
            ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
            ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
            ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
            ((x0, y1, z1), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1)),
            ((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)),
        ]
        for f in faces:
            n = (Vector(f[1]) - Vector(f[0])).cross(Vector(f[3]) - Vector(f[0]))
            ax = max(range(3), key=lambda i: abs(n[i]))
            keep = [i for i in range(3) if i != ax]
            self.quad(f, [(p[keep[0]] * scale_uv, p[keep[1]] * scale_uv) for p in f], slot)

    def to_object(self, name: str, mats: list):
        me = bpy.data.meshes.new(name)
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        for m in mats:
            me.materials.append(m)
        me.shade_flat()
        return ob


WALL, GLASS, CONCRETE, PLINTH_SLOT, INTERIOR, DEBRIS, REBAR = 0, 1, 2, 3, 4, 5, 6


def facade(b: Builder, spec: Facade, tm: TexMap, length_sections: int, frame: Matrix, keep, z_base: float,
           blown=lambda s, bay, f: False):
    """One long facade in its local frame: x along the wall, y into the building, z up, facing -y.
    `keep(section, bay, floor)` says whether that panel still stands; `blown(...)` whether its glazing is gone."""
    W = spec.width

    def P(x, y, z):
        return frame @ Vector((x, y, z + z_base))

    openings = {(o["bay"], o["floor"]): o for o in spec.openings()}
    for s in range(length_sections):
        ox = s * W
        for f in range(spec.floors):
            for bay, kind in enumerate(spec.bays):
                if not keep(s, bay, f):
                    continue
                x0, x1 = bay * spec.bay_w, (bay + 1) * spec.bay_w
                z0, z1 = f * spec.floor_h, (f + 1) * spec.floor_h
                o = openings[(bay, f)]
                ex0, ex1, ez0, ez1 = o["x0"], o["x1"], o["z0"], o["z1"]

                def wall(ax0, az0, ax1, az1, y=0.0, slot=WALL):
                    if ax1 - ax0 < 1e-4 or az1 - az0 < 1e-4:
                        return
                    b.quad([P(ox + ax0, y, az0), P(ox + ax1, y, az0), P(ox + ax1, y, az1), P(ox + ax0, y, az1)],
                           [tm.uv(ax0, az0), tm.uv(ax1, az0), tm.uv(ax1, az1), tm.uv(ax0, az1)], slot)

                # wall panel around the opening (four strips)
                wall(x0, z0, x1, ez0)
                wall(x0, ez1, x1, z1)
                wall(x0, ez0, ex0, ez1)
                wall(ex1, ez0, x1, ez1)
                depth = REVEAL if kind == WINDOW else LOGGIA
                # reveals: the opening's sides, head and sill, textured from the opening's edge pixels
                for (ax, az, bx, bz) in ((ex0, ez0, ex0, ez1), (ex1, ez1, ex1, ez0), (ex0, ez1, ex1, ez1),
                                         (ex1, ez0, ex0, ez0)):
                    b.quad([P(ox + ax, 0, az), P(ox + bx, 0, bz), P(ox + bx, depth, bz), P(ox + ax, depth, az)],
                           [tm.uv(ax, az), tm.uv(bx, bz), tm.uv(bx, bz), tm.uv(ax, az)], CONCRETE)
                glazed = not blown(s, bay, f)
                if kind == WINDOW:
                    if glazed:
                        wall(ex0, ez0, ex1, ez1, y=REVEAL, slot=GLASS)
                else:
                    # loggia: parapet panel flush with the facade, glazing recessed above it
                    pz = ez0 + spec.parapet
                    wall(ex0, ez0, ex1, pz, y=-0.02)
                    if glazed:
                        wall(ex0, pz, ex1, ez1, y=LOGGIA, slot=GLASS)
                    wall(ex0, ez0, ex1, pz, y=LOGGIA)  # back of the loggia below the glazing line
                if not glazed:
                    # the room behind a blown-out opening: a plaster backdrop, so a blown window lined up with
                    # one on the far facade does not show sky straight through the block
                    wall(ex0 - 0.3, ez0 - 0.3, ex1 + 0.3, ez1 + 0.3, y=depth + ROOM, slot=INTERIOR)


def block(spec: Facade, tm: TexMap, a, mats: list):
    """The whole block. Returns (block mesh object, rubble mesh object or None when not ruined)."""
    rng = random.Random(a.seed)
    L = a.sections * spec.width
    D = a.depth
    H = spec.height
    nb = len(spec.bays)
    total_bays = a.sections * nb

    # ruined: a corner collapse over the last COLLAPSE bay columns. Column k (0 = end wall) keeps floors
    # below stand[k] on the front and stand_back[k] on the back, so the break steps down towards the end.
    COLLAPSE = 4
    ruined = a.state == "ruined"
    stand = [min(spec.floors, 1 + 2 * k + rng.choice((0, 0, 1))) for k in range(COLLAPSE)]
    stand_back = [min(spec.floors, s + rng.choice((0, 1, 2))) for s in stand]

    def column(s, bay):
        return total_bays - 1 - (s * nb + bay)  # bay columns counted from the broken end

    def keep_front(s, bay, f):
        k = column(s, bay)
        return not ruined or k >= COLLAPSE or f < stand[k]

    def keep_back(s, bay, f):  # the back facade's frame runs the other way along the block
        k = column(a.sections - 1 - s, nb - 1 - bay)
        return not ruined or k >= COLLAPSE or f < stand_back[k]

    # damaged: shell holes punched through single panels (each opens into a room), some glazing blown out
    damaged = a.state == "damaged"
    cells = [(side, s, bay, f) for side in (0, 1) for s in range(a.sections) for bay in range(nb)
             for f in range(1, spec.floors)]
    holes = {c for c in cells if damaged and rng.random() < 0.06}
    blown = {c for c in cells if damaged and rng.random() < 0.18}

    b = Builder()
    front = Matrix.Identity(4)
    back = Matrix.Translation((L, D, 0)) @ Matrix.Rotation(math.pi, 4, "Z")
    facade(b, spec, tm, a.sections, front, lambda s, bay, f: keep_front(s, bay, f) and (0, s, bay, f) not in holes,
           PLINTH, lambda s, bay, f: (0, s, bay, f) in blown)
    facade(b, spec, tm, a.sections, back, lambda s, bay, f: keep_back(s, bay, f) and (1, s, bay, f) not in holes,
           PLINTH, lambda s, bay, f: (1, s, bay, f) in blown)
    for side, s, bay, f in sorted(holes):
        x0 = s * spec.width + bay * spec.bay_w
        z0 = PLINTH + f * spec.floor_h
        room(b, front if side == 0 else back, x0, x0 + spec.bay_w, z0, z0 + spec.floor_h, D / 2 - 0.1, rng)
    # plinth, roof slab and parapet, end walls
    b.box((0, -0.05, 0), (L, D + 0.05, PLINTH), PLINTH_SLOT)
    top = PLINTH + H
    intact_len = L if not ruined else L - COLLAPSE * spec.bay_w
    b.box((0, -0.02, top), (intact_len, D + 0.02, top + PARAPET), CONCRETE)
    b.box((0, 0.2, top), (intact_len, D - 0.2, top + 0.15), CONCRETE)
    b.box((-0.25, 0, PLINTH), (0, D, top + PARAPET), CONCRETE)  # gable at the intact end
    if not ruined:
        b.box((L, 0, PLINTH), (L + 0.25, D, top + PARAPET), CONCRETE)
    else:
        broken_end(b, spec, L, D, stand, stand_back, rng)
    ob = b.to_object(f"panel_block_{a.state}", mats)
    if ruined:
        return ob, rubble(spec, L, D, stand, rng, mats)
    return ob, None


def room(b: Builder, frame: Matrix, x0: float, x1: float, z0: float, z1: float, depth: float, rng: random.Random):
    """The flat behind a panel blown out of a facade (local frame: y into the building): plaster walls, a
    concrete floor and ceiling, and a broken stub of the panel along the floor."""
    def q(pts, slot):
        pw = [frame @ Vector(p) for p in pts]
        b.quad(pw, [(0, 0), (1, 0), (1, 1), (0, 1)], slot)

    q([(x0, depth, z0), (x1, depth, z0), (x1, depth, z1), (x0, depth, z1)], INTERIOR)        # back wall
    q([(x0, 0, z0), (x0, depth, z0), (x0, depth, z1), (x0, 0, z1)], INTERIOR)                # side walls
    q([(x1, depth, z0), (x1, 0, z0), (x1, 0, z1), (x1, depth, z1)], INTERIOR)
    q([(x0, 0, z0 + 0.01), (x1, 0, z0 + 0.01), (x1, depth, z0 + 0.01), (x0, depth, z0 + 0.01)], CONCRETE)
    q([(x0, depth, z1 - 0.01), (x1, depth, z1 - 0.01), (x1, 0, z1 - 0.01), (x0, 0, z1 - 0.01)], CONCRETE)
    # what is left of the panel: a ragged sill, higher at one end
    h0, h1 = rng.uniform(0.1, 0.7), rng.uniform(0.1, 0.7)
    q([(x0, 0, z0), (x1, 0, z0), (x1, 0, z0 + h1), (x0, 0, z0 + h0)], CONCRETE)


def rebar(b: Builder, a: Vector, c: Vector, out: Vector, rng: random.Random, spacing: float = 0.25):
    """Reinforcing bars sticking out of a broken concrete edge from a to c, pointing along `out` and bent
    down under their own weight, each a thin square bar of random length."""
    edge = c - a
    n = max(1, int(edge.length / spacing))
    side = edge.normalized()
    for i in range(n):
        if rng.random() < 0.25:  # some bars snapped flush
            continue
        root = a + edge * ((i + rng.uniform(0.2, 0.8)) / n)
        length, droop = rng.uniform(0.25, 1.0), rng.uniform(0.15, 1.1)
        axis = out.cross(Vector((0, 0, 1)))
        axis = axis if axis.length > 1e-6 else side
        tip_dir = Matrix.Rotation(droop, 3, axis) @ out
        if tip_dir.z > 0:  # rotated the wrong way about this axis: the same bend the other way points down
            tip_dir = Matrix.Rotation(-droop, 3, axis) @ out
        if not (tip_dir.z <= 1e-9 and abs(tip_dir.angle(out) - droop) < 1e-6):
            raise ValueError("rebar must bend down by droop")
        start = len(b.bm.verts)
        r = 0.008
        b.box((-r, -r, 0.0), (r, r, length), REBAR)
        frame = tip_dir.to_track_quat("Z", "Y").to_matrix()
        b.bm.verts.ensure_lookup_table()  # index only this bar's verts: no full copy per bar
        for vi in range(start, len(b.bm.verts)):
            v = b.bm.verts[vi]
            v.co = root + frame @ v.co


def ragged_slab(b: Builder, x0: float, x1: float, y_edge: float, y_solid: float, z: float, rng: random.Random):
    """A floor slab broken along one edge (y_edge; the slab runs to y_solid): strips of uneven reach, with
    rebar out of each broken face."""
    sign = 1.0 if y_solid > y_edge else -1.0
    strips = 5
    w = (x1 - x0) / strips
    for i in range(strips):
        sx0, sx1 = x0 + i * w, x0 + (i + 1) * w
        ye = y_edge + sign * rng.uniform(0.0, 0.9)
        lo, hi = (ye, y_solid) if sign > 0 else (y_solid, ye)
        b.box((sx0, lo, z - SLAB), (sx1, hi, z), CONCRETE)
        rebar(b, Vector((sx0, ye, z - SLAB / 2)), Vector((sx1, ye, z - SLAB / 2)), Vector((0, -sign, 0)), rng)


def broken_end(b: Builder, spec: Facade, L: float, D: float, stand, stand_back, rng: random.Random):
    """Exposed structure of the collapsed corner: floor slabs where the floors still stand (ragged, with
    rebar, where they broke), one pancaked slab hanging from each broken edge, cross walls (plaster inside)
    stepping down, and a gable stump."""
    fh, bw = spec.floor_h, spec.bay_w
    for k, (hf, hb) in enumerate(zip(stand, stand_back)):
        x0, x1 = L - (k + 1) * bw, L - k * bw
        hi = max(hf, hb)
        for f in range(1, hi + 1):  # floor slab at the top of each standing storey
            z = PLINTH + f * fh
            if f <= min(hf, hb):
                b.box((x0, 0.02, z - SLAB), (x1, D - 0.02, z), CONCRETE)  # set back: no z-fight with panels
                if k == 0 and f > min(stand[0], stand_back[0]) - 1:  # end edge above the gable stump
                    rebar(b, Vector((x1, 0.2, z - SLAB / 2)), Vector((x1, D - 0.2, z - SLAB / 2)),
                          Vector((1, 0, 0)), rng)
            else:  # only the back still stands this high: the slab is broken off part way across
                ragged_slab(b, x0, x1, D - D * rng.uniform(0.35, 0.7), D - 0.02, z, rng)  # set back from back panels
        # the slab that fell: hinged on the standing inner cross wall, tipped down to the rubble
        z = PLINTH + (hi + 1) * fh
        if hi + 1 <= spec.floors and rng.random() < 0.8:
            tilt = rng.uniform(0.35, 0.8)
            start = len(b.bm.verts)
            b.box((x0, 0.4, z - SLAB), (x1 - 0.2, D - 0.4, z), CONCRETE)
            rebar(b, Vector((x1 - 0.2, 0.5, z - SLAB / 2)), Vector((x1 - 0.2, D - 0.5, z - SLAB / 2)),
                  Vector((1, 0, 0)), rng)
            hinge = Vector((x0, D / 2, z))
            rot = Matrix.Rotation(tilt, 4, "Y") @ Matrix.Rotation(rng.uniform(-0.15, 0.15), 4, "X")
            for v in list(b.bm.verts)[start:]:
                v.co = hinge + rot @ (v.co - hinge)
        # cross wall on the column's inner side, as high as the taller neighbour, plaster faces inside
        h_in = max(hi, max(stand[k + 1], stand_back[k + 1]) if k + 1 < len(stand) else spec.floors)
        zt = PLINTH + h_in * fh
        b.box((x0 - 0.08, 0.15, PLINTH), (x0 + 0.08, D - 0.15, zt), CONCRETE)
        for side in (-0.081, 0.081):
            xs = x0 + side
            pts = [(xs, 0.2, PLINTH), (xs, D - 0.2, PLINTH), (xs, D - 0.2, zt), (xs, 0.2, zt)]
            if side < 0:
                pts.reverse()
            b.quad(pts, [(0, 0), (1, 0), (1, 1), (0, 1)], INTERIOR)
    # gable stump at the end: as high as the end column's lower side, with a ragged stepped top
    h0 = min(stand[0], stand_back[0])
    for i, y in enumerate((0.0, D / 3, 2 * D / 3)):
        zt = PLINTH + (h0 + (i if rng.random() < 0.5 else 0)) * fh
        b.box((L, y, PLINTH), (L + 0.25, y + D / 3, zt), CONCRETE)


def rubble(spec: Facade, L: float, D: float, stand, rng: random.Random, mats: list):
    """The fallen corner: a mound of crushed concrete under the break, whole slabs and panels tipped on it,
    and chunks thinning out into the street. Volume grows with the storeys that came down."""
    b = Builder()
    fallen = sum(spec.floors - s for s in stand)  # storeys lost across the broken columns
    cx, cy = L - 1.5 * spec.bay_w, D * 0.45
    R = 7.0 + 0.12 * fallen
    peak = 1.2 + 0.09 * fallen
    # mound: a radial grid, height falling off from the centre with lumpy noise, skirt just below ground
    n_r, n_a = 10, 28
    lump = [[rng.uniform(0.6, 1.4) for _ in range(n_a)] for _ in range(n_r + 1)]
    edge = [rng.uniform(0.7, 1.15) for _ in range(n_a)]  # ragged outline, not a disc

    def ring(i, j):
        r = R * i / n_r * edge[j % n_a]
        t = 2 * math.pi * j / n_a
        h = peak * (1 - (i / n_r) ** 1.6) * lump[i][j % n_a] - 0.05
        return (cx + r * math.cos(t) * 1.25, cy + r * math.sin(t), h)

    for i in range(n_r):
        for j in range(n_a):
            pts = [ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1)]
            if i == 0:
                pts[0] = pts[3] = (cx, cy, peak * lump[0][0])
                pts = [pts[0], pts[1], pts[2]]
                vs = [b.bm.verts.new(p) for p in pts]
                f = b.bm.faces.new(vs); f.material_index = DEBRIS
                continue
            b.quad(pts, [(p[0] * 0.25, p[1] * 0.25) for p in pts], DEBRIS)

    def piece(x, y, z, sx, sy, sz, slot, tilt, jitter):
        start = len(b.bm.verts)
        b.box((x - sx / 2, y - sy / 2, z), (x + sx / 2, y + sy / 2, z + sz), slot)
        rot = Matrix.Rotation(rng.uniform(-tilt, tilt), 4, "X") @ Matrix.Rotation(rng.uniform(-tilt, tilt), 4, "Y") \
            @ Matrix.Rotation(rng.uniform(0, math.pi), 4, "Z")
        c = Vector((x, y, z + sz / 2))
        jit: dict = {}  # box faces are unwelded quads: jitter each corner once so shared corners stay together
        for v in list(b.bm.verts)[start:]:
            k = tuple(round(t, 5) for t in v.co)
            if k not in jit:
                jit[k] = Vector((rng.uniform(-1, 1) * sx, rng.uniform(-1, 1) * sy, rng.uniform(-1, 1) * sz)) * jitter
            v.co = c + rot @ (v.co + jit[k] - c)

    def surface(x, y):
        r = math.hypot((x - cx) / 1.25, y - cy) / R
        return max(0.0, peak * (1 - min(r, 1.0) ** 1.6) - 0.1)

    for _ in range(10 + fallen // 3):  # slabs and wall panels, big and only slightly broken
        r, t = R * 0.7 * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
        x, y = cx + r * math.cos(t) * 1.25, cy + r * math.sin(t)
        piece(x, y, surface(x, y), rng.uniform(2.0, spec.bay_w), rng.uniform(1.4, 2.6), SLAB, CONCRETE, 0.7, 0.04)
    for _ in range(180 + 6 * fallen):  # broken chunks, densest on the mound, scattering out past it
        r, t = R * abs(rng.gauss(0, 0.55)), rng.uniform(0, 2 * math.pi)
        x, y = cx + r * math.cos(t) * 1.25, cy + r * math.sin(t)
        s = rng.uniform(0.15, 1.1) * (1.0 if r < R else 0.5)
        piece(x, y, surface(x, y), s * rng.uniform(0.7, 1.6), s, s * rng.uniform(0.4, 0.9), CONCRETE, 1.2, 0.22)
    return b.to_object("panel_block_rubble", mats)

# ------------------------------------------------------------------------------------------------ preview
def preview(path: pathlib.Path, L: float, D: float, H: float):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    sky = w.node_tree.nodes.new("ShaderNodeTexSky")
    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(20)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.3
    w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=400, location=(L / 2, D / 2, 0))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    target = Vector((L * 0.6, D / 2, H * 0.4))
    cam.location = target + Vector((L * 0.9, -L * 1.3, H * 0.7))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 35
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    a = args()
    spec_d = json.loads(pathlib.Path(a.spec).read_text(encoding="utf-8"))
    spec_d["bays"] = tuple(spec_d["bays"])
    spec = Facade(**spec_d)
    tex = pathlib.Path(a.texture).resolve()
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tm = TexMap(spec, tex)
    ob, rub = block(spec, tm, a, materials(tex, tm.wall_rgb(spec, tex)))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=str(out / f"panel_block_{a.state}.fbx"), use_selection=True,
                             apply_scale_options="FBX_SCALE_UNITS")
    print(f"[block] {ob.name}: {len(ob.data.polygons)} faces", flush=True)
    if rub is not None:
        print(f"[block] {rub.name}: {len(rub.data.polygons)} faces", flush=True)
    if a.preview:
        preview(out / f"panel_block_{a.state}.png", a.sections * spec.width, a.depth, spec.height + PLINTH)


if __name__ == "__main__":
    main()
