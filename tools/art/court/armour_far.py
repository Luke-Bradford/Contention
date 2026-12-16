"""Bake the source livery for a single material on distant lower shells and loose parts."""

import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armour_motion import HERE, RELEASE, SOURCE, digest, partition, verify
from court_fbx import save_json, write_fbx

STATES = {
    "closed": ("frame", *RELEASE),
    "open": ("frame", "middle", "forward", "lid"),
    "bare": ("frame",),
    **{name: (name,) for name in RELEASE},
}
MATERIAL = "CladdingPaint"


def plan(count):
    parts = partition(count)
    return {
        key: set().union(*(parts[name] for name in group))
        for key, group in STATES.items()
    }


def scorch(xyz):
    # In the same space as the original shell and the close camera stain.
    offset = xyz - [1.42, -1.69, 1.48]
    x, y, z = offset.T
    grain = 0.21 * np.sin(7.5 * x + 8.3 * y + 2.9 * z) + 0.08 * np.cos(
        13.2 * x - 16.7 * z
    )
    shade = np.clip((1.57 - np.linalg.norm(offset, axis=1) + grain) / 0.92, 0, 1)
    return 1.0 - shade[:, None] * [0.91, 0.926, 0.94]


def paint(sc, ob):
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 1
    sc.cycles.device = "CPU"
    mesh = ob.data
    mesh.color_attributes.active_color = mesh.color_attributes.new(
        name="Paint", type="FLOAT_COLOR", domain="CORNER"
    )
    result = bpy.ops.object.bake(
        type="DIFFUSE", pass_filter={"COLOR"}, target="VERTEX_COLORS", use_clear=True
    )
    if result != {"FINISHED"}:
        raise ValueError("Livery bake failed")


def get_rgb(ob):
    attr = ob.data.color_attributes.active_color
    if attr is None or attr.domain != "CORNER":
        raise ValueError("Missing corner colours")
    values = np.empty((len(attr.data), 4), "f")
    attr.data.foreach_get("color", values.ravel())
    if not np.all(np.isfinite(values)) or values[:, :3].max() < 0.015:
        raise ValueError("Empty bake")
    return values


def export(court, dest):
    import bpy
    from mathutils import Matrix
    from armour_bake import ROT, SHELL, separate

    model = court / "Field/Motorpool/Yard/adc_mbt.blend"
    if digest(model) != SOURCE:
        raise ValueError("Source changed")
    verify(court / "Organic/Armour/Bodywork")
    original = json.loads((HERE / "armour_parts.json").read_bytes())["parts"]
    bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    ob = sc.objects[SHELL]
    paint(sc, ob)
    sections = {}
    probes = {}
    dest.mkdir(parents=True, exist_ok=False)
    material = bpy.data.materials.new(MATERIAL)
    for key, faces in plan(len(ob.data.polygons)).items():
        # The three whole states keep the shell origin. Only the loose pieces use their own pivots.
        part = separate(ob, key if key in RELEASE else "frame", faces)
        source = original[key if key in RELEASE else "frame"]
        mesh = part.data
        if np.max(abs(np.array(ROT @ part.location) - source["bind"][:3])) > 0.00001:
            raise ValueError("Pivot " + key)
        part.matrix_world = Matrix.Identity(4)
        if key == "bare":
            rgba = get_rgb(part)
            positions = np.array(
                [mesh.vertices[k.vertex_index].co[:] for k in mesh.loops]
            )
            rgba[:, :3] *= scorch(positions)
            mesh.color_attributes.active_color.data.foreach_set("color", rgba.ravel())
        mesh.transform(ROT)
        mesh.materials.clear()
        mesh.materials.append(material)
        mesh.update()
        part.name = "SM_adc_mbt_cladding_far_" + key
        rec = write_fbx(part, dest, unit="adc_mbt", part=key)
        if rec["triangles"] != sum(original[k]["triangles"] for k in STATES[key]):
            raise ValueError("Different surface " + key)
        probes[key] = (
            np.array([v.co[:] for v in mesh.vertices]),
            get_rgb(part)[:, :3].copy(),
        )
        sections[key] = dict(
            mesh=part.name,
            bind=source["bind"],
            triangles=rec["triangles"],
            slots=rec["slots"],
            sha256=rec["sha256"],
            meta=digest(dest / (part.name + ".json")),
        )
    for key, (points, colour) in probes.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        rec = sections[key]
        bpy.ops.wm.fbx_import(
            filepath=str(dest / (rec["mesh"] + ".fbx")),
            import_colors="LINEAR",
            use_anim=False,
        )
        (part,) = bpy.context.scene.objects
        mesh = part.data
        mesh.calc_loop_triangles()
        if (
            not np.allclose(part.matrix_world, np.eye(4), atol=1e-5)
            or mesh.materials.keys() != [MATERIAL]
            or not mesh.uv_layers
            or len(mesh.loop_triangles) != rec["triangles"]
        ):
            raise ValueError("Reimport " + key)
        vertices = np.array([v.co[:] for v in mesh.vertices])

        err = np.max(abs(points - vertices))
        rgb = get_rgb(part)[:, :3]
        if err > 1e-5 or not np.allclose(colour, rgb, rtol=0, atol=0.0001):
            raise ValueError((key, err, colour.mean(0), rgb.mean(0)))
        print(key, len(points), rec["triangles"], err, rgb.mean(0))
    save_json(
        dest / "armour_far.json",
        dict(source=SOURCE, parts=sections, presentation_only=True),
    )


