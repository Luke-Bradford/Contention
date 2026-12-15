"""Inspect the FBX exports under low sun at game framing in Blender on CPU."""
from pathlib import Path
import math
import sys
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from combat_export import ROOT,DEST
from game_camera import config,framing


def material(ob):
    m = ob.data.materials[0]
    m.use_nodes = True
    t = m.node_tree
    bs = t.nodes.get('Principled BSDF')
    v = t.nodes.new('ShaderNodeVertexColor')
    v.layer_name = ob.data.color_attributes[0].name
    t.links.new(v.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = .81


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 5
    sc.cycles.max_bounces = 2
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    sc.render.resolution_percentage = 100
    sc.world = bpy.data.worlds.new('Sky')
    sc.world.color = (.53,.59,.69)
    bpy.ops.object.light_add(type='SUN',rotation=(math.radians(74),0,math.radians(-57)))
    sun = bpy.context.object.data
    sun.energy = 6.4
    sun.angle = .046
    sun.color = (1,.84,.67)
    bpy.ops.mesh.primitive_plane_add(size=600)
    m = bpy.data.materials.new('Earth')
    m.use_nodes = True
    bpy.context.object.data.materials.append(m)
    t = m.node_tree
    noise = t.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 184
    noise.inputs['Detail'].default_value = 6
    ramp = t.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.048,.043,.023,1)
    ramp.color_ramp.elements[1].color = (.301,.241,.143,1)
    t.links.new(noise.outputs[0],ramp.inputs[0])
    t.links.new(ramp.outputs[0],t.nodes['Principled BSDF'].inputs['Base Color'])
    bpy.ops.object.camera_add()
    sc.camera = bpy.context.object
    return sc


def inspect(sc,key,h,angle=0):
    bands,_,fov = config()
    offset,lens,_ = framing(h,bands,fov)
    cam = sc.camera
    cam.location = (offset*math.sin(angle),-offset*math.cos(angle),h)
    cam.rotation_euler = (-Vector(cam.location)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens = lens
    cam.data.sensor_width = 36
    cam.data.clip_end = 1000
    cam.data.sensor_fit = 'HORIZONTAL'
    sc.render.filepath = str(ROOT/'Review'/(key+'.png'))
    bpy.ops.render.render(write_still=True)


def put(group,label,x,y=0):
    file = DEST/group/('SM_'+label+'.fbx')
    bpy.ops.import_scene.fbx(filepath=str(file),colors_type='LINEAR',use_anim=False)
    ob, = bpy.context.selected_objects
    ob.location = (x,y,0)
    material(ob)
    return ob


def ground_marks(label,x,d):
    for i,key in enumerate(('soil','scorch')):
        bpy.ops.mesh.primitive_plane_add(size=d*2,location=(x,0,.002+i*.001))
        ob = bpy.context.object
        mat = bpy.data.materials.new(key)
        mat.use_nodes = True
        t = mat.node_tree
        bs = t.nodes['Principled BSDF']
        tex = t.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(DEST/'Textures'/f'{key}_{label}.png'))
        t.links.new(tex.outputs[0],bs.inputs['Base Color'])
        t.links.new(tex.outputs[1],bs.inputs['Alpha'])
        ob.data.materials.append(mat)


if __name__=='__main__':
    (ROOT/'Review').mkdir(exist_ok=True)
    sc = scene()
    for label,x,d in [('small',-6,1),('medium',-2,2.5),('large',5,5)]:
        put('Craters','crater_'+label,x)
        ground_marks(label,x,d)
    inspect(sc,'low_sun_150m',150)
    inspect(sc,'low_sun_18m',18)
    sc = scene()
    for i,w in enumerate(('brick_380_holed','fieldstone_600_breached','boards_on_frame_holed',
                          'concrete_panel_160_breached','pantile_on_timber_open','felt_on_slab_collapse')):
        put('Sections',w,-8+i*2.7,1 if i%2 else 0).location.z = .21 if i==4 else 0
    inspect(sc,'sections',12,.26)
    sc = scene()
    put('Vehicles','adc_mbt_burnt',-5)
    put('Vehicles','edp_mbt_turret_off',2)
    ob = put('Vehicles','edp_mbt_detached',6,1)
    ob.rotation_euler.z = 1.4
    ob.location.z = -min(p[2] for p in ob.bound_box)
    inspect(sc,'hulks',12,.47)
