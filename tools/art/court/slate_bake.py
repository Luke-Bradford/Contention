"""Build two west_6 roof swaps. Blender only, using the original plot pivot."""

import sys
from pathlib import Path
from math import cos, sin
from random import Random
import json

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slate_plan import (
    DX,
    DY,
    RIDGE,
    END,
    RUNS,
    STATES,
    distance,
    limits,
    level,
    atlas,
    coordinates,
)
from combat_atlas import png
from street_damage import (
    Chips,
    BOARD,
    BRICK,
    STONE,
    BAY,
    ROOF,
    PARENT,
    PARENT_SHA,
    WASH_SHA,
    interior,
    cut,
    original,
)
from court_fbx import write_fbx, save_json
from house_cut import WINDOW, edges, torn_lining
from street_verify import sha, verify

PITCH = 0.513
CLAY = (0.075, 0.045, 0.034)
ZINC = (0.081, 0.085, 0.079)


def strip(mesh, predicate):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        lost = [p for p in bm.faces if predicate(p)]
        if not lost:
            raise ValueError("No faces selected")
        bmesh.ops.delete(bm, geom=lost, context="FACES")
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()


def facing(f):
    x, y, z = f.calc_center_median()
    # Remove only the pitch and its boarded soffit. Gable, gutters and
    # the western pitch remain part of the surveyed shell.
    return x > 3.335 and z > 5.53 and f.material_index in (1, 3)


def timber(c, p, q, width, depth, rgb):
    """A snapped timber with a lighter torn end, running from p to q."""
    a, b = Vector(p), Vector(q)
    basis = (b - a).to_track_quat("X", "Z").to_matrix()
    first = len(c.vertices)
    for i, point in enumerate((a, b)):
        for sy, sz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            c.point(
                point
                + basis
                @ Vector(
                    (i * c.rng.uniform(-0.11, 0.066), sy * width / 2, sz * depth / 2)
                )
            )
    for face in [
        (3, 2, 1, 0),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]:
        c.face(
            tuple(first + i for i in face),
            rgb,
            1.59 if face[0] == 4 else c.rng.uniform(0.54, 1.04),
        )


