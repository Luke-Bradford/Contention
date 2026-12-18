"""UE 5.8 offscreen contact and continuity test. Use an empty private project."""
import json
from math import atan, degrees, isfinite, radians, tan
from statistics import median

import unreal as ue

from eject import CUES
from eject_gpu import blank_stage
from eject_import import ROOT as ORIGINAL
from landing_import import ROOT
from landing_pattern import landing
from landing_shader import GROUND, REST, SLOTS
from muzzle_gpu import R, set_data, transform
from muzzle_import import upload
from rim_import import ROOT as RIM
from rim_shader import GRADE
from ruin_fire_import import LIB, asset

PIXELS = 768
SPAN = 1700.


def anchors(uv, data, varied):
    coords = [landing(u,v,data[1]) if varied else ((u-.5)*1600.,(v-.5)*1600.) for u,v in uv]
    if len(coords)!=160:
        raise ValueError('Unexpected piece count')
    return [(data[9]+x*data[2]-y*data[3],data[10]+x*data[3]+y*data[2]) for x,y in coords]


def bench(world,camera,groups,terrain,rim,bed,component,fixture):
    from time import perf_counter_ns
    from eject import BOX, CENTRE, PARAMS, data

    put(terrain,fixture['terrain'],241,bed)
    clouds = []
    for cue in CUES:
        a,b = component(asset('/Engine/BasicShapes/Cube'),len(PARAMS))
        b.set_material(0,asset(ORIGINAL+'/M_'+cue))
        clouds.append((a,b))
    hits = fixture['hits']
    if len(hits)!=30:
        raise ValueError('Expected 30 bursts')
    for i,row in enumerate(hits):
        kind = i%2
        _,owner,chips,previous,flat = groups[kind]
        x,y,z,yaw,d = (row[key] for key in ('x','y','z','yaw','data'))
        s = 1. if d[8]==400 else .5
        k = rim.add_instance(transform(x,y,.01*(z+d[6]),(s,s,1.)))
        set_data(rim,k,d[7:])
        k = chips.add_instance(transform(x,y,.01*z,(1.,1.,1.)))
        set_data(chips,k,d)
        k = flat.add_instance(transform(x,y,0.,(1.,1.,1.),yaw))
        set_data(flat,k,d[:2])
        cloud = clouds[kind][1]
        k = cloud.add_instance(transform(x,y,CENTRE,BOX,yaw))
        set_data(cloud,k,data(0.,d[1],bed=0.,busy=1.))
    ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
    target = R.create_render_target2d(world,1920,1080)
    c = camera.capture_component2d
    try:
        c.set_editor_property('texture_target',target)
        c.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        c.set_editor_property('fov_angle',50.)

        def measure(mode,age):
            start = perf_counter_ns()
            for (_,owner,chips,previous,flat),(cloud,air) in zip(groups,clouds,strict=True):
                cloud.set_actor_hidden_in_game(age>=REST)
                owner.set_actor_hidden_in_game(mode!=2)
                previous.set_actor_hidden_in_game(mode!=1)
                for j in range(15):
                    if not air.set_custom_data_value(j,0,age,j==14):
                        raise ValueError('Missing airborne burst')
                    if mode and not (chips if mode==2 else flat).set_custom_data_value(j,0,age,j==14):
                        raise ValueError('Missing fragment batch')
            c.capture_scene()
            pixel = R.read_render_target_raw_pixel(world,target,960,540,False).r
            if not isfinite(pixel):
                raise ValueError('Bad readback')
            return (perf_counter_ns()-start)*1.e-6

        checked = set()
        for h in (40,150,150,40):
            pitch = 42.17779 if h==40 else 52.78174
            camera.set_actor_location_and_rotation(
                ue.Vector(-100*h/tan(radians(pitch)),0.,100*h),ue.Rotator(pitch=-pitch),False,True)
            for settled in (False,True):
                # Verify both visible paths change the same no-solids baseline
                # before timing. Keep the full readback outside the samples.
                if (h,settled) not in checked:
                    for mode in range(3):
                        measure(mode,REST if settled else .37)
                        pixels = R.read_render_target_raw(world,target,False)
                        if len(pixels)!=1920*1080:
                            raise ValueError('Incomplete cost baseline')
                        values = [pixels[j].r for j in range(0,len(pixels),7)]
                        if not mode:
                            bare = values
                        elif sum(abs(x-y)>.003 for x,y in zip(values,bare,strict=True))<5:
                            raise ValueError('No visible fragments in timed scene')
                    checked.add((h,settled))
                samples = [[],[]]
                for rep in range(39):
                    t = REST if settled else .1+.054*(rep%30)
                    order = [(rep+j)%3 for j in range(3)]
                    elapsed = {mode:measure(mode,t) for mode in order}
                    if rep>=9:
                        for mode in (1,2):
                            samples[mode-1].append(elapsed[mode]-elapsed[0])
                ue.log(f'LANDING cost {h} settled={settled} ms {[round(median(s),3) for s in samples]}')
    finally:
        R.release_render_target2d(target)


