"""Private UE 5.8 measurement. No project map, gameplay code, or saved images."""
from math import atan, degrees, isfinite, radians, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

from clatter_import import ROOT, SLOTS, asset
from clatter_trace import rows
from eject_gpu import blank_stage
from glass_gpu import KEYS, PANELS, transform
from muzzle_gpu import R, set_data

BEDS = ('/Game/Environment/Vale/M_Vale_Metalling', '/Game/Environment/Vale/M_ValeGround')


def run(path, timing=False):
    samples = rows(path.read_text(encoding='ascii'))
    world, actors = blank_stage()
    cube = asset('/Engine/BasicShapes/Cube')
    beds = list(map(asset, BEDS))
    doors = [asset(PANELS+side+'_ltv_'+key+'_bent') for side in ('adc', 'edp') for key in KEYS]
    width, height = (1920, 1080) if timing else (208, 160)
    created = []
    target = R.create_render_target2d(world, width, height)

    def spawn(kind=ue.StaticMeshActor):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(a)
        if kind==ue.StaticMeshActor:
            a.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return a

    def component(owner):
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        batch = lib.get_associated_object(lib.get_data(handle))
        if not batch:
            raise RuntimeError(str(why))
        batch.set_mobility(ue.ComponentMobility.MOVABLE)
        batch.set_static_mesh(cube)
        batch.set_cast_shadow(False)
        batch.set_num_custom_data_floats(len(SLOTS))
        batch.set_material(0, asset(ROOT+'/M_Clatter'))
        return batch

    def view(h):
        pitch = 42.17779 if h==40 else 52.78174
        d = 100*h/tan(radians(pitch))
        camera.set_actor_location_and_rotation(ue.Vector(0., d, 100*h),
                                               ue.Rotator(pitch=-pitch, yaw=-90.), False, True)

    def read():
        c.capture_scene()
        data = R.read_render_target_raw(world, target, False)
        if len(data)!=width*height:
            raise ValueError('Readback failed')
        return [(p.r,p.g,p.b) for p in data]

    def changed(before):
        values = [max(abs(a-d),abs(b-e),abs(f-g)) for (a,b,f),(d,e,g) in zip(before,read())]
        if not all(map(isfinite, values)):
            raise ValueError('Invalid colour')
        return sum(x>.001 for x in values)

    def place(row, start, scale=(1.,1.,1.), x=0., y=0.):
        p = row[start:start+3]
        p[0] += x
        p[1] += y
        return transform(p, [row[k:k+3] for k in range(start+3,start+12,3)], scale)

    def add(row, panel, x=0., y=0.):
        panel.static_mesh_component.set_static_mesh(doors[int(row[0])])
        panel.set_actor_transform(place(row,15,x=x,y=y),False,True)
        index = batch.add_instance(place(row,27,row[39:42],x,y))
        set_data(batch,index,row[42:])
        return index

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, v in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                           fov_angle=degrees(2*atan(tan(radians(25))*width/1920)),
                           capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR).items():
            c.set_editor_property(key, v)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        lamp.set_cast_shadows(False)
        owner = spawn()
        batch = component(owner)
        slab = spawn()
        slab.static_mesh_component.set_static_mesh(cube)
        slab.static_mesh_component.set_material(0,beds[1])
        slab.set_actor_transform(place(samples[8],3,(300.,300.,.5)),False,True)
        ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
        if timing:
            for i in range(20):
                # Flat rows only, five by four, one instanced dust batch.
                add(samples[(1,4,7)[i%3]*8+6],spawn(),(i%5-2)*500.,(i//5-1.5)*500.)
            for h in (40,150,150,40,40,150):
                view(h)
                extra = []
                for rep in range(40):
                    pair = {}
                    for state in (rep%2,1-rep%2):
                        owner.set_actor_hidden_in_game(state==0)
                        start = perf_counter_ns()
                        c.capture_scene()
                        R.read_render_target_raw_pixel(world,target,width//2,height//2,False)
                        pair[state] = (perf_counter_ns()-start)*1.e-6
                    if rep>=6:
                        extra.append(pair[1]-pair[0])
                ue.log(f'CLATTER 20 panels {h} extra ms {median(extra):.4f}')
            return

        panel = spawn()
        for h in (40,150):
            view(h)
            counts = {(bed,age): [] for bed in range(2) for age in (8,18,34)}
            masks = []
            for row in samples:
                key, bed, age = map(int,row[:3])
                slab.static_mesh_component.set_material(0,beds[bed])
                slab.set_actor_transform(place(row,3,(300.,300.,.5)),False,True)
                batch.clear_instances()
                index = add(row,panel)
                owner.set_actor_hidden_in_game(True)
                before = read()
                owner.set_actor_hidden_in_game(False)
                delta = changed(before)
                if not age:
                    if delta:
                        raise ValueError(f'Dust before release {delta}')
                    continue
                counts[bed,age].append(delta)
                if age==18 and key==0:
                    for slot, value in ((0,1.),(1,0.)):
                        data = row[42:]
                        data[slot] = value
                        set_data(batch,index,data)
                        if changed(before):
                            raise ValueError('Stale or wet dust')
                    late = row[42:]
                    late[0] = .99
                    set_data(batch,index,late)
                    if changed(before)>=delta:
                        raise ValueError('Tail failed to thin')
                    set_data(batch,index,row[42:])
                    panel.set_actor_hidden_in_game(True)
                    bare = read()
                    owner.set_actor_hidden_in_game(True)
                    masks.append(changed(bare)-delta)
                    owner.set_actor_hidden_in_game(False)
                    panel.set_actor_hidden_in_game(False)
                    slab.set_actor_location(ue.Vector(0.,0.,210.),False,True)
                    covered = read()
                    owner.set_actor_hidden_in_game(True)
                    if changed(covered):
                        raise ValueError('Visible through opaque cover')
            ue.log(f'CLATTER {h} removal deltas {masks}')
            for k, values in counts.items():
                ue.log(f'CLATTER {h} bed,age={k} changed {min(values)}..{max(values)} median={median(values)}')
                if k[1]==18 and min(values)<1:
                    raise ValueError(f'No panel response {h} {k} {values}')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
