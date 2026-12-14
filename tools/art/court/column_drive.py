"""Photograph the new fleet with the six reimported character variants."""
from math import radians,tan,pi,degrees
from pathlib import Path
import sys,json
import bpy
from mathutils import Matrix
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from column_fleet import R,K,AXLES,build
from column_cast import OUT,imported,bearing,view,place
from patrol_export import field_edges
from patrol_pose import vectors
from patrol_render import start,aim
from patrol_road import roadside
from suspension import RIDES,crossing

FPS=24


def set_up(width,height,samples):
    scene=start(width,height,samples)
    if '--gpu' in sys.argv:
        device=bpy.context.preferences.addons['cycles'].preferences
        device.compute_device_type='OPTIX'
        device.refresh_devices()
        if any(d.use and d.type=='OPTIX' for d in device.devices):
            scene.cycles.device='GPU'
    roadside(scene,True)
    scene.view_settings.exposure = .38
    for lamp in scene.objects:
        if lamp.type=='LIGHT' and lamp.data.type=='AREA':
            lamp.hide_render=True
    return scene


def test_clearance(wheels,samples):
    # Transform the wheel centres into body space for a conservative check
    # against the four inner arch segments, including the inclined returns.
    gaps,clearance=[],[]
    edges=[[(139,344),(214,269),(352,269),(407,331),(427,385)],
           [(939,385),(960,332),(1014,273),(1143,273),(1189,317)]]
    for (wheel,offset),outline in zip(wheels,edges):
        pts=vectors(wheel.data)
        limits=(np.array(outline)-(680,434))*(K,-K)
        for d,_,pitch in samples:
            plane=pts[:,2]*np.cos(d/R)-pts[:,0]*np.sin(d/R)+R
            for sign in [-1,1]:
                gaps.append(float(plane[sign*pts[:,1]>.70].min()))
            hub=np.array([offset*np.cos(pitch),-offset*np.sin(pitch)])
            for a,b in zip(limits,limits[1:]):
                axis=b-a
                point=a+axis*np.clip(np.dot(hub-a,axis)/np.dot(axis,axis),0,1)
                clearance.append(float(np.linalg.norm(point-hub)-R))
    report=dict(frames=len(samples),gap_mm=max(map(abs,gaps))*1000,arch_mm=min(clearance)*1000,
                up=degrees(max(v[2] for v in samples)),down=degrees(min(v[2] for v in samples)))
    print(report,flush=True)
    if report['arch_mm']<5 or report['gap_mm']>1.5:
        raise ValueError('Inspect wheel path')
    return report


def drive(team,test,movie):
    scene=set_up(1024 if test or movie else 2048,576 if test or movie else 1152,4 if test or movie else 12)
    scene.render.fps=FPS
    body,wheels=build(team)
    samples=list(crossing(RIDES[team],3.22,FPS))
    stats=test_clearance(wheels,samples)
    i=2 if team=='edp' else 1
    fig=imported(team,i)
    place(fig,3.92,-.12,-21 if team=='edp' else -14)
    bearing(fig,team,i,'stand')
    cam=aim((5.7,-10.,1.52),(.45,1.85,1.16),55)
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=11.2
    cam.data.dof.aperture_fstop=11.
    for frame,(d,speed,pitch) in enumerate(samples,1):
        body.location.x=d-10
        body.location.y=2.14
        body.rotation_euler.y=-pitch
        for wheel,axle in wheels:
            wheel.location.x=axle+d-10
            wheel.location.y=body.location.y
            wheel.rotation_euler.y=d/R
        cam.location.x=d-4.3
        for ob in [cam,body,*[wh for wh,x in wheels]]:
            ob.keyframe_insert(data_path='location',frame=frame)
            ob.keyframe_insert(data_path='rotation_euler',frame=frame)
    head=fig.pose.bones['Head']
    basis=head.bone.matrix_local.to_3x3()
    rest=head.rotation_quaternion.copy()
    for frame,angle in ((1,-27),(65,-25),(97,-10),(124,6),(144,4)):
        head.rotation_quaternion=(basis.transposed() @ Matrix.Rotation(radians(angle),3,'Z') @ basis).to_quaternion() @ rest
        head.keyframe_insert(data_path='rotation_quaternion',frame=frame)
    scene.frame_end=len(samples)
    scene.frame_set(133)
    if movie:
        folder=OUT/(team+'-drive')
        folder.mkdir(exist_ok=True)
        (folder/'motion.json').write_text(json.dumps(stats,indent=2))
        scene.render.filepath=str(folder/'Frame')
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(team+'-drive.blend')),relative_remap=False)
        bpy.ops.render.render(animation=True)
    else:
        view(scene,team+('-roadcheck' if test else '-drive'))


def distance():
    scene=set_up(1920,1080,7)
    ground=bpy.data.objects['Verge']
    ground.scale=(3,3,1)
    field_edges(ground)
    for c in ground.data.uv_layers[0].data:
        c.uv *= 3
    for team,s in [('adc',-1),('edp',1)]:
        body,wheels=build(team)
        for ob in [body]+[w[0] for w in wheels]:
            ob.location.x+=s*5.8
            ob.location.y+=2.4
        for i,style in enumerate(('stand','step','watch','stride','step','stand')):
            j=(1,2,0,2,1,2)[i]
            fig=imported(team,j)
            place(fig,s*(2.4+i*1.36),(-1.54,-.52,-2.2,.17,-1.3,-.28)[i],(34,63,151,194,-19,98)[i]*s)
            bearing(fig,team,j,style)
    for height,pitch in ((40,42.18),(90,50)):
        cam=aim((0,-height/tan(radians(pitch)),height),(0,0,0),36/(2*tan(radians(25))))
        cam.data.sensor_width=36
        view(scene,'range'+str(height),height==40)


if __name__=='__main__':
    if '--range' in sys.argv:
        distance()
    else:
        for team in RIDES:
            drive(team,'--test' in sys.argv,'--movie' in sys.argv)