def tile_field(second, whole=False, collect=None):
    c = Chips(446)
    for i in range(len(RUNS)):
        x = RIDGE + (i + 0.5) * DX
        lo, hi = limits(i, second)
        for j in range(54):
            n = distance(i, j, second)
            if collect is not None:
                if n >= 0 or (second and distance(i, j, False) < 0):
                    continue
                c = collect(i, j)
            if whole or collect is not None:
                n = 4
            if n < 0:
                continue
            rng = Random(3024 + 54 * i + j)
            r = rng.uniform
            y = END + (j + 0.5) * DY
            # Work from a separate stream per tile. Loss of a bay cannot
            # rearrange, rotate or recolour the surviving distant tiles.
            c.rng = rng
            edge = max(0, 1 - n * 0.33)
            tip = edge**2 * r(-0.073, 0.36)
            slip = max(0, tip) * 0.42
            z = level(x, y) + 0.02 - slip * 0.62 + edge * r(-0.063, 0.052)
            albedo = 0.73 + 0.17 * sin(1.33 * y + 0.6 * x) + r(-0.08, 0.14)
            colour = tuple(k * albedo for k in CLAY)
            c.block(
                (x + slip, y + r(-0.022, 0.022) * edge, z),
                (0.365, DY * 1.003, 0.054),
                colour,
                (
                    r(-0.26, 0.26) * edge**3,
                    PITCH - 0.092 + tip,
                    r(-0.31, 0.31) * edge**3,
                ),
                0.014,
            )
            if n == 0:
                # Fresh fragments expose lighter clay along surviving strips.
                for _ in range(rng.randint(1, 4)):
                    side = 1 if j < lo else -1
                    c.block(
                        (x + r(-0.105, 0.106), y + side * r(0.02, 0.14), z + 0.031),
                        (r(0.063, 0.119), 0.102, 0.058),
                        rng.choice([BRICK, CLAY, STONE]),
                        (r(-0.61, 0.61), PITCH + r(-0.31, 0.54), r(-0.43, 0.43)),
                        0.15,
                    )
        if collect is not None:
            continue
        # Slumped timber decking keeps the intact surface continuous after
        # mesh reduction, even if individual overlaps disappear.
        for start, stop in [(0, 54)] if whole else [(0, lo), (hi, 54)]:
            for j in range(start, stop, 4):
                y0 = END + j * DY
                y1 = END + min(j + 4, stop) * DY
                ids = []
                for x0, y in [
                    (x - DX * 0.5, y0),
                    (x + DX * 0.5, y0),
                    (x + DX * 0.5, y1),
                    (x - DX * 0.5, y1),
                ]:
                    ids.append(c.point((x0, y, level(x0, y) - 0.049)))
                c.face(tuple(ids), (0.027, 0.019, 0.013))
        if whole:
            continue
        # One broken batten on either side. Laths are embedded in the
        # surviving tile field rather than spanning the central void.
        for left, right, sign in [(0, lo, 1), (hi, 54, -1)]:
            y = END + DY * (right if sign == 1 else left)
            r = Random(443 + i * 2 + sign // 2).uniform
            span = r(0.14, 1.24)
            a = y - 0.74 * sign
            b = y + span * sign
            timber(
                c,
                (x, a, level(x, a) - 0.057),
                (x + r(-0.12, 0.12), b, level(x, b) - span * r(0.21, 0.62)),
                0.056,
                0.061,
                BOARD,
            )

    if collect is not None:
        return
    # Dark ridge caps break up the old straight line. In both states the
    # damaged stretch loses caps and exposes the lighter roof beneath.
    for j in range(31):
        if not whole and j in (8, 9, 11, 12):
            continue
        c.rng = Random(487 + j)
        y = END + (j + 0.5) * 12.68 / 31
        for side in (-1, 1):
            c.block(
                (RIDGE + side * 0.067, y, level(RIDGE, y) + 0.057),
                (0.196, 0.415, 0.073),
                CLAY,
                (0, PITCH * side, 0),
                0.02,
            )
    if whole:
        return c.make("Unbroken tiles")
    c.rng = Random(471)
    r = c.rng.uniform
    for j in range(18):
        y = END + (j + 0.5) * DY * 3
        stop = next(
            (i for i in range(len(RUNS)) if distance(i, 3 * j + 1, second) < 0),
            len(RUNS),
        )
        if stop == len(RUNS):
            end = 8.62
            sink = 0
        else:
            end = min(8.43, RIDGE + DX * stop + r(0.31, 2.61))
            sink = r(0.13, 1.02)
        top = (RIDGE - 0.02, y, level(RIDGE, y) - 0.111)
        bottom = (end, y + sink * r(-0.21, 0.21), level(end, y) - 0.128 - sink)
        timber(c, top, bottom, 0.142, 0.212, BOARD)
        if sink:
            for _ in range(4):
                delta = Vector((r(0.107, 0.51), r(-0.08, 0.09), r(-0.68, -0.11)))
                timber(
                    c,
                    Vector(bottom) - delta * 0.41,
                    Vector(bottom) + delta,
                    0.04,
                    0.052,
                    BOARD,
                )
    # One hanging section of the roof, still attached on the right.
    # Leave open sky between the rafters. Carry the gutter down with it.
    for j in range(3):
        y = 0.68 + j * 0.37
        timber(
            c,
            (5.54, y, level(5.54, y) - 0.13),
            (8.46, y - 0.63, 4.72 + 0.19 * j),
            0.127,
            0.199,
            BOARD,
        )
    for j in range(7):
        k = j / 6
        x = 8.75 - 0.18 * k
        y = 1.51 - 2.44 * k
        z = 5.81 - 1.27 * k * k
        c.block((x, y, z), (0.19, 0.53, 0.079), ZINC, (0.92 * k, 0.08, -0.062), 0.025)
    return c.make("Slipped roof")


def lining(second):
    c = Chips(845)
    r = c.rng.uniform
    for j in range(12):
        y = -5.83 + 0.64 * j
        end = r(4.3, 7.2)
        timber(
            c,
            (3.22, y, 5.68),
            (end, y + r(-0.22, 0.22), 5.51 - r(0.0, 1.49)),
            0.126,
            0.174,
            BOARD,
        )
    # In the room, overlapping broken boards and heaps of fallen tiles.
    for j in range(236):
        x, y = r(3.46, 7.97), r(-5.88, 1.78)
        z = r(3.18, 3.56) + 0.32 * cos(0.85 * x + y)
        c.block(
            (x, y, z),
            (r(0.19, 0.41), r(0.09, 0.33), 0.114),
            c.rng.choice((CLAY, STONE, BRICK, BOARD)),
            (r(-1, 1), r(-1, 1), r(-3, 3)),
            0.15,
        )
    for j in range(6):
        timber(
            c,
            (r(3.55, 6.23), r(-5.5, 1.5), 3.3),
            (r(7.46, 8.28), r(-4, 1.1), r(3.55, 4.69)),
            0.16,
            0.19,
            BOARD,
        )
    # Irregular plaster breaks at the exposed brick. Keep the original
    # lower storey, surviving corner pier and window to the right intact.
    for sign in (-1, 1):
        y = (-6.39 if second else -4.54) if sign < 0 else -0.51
        for j in range(17):
            z = 3.56 + j * 0.128
            d = max(0, 4.1 - z) * 0.76
            c.block(
                (8.295, y + sign * (r(-0.08, 0.11) - d), z),
                (0.135, r(0.19, 0.44), r(0.11, 0.19)),
                c.rng.choice((BRICK, STONE, STONE)),
                (r(-0.11, 0.15), r(-0.42, 0.31), r(-0.21, 0.12)),
            )
    return c.make("Fallen roof")


def wear_uv(mesh):
    size = [f.loop_total for f in mesh.polygons]
    centres = np.repeat([f.center[:] for f in mesh.polygons], size, axis=0)
    normals = np.repeat([f.normal[:] for f in mesh.polygons], size, axis=0)
    points = np.array([mesh.vertices[k.vertex_index].co[:] for k in mesh.loops])
    uv = coordinates(centres, points, normals)
    mesh.uv_layers.new(name="RoomWear").data.foreach_set("uv", uv.astype("f").ravel())
    mesh.uv_layers.active_index = 0
    mesh.update()


def assemble(root, stage):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = original(root)
    strip(ob.data, facing)
    if stage:
        cut(ob.data, BAY)
    if stage < 2:
        parts = [tile_field(False, True)]
        if stage:
            parts.append(interior(False))
    else:
        parts = open_room(ob, stage == 3)
    bpy.ops.object.select_all(action="DESELECT")
    for part in [ob, *parts]:
        part.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    wear_uv(ob.data)
    return ob


def open_room(ob, second):
    cut(ob.data, ROOF)
    inside = interior(True)
    # The old study used a ring of orange chips as its roof. Retain the
    # broken brickwork and inner room below, replace its loft as a unit.
    p = np.array([v.co[:] for v in inside.data.vertices]).reshape(-1, 8, 3)
    high = p.mean(axis=1)[:, 2] > 5.57
    strip(inside.data, lambda f: high[f.verts[0].index // 8])
    parts = [inside]
    if second:
        cut(ob.data, WINDOW)
        cut(inside.data, WINDOW)
        parts.append(edges(False))
    parts.extend([tile_field(second), torn_lining(), lining(second)])
    return parts


def inspect(folder, spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = spec["name"]
    src = folder / (name + ".fbx")
    if sha(src) != spec["sha256"]:
        raise ValueError(name)
    bpy.ops.wm.fbx_import(filepath=str(src), import_colors="LINEAR", use_anim=False)
    (ob,) = bpy.context.selected_objects
    m = ob.data
    m.calc_loop_triangles()
    if (
        not np.allclose(ob.matrix_world, np.eye(4), atol=1e-5)
        or m.materials.keys() != spec["slots"]
        or len(m.loop_triangles) != spec["triangles"]
        or len(m.materials) != 10
        or m.uv_layers.keys() != ["UVMap", "UVMap.001", "ValeWash", "RoomWear"]
        or m.color_attributes["Color"].domain != "CORNER"
    ):
        raise ValueError("Reimport " + name)
    for layer in list(m.uv_layers)[2:]:
        uv = np.empty((len(m.loops), 2), "f")
        layer.data.foreach_get("uv", uv.ravel())
        if not np.isfinite(uv).all() or np.ptp(uv, axis=0).min() < 0.45:
            raise ValueError("Lost coordinates " + name)
    stage = STATES.index(spec["state"])
    for p, d, limit, expected in [
        ((9, -2.56, 4.29), (-1, 0, 0), 1.4, stage == 0),
        ((9, -5.42, 4.31), (-1, 0, 0), 1.4, stage != 3),
        ((9, 2.1, 3.51), (-1, 0, 0), 1.4, True),
        ((9, -5.49, 1.56), (-1, 0, 0), 1.4, True),
        ((6.05, -2.75, 10), (0, 0, -1), 3.01, stage < 2),
        ((5.6, 3.71, 10), (0, 0, -1), 3.2, True),
    ]:
        if ob.ray_cast(p, d, distance=limit)[0] != expected:
            raise ValueError((name, p))
    samples = misses = 0
    for i in range(len(RUNS)):
        for j in range(54):
            if stage >= 2 and distance(i, j, stage == 3) < 2:
                continue
            x = RIDGE + (i + 0.5) * DX
            y = END + (j + 0.5) * DY
            samples += 1
            if not ob.ray_cast(
                (x, y, 10), (0, 0, -1), distance=10 - level(x, y) + 0.23
            )[0]:
                misses += 1
    print(name, samples, "probes", misses, "misses", flush=True)
    if misses:
        raise ValueError("Unsealed roof")
    return ob


def bake(root, dest):
    verify(root / "StreetDamage")
    weather = json.loads((root / "Intact" / (PARENT + ".json")).read_bytes())["weather"]
    if weather["sha256"] != WASH_SHA or weather["uv"] != 2:
        raise ValueError("Wrong weather record")
    dest.mkdir()
    records = []
    for stage, state in enumerate(STATES):
        ob = assemble(root, stage)
        ob.name = PARENT + "_" + state
        mask = dest / ("T_west_6_" + STATES[3 if stage == 3 else 2] + ".png")
        if stage in (0, 3):
            rgba = np.full((512, 512, 4), 255, np.uint8)
            rgba[:, :, :3] = atlas(stage == 3)
            png(mask, rgba)
        meta = dict(
            parent=PARENT_SHA,
            plot="west_6",
            weather=weather,
            state=state,
            wear_uv=3,
            mask=mask.name,
            mask_sha256=sha(mask),
        )
        rec = write_fbx(ob, dest, **meta)
        records.append(rec)
        ob = inspect(dest, rec)
        mod = ob.modifiers.new("Far", "DECIMATE")
        mod.ratio = 0.252
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
        ob.data.validate()
        ob.data.update()
        ob.name += "_Far"
        far = write_fbx(ob, dest, **meta, near=rec["sha256"])
        inspect(dest, far)
        records.append(far)
        print(state, rec["triangles"], far["triangles"], flush=True)
    save_json(dest / "slate_kit.json", dict(presentation_only=True, meshes=records))


if __name__ == "__main__":
    source, target = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(source).resolve(strict=True), Path(target).resolve())
