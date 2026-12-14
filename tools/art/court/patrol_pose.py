"""Private review skeleton. Bind in metres, +Z upright, -Y forward."""
from math import radians
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Euler
sys.path.insert(0,str(Path(__file__).resolve().parent))
from patrol_render import character, start, stage, aim, output, place


def ramp(x, a, b):
    t = np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


def vectors(mesh):
    co = np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',co)
    return co.reshape(-1,3)


def bind(ob):
    mesh = ob.data
    edp = ob.name.startswith('EDP')
    rig = bpy.data.armatures.new(ob.name+' | Pose')
    figure = bpy.data.objects.new(rig.name,rig)
    bpy.context.collection.objects.link(figure)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = figure
    figure.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    def bone(name,head,tail,parent=None):
        b = rig.edit_bones.new(name)
        b.head,b.tail = head,tail
        if parent:
            b.parent = rig.edit_bones[parent]
    bone('Hips',(0,0,.91),(0,0,1.08))
    bone('Spine',(0,0,1.08),(0,0,1.49),'Hips')
    neck = 1.58 if edp else 1.605
    bone('Head',(0,-.018,neck),(0,-.036,neck+.22),'Spine')
    elbow = 1.175 if edp else 1.222
    wrist = .937 if edp else .984
    knee = .535 if edp else .568
    for s,n in ((1,'.L'),(-1,'.R')):
        sh,el,wr = (s*.181,.008,1.47),(s*.268,.012,elbow),(s*.315,-.032,wrist)
        bone('Arm'+n,sh,el,'Spine')
        bone('Forearm'+n,el,wr,'Arm'+n)
        bone('Glove'+n,wr,(s*.31,-.083,wrist-.125),'Forearm'+n)
        hip,patella,ankle = (s*.093,0,.947),(s*.125,-.019,knee),(s*.143,0,.135)
        bone('Thigh'+n,hip,patella,'Hips')
        bone('Shin'+n,patella,ankle,'Thigh'+n)
        bone('Boot'+n,ankle,(s*.156,-.155,.044),'Shin'+n)
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.display_type = 'STICK'
    x,y,z = vectors(mesh).T
    arm = np.empty(len(x),'f')
    mesh.attributes['Sleeves'].data.foreach_get('value',arm)
    # The deltoid moves from the chest to the arm over the shoulder cap.
    arm *= ramp(z,1.541,1.363)
    head = ramp(z,neck-.029,neck+.064)
    spine = ramp(z,1.035,1.16)
    legs = ramp(z,1.014,.802)
    total = np.zeros_like(z)
    def skin(name, w):
        total[:] += w
        g = ob.vertex_groups.new(name=name)
        groups = np.rint(w*200).astype('i')
        ids = np.flatnonzero(groups)
        ids = ids[np.argsort(groups[ids])]
        for ix in np.split(ids,np.nonzero(np.diff(groups[ids]))[0]+1):
            if ix.size:
                g.add(ix.tolist(),float(groups[ix[0]])/200.,'REPLACE')
    skin('Head',head)
    skin('Spine',spine*(1-head)*(1-arm))
    skin('Hips',(1-legs)*(1-spine)*(1-arm))
    for s,n in ((1,'.L'),(-1,'.R')):
        hand = ramp(z,wrist+.032,wrist-.033)
        lower = ramp(z,elbow+.083,elbow-.072)
        w = arm*(x*s>0)
        skin('Arm'+n,w*(1-lower))
        skin('Forearm'+n,w*lower*(1-hand))
        skin('Glove'+n,w*hand)
        w = (1-arm)*legs*ramp(s*x,-.034,.034)
        below = ramp(z,knee+.10,knee-.083)
        boot = ramp(z,.231,.16)
        skin('Thigh'+n,w*(1-below))
        skin('Shin'+n,w*below*(1-boot))
        skin('Boot'+n,w*boot)
    if np.max(abs(total-1))>.001:
        raise ValueError('Check influence partition')
    mod = ob.modifiers.new('Cloth and equipment','ARMATURE')
    mod.object = figure
    mod.use_deform_preserve_volume = True
    ob.parent = figure
    return figure


def pose(figure, style):
    def set_bone(name, angles):
        p = figure.pose.bones[name]
        basis = p.bone.matrix_local.to_3x3()
        delta = Euler(tuple(map(radians,angles)),'XYZ').to_matrix()
        p.rotation_quaternion = (basis.transposed() @ delta @ basis).to_quaternion()
    walking = style in ('step','stride')
    lead = 1 if style in ('step','watch') else -1
    set_bone('Spine',(6 if walking else 2,lead*1.6,lead*(7 if walking else -5)))
    set_bone('Head',(-3 if walking else 1.5,-lead*3,lead*(-17 if walking else 24)))
    for s,n in ((1,'.L'),(-1,'.R')):
        ahead = s==lead
        if walking:
            upper, fore = (16,-20) if ahead else (-8,-24)
            thigh,shin,boot = (-22,11,11) if ahead else (16,25,-19)
        else:
            upper, fore = (6,-17) if ahead else (11,-33)
            thigh,shin,boot = (-9,10,-1) if ahead else (4,5,-9)
        set_bone('Arm'+n,(upper,s*(3.5 if ahead else 2.6),-s*6))
        set_bone('Forearm'+n,(fore,s*1.5,-s*9))
        set_bone('Glove'+n,(6,-s*2,0))
        set_bone('Thigh'+n,(thigh,(3 if walking else 0)*s,0))
        set_bone('Shin'+n,(shin,0,0))
        set_bone('Boot'+n,(boot,(-3 if walking else 0)*s,s*5))
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ob = max((obj for obj in figure.children if obj.type=='MESH'),key=lambda obj:obj.dimensions.z)
    pts = vectors(ob.evaluated_get(deps).data)
    x,_,z = vectors(ob.data).T
    floors = [float(pts[(x*s>0)&(z<.14),2].min()) for s in (-1,1)]
    print(style,'sole heights (m)',floors,flush=True)
    figure.location.z = -min(floors)


def actor(team,style,x,y,angle):
    fig = bind(character(team))
    place(fig,x,y,angle)
    pose(fig,style)
    return fig


def pair(test):
    scene = start(1280 if test else 2048,980 if test else 1568,4 if test else 12)
    from patrol_road import roadside
    roadside(scene,False)
    actor('adc','step',-.47,-.02,14)
    actor('edp','stand',.48,.09,-14)
    portrait_camera()
    output(scene,'pair-test' if test else 'pair',not test)


def portrait_camera():
    cam = aim((0,-5.4,1.24),(0,0,.929),73)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 5.31
    cam.data.dof.aperture_fstop = 8.


if __name__=='__main__':
    pair('--test' in sys.argv)
