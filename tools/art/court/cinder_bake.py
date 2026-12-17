"""Build and reimport two whole, single-slot truck wrecks for a cold aftermath."""

from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_damage import Batch
from combat_export import array_mesh
from court_fbx import write_fbx, save_json
from cinder_shape import (
    BASE,
    INPUTS,
    SLOT,
    UNIT,
    MANIFEST,
    LEVELS,
    sources,
    settle,
    paint,
    stipple,
    digest,
    validate,
)


def read(obj):
    obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    mesh.calc_loop_triangles()
    v = np.empty((len(mesh.vertices), 3), "f")
    mesh.vertices.foreach_get("co", v.ravel())
    t = np.empty((len(mesh.loop_triangles), 3), "i")
    mesh.loop_triangles.foreach_get("vertices", t.ravel())
    slots = np.empty(len(t), "i")
    mesh.loop_triangles.foreach_get("material_index", slots)
    m = np.array(obj.matrix_world)
    obj.to_mesh_clear()
    return v @ m[:3, :3].T + m[:3, 3], t, slots


def shell(path):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors="LINEAR", use_anim=False)
    (obj,) = bpy.context.selected_objects
    if not np.allclose(obj.matrix_world, np.eye(4), rtol=0, atol=0.0001):
        raise ValueError("Wrong pivot")
    return read(obj)


def residue():
    # Curled fragments of burnt cloth in the bed. Place their lower edges
    # into the real deck at 1.775 m before deforming all parts together.
    debris = Batch(916994)
    r = debris.r.uniform
    for i in range(102):
        x = r(-0.96, 0.96)
        if i % 3:
            x = np.sign(x) * r(0.65, 1.0)
        y = r(-0.31, 3.74)
        size = r(0.055, 0.25)
        tone = r(0.018, 0.061) if i % 6 else r(0.058, 0.108)
        debris.chip(
            (x, y, 1.776),
            (size * 1.54, size, 0.015 + size * 0.14),
            (tone, tone * 0.84, tone * 0.73),
            r(-3.14, 3.14),
            "panel",
        )
    v, t, c = debris.arrays()
    return settle(v), t, c


def parts(files):
    bpy.ops.wm.open_mainfile(
        filepath=str(files["wheels"]), load_ui=False, use_scripts=False
    )
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    for axle in range(1, 4):
        v, t, slot = read(sc.objects[f"Axle {axle}"])
        v = v[:, [1, 0, 2]] * [1, -1, 1]
        if set(slot) != {1, 2}:
            raise ValueError("Wheel materials")
        for kind, key in (("tyre", 1), ("hub", 2)):
            keep = t[slot == key]
            used, idx = np.unique(keep, return_inverse=True)
            p = v[used]
            yield kind, (settle(p), idx.reshape(-1, 3), paint(p, kind))
    v, t, s = shell(files["crushed"])
    # Drop the surviving pane slivers. Keep the hole left by the missing
    # door, mirror and mudguard. Never append the original intact shell.
    used, idx = np.unique(t[s != 3], return_inverse=True)
    p = v[used]
    yield "body", (settle(p), idx.reshape(-1, 3), paint(p, "body"))
    v, t, _ = shell(files["spent"])
    yield "hoops", (settle(v), t, paint(v, "hoops"))
    yield "scraps", residue()


def samples(points):
    tree = BVHTree.FromPolygons(
        points[0].tolist(), points[1].tolist(), all_triangles=True
    )
    return tree


# A fixed patch through the original door and side glass, in export metres.
def clear(tree):
    return tuple(
        tree.ray_cast((-2, y, z), (1, 0, 0), 1.03)[0] is None
        for y in np.linspace(-3.0, -2.68, 5)
        for z in np.linspace(1.82, 2.41, 5)
    )


def top(tree, x, y):
    hit = tree.ray_cast((x, y, 5), (0, 0, -1))[0]
    if hit is None:
        raise ValueError("Lost contact")
    return hit.z


def build(court, dest):
    from wreck_lod import load, depth
    from wreck_shape import VIEWS, cluster, compare

    files = sources(court)
    groups = list(parts(files))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    complete = array_mesh("CooledStudy", [v for _, v in groups], SLOT)
    xyz, tri, _ = read(complete)
    control = samples((xyz, tri))
    old, faces, _ = shell(files["old_mesh"])
    previous = sum(clear(samples((old, faces))))
    reference = clear(control)
    if reference != (False,) + (True,) * 24:
        raise ValueError(
            "Expected only the lower cab edge to block the control doorway"
        )
    if previous:
        raise ValueError("The earlier cab should cover the entire probe patch")
    # Seat the five cosmetic origins on surfaces in the new mesh. Use
    # identical coordinates between levels, including over the lower bed.
    sites = [
        [0, -1.09, 2.835],
        [-0.68, 1.09, 1.629],
        [-0.39, -1.3, 2.624],
        [0.34, 0.876, 1.654],
        [0, -2.36, 2.867],
    ]
    sockets = dict(fire=sites[0], smoke=sites[1], hatches=sites[2:])
    dest.mkdir()
    rows = {}
    for h, (suffix, step) in LEVELS.items():
        reduced = []
        for kind, values in groups:
            if kind == "hoops":
                reduced.append(values)
            elif kind == "scraps" and h == 150:
                continue
            elif kind == "scraps":
                reduced.append(values)
            elif kind == "body":
                reduced.append(
                    stipple(cluster(*values, step), 0.31 if h == 40 else 0.73)
                )
            else:
                reduced.append(cluster(*values, step))
        name = BASE + suffix
        mesh = array_mesh(name, reduced, SLOT)
        data = write_fbx(mesh, dest, unit=UNIT, state="burnt", attach_m=sockets)
        _, (points, faces, _) = load(dest / (name + ".fbx"), data)
        new = samples((points, faces))
        bounds = np.stack(
            [
                np.minimum(xyz.min(0), points.min(0)),
                np.maximum(xyz.max(0), points.max(0)),
            ]
        )
        views = {
            str(angle): compare(
                depth(control, bounds, h, angle), depth(new, bounds, h, angle)
            )
            for angle in VIEWS
        }
        gaps = [round(z - top(new, x, y), 5) for x, y, z in sites]
        profile = clear(new)
        if profile != reference:
            raise ValueError("Lost the original doorway profile")
        rows[str(h)] = dict(
            name=name,
            door_rays_clear=sum(profile),
            old_door_rays_clear=previous,
            gaps_m=gaps,
            sha256=data["sha256"],
            sidecar=digest(dest / (name + ".json")),
            triangles=data["triangles"],
            views=views,
        )
        print(
            "CINDERS",
            h,
            len(tri),
            data["triangles"],
            points.min(0),
            points.max(0),
            min(v["iou"] for v in views.values()),
            max(v["depth_p95_m"] for v in views.values()),
            flush=True,
        )
    doc = dict(
        unit=UNIT,
        presentation_only=True,
        sources=INPUTS,
        full_triangles=len(tri),
        width_px=1920,
        levels=rows,
    )
    validate(doc)
    save_json(dest / MANIFEST, doc)


if __name__ == "__main__":
    root, vehicles, lod, out = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.extend([str(Path(arg).resolve(strict=True)) for arg in (vehicles, lod)])
    build(Path(root).resolve(strict=True), Path(out).resolve())
