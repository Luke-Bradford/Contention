"""Faction transport, soldier and independent wheel motion in the same light."""
from pathlib import Path
import sys
from math import radians
import numpy as np
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from patrol_render import start, stage, output, ROOT, surface, CC0, normal, texture, aim, light
from suspension_render import parts, ARMY
from suspension import RIDES, crossing


def grasses(y0,seed,count=4800):
    rng = np.random.default_rng(seed)
    roots = rng.uniform((-14.,y0,-.014),(14.,y0+3,.0),(count,3))
    heights = rng.uniform(.064,.28,count)
    roots = np.repeat(roots,8,axis=0)
    height = np.repeat(heights,8)*rng.uniform(.44,1.2,len(roots))
    roots[:,:2] += rng.normal(0,.035,(len(roots),2))
    delta = rng.normal(0,.086,roots.shape)
    delta[:,2] = height
    up = delta.copy()
    up[:,:2] *= .20
    up[:,2] *= .60
    width = np.cross(delta,(0,0,1.))
    width *= .004 / np.maximum(.054,np.linalg.norm(width,axis=1,keepdims=True))
    vertices = np.stack([roots-width,roots+width,roots+up+width*.65,roots+up-width*.65,roots+delta],axis=1)
    index = np.arange(len(roots))[:,None]*5
    quads = (index+[0,1,2,3]).tolist()
    tips = (index+[3,2,4]).tolist()
    mesh = bpy.data.meshes.new('Seed heads')
    mesh.from_pydata(vertices.reshape(-1,3).tolist(),[],quads+tips)
    obj = bpy.data.objects.new('Wayside',mesh)
    bpy.context.collection.objects.link(obj)
    for c in ((.075,.082,.025),(.22,.194,.06),(.155,.145,.049),(.09,.106,.04)):
        mesh.materials.append(surface('Bent grass',c)[0])
    mesh.polygons.foreach_set('material_index',np.tile(rng.integers(0,4,len(roots),dtype=np.int32),2))
    mesh.update()


def roadside(scene,fleet):
    stage(scene,True)
    floor = bpy.data.objects['Verge']
    tree = floor.data.materials[0].node_tree
    albedo = tree.nodes['Principled BSDF'].inputs[0]
    dust = tree.nodes.new('ShaderNodeMixRGB')
    dust.blend_type = 'MULTIPLY'
    dust.inputs[0].default_value = 1.
    dust.inputs[2].default_value = (.41,.33,.24,1)
    tree.links.new(albedo.links[0].from_socket,dust.inputs[1])
    tree.links.new(dust.outputs[0],albedo)
    # Let the distant shoulder roll gradually out of sight.
    floor.scale.x = 1.7
    floor.scale.y = .54 if fleet else .25
    floor.location.y = -4 if fleet else -2
    grasses(5.7 if fleet else 1.6,7)
    if fleet:
        grasses(-4.65,18,1600)
    else:
        grasses(-4.2,20,270)
    bpy.ops.object.light_add(type='SUN')
    sun = bpy.context.object
    sun.data.energy = 1.25
    sun.data.angle = radians(9)
    sun.data.color = (1,.92,.74)
    sun.rotation_euler = (radians(27),radians(-31),radians(52))


