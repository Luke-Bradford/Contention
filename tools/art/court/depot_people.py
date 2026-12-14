"""Assemble the six scenario teams using original rigged crew."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector,Matrix,Euler
from math import radians
sys.path.insert(0,str(Path(__file__).resolve().parent))
from depot_data import battle,FOOT
from depot_gear import baggage,canvas
from patrol_pose import pose
from column_cast import imported,place,bearing,carry,PROPS
from depot_parts import Parts,ROOT,aim,photograph,scene,helmet,attach,STEEL,DARK,RUBBER,FABRIC


def member(team,i):
    fig=imported(team,i)
    body,head,prop=sorted(fig.children,key=lambda ob:ob.dimensions.z,reverse=True)
    if head.dimensions.x>.35:
        head,prop=prop,head
    helmet(fig,head,team,i)
    return fig,prop


def study(team,test):
    sc=scene(1430 if test else 2160,644 if test else 978,5 if test else 14)
    for i in range(3):
        if '--baseline' in sys.argv:
            fig=imported(team,i)
            prop=max(fig.children,key=lambda ob:ob.dimensions.x)
        else:
            fig,prop=member(team,i)
        prop.hide_render=True
        place(fig,(i-1)*.46,0,(15,-34,68)[i])
    cam=aim((0,-3.16,1.69),(0,0,1.587),81)
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=3.2
    cam.data.dof.aperture_fstop=15
    if '--baseline' in sys.argv:
        photograph(sc,team+'-earlier')
    else:
        photograph(sc,team+('-fit' if test else '-shells'),not test)


def alternate(team,k,fig,prop,transform):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.fbx_import(filepath=str(PROPS/(k+'_'+team+'.fbx')))
    ob,=bpy.context.selected_objects
    ob.data.transform(transform @ ob.matrix_world)
    ob.matrix_world=Matrix.Identity(4)
    ob.data.materials.clear()
    ob.data.materials.append(prop.data.materials[0])
    attach(ob,fig,'Spine')


def rest(fig):
    from patrol_pose import vectors
    import numpy as np
    def rotate(name,angle):
        p=fig.pose.bones[name]
        basis=p.bone.matrix_local.to_3x3()
        p.rotation_quaternion=(basis.transposed() @ Matrix.Rotation(radians(angle),3,'X') @ basis).to_quaternion()
    for name,angle in [('Thigh.L',4),('Boot.R',4),('Spine',11),('Arm.R',-10),
                       ('Forearm.R',-42),('Arm.L',-2),('Forearm.L',-24)]:
        rotate(name,angle)
    ob=max(fig.children,key=lambda o:o.dimensions.z)
    x,_,z=vectors(ob.data).T
    left=(x>0)&(z<.23)
    right=(x<0)&(z<.23)
    knee=(x>0)&(z>.34)&(z<.73)
    def contact(a,b):
        rotate('Thigh.R',a)
        rotate('Shin.R',-a-4)
        rotate('Shin.L',b)
        rotate('Boot.L',75-b)
        bpy.context.view_layer.update()
        height=vectors(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)[:,2]
        fig.location.z=-float(height.min())
        return np.array([height[right].min(),height[left].min()])-height[knee].min()
    angles=np.array([-94.,98.])
    for _ in range(5):
        error=contact(*angles)
        if max(abs(error))<.0005:break
        jacobian=np.column_stack([contact(*(angles+step))-error for step in np.eye(2)])
        angles-=np.clip(np.linalg.solve(jacobian,error),-5,5)
    if max(abs(contact(*angles)))>.001:
        raise ValueError('Knee or sole above ground')
    print('Knee fit',angles,flush=True)


def soldier(team,i,role,j,x,y,angle):
    fig,prop=member(team,i)
    place(fig,x,y,angle)
    style=('step','stand','stride','watch','stand')[j%5]
    if role=='mortar' or (role=='engineer' and j%2):
        bpy.data.objects.remove(prop,do_unlink=True)
        pose(fig,'stand' if j%2 else 'watch')
    else:
        if role in ('mg','rifle') and j==1:
            alternate(team,'lmg',fig,prop,carry(team,i))
            bpy.data.objects.remove(prop,do_unlink=True)
        if role=='at' and j!=2:
            alternate(team,'launcher',fig,prop,Matrix.Translation((-.173,.17,1.264)) @
                      Euler((0,radians(84),0)).to_matrix().to_4x4())
        bearing(fig,team,i,style)
    if (role=='mortar' and j==3) or (role=='engineer' and j==1):
        rest(fig)
    head=fig.pose.bones['Head']
    basis=head.bone.matrix_local.to_3x3()
    delta=Euler(tuple(map(radians,((11,7,12,3)[j] if role=='mortar' else 1,0,(7,-7,12,-7,3)[j%5]))))
    head.rotation_quaternion=(basis.transposed() @ delta.to_matrix() @ basis).to_quaternion()
    if role in ('engineer','recon','mortar','mg'):
        m=Parts(team)
        if j%2 or role=='engineer':
            canvas(m,(0,.173,1.49),.43,.095)
        if role=='recon' or j==1:
            m.box((.108,.207,1.34),(.104,.103,.29),2)
            m.tube((.13,.202,1.454),(.16,.215,1.94),.004,DARK,8)
        if role=='recon':
            for sign in (-1,1):
                m.tube((sign*.028,-.183,1.40),(sign*.028,-.214,1.285),.025,DARK)
                m.tube((sign*.028,-.184,1.408),(sign*.028,-.19,1.387),.021,8)
        if m.v:attach(m.finish('Section kit',.0018),fig,'Spine')
    return fig


def group(row,test):
    role=row['role']
    team=row['id'][:3]
    size=row['size']
    large=size>4
    sc=scene(1220 if test else 1920,520 if large else 790 if test else 1130,4 if test else 9)
    if large and not test:sc.render.resolution_y=820
    spread=.988 if size==3 else .918 if size==4 else .868
    centres=[(j-(size-1)/2)*spread for j in range(size)]
    for j,x in enumerate(centres):
        i=(0,1,2,1,2,0,2,1,0)[j]
        a=(24,-14,-30,26,-37,20,7,-24,32)[j]
        y=(.31,-.14,.19,-.24,.34,-.2,.18,-.12,.31)[j]
        if role=='mortar':
            a=(56,12,-24,-50)[j]
            y=(.05,.58,.51,-.08)[j]
        if role=='at':a=(47,14,-29)[j]
        if role=='recon':a=(58,13,-25,-66)[j]
        if role=='engineer':a=(19,63,-12,23,-64,8,28,-42)[j]
        soldier(team,i,role,j,x+(.10 if role=='mortar' and j==3 else 0),y,a)
    equip=baggage(team,role)
    if equip:place(equip,-.82 if role=='mg' else -.16,-.75 if role=='mortar' else -.61,-12)
    width=max(size*spread+.70,3.80)
    cam=aim((0,-width*1.84,1.57 if role!='mortar' else 1.81),(0,0,.94),64)
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=width*1.84
    cam.data.dof.aperture_fstop=11
    if len([ob for ob in sc.objects if ob.type=='ARMATURE'])!=size:raise ValueError(role)
    photograph(sc,row['id']+('-test' if test else ''),not test)


if __name__=='__main__':
    for team in ('adc','edp'):
        if '--team' in sys.argv and team!=sys.argv[sys.argv.index('--team')+1]:
            continue
        if '--units' in sys.argv:
            for row in battle():
                if row['role'] in FOOT and row['id'].startswith(team) and (
                      '--only' not in sys.argv or row['role'] in sys.argv):
                    group(row,'--test' in sys.argv)
        else:
            study(team,'--test' in sys.argv)
