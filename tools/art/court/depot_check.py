"""Read back every packed file and verify the crews and removable options."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from depot_data import TEAMS,CARS,battle
from depot_parts import ROOT
from patrol_pose import vectors


def validate(name,size):
    path=ROOT/(name+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    sc=bpy.context.scene
    rigs=[ob for ob in sc.objects if ob.type=='ARMATURE']
    if len(rigs)!=size:raise ValueError((name,size,len(rigs)))
    if not size:
        for option in ('Communications','Stowage'):
            ob=sc.objects['Optional | '+option]
            if ob.hide_render or not len(ob.data.polygons):raise ValueError(option)
    for rig in rigs:
        if len(rig.pose.bones)!=15:raise ValueError('Rig')
        shell,=[ob for ob in rig.children if 'Rigid shell' in ob.name]
        if not shell.vertex_groups.get('Head') or shell.dimensions.x>.29:raise ValueError(shell.name)
        if not name.endswith('shells'):
            body=max(rig.children,key=lambda o:o.dimensions.z)
            pts=vectors(body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
            world=np.array(body.matrix_world)
            floor=float((pts@world[2,:3]+world[2,3]).min())
            if abs(floor)>.003:raise ValueError((name,'floor',floor))
    for ob in sc.objects:
        if ob.type=='MESH' and not np.isfinite(vectors(ob.data)).all():
            raise ValueError(ob.name)
    for im in bpy.data.images:
        if im.source=='FILE' and im.users and not im.packed_file:raise ValueError(im.name)
    return path.name,hashlib.sha256(path.read_bytes()).hexdigest()


if __name__=='__main__':
    items=[(t+'-shells',3) for t in TEAMS]
    items += [(r['id']+'-loaded',0) if r['role'] in CARS else (r['id'],r['size']) for r in battle()]
    results=dict(validate(k,n) for k,n in items if '--people' not in sys.argv or n)
    if '--people' not in sys.argv:
        (ROOT/'checked.json').write_text(json.dumps(results,indent=1))
    print('Verified',len(results),'packed scenes')
