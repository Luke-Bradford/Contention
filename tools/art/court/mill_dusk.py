"""Two static night exposures for the art review. No map power logic."""
import bpy
from math import radians
from mathutils import Vector

from mill_layers import in_patch
from vale_plan import centre, height


def glow(name, rgb, energy):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    light = nodes.new('ShaderNodeEmission')
    light.inputs[0].default_value = (*rgb, 1)
    light.inputs[1].default_value = energy
    material.node_tree.links.new(light.outputs[0], nodes['Material Output'].inputs[0])
    return material


def lamp(scene, label, p, target, colour, watts, spread):
    data = bpy.data.lights.new(label, type='SPOT')
    data.energy = watts
    data.color = colour
    data.shadow_soft_size = .225
    data.spot_size = radians(spread)
    data.spot_blend = .78
    obj = bpy.data.objects.new(label, data)
    scene.collection.objects.link(obj)
    obj.location = p
    obj.rotation_euler = (Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()


def night(scene):
    # The daytime mist compositor mixes in a bright sky regardless of exposure.
    scene.render.use_compositing = False
    sun = scene.objects['Sun']
    sun.data.energy = .069
    sun.data.color = (.508, .67, 1.)
    sun.data.angle = .125
    sun.rotation_euler = (.82, .05, -.58)
    sky = scene.world.node_tree
    back = sky.nodes['Background']
    for link in list(back.inputs[0].links):
        sky.links.remove(link)
    back.inputs[0].default_value = (.36, .507, .82, 1.)
    back.inputs['Strength'].default_value = .036
    scene.view_settings.exposure = 4.14


def lit(scene):
    warm = (1., .512, .222)
    lamp_glass = glow('Streetlamp diffuser', warm, 9.)
    street = scene.objects['SM_ValeStreet']
    m = street.data
    m.materials.append(lamp_glass)
    feeders = {}
    for y in (450, 484, 515, 552):
        x, z = centre(y)-4.97, height(centre(y)-4.97, y)+.106
        feeders[y] = (x+1.5, y, z+7.142)
        lamp(scene, 'Road light', (x+1.5, y, z+6.81), (x+4.93,y,z), warm, 385., 139)
    for f in m.polygons:
        p = street.matrix_world @ f.center
        if round(p.y) in feeders and (p-Vector(feeders[round(p.y)])).length < .307:
            f.material_index = len(m.materials)-1
    # Light selected rooms. Filter by floor and wall position so both triangles
    # of each visible pane have the same light. Keep most windows dark.
    glass = glow('Lit room', (1., .58, .301), .48)
    for obj in list(scene.objects):
        if obj.type!='MESH' or 'Weather' not in obj or not in_patch(*obj.location[:2]):
            continue
        slots = [i for i, mat in enumerate(obj.data.materials) if mat.name.startswith('OpaqueGlazing')]
        if not slots:
            continue
        obj.data = obj.data.copy()
        mesh = obj.data
        mesh.materials.append(glass)
        for f in mesh.polygons:
            if f.material_index not in slots:
                continue
            p = obj.matrix_world @ f.center
            upper = p.z-obj.location.z > 3.
            if (upper and p.x>obj.location.x) or (not upper and p.x<=obj.location.x):
                f.material_index = len(mesh.materials)-1
    for x,y,dx,dy in [(525.4,494.8,-2.,0.), (525.4,491.4,-2.,0.), (498.8,441.5,0.,-2.),
                      (502.7,448.7,2.,0.), (475.,526.44,0.,-2.), (485.,476.7,0.,-2.)]:
        z = height(x,y)
        lamp(scene, 'Porch', (x,y,z+2.63), (x+dx,y+dy,z), (1., .63, .327), 16., 116)
