"""Reopen the game handoff in the Vale lighting study at 40 and 150 metres."""
import json
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vale_proof


def weather(base, image):
    mat = base.copy()
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new
    colour = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color']
    source = colour
    if colour.is_linked:
        prev = colour.links[0].from_node
        if prev.type == 'MIX_RGB' and prev.inputs[0].is_linked:
            control = prev.inputs[0].links[0].from_node
            if control.type == 'ATTRIBUTE' and control.attribute_name == 'Weather':
                source = prev.inputs[1]
    uv = new('ShaderNodeUVMap')
    uv.uv_map = 'ValeWash'
    lookup = new('ShaderNodeTexImage')
    lookup.image = image
    link(uv.outputs[0], lookup.inputs[0])
    gain = new('ShaderNodeVectorMath')
    gain.operation = 'SCALE'
    gain.inputs['Scale'].default_value = 1.5
    link(lookup.outputs[0], gain.inputs[0])
    node = new('ShaderNodeVectorMath')
    node.operation = 'MULTIPLY'
    link(gain.outputs[0], node.inputs[0])
    if source.is_linked:
        link(source.links[0].from_socket, node.inputs[1])
    else:
        node.inputs[1].default_value = source.default_value[:3]
    link(node.outputs[0], colour)
    return mat


def replace(folder):
    scene = bpy.context.scene
    for key, row in json.loads((folder/'farmsteads.json').read_bytes())['plots'].items():
        ob = scene.objects[key]
        rec = json.loads((folder/(row['mesh']+'.json')).read_bytes())
        mats = list(ob.data.materials)
        for child in ob.children:
            if child.name == key+' gutters':
                mats.append(child.data.materials[0])
                child.hide_render = True
        if len(mats) != len(rec['slots']):
            raise ValueError('Check material binding '+key)
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.wm.fbx_import(filepath=str(folder/(row['mesh']+'.fbx')), import_colors='LINEAR')
        loaded, = bpy.context.selected_objects
        ob.data = loaded.data
        bpy.data.objects.remove(loaded, do_unlink=True)
        image = bpy.data.images.load(str(folder/row['weather']))
        image.colorspace_settings.name = 'Non-Color'
        for i, (mat, slot) in enumerate(zip(mats, rec['slots'], strict=True)):
            ob.data.materials[i] = weather(mat, image) if slot in rec['weather']['slots'] else mat


if __name__ == '__main__':
    folder = Path(sys.argv[sys.argv.index('--')+1]).resolve()
    replace(folder)
    out = folder/'preview'
    out.mkdir(exist_ok=True)
    vale_proof.SHOTS.update(farm=(482, 429, 120, 40), cottage=(484, 481, 26, 40),
                            barn=(474, 382, 145, 40))
    vale_proof.render(out, ['cottage', 'barn', 'farm', 'village'])
