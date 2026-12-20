"""Blender 5.3. Add rigid link and wheel bindings to the actual Run 13 intact mesh."""

from hashlib import sha256
import json
from math import cos, pi, sin
from pathlib import Path
import sys

import numpy as np

SOURCE = "a5bde8954b4f87060b8611d3db7e38fc1be97535f804c7bcb23a6b7117403d4b"


def rest(t):
    """Centre and tangent of an original shoe. Start under the idler."""
    r, front, rear = 0.526, 2.79, -2.98
    straight, arc = front - rear, r * pi
    d = t * 2 * (straight + arc)
    if d < arc:
        return front + r * sin(d / r), 0.577 - r * cos(d / r), d / r
    if d < arc + straight:
        return front - d + arc, 1.103, pi
    if d < 2 * arc + straight:
        a = (d - arc - straight) / r
        return rear - r * sin(a), 0.577 + r * cos(a), pi + a
    return rear + d - 2 * arc - straight, 0.051, 0.0


def shoes(triangles):
    # Classify whole faces. The pins and rubber inserts do not share vertices
    # with the link body, but all their face centres fall in the same cell.
    poses = np.array([rest(i / 77) for i in range(77)])
    delta = triangles.mean(axis=1)[:, None] - poses[:, :2]
    key = np.argmin((delta**2).sum(axis=2), axis=1)
    x, z, a = poses[key].T[:, :, None]
    u, v = triangles.transpose(2, 0, 1)
    c, s = np.cos(a), np.sin(a)
    f = (u - x) * c + (v - z) * s
    h = (v - z) * c - (u - x) * s
    if not (abs(f).max() < 0.093 and h.min() > -0.069 and h.max() < 0.106):
        raise ValueError("Link does not match the original path")
    # The exported rubber below the straight was clamped at +3 mm. Give
    # every moving link the same running face, including around both ends.
    h = np.where(h < -0.042, -0.048, h)
    return np.repeat(key + 1, 3), 0.956 * f.ravel(), h.ravel()


def bind(name, xyz):
    """Return three UV X components. FBX import can invert V."""
    x, y, z = xyz.T
    if name == "hull":
        # The original arm is a tube from a fixed inboard pin to the hub.
        # Only the outer end follows the new wheel centre.
        ids = np.zeros(len(x))
        weight = ids.copy()
        for k in range(2):
            sign = 2 * k - 1
            for j in range(7):
                start = np.array([-2.64 + j * 0.85 + 0.21, sign * 1.49 * 0.73, 0.73])
                line = np.array([-0.21, sign * 1.49 * 0.26, -0.27])
                t = (xyz - start) @ line / (line @ line)
                radial = np.linalg.norm(xyz - start - t[:, None] * line, axis=1)
                ends = (abs(t - np.rint(t)) < 0.0001) & (t > -0.001) & (t < 1.001)
                hit = ends & ((abs(radial - 0.087) < 0.0001) | (radial < 0.0001))
                hit = np.repeat(hit.reshape(-1, 3).all(axis=1), 3)
                if not hit.any():
                    raise ValueError("Missing arm")
                ids[hit] = 173 + k * 7 + j
                weight[hit] = np.rint(t[hit])
        return ids, weight, np.zeros(len(x))
    base = 86 if y.mean() > 0 else 0
    if name.startswith("track_"):
        key, a, b = shoes(xyz[:, (0, 2)].reshape(-1, 3, 2))
        if len(set(key)) != 77:
            raise ValueError("Missing shoe")
        return key + base, a, b
    if name.startswith("roadwheel_"):
        j = int(name[-1]) - 1
        px, pz, scale = -2.64 + 0.85 * j, 0.52036, 0.355 / (0.45236 * 1.015)
    elif name.startswith("drive_"):
        j, px, pz, scale = 7, -2.98, 0.577, 0.305 / 0.513
    elif name.startswith("idler_"):
        j, px, pz, scale = 8, 2.79, 0.577, 0.284 / 0.470
    else:
        raise ValueError(name)
    return np.full(len(x), base + 78 + j), (x - px) * scale, (z - pz) * scale


def export(source, out):
    import bpy

    if out.exists() or sha256(source.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("Need the original intact GLB and a fresh output directory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    for material in bpy.data.materials:
        material.use_nodes = False
    objects = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
    names = sorted(set(objects) - {"turret", "weapon"})
    bpy.ops.object.select_all(action="DESELECT")
    keys = np.zeros(187, dtype=int)
    for name in names:
        ob = objects[name]
        world = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = world
        ob.select_set(True)
        mesh = ob.data
        points = np.array([tuple(ob.matrix_world @ v.co) for v in mesh.vertices])
        xyz = points[[l.vertex_index for l in mesh.loops]]
        if len(mesh.polygons) * 3 != len(xyz) or len(mesh.uv_layers) != 1:
            raise ValueError(name)
        index, u, v = bind(name, xyz)
        keys += np.bincount(index.astype(int), minlength=len(keys))
        for tag, vec in zip(("RideKey", "Along", "Height"), (index, u, v), strict=True):
            layer = mesh.uv_layers.new(name=tag)
            pairs = np.column_stack((vec, np.zeros(len(vec)))).astype("f")
            layer.data.foreach_set("uv", pairs.ravel())
    if np.any(keys == 0):
        raise ValueError("Incomplete binding")
    bpy.context.view_layer.objects.active = objects["hull"]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    out.mkdir()
    dest = out / "SM_RideHull.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(dest),
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        colors_type="SRGB",
        mesh_smooth_type="OFF",
        bake_anim=False,
    )
    record = dict(
        source=SOURCE,
        file=dest.name,
        sha256=sha256(dest.read_bytes()).hexdigest(),
        triangles=(keys // 3).tolist(),
    )
    (out / "ride.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n")
    print("RIDE", int(keys.sum() // 3), record["sha256"])


def reopen(folder, output):
    """Read back the FBX as imported. Retain the body and drive binding per face corner for the clearance check."""
    import bpy

    if output.exists():
        raise FileExistsError(output)
    record = json.loads((folder / "ride.json").read_bytes())
    model = folder / "SM_RideHull.fbx"
    if record["source"] != SOURCE or sha256(model.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError("Unexpected hull")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(model))
    (actor,) = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    mesh = actor.data
    pts = np.asarray([tuple(actor.matrix_world @ v.co) for v in mesh.vertices])
    corners = pts[[l.vertex_index for l in mesh.loops]].reshape(-1, 3, 3)
    key, a, b = [np.array([e.uv.x for e in layer.data]).reshape(-1, 3) for layer in list(mesh.uv_layers)[1:]]
    ids = key[:, 0].astype(int)
    if (
        not np.all(key == ids[:, None])
        or np.bincount(ids).tolist() != record["triangles"]
        or len(mesh.color_attributes) != 1
    ):
        raise ValueError("Lost binding or paint")
    with output.open("xb") as stream:
        np.savez(stream, x=corners, k=ids, a=a, b=b)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    if args[0] == "--reopen":
        reopen(Path(args[1]), Path(args[2]))
    else:
        export(*(Path(s) for s in args))
