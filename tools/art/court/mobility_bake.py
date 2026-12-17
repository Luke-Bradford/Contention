"""Build the private per-state geometry for the junction, without touching the source scene."""

import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mobility import (
    CONTACT,
    SETTLE,
    FPS,
    GROUPS,
    KEPT,
    FALLEN,
    SOURCE,
    solve,
    evaluate,
    digest,
    through,
)
from junction_stage import LEAD


def ground(scene):
    deps = bpy.context.evaluated_depsgraph_get()
    street = scene.objects["SM_ValeStreet"]
    m = street.matrix_world.inverted() @ LEAD
    down = m.to_3x3() @ Vector((0, 0, -1))
    tree = BVHTree.FromObject(street, deps)
    inv = m.inverted()
    samples = np.zeros((501, 241))
    for i in range(samples.shape[0]):
        for j in range(samples.shape[1]):
            hit = tree.ray_cast(
                m @ Vector((i * 0.025 - 6, j * 0.025 - 6, 0.32)), down, 1.0
            )[0]
            samples[i, j] = (inv @ hit).z if hit is not None else -0.15

    def grade(x, y):
        i = np.rint((x + 6) * 40).astype(int)
        j = np.rint((y + 6) * 40).astype(int)
        if np.min(i) < 0 or np.max(i) >= 501 or np.min(j) < 0 or np.max(j) >= 241:
            raise ValueError("Fell outside surveyed apron")
        return samples[i, j]

    return grade


def release(ob):
    from armour_roll import link_path

    xyz = np.array([v.co[:] for v in ob.data.vertices]).reshape(94, 60, 3)
    xyz[:, :, [0, 2]] = link_path(xyz[:, :, [0, 2]])(through(CONTACT))
    return xyz


def build(court, dest):
    model = court / "Field/Motorpool/Yard/adc_mbt.blend"
    if digest(model) != SOURCE:
        raise ValueError("Different source")
    bpy.ops.wm.open_mainfile(
        filepath=str(court / "Organic/ValeOrganic.blend"),
        load_ui=False,
        use_scripts=False,
    )
    grade = ground(bpy.context.scene)
    bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False, use_scripts=False)
    ob = bpy.context.scene.objects["Linked tread"]
    rest = release(ob)
    paths = solve(rest, grade)
    report(rest, paths, grade)
    export(ob, rest, paths, dest)


def report(rest, paths, grade):
    for ids, (land, path) in zip(GROUPS, paths, strict=True):
        p = path[-1][0]
        print(
            "strip",
            ids,
            land,
            p.min(0),
            p.max(0),
            "final drift",
            np.max(abs(p - path[-2][0])),
            flush=True,
        )
        knots = np.array([row[0] for row in path])
        lengths = np.linalg.norm(np.diff(knots, axis=1), axis=2)
        print("spacing", lengths.min(), lengths.max(), flush=True)
    for f in range(CONTACT, SETTLE + 1):
        shape = evaluate(rest, paths, f)
        clear = (shape[:, :, 2] - grade(shape[:, :, 0], shape[:, :, 1])).min(axis=1)
        if clear.min() < -0.0001:
            raise ValueError("Ground penetration")
        if f == SETTLE:
            print("rest gaps", np.percentile(clear, [0, 50, 95, 100]), flush=True)
            if clear.max() > 0.025:
                raise ValueError("Floating link")
            if np.max(abs(shape - evaluate(rest, paths, f - 1))) > 0.008:
                raise ValueError("Motion at rest")
    for f in (CONTACT, CONTACT + 6, CONTACT + 16, CONTACT + 28, SETTLE):
        q = evaluate(rest, paths, f)
        print(
            f,
            q.min((0, 1)),
            q.max((0, 1)),
            np.min(q[:, :, 2] - grade(q[:, :, 0], q[:, :, 1])),
            flush=True,
        )


