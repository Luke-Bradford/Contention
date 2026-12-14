"""Render painted and unpainted models with identical lens and light."""
from math import sin,cos
from mathutils import Vector
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fleet_design import STUDIES
from edp63_photo import field,landscape
from pool_review import stage,append,save
from yard_data import OUT
from patrol_render import aim,light,surface

def shoot(key):
    _,angle,distance,x,height,width=STUDIES[key]
    sc=stage(True)
    parts=append(sc,key,0,0,0,0,OUT)
    for ob in parts:
        if ob.get('state') in ('open','closed'):
            ob.hide_viewport=ob.hide_render=ob['state']=='open'
    field(sc)
    # At the far edge the ground receiver and the sky plate must have the
    # same brightness. Preserve the physical contact shadows under the model.
    tree=sc.objects['Verge'].data.materials[0].node_tree
    out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    emission=tree.nodes.new('ShaderNodeEmission')
    tree.links.new(landscape(tree),emission.inputs[0])
    emission.inputs[1].default_value=1.14
    mix=tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(out.inputs[0].links[0].from_socket,mix.inputs[1])
    tree.links.new(emission.outputs[0],mix.inputs[2])
    pos=tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(tree.nodes.new('ShaderNodeTexCoord').outputs['Window'],pos.inputs[0])
    ramp=tree.nodes.new('ShaderNodeMapRange')
    tree.links.new(pos.outputs[1],ramp.inputs[0])
    ramp.inputs[1].default_value=.372
    ramp.inputs[2].default_value=.48
    tree.links.new(ramp.outputs[0],mix.inputs[0])
    tree.links.new(mix.outputs[0],out.inputs[0])
    mud=sc.objects['Mud']
    mud.scale=(.748 if width<1 else 1,width/1.847,.812)
    sun=sc.objects['Sun']
    sun.rotation_euler=Vector((.26,.517,-.872)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=1.404
    sun.data.angle=.473
    sun.data.color=(.942,.982,1)
    light((4.36,-5.6,5.61),(0,0,1.4),5.6,456,(.968,.96,.898))
    light((-1.3,3.4,6.1),(0,0,1.4),7.4,735,(.823,.92,1))
    light((5.87,-2.93,1.62),(0.,0.,1.62),4.7,178,(1,.941,.863))
    cam=aim((x+sin(angle)*distance,-cos(angle)*distance,height+.581),(x,0,height),68)
    cam.data.dof.use_dof=False
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.118
    sc.render.resolution_x=1920
    sc.render.resolution_y=984
    sc.cycles.samples=13
    save(sc,key+'-field',OUT)
    grey=surface('Unpainted study',(.249,.245,.229),.627)[0]
    for ob in parts:
        if ob.type=='MESH':
            for slot in ob.material_slots:slot.material=grey
    sc.cycles.samples=7
    save(sc,key+'-cast',OUT)

if __name__=='__main__':
    for key in STUDIES:
        if '--only' not in sys.argv or key in sys.argv:shoot(key)
