"""Offline Cycles plates with actual folding trim, depth and open air for smoke."""

from pathlib import Path
import json
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aftermath_scene import kit, choices, shot, frame, lawn, shoulder, crossing
from aftermath_surface import scratch
from aftermath_clock import START, END, ANGLES
from junction_stage import LEAD, prune
from junction_clock import SKIES, COUNT
from vale_take_stage import build, record, sun, deps, depth_pass
from mobility import CONTACT
from shear_body import IDS, folded, coat, SIDE, SPAN, LAST, ease
from shear_clock import REGION


def pigments(sc, ob):
    pixels = np.ones((SIDE, SIDE, 4), "f")
    pixels[:, :, :3] = coat()
    image = bpy.data.images.new("Lifted paint", SIDE, SIDE, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    guide = bpy.data.objects.new("Upper paint origin", None)
    sc.collection.objects.link(guide)
    amounts = []
    for slot in ob.material_slots:
        if not slot.material or not slot.material.node_tree:
            continue
        mat = slot.material.copy()
        slot.material = mat
        tree = mat.node_tree
        shader = next(
            (node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"), None
        )
        if not shader:
            continue
        add, wire = tree.nodes.new, tree.links.new
        coord = add("ShaderNodeTexCoord")
        coord.object = guide
        uv = add("ShaderNodeVectorMath")
        uv.operation = "MULTIPLY_ADD"
        uv.inputs[1].default_value = (1 / SPAN, 1 / SPAN, 1)
        uv.inputs[2].default_value = (0.5, 0.5, 0)
        wire(coord.outputs["Object"], uv.inputs[0])
        tex = add("ShaderNodeTexImage")
        tex.image = image
        tex.extension = "CLIP"
        wire(uv.outputs[0], tex.inputs[0])
        split = add("ShaderNodeSeparateColor")
        wire(tex.outputs[0], split.inputs[0])
        base = shader.inputs["Base Color"]
        if not base.is_linked:
            rgb = add("ShaderNodeRGB")
            rgb.outputs[0].default_value = base.default_value
            wire(rgb.outputs[0], base)
        # Use height as well as XY to keep bare flecks from turning
        # into painted stripes down the vertical faces.
        noise = add("ShaderNodeTexNoise")
        wire(coord.outputs["Object"], noise.inputs[0])
        noise.inputs["Scale"].default_value = 9.4
        noise.inputs["Detail"].default_value = 4.6
        scatter = add("ShaderNodeMapRange")
        scatter.inputs[1].default_value = 0.39
        scatter.inputs[2].default_value = 0.57
        wire(noise.outputs[0], scatter.inputs[0])
        prior = base.links[0].from_socket
        for chan, tint in enumerate(
            ((0.047, 0.049, 0.055, 1), (0.113, 0.096, 0.073, 1), (0.48, 0.47, 0.43, 1))
        ):
            weight = add("ShaderNodeMath")
            weight.operation = "MULTIPLY"
            wire(split.outputs[chan], weight.inputs[0])
            amounts.append((weight.inputs[1], chan))
            mix = add("ShaderNodeMixRGB")
            if not chan:
                mix.blend_type = "MULTIPLY"
            if chan == 2:
                speck = add("ShaderNodeMath")
                speck.operation = "MULTIPLY"
                wire(weight.outputs[0], speck.inputs[0])
                wire(scatter.outputs[0], speck.inputs[1])
                wire(speck.outputs[0], mix.inputs[0])
            else:
                wire(weight.outputs[0], mix.inputs[0])
            wire(prior, mix.inputs[1])
            mix.inputs[2].default_value = tint
            prior = mix.outputs[0]
        wire(prior, base)
    if not amounts:
        raise ValueError("Missing upper finish")

    def apply(matrix, f):
        guide.matrix_world = matrix
        age = f - CONTACT
        weights = ease(age / 4), 0.47 * ease(age / 12), 0.44 * ease(age / 3)
        for weight, channel in amounts:
            weight.default_value = weights[channel]

    return apply


def install(sc, pose, out):
    from armour_motion import travel

    pose(0)
    ob = sc.objects["Moving | Upper shell"]
    ob.data = ob.data.copy()
    paint = pigments(sc, ob)
    local = Matrix.Translation((-travel(0), 0, 0)) @ LEAD.inverted() @ ob.matrix_world
    inv = local.inverted()
    verts = ob.data.vertices
    xyz = np.array([(local @ verts[k].co)[:] for k in IDS])
    if len(verts) != 17254 or not np.allclose(
        xyz[8], [1.040, -1.196, 2.574], atol=0.003
    ):
        raise ValueError("Upper body changed")
    data = np.stack([folded(xyz, f) for f in range(CONTACT, LAST + 1)])
    np.save(out / "trim.npy", data, allow_pickle=False)

    def bend(f):
        for k, p in zip(
            IDS, data[min(max(0, f - CONTACT), LAST - CONTACT)], strict=True
        ):
            verts[k].co = inv @ Vector(p)
        ob.data.update()
        paint(ob.matrix_world @ inv, f)
        sc.view_layers[0].update()

    return bend


def draw(root, out, h, mode):
    if h not in REGION or mode not in ("still", "moving"):
        raise ValueError("Take")
    out.mkdir()
    sc, pose = build(root, h, 10 if mode == "still" else 5)
    bend = install(sc, pose, out)
    files = depth_pass(sc, out)
    if mode == "still":
        lawn(sc)
        shoulder(sc)
        crossing(sc)
        show = choices(sc, root, h, pose)
        show("aftermath")
        bend(COUNT - 1)
        for sky in SKIES:
            sun(sc, sky)
            for angle in ANGLES:
                frame(sc, h, angle)
                label = sky + "_" + angle
                (out / (label + ".json")).write_text(
                    json.dumps(record(sc, h)), encoding="utf8"
                )
                shot(sc, files, out, label)
        return
    if h == 150:
        prune(sc, 99)
    select = kit(sc, root, h)
    marks = scratch(sc)
    x, y, w, height = REGION[h]
    r = sc.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
    r.border_min_y, r.border_max_y = (
        (720 - y - height + 0.25) / 720,
        (720 - y + 0.25) / 720,
    )
    for f in range(START, END):
        pose(f)
        select(f, "aftermath")
        marks("aftermath", f)
        bend(f)
        for key in ("Airborne origin", "Airborne target"):
            sc.objects[key].hide_render = True
        sc.view_layers[0].update()
        rec = record(sc, h)
        if f == START:
            first = rec
            (out / "pose.json").write_text(json.dumps(rec), encoding="utf8")
        if rec != first:
            raise ValueError("Camera moved")
        shot(sc, files, out, f"{f:04}")


if __name__ == "__main__":
    court, v, s, b, out, h, mode = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(b).resolve(strict=True)))
    deps(Path(v).resolve(strict=True), Path(s).resolve(strict=True))
    draw(Path(court).resolve(strict=True), Path(out).resolve(), int(h), mode)
