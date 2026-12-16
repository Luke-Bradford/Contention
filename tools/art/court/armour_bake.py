"""Build private lower-body inserts and bake their grounded motion once in Blender."""

from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armour_motion import (
    COUNT,
    FPS,
    PAINT,
    RELEASE,
    SOURCE,
    digest,
    partition,
    travel,
    validate_motion,
)
from bodywork_bake import ROT, encode, rigid, separate, throw
from court_fbx import save_json, write_fbx

SHELL = "Fixed | Lower hull"
KINDS = (
    "DustPaint",
    "Weathered",
    "Steel",
    "Rubber",
    "Canvas",
    "Rim",
    "Trim",
    "Glazing",
    "Garnet",
    "Glass",
    "Line",
    "NetA",
    "NetB",
    "NetC",
    "NetD",
)
# Art-directed motion in the same frame as the moving vehicle at release.
LIFTS = dict(
    rear=((1.5, -3.0, 0.7), (-5.7, -0.92, 0.9)),
    middle=((2.2, -4.5, 1.56), (-4.0, 2.0, 2.8)),
    forward=((5.1, -3.22, 1.25), (6.9, -2.04, -3.0)),
    lid=((1.46, -2.25, 2.63), (-4.7, 0.62, 2.5)),
)


def flaking(source):
    # Follow the authored exterior in 3D. The pale centre never floats over an edge.
    rng = Random(916)
    tree = BVHTree.FromObject(source, bpy.context.evaluated_depsgraph_get())
    data = []
    paints = []
    for mat in ((0.053, 0.036, 0.022), (0.42, 0.405, 0.37), (0.229, 0.114, 0.065)):
        paint = bpy.data.materials.new("Abraded")
        paint.use_nodes = True
        node = paint.node_tree.nodes.get("Principled BSDF")
        node.inputs["Base Color"].default_value = (*mat, 1)
        node.inputs["Metallic"].default_value = 0.41
        node.inputs["Roughness"].default_value = 0.42
        paints.append(paint)
    for number, (x, z) in enumerate(PAINT):
        verts = []
        faces = []
        slots = []

        def surface(u, v, depth):
            point, _, _, _ = tree.ray_cast(
                Vector((u, -2.3, v)), Vector((0, 1, 0)), 0.55
            )
            if point is None:
                raise ValueError("Scrape missed panel")
            return point + Vector((0, -depth, 0))

        centre = surface(x, z, 0.012)
        scale = (0.93, 1.21, 0.64)[number]
        slope = (0.18, -0.09, 0.39)[number]
        for i in range(24):
            centre_x = x + rng.uniform(-0.106, 0.049) * scale
            half = rng.uniform(0.011, 0.113) * scale
            gap = rng.gauss(0, 0.018) * scale
            width = (0.004 if i > 12 else 0.014) * rng.uniform(0.31, 1.54) * scale
            for j in range(8):
                u = centre_x + half * (j / 3.5 - 1)
                v = z + gap - (u - x) * slope + rng.uniform(-0.006, 0.006)
                d = width * rng.uniform(0.5, 1.4) * (1 if j not in (0, 7) else 0.075)
                start = len(verts)
                for side in (-1, 1):
                    verts.append(surface(u, v + side * d, 0.0018 + i * 0.00022))
                if j:
                    faces.append((start - 2, start, start + 1, start - 1))
                    slots.append(0 if i <= 12 else (1 if i % 4 else 2))
        geo = bpy.data.meshes.new("Abrasion")
        geo.from_pydata(verts, [], faces)
        for paint in paints:
            geo.materials.append(paint)
        layer = geo.uv_layers.new(name="Surface")
        for face, slot in zip(geo.polygons, slots, strict=True):
            face.material_index = slot
            for loop in face.loop_indices:
                p = geo.vertices[geo.loops[loop].vertex_index].co
                layer.data[loop].uv = (p.x, p.z)
        geo.update()
        part = bpy.data.objects.new("Scuff" + str(number), geo)
        bpy.context.scene.collection.objects.link(part)
        data.append((part, centre))
    return data


def split(sc):
    source = sc.objects[SHELL]
    if (
        not np.allclose(source.matrix_world, np.eye(4))
        or len(source.data.polygons) != 10780
    ):
        raise ValueError(SHELL)
    marks = flaking(source)
    groups = partition(len(source.data.polygons))
    parts = {key: separate(source, key, ids) for key, ids in groups.items()}
    source.hide_render = True
    for part in parts.values():
        bevel = part.modifiers.new("Soft edges", "BEVEL")
        bevel.width = 0.006
        bevel.segments = 1
        bevel.limit_method = "ANGLE"
    bpy.context.view_layer.update()
    return parts, marks


