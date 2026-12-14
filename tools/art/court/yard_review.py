"""Rebuild the roster and make a rotation proof directly from the editable scenes."""
import sys,math
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from yard_data import OUT,FACTIONS,HEIGHTS
from pool_review import stage,append,lineup,compare
from depot_parts import aim


def pair(role):
    # Same lens, depth and light for both factions. The two vehicles retain
    # their independent scales, including the wheelbase and roof height.
    from yard_detail import lighting
    from pool_review import save
    sc=stage(False)
    lighting(sc)
    sc.view_settings.exposure=-.153
    sc.render.resolution_x=2160
    sc.render.resolution_y=945
    offset=5.46 if role=='mbt' else 4.59
    for team,s in (('adc',-1),('edp',1)):
        append(sc,team+'_'+role,s*offset-(.919 if role=='mbt' else 0),0,-49,0,OUT)
    cam=aim((0,-38,11.2),(0,0,1.346),65 if role=='mbt' else 75)
    cam.data.dof.use_dof=False
    save(sc,'pair-'+role,OUT)


def portrait(team,side=False):
    from mathutils import Vector
    from pool_review import save
    from yard_detail import lighting
    sc=stage(False)
    lighting(sc)
    append(sc,team+'_mbt',0,0,0,0,OUT)
    sc.view_settings.exposure=-.127
    sc.render.resolution_x=1920
    sc.render.resolution_y=900
    sc.cycles.samples=11
    if side:
        from patrol_render import surface,light
        # Side-on studio views must expose the entire contact patch.
        for ob in sc.objects:
            if ob.name.startswith('Wayside'):ob.hide_render=True
        bpy.ops.mesh.primitive_plane_add(size=48,location=(0,4,4),rotation=(math.pi/2,0,0))
        bpy.context.object.data.materials.append(surface('Seamless',(.32,.335,.359),.9)[0])
        light((0,-5,2.37),(0,0,1.48),6,296,(.929,.956,1))
        cam=aim((1.12,-23,1.574),(1.12,0,1.573),70)
        cam.data.type='ORTHO'
        cam.data.ortho_scale=11.61
    else:
        append(sc,team+'_logistics',-12,(1.09 if team=='adc' else -1.93),-6,0,OUT)
        from patrol_render import light
        light((2.1,-6.6,4.4),(0,0,1.35),6.,523,(.912,.945,1))
        cam=aim((10.33,-11.2,2.43),(.851,0,1.411),45) if team=='adc' else aim((16.03,-3.37,2.13),(.725,0,1.412),59)
        cam.data.dof.use_dof=True
        cam.data.dof.focus_distance=13.38
        cam.data.dof.aperture_fstop=4.2
        sun=sc.objects['Sun']
        sun.rotation_euler=Vector((.85,-.289,-.58)).to_track_quat('-Z','Y').to_euler()
        sun.data.energy=2.68
    if '--preview' in sys.argv:
        sc.render.resolution_percentage=53
        sc.cycles.samples=4
    stem=team+('-profile' if side else '-road')
    save(sc,stem+('-test' if '--preview' in sys.argv else ''),OUT)


def detail(team):
    from patrol_render import surface,light
    from yard_detail import lighting
    from pool_review import save
    sc=stage(False)
    lighting(sc)
    append(sc,team+'_mbt',0,0,0,0,OUT)
    sc.render.resolution_x=1920
    sc.render.resolution_y=1350
    sc.cycles.samples=14
    sc.view_settings.exposure=-.113
    light((1,-5,2),(0,0,1.553),4.,252,(.885,.917,1.))
    cam=aim((4.648,-10.625,5.44),(.25,-.871,1.586),61)
    cam.data.dof.use_dof=False
    save(sc,team+'-close',OUT)
    sc.view_layers[0].material_override=surface('Casting',(.222,.219,.214),.621)[0]
    save(sc,team+'-neutral',OUT)


def turn():
    sc=stage(True)
    from yard_detail import lighting
    lighting(sc)
    sc.view_settings.exposure=-.226
    sc.render.resolution_x=1280
    sc.render.resolution_y=720
    sc.render.fps=24
    sc.cycles.samples=3
    sc.frame_end=144
    sc.render.use_persistent_data=True
    cam=aim((0,-19,22),(0,0,1.15),50)
    cam.data.type='ORTHO'
    cam.data.ortho_scale=25.58
    for team,x in (('adc',-6.19),('edp',6.19)):
        parts=append(sc,team+'_mbt',x,0,-24,0,OUT)
        pivot=next(ob for ob in parts if ob.name.startswith('turret_pivot'))
        base=pivot.rotation_euler.z
        for f in range(145):
            pivot.rotation_euler.z=base+math.tau*f/144
            pivot.keyframe_insert(data_path='rotation_euler',frame=f+1)
    sc.frame_set(1)
    folder=OUT/'turn'
    folder.mkdir(exist_ok=True)
    sc.render.filepath=str(folder/'Frame')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'turn.blend'),relative_remap=False)
    bpy.ops.render.render(animation=True)


if __name__=='__main__':
    if '--motion' in sys.argv:turn()
    elif '--roster' in sys.argv:
        for team in FACTIONS:lineup(team,OUT)
        for h in HEIGHTS:compare(h,OUT)
    elif '--lineups' in sys.argv:
        for team in FACTIONS:
            if team in sys.argv:lineup(team,OUT)
    elif '--edp' in sys.argv:
        lineup('edp',OUT)
        for h in HEIGHTS:compare(h,OUT)
        pair('mbt')
        detail('edp')
        for side in (False,True):portrait('edp',side)
    elif '--detail' in sys.argv:
        for team in ('adc','edp'):detail(team)
    elif '--portraits' in sys.argv:
        for team in ('adc','edp'):
            for side in (False,True):portrait(team,side)
    else:
        lead='--lead' in sys.argv
        if '--pairs' not in sys.argv:
            for t in (('adc','edp') if lead else FACTIONS):lineup(t,OUT)
            for h in HEIGHTS:compare(h,OUT)
        for role in (('mbt',) if lead else ('logistics','apc','mbt')):pair(role)
        if '--pairs' not in sys.argv:
            for team in ('adc','edp'):
                detail(team)
                for side in (False,True):portrait(team,side)
