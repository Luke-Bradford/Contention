"""Make static rubble and reduced variants, then test all meshes by reimport."""

import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from court_fbx import save_json, write_fbx  # noqa: E402
from street_damage import digest, PARENT_SHA, WASH_SHA, scar  # noqa: E402
from street_stage import fragments  # noqa: E402
from street_timing import FRAMES, HOLD  # noqa: E402

ORIGIN = Vector((481.666667, 577, 11.8109))


def load(folder, spec):
    path = folder / (spec["name"] + ".fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if digest(path) != spec["sha256"]:
        raise ValueError(path)
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors="LINEAR", use_anim=False)
    (ob,) = bpy.context.scene.objects
    m = ob.data
    m.calc_loop_triangles()
    if (
        ob.name != spec["name"]
        or not np.allclose(ob.matrix_world, np.eye(4), atol=0.00001)
        or len(m.loop_triangles) != spec["triangles"]
        or m.materials.keys() != spec["slots"]
        or not np.allclose(
            [np.min(ob.bound_box, 0), np.max(ob.bound_box, 0)],
            spec["bounds"],
            atol=0.0001,
        )
    ):
        raise ValueError("Unexpected topology or transform " + str(path))
    col = m.color_attributes["Color"]
    values = np.empty(4 * len(col.data), dtype="f")
    col.data.foreach_get("color", values)
    if not np.isfinite(values).all() or np.ptp(values.reshape(-1, 4)[:, :3]) < 0.04:
        raise ValueError("Missing colour " + str(path))
    if "weather" in spec:
        if (
            spec["parent"] != PARENT_SHA
            or spec["weather"]["sha256"] != WASH_SHA
            or m.uv_layers.keys() != ["UVMap", "UVMap.001", "ValeWash"]
        ):
            raise ValueError("Wrong parent, atlas or UV set")
        wash = np.empty(len(m.loops) * 2, dtype="f")
        m.uv_layers[2].data.foreach_get("uv", wash)
        if not np.isfinite(wash).all() or np.ptp(wash) < 0.45:
            raise ValueError("Lost wash coordinates")
        # Wall and roof must really have holes. A projection through the
        # middle also hits the far side, so limit the length to the near side.
        for p, d, dist, expected in [
            ((9, -2.56, 4.29), (-1, 0, 0), 1.4, False),
            ((9, 2.1, 3.51), (-1, 0, 0), 1.4, True),
            ((6.05, -2.75, 10), (0, 0, -1), 3.01, "OpenBay" in spec["name"]),
            ((5.6, 3.71, 10), (0, 0, -1), 3.2, True),
        ]:
            if ob.ray_cast(p, d, distance=dist)[0] != expected:
                raise ValueError(f"Bad opening at {p} in {ob.name}")
    return ob


def rubble(far):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    pose = fragments(sc)
    pose(HOLD - 1)
    objects = [
        o
        for o in sc.objects
        if o.get("event", -1) in (2, 3) and (not far or max(o.scale) > 0.34)
    ]
    transforms = [(o.location.copy(), o.rotation_euler.copy()) for o in objects]
    pose(FRAMES - 1)
    for ob, (p, r) in zip(objects, transforms, strict=True):
        if (ob.location - p).length > 0.0001 or any(
            abs(a - b) > 0.0001 for a, b in zip(ob.rotation_euler, r)
        ):
            raise ValueError("Debris still moving during final hold")
        ob.select_set(True)
    # Join at the exact pivot of the intact building. Only structural
    # fragments belong here. The two surface examples have separate origins.
    target = bpy.data.objects.new(
        "SM_Vale_west_6_Rubble" + ("_Far" if far else ""), bpy.data.meshes.new("Rubble")
    )
    sc.collection.objects.link(target)
    target.data.materials.append(objects[0].data.materials[0])
    target.location = ORIGIN
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.context.view_layer.update()
    bpy.ops.object.join()
    target.location = (0, 0, 0)
    return target


def finish(folder):
    if (folder / "finish.json").exists():
        raise FileExistsError(
            "Keep the released kit intact. Rebuild in an empty folder."
        )
    data = json.loads((folder / "street.json").read_text())
    records = []
    for spec in data["meshes"]:
        ob = load(folder, spec)
        if "weather" in spec:
            mod = ob.modifiers.new("Far", "DECIMATE")
            mod.ratio = 0.27
            mod.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=mod.name)
            ob.name += "_Far"
            rec = write_fbx(
                ob,
                folder,
                parent=PARENT_SHA,
                plot="west_6",
                weather=spec["weather"],
                near=spec["sha256"],
            )
        else:
            rec = write_fbx(
                scar(spec["surface"] == "asphalt", True),
                folder,
                surface=spec["surface"],
                near=spec["sha256"],
            )
        if rec["triangles"] > spec["triangles"] * 0.36:
            raise ValueError("Insufficient reduction")
        records.append(rec)
    for far in [False, True]:
        records.append(
            write_fbx(
                rubble(far),
                folder,
                plot="west_6",
                **({"near": records[-1]["sha256"]} if far else {}),
            )
        )
    for spec in records:
        load(folder, spec)
    save_json(
        folder / "finish.json",
        dict(street=digest(folder / "street.json"), meshes=records),
    )


if __name__ == "__main__":
    finish(Path(sys.argv[sys.argv.index("--") + 1]).resolve() / "StreetDamage" / "Kit")
