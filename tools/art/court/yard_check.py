"""Check the reopened Blender models and test the full turn against the fixed hull."""
import sys,json,hashlib
from pathlib import Path
from math import radians
import bpy
import numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from yard_data import OUT,ARCHIVE,TANKS,BUSES,TRUCKS,NEW,PASSENGERS,PIVOTS,models
from patrol_pose import vectors


def restore_base(key):
    import shutil
    bpy.ops.wm.open_mainfile(filepath=str(ARCHIVE/(key+'.blend')),load_ui=False)
    sc=bpy.context.scene
    for k in ('Stowage','Communications'):
        bpy.data.objects.remove(sc.objects['Optional | '+k],do_unlink=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),relative_remap=False)
    shutil.copyfile(ARCHIVE/(key+'-base.png'),OUT/(key+'-base.png'))


def sweep(sc,carrier=False):
    parent=sc.objects['turret_pivot']
    moving=set(parent.children_recursive)
    tank=sc['unit_id'] in TANKS
    required={'Moving | Upper shell','weapon'}
    if tank:required.update(('Hatch | Raised','Hatch | Shut'))
    if not carrier and not required.issubset({o.name for o in moving}):
        raise ValueError('Incomplete animation group')
    crew=[o for o in sc.objects if o.name.startswith('Crew |')]
    if (not crew and (carrier or tank)) or any((o in moving)==carrier for o in crew):raise ValueError('Crew')
    if carrier and any('Seated' not in o.name for o in crew):raise ValueError('Open hatch')
    fixed=sc.objects['Personnel compartment' if carrier else 'Fixed | Lower hull']
    def evaluated(o):
        obj=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return [obj.matrix_world@v.co for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons]
    pts,faces=evaluated(fixed)
    if carrier:
        if 'Cab trim' in sc.objects:
            vs,fs=evaluated(sc.objects['Cab trim'])
            faces.extend([tuple(i+len(pts) for i in f) for f in fs])
            pts.extend(vs)
        for person in crew+[o for o in sc.objects if o.name=='Field finish']:
            vs,fs=evaluated(person)
            if max(v.z for v in vs)>=parent.matrix_world.translation.z:raise ValueError('Roof clearance')
            faces.extend([tuple(i+len(pts) for i in f) for f in fs])
            pts.extend(vs)
    else:
        prop=BVHTree.FromPolygons(*evaluated(sc.objects['weapon']))
        if any(prop.overlap(BVHTree.FromPolygons(*evaluated(o))) for o in crew):
            raise ValueError('Co-moving crew intersection')
    hull=BVHTree.FromPolygons(pts,faces)
    ceiling=max(p.z for p in pts)
    low=[]
    for o in moving:
        if o.type!='MESH':continue
        verts,polys=evaluated(o)
        # A rotation about world Z leaves vertical separation unchanged.
        if min(p.z for p in verts)>ceiling:continue
        low.append((o.name,verts,[f for f in polys if min(verts[i].z for i in f)<=ceiling]))
    origin=parent.matrix_world.translation
    for angle in range(360):
        rot=Matrix.Translation(origin)@Matrix.Rotation(radians(angle),4,'Z')@Matrix.Translation(-origin)
        for name,vs,fs in low:
            if fs and hull.overlap(BVHTree.FromPolygons([rot@p for p in vs],fs)):
                raise ValueError((name,angle,'intersects fixed mesh'))
    return 360