def export(ob, rest, paths, dest, *, variant="mobility"):
    if variant not in ("mobility", "aftermath"):
        raise ValueError("Unknown debris take")
    from mathutils import Matrix
    from armour_bake import ROT
    from armour_far import get_rgb
    from court_fbx import write_fbx, save_json

    dest.mkdir(parents=True, exist_ok=False)

    # The dropped strips share a final, stopped-vehicle pivot so the late
    # state needs no pose stream. Transforms below go from rest to frame.
    def affine(p, r):
        a = Matrix(r.tolist()).to_4x4()
        a.translation = Vector(p.tolist())
        return ROT @ a @ ROT.inverted()

    poses = []
    for i in range(SETTLE - CONTACT + 1):
        frame = []
        for _, path in paths:
            for p, r, last, rotation in zip(*path[i], *path[-1], strict=True):
                relative = affine(p, r) @ affine(last, rotation).inverted()
                frame.append(
                    [
                        round(x, 7)
                        for x in (*relative.translation, *relative.to_quaternion())
                    ]
                )
        poses.append(frame)
    stream = dest / "poses.json"
    import json

    stream.write_text(
        json.dumps(poses, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf8",
        newline="\n",
    )
    settled = evaluate(rest, paths, SETTLE)
    # The distant meshes retain the original closed centre block and pad, with
    # the outside details reserved for 40 m.
    sections = {}
    checks = {}
    material = bpy.data.materials.new("Shoes")
    for key, ids, xyz in (
        ("anchor", KEPT, rest[list(KEPT)]),
        ("strip", FALLEN, settled),
    ):
        for size in (60, 16):
            part = key + ("_far" if size == 16 else "")
            mesh = bpy.data.meshes.new(part)
            faces = []
            shades = []
            by_id = {shoe: i for i, shoe in enumerate(ids)}
            for poly in ob.data.polygons:
                shoe = poly.vertices[0] // 60
                if any(v // 60 != shoe for v in poly.vertices):
                    raise ValueError("Joined shoe")
                if shoe not in by_id or any(v % 60 >= size for v in poly.vertices):
                    continue
                faces.append(tuple(size * by_id[shoe] + v % 60 for v in poly.vertices))
                k = poly.vertices[0] % 60
                colour = (
                    (0.048, 0.041, 0.032)
                    if k < 8
                    else ((0.025, 0.022, 0.019) if k < 16 else (0.136, 0.107, 0.079))
                )
                shades.append(
                    np.array(colour) * (0.67 + 0.57 * ((shoe * 79) % 17) / 16)
                )
            points = xyz[:, :size].reshape(-1, 3)
            mesh.from_pydata(points, [], faces)
            mesh.materials.append(material)
            uv = mesh.uv_layers.new(name="Local")
            paint = mesh.color_attributes.new(
                name="Paint", type="FLOAT_COLOR", domain="CORNER"
            )
            mesh.color_attributes.active_color = paint
            for face, col in zip(mesh.polygons, shades, strict=True):
                for i in face.loop_indices:
                    uv.data[i].uv = points[mesh.loops[i].vertex_index, :2]
                    paint.data[i].color = (*col, 1)
            mesh.transform(ROT)
            mesh.update()
            piece = bpy.data.objects.new("SM_adc_mbt_" + variant + "_" + part, mesh)
            bpy.context.scene.collection.objects.link(piece)
            rec = write_fbx(piece, dest, unit="adc_mbt", part=part)
            sections[part] = dict(
                mesh=rec["sha256"],
                sidecar=digest(dest / (piece.name + ".json")),
                triangles=rec["triangles"],
                vertices=size * len(ids),
                links=len(ids),
            )
            checks[part] = (
                np.array([v.co[:] for v in mesh.vertices]),
                get_rgb(piece)[:, :3].copy(),
            )
    for key, (xyz, rgb) in checks.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(
            filepath=str(dest / ("SM_adc_mbt_" + variant + "_" + key + ".fbx")),
            import_colors="LINEAR",
            use_anim=False,
        )
        (part,) = bpy.context.scene.objects
        data = part.data
        data.calc_loop_triangles()
        coords = np.array([v.co[:] for v in data.vertices])
        if (
            data.materials.keys() != ["Shoes"]
            or not data.uv_layers
            or len(data.loop_triangles) != sections[key]["triangles"]
            or not np.allclose(part.matrix_world, np.eye(4), atol=1e-6)
            or not np.allclose(xyz, coords, atol=1e-5, rtol=0)
            or not np.allclose(get_rgb(part)[:, :3], rgb, rtol=0, atol=0.0001)
        ):
            raise ValueError(key)
        print(key, len(data.loop_triangles), flush=True)
    save_json(
        dest / (variant + "_kit.json"),
        dict(
            source=SOURCE,
            fps=FPS,
            start=CONTACT,
            end=SETTLE,
            pieces=sections,
            poses=digest(stream),
            contact_frames=[t for t, _ in paths],
            presentation_only=True,
        ),
    )


if __name__ == "__main__":
    court, support, dest = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.insert(0, str(Path(support).resolve()))
    build(Path(court).resolve(), Path(dest).resolve())
