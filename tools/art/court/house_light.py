"""In-scene shading for the room, drifting column, permanent residue and reflected light."""

import bpy
from mathutils import Vector

from house_clock import FLAME, COUNT, HIT, ROOM, PLUME, CONTACT, flicker, ramp


def product(tree, a, b):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = "MULTIPLY"
    tree.links.new(a, node.inputs[0])
    if isinstance(b, (int, float)):
        node.inputs[1].default_value = b
    else:
        tree.links.new(b, node.inputs[1])
    return node.outputs[0]


def scale(tree, source, lo, hi):
    node = tree.nodes.new("ShaderNodeMapRange")
    tree.links.new(source, node.inputs[0])
    node.inputs[1].default_value = lo
    node.inputs[2].default_value = hi
    node.clamp = True
    return node.outputs[0]


def material(sc, folder, origin, column):
    corner, size, step, start = PLUME if column else ROOM
    label = "Plume" if column else "Room"
    grid = bpy.data.volumes.new(label)
    grid.filepath = str(folder / label / "data/fluid_data_0001.vdb")
    grid.is_sequence = True
    grid.frame_start = start
    grid.frame_duration = COUNT - start
    grid.render.step_size = step * 0.76
    ob = bpy.data.objects.new(label, grid)
    sc.collection.objects.link(ob)
    ob.location = origin + Vector(corner) + Vector((step / 2,) * 3)
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    grid.materials.append(mat)
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new
    nodes.remove(nodes["Principled BSDF"])
    vol = nodes.new("ShaderNodeVolumePrincipled")
    link(vol.outputs[0], nodes["Material Output"].inputs["Volume"])
    vol.inputs["Color"].default_value = (
        (0.14, 0.124, 0.112, 1) if column else (0.133, 0.113, 0.097, 1)
    )
    vol.inputs["Anisotropy"].default_value = 0.13
    local = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    link(local, xyz.inputs[0])
    # Blend the two domains in a vertical band. Fade before any hard domain edge.
    fade = scale(
        tree, xyz.outputs[2], 0.54 if column else 0.43, 2.8 if column else 0.88
    )
    fade = product(
        tree,
        fade,
        scale(
            tree, xyz.outputs[2], size[2] - 0.81, size[2] - (7.8 if column else 5.68)
        ),
    )
    for i in (0, 1):
        edge = 3.3 if column else 1.36
        fade = product(tree, fade, scale(tree, xyz.outputs[i], 0.20, edge))
        fade = product(
            tree, fade, scale(tree, xyz.outputs[i], size[i] - 0.2, size[i] - edge)
        )
    offset = nodes.new("ShaderNodeVectorMath")
    offset.operation = "ADD"
    link(local, offset.inputs[0])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 0.95 if column else 2.85
    noise.inputs["Detail"].default_value = 4.6
    noise.inputs["Roughness"].default_value = 0.67
    noise.inputs["Distortion"].default_value = 0.22
    link(offset.outputs[0], noise.inputs[0])
    strength = nodes.new("ShaderNodeValue")
    breakup = scale(tree, noise.outputs[0], 0.25, 0.62)
    density = product(tree, product(tree, fade, breakup), strength.outputs[0])
    if not column:
        # Keep glimpses of the glowing room behind the rafters.
        weight = nodes.new("ShaderNodeMapRange")
        link(xyz.outputs[2], weight.inputs[0])
        for socket, value in enumerate((1.74, 5.72, 0.28, 1.0), 1):
            weight.inputs[socket].default_value = value
        density = product(tree, density, weight.outputs[0])
        flame = nodes.new("ShaderNodeAttribute")
        flame.attribute_name = "flame"
        fire = product(
            tree,
            product(tree, flame.outputs["Fac"], fade),
            scale(tree, noise.outputs[0], 0.465, 0.772),
        )
        colour = nodes.new("ShaderNodeValToRGB")
        keys = colour.color_ramp.elements
        keys[0].color = (0.11, 0.008, 0.0007, 1)
        keys.new(0.121).color = (1.0, 0.163, 0.001, 1)
        keys.new(0.31).color = (1.0, 0.334, 0.007, 1)
        keys.new(0.57).color = (1.0, 0.58, 0.026, 1)
        keys[-1].color = (1.0, 0.81, 0.32, 1)
        link(fire, colour.inputs[0])
        link(colour.outputs[0], vol.inputs["Emission Color"])
        emit = nodes.new("ShaderNodeValue")
        link(product(tree, fire, emit.outputs[0]), vol.inputs["Emission Strength"])
    link(density, vol.inputs["Density"])

    def pose(f, cold):
        ob.hide_render = cold or f < start
        elapsed = max(0, f - start)
        strength.outputs[0].default_value = (
            4.25 * ramp(f, start, start + 36) if column else 4.32
        )
        speed = (-0.026, -0.064, -0.123) if column else (-0.008, -0.014, -0.071)
        offset.inputs[1].default_value = Vector(speed) * elapsed
        noise.inputs["W"].default_value = elapsed * (0.013 if column else 0.038)
        if not column:
            emit.outputs[0].default_value = 9 + 19 * ramp(f, FLAME + 1, FLAME + 41)

    return pose


