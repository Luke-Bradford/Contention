"""Connect the full-map bake to the private Vale edge study. In-memory only."""
import hashlib
import json
import os
from pathlib import Path

import bpy


def apply(folder):
    rec = json.loads((folder/'ground.json').read_text(encoding='utf-8'))
    if rec['edge_sha256'] != hashlib.sha256((folder/'edges.json').read_bytes()).hexdigest():
        raise ValueError('Rebake ground after changing edge inputs')
    mat = bpy.data.materials.get('Vale soil')
    if mat is None:
        raise ValueError('Apply the edge study first')
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bs = nodes['Principled BSDF']
    uv = nodes['parcels'].inputs[0].links[0].from_socket
    point = nodes.new('ShaderNodeNewGeometry').outputs['Position']

    def tex(path, vector, linear=False):
        n = nodes.new('ShaderNodeTexImage')
        n.image = bpy.data.images.load(str(path))
        if linear:
            n.image.colorspace_settings.name = 'Non-Color'
        n.extension = 'EXTEND' if vector == uv else 'REPEAT'
        link(vector, n.inputs[0])
        return n.outputs[0]

    def bake(key):
        path = folder/rec[key]['file']
        if hashlib.sha256(path.read_bytes()).hexdigest() != rec[key]['sha256']:
            raise ValueError(key)
        return tex(path, uv, key == 'substrate')

    split = nodes.new('ShaderNodeSeparateColor')
    link(bake('substrate'), split.inputs[0])
    rough, soil, wet = split.outputs
    link(rough, bs.inputs['Roughness'])

    def mix(a, b, factor, mode='MIX'):
        n = nodes.new('ShaderNodeMixRGB')
        n.blend_type = mode
        link(a, n.inputs[1])
        link(b, n.inputs[2])
        if isinstance(factor, float):
            n.inputs[0].default_value = factor
        else:
            link(factor, n.inputs[0])
        return n.outputs[0]

    # Bend the fine UVs and give each scan a different axis and repeat length.
    warp = nodes.new('ShaderNodeTexNoise')
    link(point, warp.inputs[0])
    warp.inputs['Scale'].default_value = .83
    distorted = mix(point, warp.outputs[1], .38, 'ADD')
    root = Path(os.environ['CONTENTION_CC0'])

    def detail(key, scale, rotation):
        mapping = nodes.new('ShaderNodeMapping')
        link(distorted, mapping.inputs['Vector'])
        mapping.inputs['Scale'].default_value = (1/scale,)*3
        mapping.inputs['Rotation'].default_value[2] = rotation
        path = root/key/(key+'_2K-JPG_Color.jpg')
        return tex(path, mapping.outputs[0])

    grass = detail('Grass004', 3.8, .13)
    loam = detail('Ground109', 4.7, -.43)
    mud = detail('Ground112', 3.37, 1.03)
    grain = mix(mix(grass, loam, soil), mud, wet)
    # Contrast the fine scan, including the millimetre-scale grass shadows.
    fine = nodes.new('ShaderNodeValToRGB')
    link(grain, fine.inputs[0])
    for element, level, value in zip(fine.color_ramp.elements, (.035, .35), (.04, .97)):
        element.position = level
        element.color = (value, value, value, 1)
    link(mix(bake('albedo'), fine.outputs[0], .62, 'OVERLAY'), bs.inputs[0])
    bump = nodes.new('ShaderNodeBump')
    link(grain, bump.inputs['Height'])
    link(rough, bump.inputs['Strength'])
    bump.inputs['Distance'].default_value = .071
    link(bump.outputs[0], bs.inputs['Normal'])