def weather(team,body,wheels):
    # Existing fleet ORM channels for roughness and metal, plus a band of
    # road dirt. Object coordinates follow the cab at all suspension angles.
    tree = body.data.materials[0].node_tree
    bsdf = tree.nodes['Principled BSDF']
    node = tree.nodes.new
    link = tree.links.new
    orm = texture(tree,ARMY/team/'orm.png',True)
    split = node('ShaderNodeSeparateXYZ')
    link(orm.outputs[0],split.inputs[0])
    link(split.outputs[1],bsdf.inputs['Roughness'])
    link(split.outputs[2],bsdf.inputs['Metallic'])
    coords = node('ShaderNodeTexCoord')
    xyz = node('ShaderNodeSeparateXYZ')
    link(coords.outputs['Object'],xyz.inputs[0])
    noise = node('ShaderNodeTexNoise')
    link(coords.outputs['Object'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value = 6.6
    noise.inputs['Detail'].default_value = 7
    height = node('ShaderNodeMath')
    height.operation = 'SUBTRACT'
    link(noise.outputs[0],height.inputs[0])
    link(xyz.outputs[2],height.inputs[1])
    dirt = node('ShaderNodeMapRange')
    link(height.outputs[0],dirt.inputs[0])
    dirt.inputs[1].default_value = -.10
    dirt.inputs[2].default_value = .94
    dirt.inputs[4].default_value = .35
    dust = node('ShaderNodeMixRGB')
    dust.inputs[2].default_value = (.145,.102,.058,1)
    link(dirt.outputs[0],dust.inputs[0])
    link(bsdf.inputs[0].links[0].from_socket,dust.inputs[1])
    link(dust.outputs[0],bsdf.inputs[0])
    # Wheel material has a separate object origin. Keep its dirt rotationally
    # fixed to the tread, without a light stripe across the tyre.
    tyre = body.data.materials[0].copy()
    tyre.name = team+' | Rubber'
    tyre.node_tree.nodes[dirt.name].inputs[4].default_value = .13
    for wheel, *_ in wheels:
        wheel.data.materials[0] = tyre


def fleet(team,test,animate):
    from patrol_pose import actor
    size = (1024,576) if test or animate else (1920,1080)
    scene = start(*size,3 if test or animate else 12)
    if '--gpu' in sys.argv:
        device = bpy.context.preferences.addons['cycles'].preferences
        device.compute_device_type = 'OPTIX'
        device.refresh_devices()
        if any(d.use and d.type=='OPTIX' for d in device.devices):
            scene.cycles.device = 'GPU'
            scene.cycles.samples = 6 if test or animate else 20
    roadside(scene,True)
    body,wheels,base = parts(team)
    weather(team,body,wheels)
    figure = actor(team,'watch' if team=='adc' else 'stand',4.25,-.22,-18 if team=='adc' else -10)
    mid = body.location.x
    samples = list(crossing(RIDES[team],base))
    camera = aim((6.8,-11.,1.33),(.47,1.76,1.28),58)
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = 11
    for frame,(d,speed,pitch) in enumerate(samples,1):
        offset = d-10
        body.location.x = offset+mid
        body.location.y = 2.23
        body.rotation_euler.y = -pitch
        for wheel,x,r in wheels:
            wheel.location.x = x+offset
            wheel.location.y = body.location.y
            wheel.rotation_euler.y = d/r
        camera.location.x = 6.8+offset
        camera.data.dof.focus_distance = 13.0
        for item in [body,camera,*(w[0] for w in wheels)]:
            item.keyframe_insert(data_path='location',frame=frame)
            item.keyframe_insert(data_path='rotation_euler',frame=frame)
    # Track the arrival with a small independent head turn.
    head = figure.pose.bones['Head']
    basis = head.bone.matrix_local.to_3x3()
    rest = head.rotation_quaternion.copy()
    from mathutils import Matrix
    for frame,angle in [(1,-31),(82,-31),(122,-10),(157,0),(180,-3)]:
        delta = basis.transposed() @ Matrix.Rotation(radians(angle),3,'Z') @ basis
        head.rotation_quaternion = delta.to_quaternion() @ rest
        head.keyframe_insert(data_path='rotation_quaternion',frame=frame)
    scene.frame_end = len(samples)
    scene.frame_set(155)
    if animate and not test:
        folder = ROOT/(team+'-road')
        folder.mkdir(exist_ok=True)
        scene.render.filepath = str(folder/'Frame')
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/(team+'-road.blend')),relative_remap=False)
        bpy.ops.render.render(animation=True)
    else:
        output(scene,team+('-road-test' if test else '-road'))


if __name__=='__main__':
    for team in RIDES:
        fleet(team, '--test' in sys.argv, '--movie' in sys.argv)
