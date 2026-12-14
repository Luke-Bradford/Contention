"""Check the rear doorway in the saved boarding poses using a posed Depot soldier."""
import sys,json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from yard_data import OUT,BUSES,PASSENGERS
from fleet_design import ROAD,TRACK
from depot_people import member,rest
from patrol_pose import vectors


def envelope(team):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fig,prop=member(team,1)
    bpy.data.objects.remove(prop,do_unlink=True)
    rest(fig)
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    cloud=[]
    for o in fig.children:
        if o.type!='MESH':continue
        geo=o.evaluated_get(deps)
        mat=np.asarray(geo.matrix_world)
        cloud.append(vectors(geo.data)@mat[:3,:3].T+mat[:3,3])
    w,depth,h=np.ptp(np.concatenate(cloud),axis=0)
    if not (.24<w<1.12 and 1.0<h<1.61):raise ValueError((team,w,h))
    return round(float(w),3),round(float(h),3)


def inspect(key,size):
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(key+'.blend')),load_ui=False)
    sc=bpy.context.scene
    for ob in sc.objects:
        if ob.get('state') in ('up','down'):
            ob.hide_viewport=ob['state']=='up'
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    shell=BVHTree.FromObject(sc.objects['Personnel compartment'],deps)
    ramp=BVHTree.FromObject(sc.objects['Ramp | Open'],deps)
    if key in BUSES:
        back=-3.647 if key=='adc_apc' else -3.436
        floor=.857
    else:
        back=-.5*(TRACK.get(key) or ROAD[key])[4]
        floor=.571
    w,h=size
    # Horizontal probes across the sill plane. Start above the raised tread.
    # This checks the opening only, not a walk cycle or passage down the aisle.
    for i in range(23):
        for j in range(41):
            y=(w+.09)*(i/22-.5)
            z=floor+.065+h*j/40
            for tree in (shell,ramp):
                if tree.ray_cast(Vector((back-.292,y,z)),Vector((1,0,0)),.544)[0] is not None:
                    raise ValueError((key,'Sill obstructed',i,j,y,z))
    return dict(width=w,height=h,rays=943)


if __name__=='__main__':
    sizes={team:envelope(team) for team in ('adc','edp')}
    print('Crouch',sizes,flush=True)
    results={}
    for key in sorted(PASSENGERS):
        if '--only' in sys.argv and key not in sys.argv:continue
        results[key]=inspect(key,sizes['adc' if key[:3] in ('adc','dsa','scu') else 'edp'])
    print('Doorways checked',len(results))
    if set(results)==PASSENGERS:(OUT/'doors.json').write_text(json.dumps(results,indent=1))
