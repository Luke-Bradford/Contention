"""Flat-ground RTS framing from the same zoom bands as ContentionCameraPawn."""
import math
import re
from pathlib import Path

CONFIG=Path(__file__).resolve().parents[3]/'Config/DefaultGame.ini'
VIEWS={'Closest':'close','Side view':'angle','40 m':'middle','Start':'start','4K detail':'detail'}
# The centre two teams are inside the native-pixel 4K crop.
GROUPS=(('adc_mg_team',-8.22),('adc_guided_mortar',-2.4),
        ('edp_mg_team',2.35),('edp_mortar_team',8.16))


def config():
    section=CONFIG.read_text(encoding='utf-8-sig').split('[/Script/Contention.ContentionCameraSettings]')[1].split('\n[')[0]
    bands=[(float(h),-float(p)) for h,p in re.findall(r'HeightMetres=([.\d]+),PitchDegrees=(-[.\d]+)',section)]
    def number(key):
        return float(re.search('^'+key+r'=([.\d]+)',section,re.M)[1])
    return bands,number('StartHeightMetres'),number('FieldOfView')


def framing(height,bands,fov,width=1920):
    if not bands[0][0]<=height<=bands[-1][0]:raise ValueError(height)
    for (low,a),(high,b) in zip(bands,bands[1:]):
        if height<=high:
            t=math.log(height/low)/math.log(high/low)
            pitch=math.radians(a+(b-a)*t*t*(3-2*t))
            break
    d=height/math.sin(pitch)
    focal=.5/math.tan(math.radians(fov*.5))
    # Exact perspective projection of a standing reference at the focus.
    pixels=width*focal*1.8*math.cos(pitch)/(d-1.8*math.sin(pitch))
    return height/math.tan(pitch),36*focal,pixels


def render():
    import bpy,sys
    from mathutils import Matrix
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from depot_parts import scene,ROOT,aim,photograph
    from patrol_export import field_edges
    sc=scene(1920,1080,12,True)
    ground=bpy.data.objects['Verge']
    ground.scale=(4,4,1)
    for c in ground.data.uv_layers.active.data:c.uv*=4
    field_edges(ground)
    for ob in sc.objects:
        if ob.type=='LIGHT' and ob.data.type=='AREA':ob.hide_render=True
    sc.view_settings.exposure=.38
    # Continue the verge across the wider camera frames.
    for ob in list(sc.objects):
        if ob.name.startswith('Wayside'):
            for j in (-3,-2,-1,1,2,3):
                extra=ob.copy()
                extra.location.x=27.9*j
                sc.collection.objects.link(extra)
    groups=[]
    for key,x in GROUPS:
        with bpy.data.libraries.load(str(ROOT/(key+'.blend')),link=False) as (src,dst):
            dst.objects=src.objects[:]
        rigs=[o for o in dst.objects if o.type=='ARMATURE']
        kit=[o for o in dst.objects if 'Team equipment' in o.name]
        if len(kit)!=1 or len(rigs)!=(4 if 'mortar' in key else 3):raise ValueError(key)
        for ob in dst.objects:
            if ob in rigs+kit or ob.parent in rigs:
                sc.collection.objects.link(ob)
        bpy.context.view_layer.update()
        for ob in rigs+kit:groups.append((ob,x,ob.matrix_world.copy()))
    bands,start,fov=config()
    for name in VIEWS.values():
        h={'middle':40,'start':start}.get(name,bands[0][0])
        width=3840 if name=='detail' else 1920
        sc.render.resolution_x=width
        sc.render.resolution_y=width*9//16
        sc.render.use_border=sc.render.use_crop_to_border=name=='detail'
        if name=='detail':
            sc.render.border_min_x=sc.render.border_min_y=.25
            sc.render.border_max_x=sc.render.border_max_y=.75
        for ob,x,mat in groups:
            ob.matrix_world=Matrix.Translation((x,0,0))@Matrix.Rotation(math.radians(60 if name=='angle' else 0),4,'Z')@mat
        offset,lens,px=framing(h,bands,fov,width)
        cam=aim((0,-offset,h),(0,0,0),lens)
        cam.data.dof.use_dof=False
        cam.data.sensor_fit='HORIZONTAL'
        cam.data.sensor_width=36
        print(name,h,px,flush=True)
        photograph(sc,'zoom-'+name)


if __name__=='__main__':render()
