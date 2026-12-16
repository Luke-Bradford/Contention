"""Cycles light, shadow, depth and wet road response at both Vale cameras."""

import json
from math import pi
from pathlib import Path
import sys
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_scene import stage, light, capture
from deck_fire import checked, HEIGHTS
from runoff import BASE, CONTACT, TEX, LABEL, HERE


def sheen(scene):
    slot = scene.objects["SM_ValeStreet"].material_slots[0]
    material = slot.material
    if material.name.partition(".")[0] != "Metalling":
        raise ValueError("Expected asphalt")
    tree = material.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    wire = tree.links.new
    make = tree.nodes.new
    dest = bsdf.inputs["Base Color"]
    tint = make("ShaderNodeVectorMath")
    tint.operation = "MULTIPLY"
    tint.inputs[1].default_value = (0.094, 0.087, 0.081)
    wire(dest.links[0].from_socket, tint.inputs[0])
    wire(tint.outputs[0], dest)
    noise = make("ShaderNodeTexNoise")
    wire(make("ShaderNodeNewGeometry").outputs["Position"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 8.6
    noise.inputs["Detail"].default_value = 4.0
    bump = make("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.3
    bump.inputs["Distance"].default_value = 0.007
    wire(noise.outputs["Fac"], bump.inputs["Height"])
    wire(bump.outputs["Normal"], bsdf.inputs["Normal"])
    response = make("ShaderNodeMapRange")
    response.inputs["To Min"].default_value = 0.089
    response.inputs["To Max"].default_value = 0.277
    wire(noise.outputs["Fac"], response.inputs["Value"])
    wire(response.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["IOR"].default_value = 1.46


def basis(court, h, samples):
    if h not in HEIGHTS or not 1 <= samples <= 4096:
        raise ValueError("Unknown look")
    root = court / "Organic/Runoff"
    checked(root / "Kit" / TEX, json.loads((HERE / LABEL).read_bytes())["sha256"])
    base = (
        Matrix.Translation(BASE)
        @ Matrix.Rotation(1.769, 4, "Z")
        @ Matrix.Rotation(0.013, 4, "X")
        @ Matrix.Rotation(pi / 2, 4, "Z")
    )
    sc, rec, lamps = stage(
        court, h, "sun", samples, base, Vector((501.11, 584.95, 13.64)), -0.625
    )
    sun = sc.objects["Sun"]
    sun.rotation_euler = (1.30, 0, -1.43)
    sun.data.angle = 0.066
    sun.data.energy = 2.7
    sun.data.color = (1.0, 0.762, 0.563)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.395
    bpy.context.view_layer.update()
    rec["sun"] = list(sun.matrix_world.to_3x3() @ Vector((0, 0, 1)))
    rec["body_m"] = BASE
    rec["apron_xy_m"] = CONTACT
    return sc, rec, lamps


def render(court, h, samples):
    out = court / "Organic/Runoff" / f"day{h}"
    if out.exists():
        raise FileExistsError(out)
    sc, rec, lamps = basis(court, h, samples)
    out.mkdir()
    (out / "scene.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf8")
    capture(sc, out, lamps)
    # Render an independent wet BRDF. The flow mask and the dry street Z
    # determine which fragments of this response the audience actually sees.
    sheen(sc)
    wet = out / "wet"
    wet.mkdir()
    capture(sc, wet, lamps)
    for lamp, _ in lamps:
        lamp.energy = 0
    drops = [
        (light(sc, Vector((*CONTACT, 12.25)), 0.31), 106),
        (light(sc, Vector((503.06, 583.06, 12.18)), 0.28), 69),
    ]
    # Only the lower light contribution, masked to the matched central area.
    # Its cold counterpart is the wet/cold image just rendered.
    for lamp, w in drops:
        lamp.energy = w
    from deck_scene import passes
    import numpy as np
    from deck_fire import HEIGHT, WIDTH

    path = out / "glints"
    path.mkdir()
    output = passes(sc, path)
    output.directory = str(path)
    sc.render.filepath = str(path / "spill.png")
    bpy.ops.render.render(write_still=True, scene=sc.name)
    (file,) = path.glob("*Image*.exr")
    image = bpy.data.images.load(str(file))
    raw = np.empty(HEIGHT * WIDTH * 4, "f")
    image.pixels.foreach_get(raw)
    data = raw.reshape(HEIGHT, WIDTH, 4)[::-1, :, :3]
    if not np.isfinite(data).all():
        raise ValueError("Invalid spill light")
    np.save(out / "glints.npy", data)
    print("Finished", h, flush=True)


if __name__ == "__main__":
    folder, street, junction, motion, h, samples = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.extend(
        str(Path(d).resolve(strict=True)) for d in (street, junction, motion)
    )
    render(Path(folder).resolve(strict=True), int(h), int(samples))
