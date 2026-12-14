"""New models and gallery photographs. No universal roof attachments."""
import sys,math
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from yard_data import OUT,ARCHIVE,TANKS,BUSES,TRUCKS,NEW,models,views
from yard_parts import coat
from pool_render import environment,aim


def build(row):
    key=row['id']
    if key=='adc_logistics':
        from haul import hauler
        return hauler()
    coat(row['team'])
    from fleet_design import TRACK,BOARD
    if key in TRACK:
        from fleet_tracks import tracked
        return tracked(row)
    if key in TANKS:
        from yard_heavy import heavy_model
        return heavy_model(row)
    if key in BUSES|TRUCKS:
        from yard_road import vehicle
        from fleet_road import refinish
        states=vehicle(row)
        refinish(row)
        return states
    from fleet_road import road
    return road(row)


def setup(row):
    sc=environment('--test' in sys.argv)
    from yard_detail import lighting
    lighting(sc)
    existing=set(sc.objects)
    options=build(row)
    bpy.context.view_layer.update()
    for ob in list(sc.objects):
        if any(c.name.startswith('glTF_not_exported') for c in ob.users_collection):
            bpy.data.objects.remove(ob,do_unlink=True)
            continue
        if ob not in existing:
            ob['motorpool']=True
            if ob in options:ob['state']=options[ob]
    sc['unit_id']=row['id']
    from fleet_design import BOARD
    sc['concept']=BOARD[row['id']]+'.png'
    sc['art_family']=row['family']
    return sc


def frame(sc,key,mode):
    v=(.75,-1.52,.589)
    if mode=='rear':v=(-1.681,-1.015,.747)
    if mode=='turn':v=(.5,-.756,1.54)
    if mode=='cab':v=(1.15,-1.67,.392)
    if mode=='clay':v=(.822,-1.46,.48)
    if mode=='inside':v=(-1.87,-.129,-.08)
    eye=Vector(v).normalized()
    cam=aim(eye*19,(0,0,0),67)
    cam.data.sensor_fit='HORIZONTAL'
    cam.data.sensor_width=36
    for ob in sc.objects:
        state=ob.get('state')
        if state:
            show={'open':mode!='closed','closed':mode=='closed','load':mode!='empty',
                  'down':mode in ('rear','inside'),'up':mode=='base'}[state]
            ob.hide_render=ob.hide_viewport=not show
    if key in TANKS:
        sc.objects['turret_pivot'].rotation_euler.z=math.radians(-90 if mode=='turn' else 0)
    bpy.context.view_layer.update()
    mat=cam.matrix_world.to_3x3().transposed()
    pts=[mat@(ob.matrix_world@Vector(p)) for ob in sc.objects if ob.get('motorpool')
         and ob.type=='MESH' and not ob.hide_render for p in ob.bound_box]
    mid=Vector([(min(p[i] for p in pts)+max(p[i] for p in pts))/2 for i in range(3)])
    depth=max((p-mid).z+max(abs((p-mid).x),abs((p-mid).y)*sc.render.resolution_x/sc.render.resolution_y)*67/16.3 for p in pts)
    centre=mat.transposed()@mid
    if mode=='inside':centre=Vector((-1.72,0,1.58 if key in BUSES else 1.27));depth=7.41
    if mode=='cab':centre=Vector((2.414 if key.startswith('adc') else 2.466,0,1.799));depth=8.711
    aim(centre+eye*depth,centre,67)
    cam.data.dof.use_dof=False
    sc.view_settings.exposure=-.271
    bpy.context.view_layer.update()


def save(sc,key):
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),relative_remap=False)


def render(row):
    key=row['id']
    sc=setup(row)
    for mode in views(key).values():
        if '--test' in sys.argv and mode!='base' and mode not in sys.argv:continue
        frame(sc,key,mode)
        if mode=='clay':
            from patrol_render import surface
            sc.view_layers[0].material_override=surface('Neutral cast',(.27,.268,.245),.593)[0]
        if mode=='base' and '--test' not in sys.argv:save(sc,key)
        sc.render.filepath=str(OUT/(key+'-'+mode+('-test' if '--test' in sys.argv else '')+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    for row in models():
        key=row['id']
        if key not in NEW:continue
        if '--only' in sys.argv and key not in sys.argv and row['role'] not in sys.argv:continue
        render(row)
