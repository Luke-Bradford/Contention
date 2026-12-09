"""Hero-asset pipeline helpers for Blender 5.x, headless (ADR-0012, #479).

One way to build every environment and vehicle asset:

1. Model real geometry with `MeshBuilder` (reveals, frames, sills, rails: no painted-on detail), in metres.
2. `finish()` bevels every hard edge, so edges catch light and can wear.
3. `unwrap_mask_uv()` gives the mesh one unique UV set, and `bake_masks()` bakes three masks into one image:
   R = ambient occlusion (1 = open), G = edge wear (1 = on an edge), B = grime and rain streaks (1 = dirty).
4. Surfaces are *layers*: a CC0 tiling texture set projected in object space (no unwrap), tinted, then dirtied and
   worn by the masks. `layer_material()` builds that shader for the preview render; the manifest carries the same
   numbers so the Unreal master material can rebuild it (world-aligned textures + the mask on UV0).
5. `export()` writes a GLB (geometry, material slots, the mask UV), the mask PNG and a JSON manifest.
6. `render()` renders the asset at the game cameras for the compare sheet (tools/art/pipeline/compare_sheet.py).

Nothing here writes into the repo: outputs go where the caller says (ADR-0009).
"""
from __future__ import annotations

import dataclasses
import json
import math
import pathlib
import time

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

import blockplan
import propplan

MASK_UV = "mask"
DIRT_RGB = (0.035, 0.030, 0.024)


@dataclasses.dataclass(frozen=True)
class Layer:
    """One surface layer. `texture` names a folder under the ambientCG root, or "" for a plain colour."""
    name: str
    texture: str = ""
    tint: tuple = (1.0, 1.0, 1.0)     # multiplies the texture colour (linear)
    size_m: float = 2.0               # metres covered by one texture repeat
    roughness: float = 0.85           # used when there is no texture; else scales the texture roughness
    metallic: float = 0.0
    dirt: float = 0.7                 # how strongly occlusion and grime darken it, 0..1
    wear: float = 0.35                # how strongly edges chip to `wear_rgb`, 0..1
    wear_rgb: tuple = (0.42, 0.40, 0.37)
    emit_dark: bool = False           # unlit black (room interiors seen through glass)