def check(row):
    key=row['id']
    path=OUT/(key+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    sc=bpy.context.scene
    if sc['unit_id']!=key or sc['art_family']!=row['family']:raise ValueError(key)
    if '--clean' in sys.argv:
        for o in list(sc.objects):
            if any(c.name.startswith('glTF_not_exported') for c in o.users_collection):
                bpy.data.objects.remove(o,do_unlink=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(path),relative_remap=False)
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
        sc=bpy.context.scene
    if any(o.name.startswith('Optional |') for o in sc.objects):raise ValueError('Legacy packs')
    for im in bpy.data.images:
        if im.source=='FILE' and im.users and not im.packed_file:raise ValueError((key,im.name))
    if key in BUSES|TRUCKS:
        occupants={tuple(o.location) for o in sc.objects if o.name.startswith('Crew | Seated') and len(o.data.vertices)}
        if len(occupants)!=(4 if key in BUSES else 2):raise ValueError((key,'Seated poses',occupants))
        pairs=[o for o in sc.objects if o.name.startswith('Axle ')]
        if len(pairs)!=(4 if key in BUSES else 3):raise ValueError((key,'Axles'))
        for ob in pairs:
            pts=vectors(ob.data)
            for s in (-1,1):
                side=pts[pts[:,1]*s>.5]
                if not len(side) or abs(float(side[:,2].min())+ob.location.z)>.002:
                    raise ValueError((key,ob.name,'Tyre contact',s))
        states={o.get('state') for o in sc.objects if o.get('state')}
        if states!=({'up','down'} if key in BUSES else {'load'}):raise ValueError((key,states))
    if key in ('adc_mbt','edp_mbt'):
        pivot=sc.objects['turret_pivot']
        net=sc.objects['Draped open mesh']
        if net.parent!=pivot or len(net.data.polygons)<1000:raise ValueError((key,'Netting'))
        if key=='edp_mbt' and not any(p.material_index==9 for p in sc.objects['Moving | Upper shell'].data.polygons):
            raise ValueError('Missing red glass')
        for prefix in ('Recessed wheels','Linked tread'):
            if sum(o.name.startswith(prefix) for o in sc.objects)!=2:raise ValueError((key,prefix))
        for ob in (net,sc.objects['Moving | Upper shell'],sc.objects['Fixed | Lower hull']):
            if any(not (0<=l.uv.x<=1 and 0<=l.uv.y<=1) for l in ob.data.uv_layers.active.data):
                raise ValueError((key,ob.name,'Sheet coordinates'))
    grounded=0
    for ob in sc.objects:
        if not ob.get('motorpool') or ob.type!='MESH':continue
        pts=vectors(ob.data)
        if not len(pts) or not np.isfinite(pts).all():raise ValueError((key,ob.name))
        world=np.array(ob.matrix_world)
        floor=float((pts@world[2,:3]+world[2,3]).min())
        if floor<-.025:raise ValueError((key,ob.name,floor))
        if floor<.025:grounded+=1
    if grounded<2:raise ValueError(key)
    if key in PASSENGERS:
        occupied={tuple(o.location) for o in sc.objects if o.name.startswith('Crew | Seated') and len(o.data.vertices)}
        if len(occupied)!=4:raise ValueError((key,'Missing passengers'))
        if not all('Ramp | '+suffix in sc.objects for suffix in ('Open','Shut')):raise ValueError('Ramp')
    if key=='edp_mbt' and sc.objects['weapon'].get('artwork')!='edp63.png':raise ValueError('Old silhouette')
    angles=sweep(sc,key in PASSENGERS) if key in PIVOTS else 0
    print(key,'angles',angles,flush=True)
    return key,dict(sha=hashlib.sha256(path.read_bytes()).hexdigest(),angles=angles)


if __name__=='__main__':
    if '--strip' in sys.argv:
        for row in models():
            if row['id'] not in NEW:restore_base(row['id'])
    else:
        rows=[r for r in models() if '--only' not in sys.argv or r['id'] in sys.argv or r['role'] in sys.argv]
        results={}
        errors={}
        for r in rows:
            try:
                k,report=check(r)
                results[k]=report
            except ValueError as e:
                errors[r['id']]=str(e)
        if errors:raise ValueError(errors)
        if len(results)==len(models()):(OUT/'checked.json').write_text(json.dumps(results,indent=1))
        print('Passed',len(rows),'scenes')
