"""Replace the settled film vehicle with real FBXs on the same Vale street."""

import json
from math import cos, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cinder_shape import verify, sources, SLOT
from canopy_bake import ROT
from cooling_stage import supports, cover, scorching, lamps, LOADER
from aftermath_scene import kit, scratch, shot, crossing, lawn, shoulder
from shear_stage import install
from vale_take_stage import build, deps, record, depth_pass
from junction_clock import BACK, ANGLE, CENTRE, COUNT


def imported(file):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.fbx_import(filepath=str(file), import_colors="LINEAR", use_anim=False)
    (obj,) = bpy.context.selected_objects
    if not obj.data.color_attributes.get("Paint") or len(obj.data.materials) != 1:
        raise ValueError("Lost paint")
    material = obj.data.materials[0]
    if material.name.split(".")[0] != SLOT:
        raise ValueError("Unexpected slot")
    material.use_nodes = True
    tree = material.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.72
    bsdf.inputs["Metallic"].default_value = 0.24
    colour = tree.nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Paint"
    tree.links.new(colour.outputs["Color"], bsdf.inputs["Base Color"])
    # The importer material is single sided. Make thin surfaces transparent
    # from behind rather than silently rendering the backs in Cycles.
    side = tree.nodes.new("ShaderNodeNewGeometry")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(side.outputs["Backfacing"], mix.inputs[0])
    tree.links.new(bsdf.outputs[0], mix.inputs[1])
    tree.links.new(
        tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2]
    )
    tree.links.new(mix.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
    obj.matrix_world = LOADER @ ROT.inverted()
    return obj


def draw(court, root, out, h, samples):
    selected = verify(root)
    files = sources(court)
    out.mkdir()
    sc, pose = build(court, h, samples)
    bend = install(sc, pose, out)
    lawn(sc)
    shoulder(sc)
    crossing(sc)
    stop = kit(sc, court, h)
    marks = scratch(sc)
    f = COUNT - 1
    pose(f, True)
    stop(f, "aftermath")
    marks("aftermath", f)
    bend(f)
    supports(sc)(22)
    scorching(sc)(22)
    lamps(sc)(22)
    cover(sc)(22)
    sc.view_layers[0].update()
    z = depth_pass(sc, out)
    intact = [
        sc.objects[n]
        for n in (
            "Break crushed",
            "Cargo cover",
            "Bare hoops",
            "Axle 1",
            "Axle 2",
            "Axle 3",
        )
    ]
    loose = [sc.objects["Break " + label] for label in ("door", "arch", "mirror")]
    if any(o.hide_render for o in intact + loose):
        raise ValueError("Missing shell or loose parts")
    objects = {
        "earlier": imported(files["old_mesh"]),
        "revised": imported(root / (selected["levels"][str(h)]["name"] + ".fbx")),
    }
    sc.cycles.transparent_max_bounces = 24
    for view, centre, az in [
        ("street", Vector(CENTRE), ANGLE),
        ("side", LOADER.translation, 0.36),
    ]:
        cam = sc.camera
        cam.location = centre + Vector((cos(az) * BACK[h], sin(az) * BACK[h], h))
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.view_layers[0].update()
        rec = record(sc, h)
        rec["loose"] = {o.name: [list(r) for r in o.matrix_world] for o in loose}
        (out / (view + ".json")).write_text(json.dumps(rec, indent=2), encoding="utf8")
        for state in ("earlier", "revised", "film"):
            for key, ob in objects.items():
                ob.hide_render = key != state
            for ob in intact:
                ob.hide_render = state != "film"
            sc.view_layers[0].update()
            current = record(sc, h)
            current["loose"] = {
                o.name: [list(r) for r in o.matrix_world] for o in loose
            }
            if current != rec or any(o.hide_render for o in loose):
                raise ValueError("View or debris drift")
            shot(sc, z, out, view + "_" + state)


if __name__ == "__main__":
    home, v, s, b, root, source, folder, h, n = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(b).resolve(strict=True)))
    deps(Path(v).resolve(strict=True), Path(s).resolve(strict=True))
    base = Path(root).resolve(strict=True)
    draw(Path(home).resolve(strict=True), base / source, base / folder, int(h), int(n))