def simulate(sc, parts):
    sc.frame_start = 0
    sc.frame_end = COUNT - 1
    sc.render.fps = FPS
    sc.render.fps_base = 1.0
    sc.frame_set(0)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.125))
    floor = bpy.context.object
    floor.scale = (60, 60, 0.25)
    rigid(floor, 0)
    world = sc.rigidbody_world
    world.point_cache.frame_start = 0
    world.point_cache.frame_end = COUNT - 1
    world.substeps_per_frame = 48
    world.solver_iterations = 28
    tracks = {k: [] for k in RELEASE}
    for k, start in RELEASE.items():
        part = parts[k]
        part.location.x += travel(start)
        velocity, spin = LIFTS[k]
        throw(part, start, velocity, spin, 18 if k != "lid" else 6)
        part.rigid_body.collision_margin = 0.006
    for f in range(COUNT):
        sc.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        for k, start in RELEASE.items():
            if f < start:
                continue
            mat = parts[k].evaluated_get(graph).matrix_world.copy()
            clearance = min((mat @ v.co).z for v in parts[k].data.vertices)
            if clearance < -0.02:
                raise ValueError((k, f, clearance))
            mat.translation.z -= min(0.0, clearance)
            tracks[k].append(encode(mat))
    bpy.ops.rigidbody.world_remove()
    for k, rows in tracks.items():
        parts[k].animation_data_clear()
        if max(np.linalg.norm(np.subtract(rows[-1], v)) for v in rows[-12:]) > 0.01:
            raise ValueError("Extend playback for " + k)
        rows[-12:] = [rows[-1]] * 12
    return tracks


def export(court, folder):
    path = court / "Field/Motorpool/Yard/adc_mbt.blend"
    if digest(path) != SOURCE:
        raise ValueError("Remap bodywork for changed model")
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    parts, marks = split(sc)
    bind = {k: encode(ob.matrix_world) for k, ob in parts.items()}
    contact = [list(ROT @ p) for ob, p in marks] + [
        list(ROT @ Vector(p)) for p in ((0.48, -1.908, 1.36), (1.53, -1.93, 1.27))
    ]
    tracks = simulate(sc, parts)
    # One combined overlay once the burst ends at tactical height.
    bpy.ops.object.select_all(action="DESELECT")
    for ob, _ in marks:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = marks[0][0]
    bpy.ops.object.join()
    parts["scrape"] = marks[0][0]
    bind["scrape"] = encode(Matrix.Identity(4))
    folder.mkdir(parents=True, exist_ok=False)
    records = {}
    for key, ob in parts.items():
        ob.modifiers.clear()
        ob.matrix_world = Matrix.Identity(4)
        mesh = ob.data
        mesh.transform(ROT)
        slots = ("Primer", "Bare", "Oxide") if key == "scrape" else KINDS
        ids = sorted({p.material_index for p in mesh.polygons})
        indices = [ids.index(p.material_index) for p in mesh.polygons]
        mesh.materials.clear()
        for i in ids:
            mesh.materials.append(
                bpy.data.materials.get(slots[i]) or bpy.data.materials.new(slots[i])
            )
        for face, idx in zip(mesh.polygons, indices, strict=True):
            face.material_index = idx
        mesh.update()
        ob.name = "SM_adc_mbt_cladding_" + key
        rec = write_fbx(ob, folder, unit="adc_mbt", part=key)
        records[key] = dict(
            mesh=ob.name,
            bind=bind[key],
            triangles=rec["triangles"],
            slots=rec["slots"],
            sha256=rec["sha256"],
            meta=digest(folder / (ob.name + ".json")),
        )
    loose = {}
    for key, item in records.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fbx = folder / (item["mesh"] + ".fbx")
        bpy.ops.wm.fbx_import(filepath=str(fbx), import_colors="LINEAR", use_anim=False)
        (ob,) = bpy.context.scene.objects
        if (
            not np.allclose(ob.matrix_world, np.eye(4), atol=1e-5)
            or ob.data.materials.keys() != item["slots"]
            or not ob.data.uv_layers
        ):
            raise ValueError("Reimport transform or materials " + key)
        ob.data.calc_loop_triangles()
        if len(ob.data.loop_triangles) != item["triangles"]:
            raise ValueError(key)
        if key in tracks:
            heights = []
            for x, y, z, qx, qy, qz, qw in tracks[key]:
                normal = Quaternion((qw, qx, qy, qz)).to_matrix()[2]
                heights.append(z + min(normal.dot(v.co) for v in ob.data.vertices))
            if min(heights) < -0.001 or heights[-1] > 0.012:
                raise ValueError((key, min(heights), heights[-1]))
            start = RELEASE[key]
            land = start + next(i for i, h in enumerate(heights) if h <= 0.012)
            print(key, "land", land, "held at", tracks[key][-1][:3])
            loose[key] = dict(release=start, land=land, poses=tracks[key])
    motion = dict(
        presentation_only=True,
        fps=FPS,
        first_frame=0,
        count=COUNT,
        loose=loose,
        body=[[0, round(-travel(i), 6), 0, 0, 0, 0, 1] for i in range(COUNT)],
    )
    validate_motion(motion, records)
    save_json(folder / "motion.json", motion)
    save_json(
        folder / "armour_parts.json",
        dict(
            unit="adc_mbt",
            source=SOURCE,
            front="-Y",
            units="metres",
            presentation_only=True,
            parts=records,
            contacts=contact,
            motion=digest(folder / "motion.json"),
        ),
    )


if __name__ == "__main__":
    court, dest = sys.argv[sys.argv.index("--") + 1 :]
    export(Path(court).resolve(), Path(dest).resolve())
