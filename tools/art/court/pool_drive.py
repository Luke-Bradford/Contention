"""Loaded Packhorse. Staged axle rotation and sprung load on flat ground."""
from pathlib import Path
import math,sys,json
import numpy as np
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool_render import environment,aim
from patrol_export import field_edges
from haul import K
from yard_render import build
from yard_data import OUT,sheet
from patrol_pose import vectors
from suspension import Ride,crossing

FPS=24
FOLDER=OUT/'packhorse'
SCENE=OUT/'packhorse.blend'


def shoot():
    sc=environment(False)
    from yard_detail import lighting
    lighting(sc)
    field_edges(sc.objects['Verge'])
    sc.render.fps=FPS
    sc.render.resolution_x=1024
    sc.render.resolution_y=576
    sc.cycles.samples=3
    sc.view_settings.exposure=-.236
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.28
    before=set(sc.objects)
    row=next(r for r in sheet('adc') if r['id']=='adc_logistics')
    build(row)
    for ob in list(sc.objects):
        if any(c.name.startswith('glTF_not_exported') for c in ob.users_collection):
            bpy.data.objects.remove(ob,do_unlink=True)
    wheels=sorted([ob for ob in sc.objects if ob.name.startswith('Axle ')],key=lambda ob:ob.location.x)
    assert len(wheels)==3
    radius=wheels[0].location.z
    positions=[ob.location.x for ob in wheels]
    centre=.5*(positions[0]+positions[-1])
    span=positions[-1]-positions[0]
    ride=Ride(.94,.565,3.91,.068)
    poses=list(crossing(ride,span,FPS))
    root=bpy.data.objects.new('Loaded cab and bed',None)
    sc.collection.objects.link(root)
    pivot=Vector((centre,0,radius))
    for ob in set(sc.objects)-before-set(wheels)-{root}:
        if ob.parent in wheels:continue
        ob.parent=root
        ob.location-=pivot
    cam=aim((5.92,-14.38,6.364),(0,0,1.66),52)
    for frame,(distance,speed,pitch) in enumerate(poses,1):
        x=distance-5
        root.location=pivot+Vector((x,0,0))
        root.rotation_euler.y=-pitch
        angle=.107+.675*(frame-1)/(len(poses)-1)
        cam.location=(x+15.6*math.sin(angle),-15.6*math.cos(angle),6.42)
        cam.rotation_euler=(Vector((x,0,1.72))-cam.location).to_track_quat('-Z','Y').to_euler()
        for ob,u in zip(wheels,positions):
            ob.location.x=u+x
            ob.rotation_euler.y=distance/radius
        for ob in [root,cam,*wheels]:
            ob.keyframe_insert(data_path='location',frame=frame)
            ob.keyframe_insert(data_path='rotation_euler',frame=frame)
    sc.frame_end=len(poses)
    sc.frame_set(1)
    FOLDER.mkdir(exist_ok=True)
    sc.render.filepath=str(FOLDER/'Frame')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(SCENE),relative_remap=False)
    # Read back the evaluated animation. Check both tyres on all three axles.
    bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False)
    sc=bpy.context.scene
    root=sc.objects['Loaded cab and bed']
    wheels=[sc.objects['Axle '+str(i)] for i in range(1,4)]
    points=[vectors(ob.data) for ob in wheels]
    low,gap,angles=1.,0.,[]
    for f in range(1,sc.frame_end+1):
        sc.frame_set(f)
        angles.append(-math.degrees(root.rotation_euler.y))
        for ob,p in zip(wheels,points):
            mat=np.array(ob.matrix_world)
            z=p@mat[2,:3]+mat[2,3]
            for s in (-1,1):
                gap=max(gap,abs(float(z[p[:,1]*s>.5].min())))
            delta=root.matrix_world.inverted()@ob.matrix_world.translation
            top=(537-290)*K
            # Minimum clearance under the horizontal inner arch.
            low=min(low,top-2*radius-delta.z)
    stats=dict(up=max(angles),down=min(angles),rest=angles[-1],floor_mm=1000*gap,
               arch_mm=1000*low,frames=len(angles))
    print(stats,flush=True)
    if not (stats['up']>.6 and stats['down']<-.6 and abs(stats['rest'])<.05 and gap<.002 and low>.005):
        raise ValueError(stats)
    (FOLDER/'motion.json').write_text(json.dumps(stats,indent=1))
    if '--movie' in sys.argv:bpy.ops.render.render(animation=True)
    else:
        sc.frame_set(83)
        sc.render.filepath=str(OUT/'packhorse-test.png')
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':shoot()