def check(folder):
    record = json.loads((HERE / "armour_far.json").read_bytes())
    if (
        json.loads((folder / "armour_far.json").read_bytes()) != record
        or record["source"] != SOURCE
        or set(record["parts"]) != set(STATES)
    ):
        raise ValueError("Different distant kit")
    for key, part in record["parts"].items():
        mesh = "SM_adc_mbt_cladding_far_" + key
        if (
            part["mesh"] != mesh
            or part["slots"] != [MATERIAL]
            or digest(folder / (mesh + ".fbx")) != part["sha256"]
            or digest(folder / (mesh + ".json")) != part["meta"]
        ):
            raise ValueError("Different distant mesh " + key)


def visible(frame):
    if frame < RELEASE["rear"]:
        return {"closed"}
    if frame < RELEASE["middle"]:
        return {"open", "rear"}
    return {"bare", *RELEASE}


def preview(path, parts, marks):
    """Compare reimported components with the same transforms and grade in Blender."""
    import bpy

    from armour_bake import ROT

    check(path)
    # FBX vertices already face -Y. The in-memory source geometry faces +X.
    to_source = ROT.inverted()
    material = bpy.data.materials.new("Paint preview")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    paint = nodes.new("ShaderNodeVertexColor")
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.79
    material.node_tree.links.new(paint.outputs["Color"], shader.inputs["Base Color"])
    meshes = {}
    for key in STATES:
        file = path / ("SM_adc_mbt_cladding_far_" + key + ".fbx")
        bpy.ops.wm.fbx_import(
            filepath=str(file), import_colors="LINEAR", use_anim=False
        )
        (ob,) = bpy.context.selected_objects
        ob.data.materials[0] = material
        meshes[key] = ob

    for obj in parts.values():
        obj.hide_render = True

    def pose(frame):
        show = visible(frame)
        for k, ob in meshes.items():
            ob.hide_render = k not in show
            ob.matrix_world = (
                parts[k if k in RELEASE else "frame"].matrix_world @ to_source
            )
            if ob.hide_render:
                continue
            original = parts[k if k in RELEASE else "frame"]
            # A round trip can preserve the pivot but still rotate the visible shell.
            relative = original.matrix_world.inverted() @ ob.matrix_world @ ROT
            if not np.allclose(relative, np.eye(4), atol=0.0002):
                raise ValueError("Distant geometry slipped: " + k)
        for obj, _ in marks:
            obj.hide_render = True

    return pose


if __name__ == "__main__":
    if "--" in sys.argv:
        root, output = sys.argv[sys.argv.index("--") + 1 :]
        export(Path(root).resolve(), Path(output).resolve())
    else:
        check(Path(sys.argv[1]))
