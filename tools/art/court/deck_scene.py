"""Linear light and depth from the actual Vale geometry, shared by both takes."""

import json
from math import cos, sin, pi
from pathlib import Path
import sys
import re

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_fire import (
    verify_source,
    HEIGHTS,
    HEIGHT,
    WIDTH,
    BEARING,
    SCORCH,
    OXIDE,
    checked,
)


def road(sc, court, base):
    path = court / "Combat/Kills/Textures/wreck_scorch.png"
    checked(path, SCORCH)
    image = bpy.data.images.load(str(path))
    guide = bpy.data.objects.new("Stain centre", None)
    sc.collection.objects.link(guide)
    guide.matrix_world = base
    for slot in sc.objects["SM_ValeStreet"].material_slots:
        if not slot.material or not slot.material.use_nodes:
            continue
        mat = slot.material.copy()
        slot.material = mat
        t = mat.node_tree
        n = t.nodes.new
        wire = t.links.new
        bsdf = t.nodes.get("Principled BSDF")
        if not bsdf or not bsdf.inputs["Base Color"].links:
            continue
        coord = n("ShaderNodeTexCoord")
        coord.object = guide
        shift = n("ShaderNodeVectorMath")
        shift.operation = "MULTIPLY_ADD"
        shift.inputs[1].default_value = (1 / 10, 1 / 10, 1)
        shift.inputs[2].default_value = (0.5, 0.5, 0)
        wire(coord.outputs["Object"], shift.inputs[0])
        tex = n("ShaderNodeTexImage")
        tex.image = image
        tex.extension = "CLIP"
        wire(shift.outputs[0], tex.inputs[0])
        mix = n("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        wire(tex.outputs["Alpha"], mix.inputs[0])
        dest = bsdf.inputs["Base Color"]
        wire(dest.links[0].from_socket, mix.inputs[1])
        mix.inputs[2].default_value = (0.19, 0.124, 0.083, 1)
        wire(mix.outputs[0], dest)


def wreck(sc, root, h, base):
    path, source = verify_source(root, h)
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors="LINEAR", use_anim=False)
    (hull,) = bpy.context.selected_objects
    hull.matrix_world = base
    hull.data.calc_loop_triangles()
    if len(hull.data.loop_triangles) != source[
        "triangles"
    ] or hull.data.materials.keys() != ["BurntSteel"]:
        raise ValueError("Incorrect burnt shell")
    mat = bpy.data.materials.new("Ash and steel")
    mat.use_nodes = True
    tree = mat.node_tree
    pigment = tree.nodes.new("ShaderNodeVertexColor")
    shader = tree.nodes["Principled BSDF"]
    oxide = root / "WreckFire/oxide.png"
    checked(oxide, OXIDE)
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(oxide))
    texture.image.colorspace_settings.name = "Non-Color"
    n = tree.nodes.new
    wire = tree.links.new
    scale = n("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / 2.8
    wire(n("ShaderNodeTexCoord").outputs["UV"], scale.inputs[0])
    wire(scale.outputs[0], texture.inputs["Vector"])
    channels = n("ShaderNodeSeparateColor")
    wire(texture.outputs[0], channels.inputs[0])
    colour = n("ShaderNodeMixRGB")
    colour.blend_type = "MULTIPLY"
    colour.inputs[0].default_value = 1
    wire(pigment.outputs[0], colour.inputs[1])
    wire(channels.outputs[0], colour.inputs[2])
    tint = n("ShaderNodeVectorMath")
    tint.operation = "MULTIPLY"
    tint.inputs[1].default_value = (1.37, 1.66, 2.0)
    wire(colour.outputs[0], tint.inputs[0])
    wire(tint.outputs[0], shader.inputs["Base Color"])
    wire(channels.outputs[1], shader.inputs["Roughness"])
    shader.inputs["Metallic"].default_value = 0.33
    bump = n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.41
    bump.inputs["Distance"].default_value = 0.026
    wire(channels.outputs[2], bump.inputs["Height"])
    wire(bump.outputs[0], shader.inputs["Normal"])
    hull.data.materials[0] = mat
    return source["attach_m"]


def light(sc, point, radius):
    lamp = bpy.data.lights.new("Deck bounce", "POINT")
    lamp.energy = 0
    lamp.shadow_soft_size = radius
    lamp.color = (1, 0.22, 0.042)
    obj = bpy.data.objects.new(lamp.name, lamp)
    obj.location = point
    sc.collection.objects.link(obj)
    return lamp


def passes(sc, out):
    sc.render.use_compositing = True
    sc.view_layers[0].use_pass_z = True
    tree = bpy.data.node_groups.new("Linear passes", "CompositorNodeTree")
    sc.compositing_node_group = tree
    layers = tree.nodes.new("CompositorNodeRLayers")
    files = tree.nodes.new("CompositorNodeOutputFile")
    files.directory = str(out)
    files.file_name = ""
    files.format.media_type = "IMAGE"
    files.format.file_format = "OPEN_EXR"
    files.format.color_depth = "32"
    for channel, kind in [("Depth", "FLOAT"), ("Image", "RGBA")]:
        files.file_output_items.new(kind, channel)
        tree.links.new(layers.outputs[channel], files.inputs[channel])
    tree.interface.new_socket(
        name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
    )
    tree.links.new(layers.outputs["Image"], tree.nodes.new("NodeGroupOutput").inputs[0])
    return files


def capture(sc, out, sources):
    output = passes(sc, out)
    for i, label in enumerate(("cold", "lit")):
        for lamp, energy in sources:
            lamp.energy = energy * i
        folder = out / label
        folder.mkdir()
        output.directory = str(folder)
        sc.render.filepath = str(out / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)
        for channel in ["Image", "Depth"] if i == 0 else ["Image"]:
            (path,) = folder.glob("*" + channel + "*.exr")
            img = bpy.data.images.load(str(path))
            pixels = np.empty(len(img.pixels), dtype="f")
            img.pixels.foreach_get(pixels)
            grid = pixels.reshape(HEIGHT, WIDTH, -1)[::-1]
            data = grid[:, :, 0] if channel == "Depth" else grid[:, :, :3]
            print(
                channel,
                data.shape,
                data[HEIGHT // 2, WIDTH // 2],
                float(np.max(data)),
                flush=True,
            )
            if not np.isfinite(data).all() or np.ptp(data) == 0:
                raise ValueError(channel)
            np.save(out / (label + channel + ".npy"), data)
            bpy.data.images.remove(img)


def stage(court, h, sky, samples, base, aim, bearing):
    from street_stage import setup, site, fragments, tiles
    from junction_verge import dress
    from mobility_lane import ruts
    from game_camera import config, framing
    from deck_fire import VALE

    if h not in HEIGHTS or sky not in ("sun", "dusk") or not 1 <= samples <= 4096:
        raise ValueError("Look")
    root = court / "Organic"
    checked(root / "ValeOrganic.blend", VALE)
    sc = setup(root, h, WIDTH, samples)
    sc.cycles.device = "CPU"
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.image_settings.file_format = "PNG"
    dress(sc)
    # Restrain the saturated foreground roof equally in both staging passes.
    for mat in list(bpy.data.materials):
        if mat.name.startswith("ClayTile") and mat.node_tree:
            node = mat.node_tree.nodes.get("Principled BSDF")
            if node and node.inputs[0].links:
                tree = mat.node_tree
                tint = tree.nodes.new("ShaderNodeHueSaturation")
                tint.inputs["Saturation"].default_value = 0.69
                tint.inputs["Value"].default_value = 0.64
                tree.links.new(
                    node.inputs[0].links[0].from_socket, tint.inputs["Color"]
                )
                tree.links.new(tint.outputs[0], node.inputs[0])
    ruts(sc)
    for pose in (site(sc, root, h == 150), fragments(sc), tiles(sc)):
        pose(191)
    road(sc, court, base)
    points = wreck(sc, root, h, base)
    emit = [base @ Vector(point) for point in [points["fire"], points["hatches"][1]]]
    smoke = base @ Vector(points["smoke"])
    lamps = [
        (light(sc, p + Vector((0, 0, 0.46)), 0.48), w)
        for p, w in zip(emit, [380, 195], strict=True)
    ]
    sun = sc.objects["Sun"]
    sun.rotation_euler = (1.13, 0, -0.87) if sky == "sun" else (1.515, 0, -0.61)
    sun.data.angle = 0.081
    sun.data.energy = 3.1 if sky == "sun" else 0.34
    sun.data.color = (1, 0.859, 0.717) if sky == "sun" else (1, 0.39, 0.144)
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[1].default_value = 0.72 if sky == "sun" else 0.093
    cam = sc.camera
    back, lens, _ = framing(h, config()[0], config()[2], WIDTH)
    eye = Vector((cos(bearing) * back, sin(bearing) * back, h))
    cam.location = aim + eye
    cam.rotation_euler = (-eye).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.shift_x = cam.data.shift_y = 0
    sc.frame_set(191)
    bpy.context.view_layer.update()
    rec = dict(
        height=h,
        sky=sky,
        lens=lens,
        eye=list(cam.location),
        matrix=[list(r) for r in cam.matrix_world],
        sources=[list(p) for p in emit],
        smoke=list(smoke),
        sun=list(sun.matrix_world.to_3x3() @ Vector((0, 0, 1))),
        samples=samples,
        width=WIDTH,
        presentation_only=True,
    )
    return sc, rec, lamps


def scene(court, h, sky, name, samples):
    if not re.fullmatch("[A-Za-z0-9_]+", name):
        raise ValueError("Look")
    out = court / "Organic/WreckFire" / name
    if out.exists():
        raise FileExistsError(out)
    base = (
        Matrix.Translation((501.62, 585.26, 11.925))
        @ Matrix.Rotation(1.769, 4, "Z")
        @ Matrix.Rotation(0.012, 4, "X")
        @ Matrix.Rotation(pi / 2, 4, "Z")
    )
    sc, rec, lamps = stage(
        court, h, sky, samples, base, Vector((501.46, 585.15, 14.45)), BEARING
    )
    out.mkdir(exist_ok=False)
    (out / "scene.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf8")
    capture(sc, out, lamps)


if __name__ == "__main__":
    court, street, junction, motion, h, sky, name, samples = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    sys.path.extend(str(Path(d).resolve()) for d in [street, junction, motion])
    scene(Path(court).resolve(), int(h), sky, name, int(samples))