class MeshBuilder:
    """Accumulates closed boxes, panels with openings and tubes in one bmesh, one material slot per layer name."""

    def __init__(self):
        self.bm = bmesh.new()
        self.slots: list[str] = []

    def slot(self, layer: str) -> int:
        if layer not in self.slots:
            self.slots.append(layer)
        return self.slots.index(layer)

    def _faces(self, verts, quads, layer: str, smooth: bool = False):
        m = self.slot(layer)
        for q in quads:
            f = self.bm.faces.new([verts[i] for i in q])
            f.material_index = m
            f.smooth = smooth

    def box(self, lo, hi, layer: str):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            raise ValueError(f"empty box {lo} {hi}")
        v = [self.bm.verts.new(p) for p in (
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        self._faces(v, ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)), layer)

    def box_rot(self, centre, size, euler_xyz, layer: str):
        """A box of `size` (x, y, z) turned by `euler_xyz` radians about its centre: debris, hanging slabs."""
        if min(size) <= 0:
            raise ValueError(f"empty box {size}")
        rot = Euler(euler_xyz).to_matrix()
        c, h = Vector(centre), Vector(size) / 2
        v = [self.bm.verts.new(c + rot @ Vector((sx * h.x, sy * h.y, sz * h.z)))
             for sz in (-1, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self._faces(v, ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)), layer)

    def sheet(self, nu: int, nv: int, cell_u: float, cell_v: float, keep, at, thickness: float, layer: str):
        """A skin of nu by nv cells with some cells missing (fallen plaster, a roof with holes).

        `keep(i, j)` says which cells exist; `at(u, w, d)` places a point (d = 0 is the outer face, d =
        thickness the inner). Cells share vertices, so the skin is one smooth surface with edges only where
        it is broken. Which cells survive and which faces close the skin are decided in blockplan
        (`solid_cells`, `sheet_quads`), where they are tested: every patch is a closed, manifold solid."""
        if thickness <= 0 or cell_u <= 0 or cell_v <= 0:
            raise ValueError("sheet needs positive cell sizes and thickness")
        cells = blockplan.solid_cells(nu, nv, keep)
        verts = {}
        m = self.slot(layer)
        for quad in blockplan.sheet_quads(cells):
            for key in quad:
                if key not in verts:
                    i, j, inner = key
                    verts[key] = self.bm.verts.new(at(i * cell_u, j * cell_v, thickness if inner else 0.0))
            self.bm.faces.new([verts[k] for k in quad]).material_index = m
        return len(cells)

    def extrude(self, points, offset, layer: str):
        """A prism: the polygon `points` (3D, in order) swept by the vector `offset` (gable triangles)."""
        if len(points) < 3:
            raise ValueError("extrude needs at least three points")
        off = Vector(offset)
        low = [self.bm.verts.new(Vector(p)) for p in points]
        high = [self.bm.verts.new(Vector(p) + off) for p in points]
        m = self.slot(layer)
        self.bm.faces.new(list(reversed(low))).material_index = m
        self.bm.faces.new(high).material_index = m
        for k in range(len(points)):
            n = (k + 1) % len(points)
            self.bm.faces.new((low[k], low[n], high[n], high[k])).material_index = m

    def mound(self, x0, y0, nx: int, ny: int, cell: float, height, layer: str, floor_z: float = -0.3):
        """A closed lump over an nx by ny grid of `cell` metres whose top is `height(x, y)` (a rubble heap)."""
        if nx < 1 or ny < 1 or cell <= 0:
            raise ValueError("mound needs a grid of at least one cell")
        top = [[self.bm.verts.new((x0 + i * cell, y0 + j * cell, max(floor_z + 0.01, height(x0 + i * cell, y0 + j * cell))))
                for j in range(ny + 1)] for i in range(nx + 1)]
        m = self.slot(layer)

        def quad(*vs):
            self.bm.faces.new(vs).material_index = m
        for i in range(nx):
            for j in range(ny):
                quad(top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1])
        rim = ([top[i][0] for i in range(nx + 1)] + [top[nx][j] for j in range(1, ny + 1)]
               + [top[i][ny] for i in range(nx - 1, -1, -1)] + [top[0][j] for j in range(ny - 1, 0, -1)])
        low = [self.bm.verts.new((v.co.x, v.co.y, floor_z)) for v in rim]
        for k in range(len(rim)):
            n = (k + 1) % len(rim)
            quad(rim[k], low[k], low[n], rim[n])
        quad(*reversed(low))

    def panel(self, x0, x1, z0, z1, y0, y1, opening, layer: str, at=None):
        """A slab in the XZ plane (thickness y0..y1) with one rectangular hole `opening` = (ox0, ox1, oz0, oz1).

        `at(u, w, d)` maps (along, up, depth) to a point, so the same slab can stand on any facade."""
        ox0, ox1, oz0, oz1 = opening
        if not (x0 < ox0 < ox1 < x1 and z0 < oz0 < oz1 < z1):
            raise ValueError(f"opening {opening} is not inside the panel {(x0, x1, z0, z1)}")
        xs, zs = (x0, ox0, ox1, x1), (z0, oz0, oz1, z1)
        at = at or (lambda u, w, d: (u, d, w))
        front = [[self.bm.verts.new(at(u, w, y0)) for w in zs] for u in xs]
        back = [[self.bm.verts.new(at(u, w, y1)) for w in zs] for u in xs]
        m = self.slot(layer)

        def quad(a, b, c, d):
            f = self.bm.faces.new((a, b, c, d))
            f.material_index = m
        for i in range(3):
            for j in range(3):
                if (i, j) == (1, 1):
                    continue
                quad(front[i][j], front[i + 1][j], front[i + 1][j + 1], front[i][j + 1])
                quad(back[i][j], back[i][j + 1], back[i + 1][j + 1], back[i + 1][j])
        for i in range(3):   # bottom and top edges
            quad(front[i][0], back[i][0], back[i + 1][0], front[i + 1][0])
            quad(front[i][3], front[i + 1][3], back[i + 1][3], back[i][3])
        for j in range(3):   # left and right edges
            quad(front[0][j], front[0][j + 1], back[0][j + 1], back[0][j])
            quad(front[3][j], back[3][j], back[3][j + 1], front[3][j + 1])
        # the reveal: four faces around the hole
        quad(front[1][1], back[1][1], back[2][1], front[2][1])
        quad(front[1][2], front[2][2], back[2][2], back[1][2])
        quad(front[1][1], front[1][2], back[1][2], back[1][1])
        quad(front[2][1], back[2][1], back[2][2], front[2][2])

    def tube(self, a, b, radius: float, layer: str, segments: int = 10):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.orthogonal().normalized()
        up = axis.cross(side)
        ring = lambda c: [self.bm.verts.new(c + radius * (math.cos(t) * side + math.sin(t) * up))
                          for t in (2 * math.pi * k / segments for k in range(segments))]
        ra, rb = ring(a), ring(b)
        m = self.slot(layer)
        for k in range(segments):
            f = self.bm.faces.new((ra[k], ra[(k + 1) % segments], rb[(k + 1) % segments], rb[k]))
            f.material_index, f.smooth = m, True
        for cap in (list(reversed(ra)), rb):
            self.bm.faces.new(cap).material_index = m

    def loft(self, rings, layer: str, smooth: bool = False):
        """A closed skin over cross-sections: `rings` is a list of rings, each the same number of (x, y, z)
        points in the same order (a barrier with chips, a tapering pole, a car body). Which faces close it is
        decided in propplan.loft_faces, where the topology is tested."""
        verts = [[self.bm.verts.new(p) for p in ring] for ring in rings]
        if len({len(r) for r in verts}) != 1:
            raise ValueError("every ring of a loft needs the same number of points")
        m = self.slot(layer)
        for face in propplan.loft_faces(len(verts), len(verts[0])):
            f = self.bm.faces.new([verts[r][p] for r, p in face])
            f.material_index, f.smooth = m, smooth and len(face) == 4

    def wire(self, points, radius: float, layer: str, sides: int = 3):
        """A thin round bar along the polyline `points` (fence wire, a cable, bent rebar): one ring of `sides`
        vertices per point, lofted. The ring keeps one orientation along the wire, so it does not twist."""
        pts = [Vector(p) for p in points]
        if len(pts) < 2 or radius <= 0 or sides < 3:
            raise ValueError("a wire needs two points, a radius above 0 and at least three sides")
        rings, side = [], None
        for k, p in enumerate(pts):
            axis = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
            if side is None:
                side = axis.orthogonal().normalized()
            side = (side - axis * side.dot(axis)).normalized()   # carry the frame along: no twist
            up = axis.cross(side)
            rings.append([p + radius * (math.cos(t) * side + math.sin(t) * up)
                          for t in (2 * math.pi * i / sides for i in range(sides))])
        self.loft(rings, layer, smooth=True)

    def mark(self) -> int:
        """A bookmark for `move`: everything built after this call can be moved as one piece."""
        return len(self.bm.verts)

    def move(self, mark: int, matrix):
        """Applies a 4x4 `matrix` to every vertex made since `mark` (a fallen panel, a barrier on its side)."""
        self.bm.verts.ensure_lookup_table()
        for v in self.bm.verts[mark:]:
            v.co = matrix @ v.co

    def points(self):
        """Every vertex position so far, for measuring the asset's real bounds."""
        return [tuple(v.co) for v in self.bm.verts]

    def finish(self, name: str) -> bpy.types.Object:
        """Makes the object with consistent normals. Unwrap it first, then call `bevel()`."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for layer in self.slots:
            mesh.materials.append(bpy.data.materials.get(layer) or bpy.data.materials.new(layer))
        return obj


BEVEL_ANGLE = math.radians(40)


def bevel(obj, width_m: float = 0.008, skip_layers=()):
    """Bevels every hard edge so it catches light and can wear. Run it *after* `unwrap_mask_uv`: unwrapping the
    bevelled mesh gives one UV island per sliver and the walls end up with no texels.

    Edges of `skip_layers` faces are left alone (fence wire and cables are thinner than the bevel). With none,
    the modifier picks edges by angle, as it always has; with some, the same edges are picked here and handed
    to it as bevel weights."""
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments = width_m, 2
    skip = {i for i, s in enumerate(obj.material_slots) if s.name in skip_layers}
    if skip:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        weights = [1.0 if len(e.link_faces) == 2 and e.calc_face_angle() > BEVEL_ANGLE
                   and not any(f.material_index in skip for f in e.link_faces) else 0.0 for e in bm.edges]
        bm.free()
        attr = obj.data.attributes.get("bevel_weight_edge") or obj.data.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
        attr.data.foreach_set("value", weights)
        mod.limit_method = "WEIGHT"
    else:
        mod.limit_method, mod.angle_limit = "ANGLE", BEVEL_ANGLE
    select_only(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def select_only(obj):
    bpy.context.view_layer.update()   # drops objects removed since the last call
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def reset_scene(threads: int = 12):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"        # the server's GPU faults on volumes; CPU is the project default for look-dev
    s.render.threads_mode, s.render.threads = "FIXED", threads
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1.0
    return s


def unwrap_mask_uv(obj, skip_layers=()):
    """One unique UV set for the baked masks. Tiling surfaces are projected in object space and need no UVs.

    Faces of `skip_layers` (unlit interiors and the like) get no texels: their UVs stay at the origin."""
    select_only(obj)
    uv = obj.data.uv_layers.new(name=MASK_UV)
    obj.data.uv_layers.active = uv
    uv.active_render = True
    skip = {i for i, s in enumerate(obj.material_slots) if s.name in skip_layers}
    for poly in obj.data.polygons:
        poly.select = poly.material_index not in skip
        if not poly.select:   # a new UV layer starts every face on the full 0..1 square: it would bake over all
            for li in poly.loop_indices:
                uv.data[li].uv = (0.0, 0.0)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    # Every face gets its own rectangle, sized by its area. The meshes here are built from boxes and slabs, so
    # this is exact and fast (2 s for 27,000 faces).
    bpy.ops.uv.lightmap_pack(PREF_CONTEXT="SEL_FACES", PREF_PACK_IN_ONE=True, PREF_NEW_UVLAYER=False,
                             PREF_BOX_DIV=48, PREF_MARGIN_DIV=0.1)
    bpy.ops.object.mode_set(mode="OBJECT")


class Timer:
    """Prints how long each stage took, so a slow step is visible in the log."""

    def __init__(self):
        self._now, self._t = time.perf_counter, time.perf_counter()

    def lap(self, label: str):
        t = self._now()
        print(f"[time] {label}: {t - self._t:.1f} s", flush=True)
        self._t = t


def _pixels(img) -> np.ndarray:
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def _bake_material(kind: str, img):
    """A throwaway emission material whose brightness is the mask being baked."""
    m = bpy.data.materials.new(f"bake_{kind}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    def math_node(op, a, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    if kind == "edge":
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 8
        bevel.inputs["Radius"].default_value = 0.035
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        nt.links.new(bevel.outputs[0], dot.inputs[0])
        nt.links.new(geo.outputs["True Normal"], dot.inputs[1])
        value = math_node("MULTIPLY", math_node("SUBTRACT", 1.0, dot.outputs["Value"]), 6.0, clamp=True)
    else:  # grime: ground splash, rain streaks on walls, blotches on flat tops; object space, metres
        coord = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(coord.outputs["Object"], sep.inputs[0])
        nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["True Normal"], nsep.inputs[0])
        wall = math_node("SUBTRACT", 1.0, math_node("ABSOLUTE", nsep.outputs["Z"]), clamp=True)

        def noise(scale_xyz, scale, detail):
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = scale_xyz
            nt.links.new(coord.outputs["Object"], mp.inputs["Vector"])
            n = nt.nodes.new("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
            nt.links.new(mp.outputs[0], n.inputs["Vector"])
            return n.outputs["Fac"] if "Fac" in n.outputs else n.outputs[0]

        def ramp(v, lo, hi):   # smooth 0..1 between lo and hi
            n = nt.nodes.new("ShaderNodeMapRange")
            n.interpolation_type = "SMOOTHSTEP"
            n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
            nt.links.new(v, n.inputs["Value"])
            return n.outputs["Result"]
        fine = noise((6.0, 6.0, 0.18), 1.0, 4.0)
        streak = math_node("MULTIPLY", ramp(fine, 0.43, 0.63), wall)
        patch = ramp(noise((1.0, 1.0, 1.0), 0.35, 5.0), 0.42, 0.72)
        # Drips: how much of the sky straight above is blocked within 2 m (under sills, slabs, copings),
        # broken up by the same vertical noise so each ledge sheds its own runs.
        under = nt.nodes.new("ShaderNodeAmbientOcclusion")
        under.samples, under.only_local = 8, True
        under.inputs["Distance"].default_value = 2.0
        under.inputs["Normal"].default_value = (0.0, 0.0, 1.0)
        ledge = math_node("SUBTRACT", 1.0, under.outputs["AO"], clamp=True)
        drips = math_node("MULTIPLY", math_node("MULTIPLY", ledge, wall),
                          math_node("ADD", 0.45, math_node("MULTIPLY", ramp(fine, 0.35, 0.65), 0.9)), clamp=True)
        splash_h = nt.nodes.new("ShaderNodeMapRange")
        splash_h.inputs["From Min"].default_value, splash_h.inputs["From Max"].default_value = 1.6, 0.0
        nt.links.new(sep.outputs["Z"], splash_h.inputs["Value"])
        splash = math_node("MULTIPLY", splash_h.outputs["Result"], ramp(noise((1, 1, 1), 2.5, 6.0), 0.3, 0.7))
        value = math_node("MAXIMUM", math_node("MAXIMUM", math_node("MULTIPLY", streak, 0.9), splash),
                          math_node("MAXIMUM", math_node("MULTIPLY", patch, 0.65), drips), clamp=True)
    nt.links.new(value, emit.inputs["Color"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex
    return m


def bake_masks(obj, out_png: pathlib.Path, size: int = 2048, samples: int = 12) -> pathlib.Path:
    """Bakes AO, edge wear and grime on the mask UV and packs them into one RGB image (R, G, B in that order)."""
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.render.bake.margin = 6
    select_only(obj)
    originals = list(obj.data.materials)
    channels = []
    try:
        for kind in ("ao", "edge", "grime"):
            img = bpy.data.images.new(f"bake_{kind}", size, size, alpha=False, float_buffer=True)
            img.colorspace_settings.name = "Non-Color"
            mat = _bake_material(kind, img)
            for i in range(len(originals)):
                obj.data.materials[i] = mat
            bpy.ops.object.bake(type="AO" if kind == "ao" else "EMIT", use_clear=True)
            channels.append(_pixels(img)[:, :, 0].copy())
            bpy.data.images.remove(img)
            bpy.data.materials.remove(mat)
    finally:   # a failed bake must not leave the throwaway material on the object
        for i, m in enumerate(originals):
            obj.data.materials[i] = m
    packed = bpy.data.images.new("masks", size, size, alpha=False)
    packed.colorspace_settings.name = "Non-Color"
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, 0], rgba[:, :, 1], rgba[:, :, 2] = (np.clip(c, 0.0, 1.0) for c in channels)
    packed.pixels.foreach_set(rgba.ravel())
    out_png.parent.mkdir(parents=True, exist_ok=True)
    packed.filepath_raw, packed.file_format = str(out_png), "PNG"
    packed.save()
    return out_png


def layer_material(layer: Layer, mask_png: pathlib.Path | None, cc0_root: pathlib.Path):
    """Preview shader for one layer: projected CC0 set, tint, then dirt and edge wear from the baked masks."""
    m = bpy.data.materials.get(layer.name) or bpy.data.materials.new(layer.name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if layer.emit_dark:
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (0.004, 0.004, 0.005, 1.0)
        nt.links.new(e.outputs[0], out.inputs["Surface"])
        return m
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Metallic"].default_value = layer.metallic

    def mix_rgb(fac, a, b):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for key, v in (("Factor", fac), ("A", a), ("B", b)):
            sock = n.inputs[key] if key == "Factor" else [s for s in n.inputs if s.name == key and s.type == "RGBA"][0]
            if hasattr(v, "is_output"):
                nt.links.new(v, sock)
            elif key == "Factor":
                sock.default_value = v
            else:
                sock.default_value = (*v, 1.0)
        return [s for s in n.outputs if s.type == "RGBA"][0]

    def scalar(op, a, b, clamp=True):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if hasattr(v, "is_output"):
                nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    colour, rough = layer.tint, layer.roughness
    folder = cc0_root / layer.texture if layer.texture else None
    if folder is not None:
        coord = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / layer.size_m,) * 3
        nt.links.new(coord.outputs["Object"], mp.inputs["Vector"])

        def tex(suffix, data):
            files = sorted(folder.glob(f"*_{suffix}.jpg")) + sorted(folder.glob(f"*_{suffix}.png"))
            if not files:
                raise FileNotFoundError(f"{folder} has no *_{suffix} map")
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = bpy.data.images.load(str(files[0]), check_existing=True)
            n.projection, n.projection_blend = "BOX", 0.25
            if data:
                n.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mp.outputs[0], n.inputs["Vector"])
            return n.outputs["Color"]
        colour = mix_rgb(1.0, tex("Color", False), layer.tint)
        colour.node.blend_type = "MULTIPLY"
        rough = scalar("MULTIPLY", tex("Roughness", True), layer.roughness / 0.85)
        # Box projection has no tangents for a normal map; a bump from the height map keeps the relief.
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.6, 0.01
        nt.links.new(tex("Displacement", True), bump.inputs["Height"])
        nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    if mask_png is not None:
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = MASK_UV
        mk = nt.nodes.new("ShaderNodeTexImage")
        mk.image = bpy.data.images.load(str(mask_png), check_existing=True)
        mk.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs[0], mk.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(mk.outputs["Color"], sep.inputs[0])
        ao, edge, grime = sep.outputs[0], sep.outputs[1], sep.outputs[2]
        occluded = scalar("MULTIPLY", scalar("SUBTRACT", 1.0, ao), 2.0)
        dirt = scalar("MULTIPLY", scalar("ADD", occluded, grime), layer.dirt)
        wear = scalar("MULTIPLY", scalar("MULTIPLY", edge, scalar("SUBTRACT", 1.0, occluded)), layer.wear)
        colour = mix_rgb(wear, colour, layer.wear_rgb)
        colour = mix_rgb(dirt, colour, DIRT_RGB)
        rough = scalar("ADD", rough, scalar("MULTIPLY", dirt, 0.3))
    for key, v in (("Base Color", colour), ("Roughness", rough)):
        if hasattr(v, "is_output"):
            nt.links.new(v, bsdf.inputs[key])
        elif key == "Base Color":
            bsdf.inputs[key].default_value = (*v, 1.0)
        else:
            bsdf.inputs[key].default_value = v
    return m


def export(obj, layers: list[Layer], mask_png: pathlib.Path, out_dir: pathlib.Path, extra: dict | None = None):
    """GLB (geometry, slots, mask UV) + manifest.json. Unreal rebuilds the layers from the manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    select_only(obj)
    glb = out_dir / f"{obj.name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True,
                              export_materials="PLACEHOLDER", export_yup=True)
    used = [s.name for s in obj.material_slots]
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    manifest = {
        "asset": obj.name, "mesh": glb.name, "units": "metres, Z up in Blender (glTF Y up)",
        "triangles": tris, "size_m": [round(d, 3) for d in obj.dimensions],
        "mask": {"file": mask_png.name, "uv": 0, "r": "ambient occlusion, 1 = open",
                 "g": "edge wear, 1 = edge", "b": "grime and streaks, 1 = dirty"},
        "dirt_rgb_linear": DIRT_RGB,
        "layers": [dataclasses.asdict(l) for l in layers if l.name in used],
        "projection": "object-space box projection, one repeat per size_m metres",
    }
    manifest.update(extra or {})
    (out_dir / f"{obj.name}.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return glb


def setup_look(hdri: pathlib.Path, ground: Layer, cc0_root: pathlib.Path, strength: float = 1.0,
               ground_z: float = 0.0):
    """Overcast sky and a ground plane, so previews are judged in the mood the game uses. `ground_z` is the
    plane's level: below 0 for a prop that stands on the sunken road."""
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(hdri), check_existing=True)
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    b = MeshBuilder()
    b.box((-150.0, -150.0, ground_z - 0.5), (150.0, 150.0, ground_z), ground.name)
    plane = b.finish("ground")
    layer_material(ground, None, cc0_root)
    return plane


def render(path: pathlib.Path, eye, target, lens_mm: float = 50.0, res=(1280, 720), samples: int = 48):
    scene = bpy.context.scene
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam.data.lens, cam.data.clip_end = lens_mm, 2000.0
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    scene.view_settings.view_transform = "AgX"
    scene.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    return path