def wear(ob, path):
    """Isolate the masks on the opened house. Never adjust a neighbour's materials."""
    image = bpy.data.images.load(str(path), check_existing=True)
    image.colorspace_settings.name = "Non-Color"
    factors = []
    for slot in ob.material_slots:
        m = slot.material.copy()
        slot.material = m
        tree = m.node_tree
        nodes = tree.nodes
        link = tree.links.new
        bsdf = nodes.get("Principled BSDF")
        if not bsdf:
            raise ValueError(m.name)
        uv = nodes.new("ShaderNodeUVMap")
        uv.uv_map = "RoomWear"
        sample = nodes.new("ShaderNodeTexImage")
        sample.image = image
        sample.extension = "CLIP"
        link(uv.outputs[0], sample.inputs[0])
        split = nodes.new("ShaderNodeSeparateColor")
        link(sample.outputs[0], split.inputs[0])
        base = bsdf.inputs["Base Color"]
        if slot.material.name.startswith("ValeFracture"):
            tex = nodes.new("ShaderNodeTexCoord")
            grain = nodes.new("ShaderNodeTexNoise")
            grain.inputs["Scale"].default_value = 9.4
            grain.inputs["Detail"].default_value = 5
            grain.inputs["Roughness"].default_value = 0.74
            link(tex.outputs["Object"], grain.inputs["Vector"])
            wash = nodes.new("ShaderNodeMixRGB")
            wash.blend_type = "MULTIPLY"
            wash.inputs[0].default_value = 0.72
            link(base.links[0].from_socket, wash.inputs[1])
            link(scale(tree, grain.outputs[0], 0.28, 0.67), wash.inputs[2])
            link(wash.outputs[0], base)
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.43
            bump.inputs["Distance"].default_value = 0.017
            link(grain.outputs[0], bump.inputs["Height"])
            link(bump.outputs[0], bsdf.inputs["Normal"])
        shade = nodes.new("ShaderNodeValue")
        burn = nodes.new("ShaderNodeValue")
        factors.append((shade, burn))
        for i, tint, weight in [
            (0, (0.31, 0.267, 0.215, 1), shade),
            (1, (0.34, 0.31, 0.286, 1), burn),
            (2, (0.131, 0.115, 0.104, 1), burn),
        ]:
            mix = nodes.new("ShaderNodeMixRGB")
            mix.blend_type = "MULTIPLY" if i < 2 else "MIX"
            link(product(tree, split.outputs[i], weight.outputs[0]), mix.inputs[0])
            if base.is_linked:
                link(base.links[0].from_socket, mix.inputs[1])
            else:
                mix.inputs[1].default_value = base.default_value
            mix.inputs[2].default_value = tint
            link(mix.outputs[0], base)

    def pose(f, cold):
        for shade, burn in factors:
            shade.outputs[0].default_value = 1.0 if cold else ramp(f, FLAME, 144)
            burn.outputs[0].default_value = 1.0 if cold else ramp(f, 88, 195)

    return pose


LAMPS = ((7.38, -5.04, 4.06), (6.36, -2.91, 4.23), (5.16, -3.53, 6.57))


def lamps(sc, origin):
    bulbs = []
    for i, p in enumerate([*LAMPS, (CONTACT[0] + 0.64, *CONTACT[1:])]):
        lamp = bpy.data.lights.new("Broken opening", "POINT")
        lamp.color = (1, 0.292, 0.029) if i != 3 else (1.0, 0.557, 0.223)
        lamp.shadow_soft_size = (0.39, 0.58, 0.67, 0.55)[i]
        lamp.use_custom_distance = True
        lamp.cutoff_distance = 14
        obj = bpy.data.objects.new(lamp.name, lamp)
        obj.location = origin + Vector(p)
        sc.collection.objects.link(obj)
        bulbs.append(lamp)

    def pose(f, cold):
        for i, (lo, hi, energy) in enumerate(
            [(54, 84, 717), (50, 90, 1094), (88, 151, 628)]
        ):
            bulbs[i].energy = (
                0 if cold else ramp(f, lo, hi) * energy * flicker(f, 3 * i)
            )
        bulbs[-1].energy = {0: 17900, 1: 4220, 2: 807}.get(f - HIT, 0)

    return pose
