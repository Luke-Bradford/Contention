"""Private SM6 tank contact and response checks at full game pixel scale."""
from math import atan, degrees, hypot, isfinite, radians, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

from eject_gpu import blank_stage
from glass_gpu import transform
from muzzle_gpu import R, set_data
from steel_extract import VEHICLES
from steel_import import PATH, SLOTS, asset
from steel_trace import bore_rows, rows


def run(path, timing=False, bore=None):
    samples = rows(path.read_text(encoding='ascii'))
    aim = bore_rows(bore.read_text(encoding='ascii')) if bore else []
    world, actors = blank_stage()
    cube = asset('/Engine/BasicShapes/Cube')
    road = asset('/Game/Environment/Vale/M_Vale_Metalling')
    tanks = [[asset(VEHICLES+side+'_mbt_'+part+suffix) for part in ('Hull','Turret')]
             for side in ('adc','edp') for suffix in ('','_Damaged')]
    width, height = (1920,1080) if timing else (161,129)
    created = []
    target = (R.create_render_target2d(world,width,height) if timing else
              R.create_render_target2d(world,width,height,ue.TextureRenderTargetFormat.RTF_RGBA32F))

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
        batch.set_material(0, asset(PATH))
        return batch

    def view(h, hit=(0.,0.,120.), front=False):
        x,y,z = hit
        pitch = 42.17779 if h==40 else 52.78174
        d = (100*h-z)/tan(radians(pitch))
        pos = ue.Vector(x+d,y,100*h) if front else ue.Vector(x,y+d,100*h)
        camera.set_actor_location_and_rotation(pos,ue.Rotator(pitch=-pitch,yaw=180. if front else -90.),False,True)
        return hypot(d,100*h-z)

    def update(items, dx=0., dy=0.):
        for row in items:
            p = [row[0]+dx,row[1]+dy,row[2]]
            index = batch.add_instance(transform(p,[row[k:k+3] for k in (6,9,12)],row[3:6]))
            set_data(batch,index,row[15:])

    def place(actors_, index, x=0., y=0.):
        for part, obj in enumerate(actors_):
            obj.static_mesh_component.set_static_mesh(tanks[index][part])
            obj.set_actor_location(ue.Vector(x+35.*part,y,187.*part),False,True)

    def read():
        c.capture_scene()
        data = R.read_render_target_raw(world,target,False)
        if len(data)!=width*height:
            raise ValueError('Readback failed')
        return [p.r for p in data]

    def depth():
        c.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_SCENE_DEPTH)
        c.capture_scene()
        value = R.read_render_target_raw_pixel(world,target,width//2,height//2,False).r
        c.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        if not isfinite(value) or value<=0.:
            raise ValueError('Invalid depth')
        return value

    def change(before):
        diffs = [abs(x-y) for x,y in zip(before,read())]
        if not all(map(isfinite,diffs)):
            raise ValueError('Non-finite steel colour')
        return sum(v>.01 for v in diffs),sum(diffs),diffs[len(diffs)//2]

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
        slab.static_mesh_component.set_material(0,road)
        slab.set_actor_scale3d(ue.Vector(300.,300.,.5))
        slab.set_actor_location(ue.Vector(0.,0.,-25.),False,True)
        ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
        if timing:
            for i in range(10):
                x,y = (i%5-2)*950.,(i//5-.5)*920.
                place([spawn(),spawn()],i%4,x,y)
                for j in range(3):
                    update(samples[i%4*8+j*2+(i+j)%2][1][1],x,y)
            ue.log(f'STEEL 30 responses instances={batch.get_instance_count()}')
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
                ue.log(f'STEEL 30 strikes {h} extra ms {median(extra):.4f}')
            return

        pair = [spawn(),spawn()]
        for h in (40,150):
            results = []
            for meta,frames in samples:
                tank,ray,pen = map(int,meta[:3])
                place(pair,tank)
                batch.clear_instances()
                distance = view(h,meta[11:14],ray==3)
                z = depth()
                before = read()
                signals = []
                for items in frames:
                    batch.clear_instances()
                    update(items)
                    signals.append(change(before))
                if signals[-1][0]:
                    raise ValueError('Stale steel flash')
                if signals[1][0]==0:
                    raise ValueError('Invisible strike at 40 ms')
                if ray==3 and not pen and tank%2==0:
                    pair[1].set_actor_rotation(ue.Rotator(yaw=55.),False)
                    clear_z = depth()
                    clear_colour = read()
                    update(frames[0])
                    seen = change(clear_colour)[0]
                    ue.log(f'STEEL nose tank={tank} h={h} rotated depth-cm={clear_z-distance:.2f} pixels={seen}')
                    if not seen or abs(clear_z-distance)>1.:
                        raise ValueError('Gun moved aside but contact still hidden')
                    pair[1].set_actor_rotation(ue.Rotator(),False)
                    batch.clear_instances()
                if not (tank or pen or ray):
                    slab.set_actor_location(ue.Vector(0.,0.,590.),False,True)
                    hidden = read()
                    update(frames[1])
                    if change(hidden)[0]:
                        raise ValueError('Steel showing through cover')
                    slab.set_actor_location(ue.Vector(0.,0.,-25.),False,True)
                results.append((z-distance,signals))
            for pen in (0,1):
                subset = results[pen::2]
                errors = [round(z,1) for z,_ in subset]
                ue.log(f'STEEL {h} pen={pen} depth-cm {errors}')
                for phase in range(3):
                    counts = [v[phase][0] for _,v in subset]
                    ue.log(f'STEEL {h} pen={pen} phase={phase} pixels {min(counts)}..{max(counts)} '
                           f'median={median(counts)} zero={counts.count(0)}')
            if any(a[1][0][1]>=b[1][0][1] for a,b in zip(results[::2],results[1::2])):
                raise ValueError('Penetration core lost')
        batch.clear_instances()
        errors = []
        for index, angle, h, point in aim:
            place(pair,index)
            component_ = pair[1].static_mesh_component
            for slot, material in enumerate(tanks[index][1].get_editor_property('static_materials')):
                mid = component_.create_dynamic_material_instance(slot,material.get_editor_property('material_interface'))
                mid.set_scalar_parameter_value('GunPitch',angle)
            distance = view(h,point)
            errors.append(round(depth()-distance,3))
        if aim:
            ue.log(f'STEEL barrel depths cm {errors}')
            if max(map(abs,errors))>.1:
                raise ValueError('Barrel pitch and surface disagree')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
