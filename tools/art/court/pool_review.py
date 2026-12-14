"""Use packed geometry for both the six lineups and flat-ground RTS views."""
import sys,math
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from depot_zoom import config,framing
from depot_parts import aim
from yard_data import FACTIONS,OUT,sheet,HEIGHTS
from pool_render import environment
from patrol_export import field_edges


def append(sc,key,x,y,angle,options,folder=OUT):
    with bpy.data.libraries.load(str(folder/(key+'.blend')),link=False) as (src,dst):
        dst.objects=[name for name in src.objects if not name.startswith(('Wayside','Verge','Camera','Area','Sun'))]
    move=Matrix.Translation((x,y,0))@Matrix.Rotation(math.radians(angle),4,'Z')
    parts=[o for o in dst.objects if o.get('motorpool')]
    if not parts:raise ValueError(key)
    for o in parts:
        sc.collection.objects.link(o)
        if not o.parent:o.matrix_basis=move@o.matrix_basis
    bpy.context.view_layer.update()
    return parts


def stage(wide):
    sc=environment(False)
    sc.render.resolution_x=2160 if wide else 1920
    sc.render.resolution_y=1116 if wide else 1080
    sc.view_settings.exposure=.21
    floor=sc.objects['Verge']
    floor.scale=(6,6,1)
    for v in floor.data.uv_layers.active.data:
        v.uv.x*=3
        v.uv.y*=1.6667
    if not wide:
        field_edges(floor)
        for ob in list(sc.objects):
            if ob.name.startswith('Wayside'):
                for j in (-3,-2,-1,1,2,3):
                    copy=ob.copy()
                    copy.location.x=27.9*j
                    sc.collection.objects.link(copy)
    else:
        for ob in sc.objects:
            if ob.name.startswith('Wayside'):ob.hide_render=True
    cam=sc.camera
    cam.data.sensor_fit='HORIZONTAL'
    cam.data.sensor_width=36
    cam.data.dof.use_dof=False
    return sc


def save(sc,stem,folder=OUT):
    sc.render.filepath=str(folder/(stem+'.png'))
    bpy.ops.render.render(write_still=True)


def lineup(team,folder=OUT):
    sc=stage(True)
    from yard_detail import lighting
    lighting(sc)
    sc.view_settings.exposure=-.226
    rows=sheet(team)
    cols=(len(rows)+1)//2
    for j,group in enumerate((rows[:cols],rows[cols:])):
        for i,row in enumerate(group):
            append(sc,row['id'],(i-.5*(len(group)-1))*10.44,5.79-11.58*j,-32,(i+j)%4,folder)
    cam=aim((0,-58,38),(0,0,1.38),50)
    cam.data.type='ORTHO'
    # Every team gets the same image span, even with fewer vehicles.
    cam.data.ortho_scale=10.44*5+1.85
    save(sc,team+'-line',folder)


def compare(h,folder=OUT):
    sc=stage(False)
    from yard_detail import lighting
    lighting(sc)
    sc.view_settings.exposure=-.226
    bands,start,fov=config()
    if h==bands[0][0]:
        for team,x in (('adc',-5.34),('edp',5.34)):
            append(sc,team+'_mbt',x-1.34,0,-24,3,folder)
    else:
        for j,team in enumerate(('adc','edp')):
            for i,role in enumerate(('ltv','apc','ifv','mbt')):
                append(sc,team+'_'+role,(i-1.5)*10.51,5.15-j*10.3,-24,i,folder)
    offset,lens,_=framing(h,bands,fov)
    aim((0,-offset,h),(0,0,0),lens)
    save(sc,'height-'+str(h),folder)


if __name__=='__main__':
    for t in FACTIONS:
        if '--only' not in sys.argv or t in sys.argv:lineup(t)
    for h in HEIGHTS:
        if '--only' not in sys.argv or str(h) in sys.argv:compare(h)