def put(terrain,zs,n,bed):
    if len(zs)!=n*n:
        raise ValueError('Bad fixture grid')
    indices = []
    for j in range(n-1):
        for i in range(n-1):
            k = j*n+i
            f = [k,k+n,k+1,k+n,k+n+1,k+1]
            indices.extend(f+f[::-1])
    verts = [ue.Vector((i%n-n//2)*25.,(i//n-n//2)*25.,z) for i,z in enumerate(zs)]
    uv = [ue.Vector2D(v.x*.002,v.y*.002) for v in verts]
    terrain.create_mesh_section(0,verts,indices,[],uv,[],[],False)
    terrain.set_material(0,bed)


def run(folder, *, timing=False):
    world, actors = blank_stage()
    rows = json.loads((folder/'sites.json').read_bytes())
    scratch = '/Game/Bench/Court/LandingBench' if timing else '/Game/Bench/Court/LandingTest'
    if LIB.does_directory_exist(scratch) or len(rows)!=18:
        raise ValueError('Use a blank stage and the six grade patches')
    grades = upload(folder,'T_LandingTest',True,root=scratch)
    heights = upload(folder,'T_RimTest',True,root=scratch)
    beds = [asset('/Game/Environment/Vale/M_Vale'+name) for name in ('_Metalling','Ground')]
    created = []
    target = R.create_render_target2d(world,PIXELS,PIXELS,ue.TextureRenderTargetFormat.RTF_RGBA32F)
    width = 416
    view = R.create_render_target2d(world,width,width)

    def spawn(kind):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(a)
        return a

    def component(mesh, n):
        owner = spawn(ue.StaticMeshActor)
        owner.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=(ue.InstancedStaticMeshComponent if mesh else ue.ProceduralMeshComponent)))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        batch = lib.get_associated_object(lib.get_data(handle))
        if not batch:
            raise RuntimeError(str(why))
        batch.set_mobility(ue.ComponentMobility.MOVABLE)
        if mesh:
            batch.set_static_mesh(mesh)
            batch.set_num_custom_data_floats(n)
        batch.set_cast_shadow(False)
        return owner, batch

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for k, v in dict(capture_every_frame=False, capture_on_movement=False,
                         texture_target=target).items():
            c.set_editor_property(k, v)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        lamp.set_cast_shadows(False)
        floor, terrain = component(None,0)
        border, rim = component(asset(RIM+'/SM_Rim'),10)
        rim.create_dynamic_material_instance(0,asset(RIM+'/M_Rim')).set_texture_parameter_value(GRADE,heights)
        groups = []
        for cue in CUES:
            mesh = asset(ROOT+'/SM_'+cue)
            a, chips = component(mesh,len(SLOTS))
            b, flat = component(asset(ORIGINAL+'/SM_'+cue),2)
            mid = chips.create_dynamic_material_instance(0,asset(ROOT+'/M_Chip_'+cue))
            mid.set_texture_parameter_value(GROUND,grades)
            a.set_actor_hidden_in_game(True)
            b.set_actor_hidden_in_game(True)
            groups.append((mesh,a,chips,b,flat))
        ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
        if timing:
            bench(world,camera,groups,terrain,rim,beds[1],component,
                  json.loads((folder/'stress.json').read_bytes()))
            return

        def ground(zs,bed):
            put(terrain,zs,69,bed)
            floor.set_actor_hidden_in_game(False)

        def depth(points, below, centre=(0.,0.),span=SPAN):
            sign = -1 if below else 1
            c.set_editor_property('texture_target',target)
            c.set_editor_property('projection_type',ue.CameraProjectionMode.ORTHOGRAPHIC)
            c.set_editor_property('ortho_width',span)
            c.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_SCENE_DEPTH)
            camera.set_actor_location_and_rotation(ue.Vector(centre[0],centre[1],1500.*sign),
                                                   ue.Rotator(pitch=-90.*sign),False,True)
            c.capture_scene()
            values = R.read_render_target_raw(world,target,False)
            if len(values)!=PIXELS**2:
                raise ValueError('Incomplete depth pass')
            return [values[int((.5-sign*(x-centre[0])/span)*PIXELS)*PIXELS+int((.5+(y-centre[1])/span)*PIXELS)].r for x,y in points]

        def sight(h):
            pitch = 42.17779 if h==40 else 52.78174
            c.set_editor_property('texture_target',view)
            c.set_editor_property('projection_type',ue.CameraProjectionMode.PERSPECTIVE)
            c.set_editor_property('fov_angle',degrees(2*atan(tan(radians(25))*width/1920)))
            c.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
            camera.set_actor_location_and_rotation(ue.Vector(-100*h/tan(radians(pitch)),0.,100*h),
                                                   ue.Rotator(pitch=-pitch),False,True)
            c.capture_scene()
            values = R.read_render_target_raw(world,view,False)
            if len(values)!=width**2 or not isfinite(sum(p.r for p in values)):
                raise ValueError('Incomplete camera pass')
            return [p.r+p.g+p.b for p in values]

        cameras = {(cue,h):[] for cue in CUES for h in (40,150)}
        ground([0.]*(69**2),beds[0])
        plane = depth([(0.,0.)],False)[0]+depth([(0.,0.)],True)[0]
        ue.log(f'LANDING plane {plane}')
        gaps = {'flat':[], 'fitted':[], 'retargeted':[]}
        for cue,bed,group in zip(CUES,beds,groups,strict=True):
            mesh, owner, chips, previous, flat = group
            mapping = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,0)[3]
            uv = sorted({(p.x,p.y) for p in mapping})
            for index,row in enumerate(rows):
                d = row['data'].copy()
                d[0] = REST
                d[13] += 2 if cue=='road' else 0
                anchors_xy = anchors(uv,d,True)
                flat_xy = anchors(uv,d,False)
                ground(row['ground'],bed)
                border.set_actor_hidden_in_game(False)
                rim.clear_instances()
                s = 1. if d[8]==400 else .5
                rim.add_instance(transform(0.,0.,.01*(row['z']+d[6]),(s,s,1.)))
                set_data(rim,0,d[7:])
                support = depth(anchors_xy+flat_xy,False)
                base, flat_z = support[:160],support[160:]
                floor.set_actor_hidden_in_game(True)
                border.set_actor_hidden_in_game(True)
                previous.set_actor_hidden_in_game(False)
                flat.clear_instances()
                flat.add_instance(transform(.09,-.06,.01*(row['z']+d[5]),(1.,1.,1.),row['yaw']))
                set_data(flat,0,d[:2])
                old = depth(flat_xy,True)
                previous.set_actor_hidden_in_game(True)
                owner.set_actor_hidden_in_game(False)
                chips.clear_instances()
                chips.add_instance(transform(0.,0.,row['z']*.01,(1.,1.,1.)))
                set_data(chips,0,d)
                new = depth(anchors_xy,True)
                # A low-resolution depth pixel can straddle a tear in the lip.
                # Remeasure large discrepancies with the pivot at the pixel centre.
                coarse = [a+b-plane for a,b in zip(base,new,strict=True)]
                fine = []
                for xy,delta in zip(anchors_xy,coarse,strict=True):
                    if abs(delta)<=2.5:
                        continue
                    if not isfinite(delta) or abs(delta)>300.:
                        raise ValueError('Missing fragment')
                    point = (xy[0]+.5*45./PIXELS,xy[1]-.5*45./PIXELS)
                    centre = depth([xy],True,point,45.)[0]
                    owner.set_actor_hidden_in_game(True)
                    floor.set_actor_hidden_in_game(False)
                    # Both cameras must see the same point on opposite sides.
                    border.set_actor_hidden_in_game(False)
                    point = (xy[0]-.5*45./PIXELS,xy[1]-.5*45./PIXELS)
                    fine.append(abs(centre+depth([xy],False,point,45.)[0]-plane))
                    floor.set_actor_hidden_in_game(True)
                    border.set_actor_hidden_in_game(True)
                    owner.set_actor_hidden_in_game(False)
                gaps['retargeted'].extend(fine)
                owner.set_actor_hidden_in_game(True)
                for name, z, sample in (('flat',flat_z,old),('fitted',base,new)):
                    gap = sorted(abs(a+b-plane) for a,b in zip(z,sample,strict=True))
                    gaps[name].extend(gap)
                    if not isfinite(sum(gap)) or gap[-1]>300. or (name=='fitted' and gap[151]>1.):
                        raise ValueError(f'Lost contact at {cue} {index} {name}')
                floor.set_actor_hidden_in_game(False)
                border.set_actor_hidden_in_game(False)
                for h in (40,150):
                    blank = sight(h)
                    owner.set_actor_hidden_in_game(False)

                    def frame(age):
                        if not chips.set_custom_data_value(0,0,age,True):
                            raise ValueError('Could not change age')
                        return sight(h)

                    start = frame(0.)
                    toss = frame(.23)
                    late = frame(.82)
                    rest = frame(REST)
                    still = frame(REST+60.)
                    if not chips.set_custom_data_value(0,1,(d[1]+.437)%1.,True):
                        raise ValueError('Could not change spread')
                    other = frame(REST)
                    chips.clear_instances()
                    sight(150 if h==40 else 40)
                    chips.add_instance(transform(0.,0.,row['z']*.01,(1.,1.,1.)))
                    set_data(chips,0,d)
                    back = sight(h)
                    owner.set_actor_hidden_in_game(True)

                    def difference(a,b):
                        return sum(abs(x-y)>.015 for x,y in zip(a,b,strict=True))

                    counts = (difference(toss,blank),difference(toss,late),difference(rest,blank),
                              difference(rest,other),difference(start,blank),difference(rest,still),difference(rest,back))
                    cameras[cue,h].append(counts)
        for name,values in gaps.items():
            if values:
                ordered = sorted(values)
                p95 = ordered[(95*len(values)-1)//100]
                ue.log(f'LANDING {name} n={len(values)} median {median(values):.3f} p95 {p95:.3f} peak {ordered[-1]:.3f}')
        if any(not isfinite(d) or d>1.5 for d in gaps['retargeted']):
            raise ValueError('Pivot above or below surface')
        for key,samples in cameras.items():
            low = tuple(map(min,zip(*samples)))
            high = tuple(map(max,zip(*samples)))
            ue.log(f'LANDING camera {key} min {low} max {high}')
            if min(low[:4])<1 or any(high[4:]):
                raise ValueError('Missing flight or unstable rest')
    finally:
        for actor in reversed(created):
            actors.destroy_actor(actor)
        R.release_render_target2d(target)
        R.release_render_target2d(view)
