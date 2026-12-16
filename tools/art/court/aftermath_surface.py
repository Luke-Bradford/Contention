"""Bake the scratch and burn masks onto the existing material in staging."""

import bpy
import numpy as np

from aftermath_scars import scars, SPAN, EDGE, ease
from junction_stage import LEAD
from mobility import CONTACT


def scratch(sc):
    rgb = scars()
    image = bpy.data.images.new("Drag and ash", EDGE, EDGE, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    pixels = np.ones((EDGE, EDGE, 4), "f")
    pixels[:, :, :3] = rgb
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    guide = bpy.data.objects.new("Scrape origin", None)
    sc.collection.objects.link(guide)
    guide.matrix_world = LEAD
    amounts = []
    for slot in sc.objects["SM_ValeStreet"].material_slots:
        if not slot.material or not slot.material.use_nodes:
            continue
        m = slot.material.copy()
        slot.material = m
        tree = m.node_tree
        surface = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not surface:
            continue
        base = surface.inputs["Base Color"]
        if not base.is_linked:
            continue
        add, wire = tree.nodes.new, tree.links.new
        pos = add("ShaderNodeTexCoord")
        pos.object = guide
        move = add("ShaderNodeVectorMath")
        move.operation = "MULTIPLY_ADD"
        move.inputs[1].default_value = (1 / SPAN, 1 / SPAN, 1)
        move.inputs[2].default_value = (0.5, 0.5, 0)
        wire(pos.outputs["Object"], move.inputs[0])
        tex = add("ShaderNodeTexImage")
        tex.image = image
        tex.extension = "CLIP"
        wire(move.outputs[0], tex.inputs[0])
        split = add("ShaderNodeSeparateColor")
        wire(tex.outputs[0], split.inputs[0])
        last = base.links[0].from_socket
        for channel, colour in enumerate(
            ((0.18, 0.135, 0.12, 1), (0.38, 0.35, 0.32, 1), (0.061, 0.058, 0.062, 1))
        ):
            factor = add("ShaderNodeMath")
            factor.operation = "MULTIPLY"
            wire(split.outputs[channel], factor.inputs[0])
            amounts.append((channel, factor.inputs[1]))
            mix = add("ShaderNodeMixRGB")
            if channel != 1:
                mix.blend_type = "MULTIPLY"
            wire(factor.outputs[0], mix.inputs[0])
            wire(last, mix.inputs[1])
            mix.inputs[2].default_value = colour
            last = mix.outputs[0]
        wire(last, base)

    if len(amounts) < 6:
        raise ValueError("Missing road or verge shader")

    def show(case, f):
        damage = case == "aftermath"
        weights = (
            ease((f - CONTACT) / 18) * damage,
            0.67 * ease((f - CONTACT - 4) / 17) * damage,
            float(case == "burnt"),
        )
        for channel, value in amounts:
            value.default_value = float(weights[channel])

    return show


def ash(ob):
    # Retain oxide and paint variation under cracked white ash.
    tree = ob.data.materials[0].node_tree
    add, wire = tree.nodes.new, tree.links.new
    shader = tree.nodes["Principled BSDF"]
    base = shader.inputs["Base Color"]
    grain = add("ShaderNodeTexNoise")
    wire(add("ShaderNodeTexCoord").outputs["Object"], grain.inputs[0])
    grain.inputs["Scale"].default_value = 2.1
    grain.inputs["Detail"].default_value = 7
    grain.inputs["Roughness"].default_value = 0.73
    ramp = add("ShaderNodeValToRGB")
    a, b = ramp.color_ramp.elements
    a.position, b.position = 0.33, 0.72
    a.color, b.color = (0.04, 0.05, 0.06, 1), (0.32, 0.29, 0.24, 1)
    ramp.color_ramp.elements.new(0.54).color = (0.12, 0.135, 0.15, 1)
    ramp.color_ramp.elements.new(0.61).color = (0.56, 0.57, 0.59, 1)
    wire(grain.outputs[0], ramp.inputs[0])
    mix = add("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.94
    wire(base.links[0].from_socket, mix.inputs[1])
    wire(ramp.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], base)
    shader.inputs["Metallic"].default_value = 0.12
