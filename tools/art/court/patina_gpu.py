"""Numerical checks on staged SM6 tanks at game pixel scale. No files captured."""
from math import atan, cos, degrees, hypot, isfinite, radians, sin, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

from eject_gpu import R, asset, blank_stage
from patina_import import NAMES, path, source
from steel_extract import VEHICLES
from patina_trace import samples, pivots

WRECK = '/Game/Bench/Court/Combat/Wreck13/SM_'
STATES = (('Hull', 'Turret'), ('Hull_Damaged', 'Turret_Damaged'),
          ('burnt', 'seated'), ('disabled', 'disabled_seated'), ('turret_off', 'detached'))
V, ROT = ue.Vector, ue.Rotator


def run(fixture, pivot_file, timing=False):
    rows = []
    points = pivots(pivot_file.read_text(encoding='ascii'))
    for unit, part, state, data in samples(fixture.read_text(encoding='ascii')):
        side = 'char' if state>=2 else unit[:3]
        key = unit+STATES[state][int(part>0)]
        mesh = asset((WRECK if state>=2 else VEHICLES)+key)
        rows.append((unit, part, state, mesh, asset(source(side)), asset(path(side)), data))
    world, actors = blank_stage()
    width, height = (1920, 1080) if timing else (71, 61)
    target = R.create_render_target2d(world, width, height, ue.TextureRenderTargetFormat.RTF_RGBA32F)
    created = []

    def spawn(kind=ue.StaticMeshActor):
        a = actors.spawn_actor_from_class(kind, V(), ROT(), transient=True)
        created.append(a)
        if kind==ue.StaticMeshActor:
            a.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return a

    def view(h, x=0., y=0., z=120.):
        pitch = 42.17779 if h==40 else 52.78174
        d = (100*h-z)/tan(radians(pitch))
        camera.set_actor_location_and_rotation(V(x, y+d, 100*h), ROT(pitch=-pitch, yaw=-90.), False, True)

    def capture():
        lens.capture_scene()
        values = [p.r+p.g+p.b for p in R.read_render_target_raw(world, target, False)]
        if len(values)!=width*height or not isfinite(sum(values)):
            raise RuntimeError('Invalid readback')
        return values

    def changed(base):
        result = [i for i, (a,b) in enumerate(zip(base, capture())) if abs(a-b)>.01]
        return len(result), min((hypot(i%width-width//2, i//width-height//2) for i in result), default=99.)

    try:
        camera = spawn(ue.SceneCapture2D)
        lens = camera.capture_component2d
        mode = ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR if timing else ue.SceneCaptureSource.SCS_BASE_COLOR
        for key, value in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                               fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), capture_source=mode).items():
            lens.set_editor_property(key, value)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
        if timing:
            light = spawn(ue.DirectionalLight)
            light.set_actor_rotation(ROT(pitch=-48., yaw=142.), False)
            lamp = light.get_component_by_class(ue.DirectionalLightComponent)
            lamp.set_mobility(ue.ComponentMobility.MOVABLE)
            lamp.set_intensity(5.)
            lamp.set_cast_shadows(False)
            road = spawn()
            road.static_mesh_component.set_static_mesh(asset('/Engine/BasicShapes/Cube'))
            road.static_mesh_component.set_material(0, asset('/Game/Environment/Vale/M_Vale_Metalling'))
            road.set_actor_scale3d(V(300., 300., .5))
            road.set_actor_location(V(0., 0., -25.), False, True)
            pairs = []
            for i in range(10):
                for part in (0, 1):
                    _, _, _, mesh, base, coat, data = rows[40*(i%2)+part*10]
                    a = spawn()
                    a.set_actor_location(V((i%5-2)*950.+35.*part, (i//5-.5)*920., 187.*part), False, True)
                    comp = a.static_mesh_component
                    comp.set_static_mesh(mesh)
                    # Four live slots, spread across the component.
                    comp.set_custom_primitive_data_float_array(0, [v+dx if k==0 else v
                        for dx in (0., -40., -80., -120.) for k, v in enumerate(data[:8])])
                    pairs.append((comp, (base, coat)))
            for h in (40, 150, 150, 40):
                view(h)
                extra = []
                for rep in range(36):
                    elapsed = {}
                    for toggle in (rep%2, 1-rep%2):
                        for component, options in pairs:
                            component.set_material(0, options[toggle])
                        start = perf_counter_ns()
                        lens.capture_scene()
                        R.read_render_target_raw_pixel(world, target, width//2, height//2, False)
                        elapsed[toggle] = (perf_counter_ns()-start)*1.e-6
                    if rep>=6:
                        extra.append(elapsed[1]-elapsed[0])
                ue.log(f'PATINA {h} m ten tanks extra ms {median(extra):.4f}')
            return

        subject = spawn()
        comp = subject.static_mesh_component
        for h in (40, 150):
            visible = set()
            for index, (unit, part, state, mesh, base, coat, data) in enumerate(rows):
                pitch = 12. if part==2 and state<2 else 0.
                yaw = (13. if part else 0.)-(90. if state>=2 else 0.)
                subject.set_actor_location_and_rotation(V(0., 0., 187.*int(part>0)), ROT(yaw=yaw), False, True)
                comp.set_static_mesh(mesh)
                x, y, z = data[:3]
                if pitch:
                    px, pz = points[mesh.get_name()[3:]]
                    c, s = cos(radians(pitch)), sin(radians(pitch))
                    x, z = px+c*(x-px)-s*(z-pz), pz+s*(x-px)+c*(z-pz)
                c, s = cos(radians(yaw)), sin(radians(yaw))
                view(h, c*x-s*y, s*x+c*y, z+187.*int(part>0))

                def apply(mat):
                    if pitch:
                        mid = comp.create_dynamic_material_instance(0, mat)
                        mid.set_scalar_parameter_value('GunPitch', pitch)
                    else:
                        comp.set_material(0, mat)

                apply(base)
                capture()
                before = capture()
                apply(coat)
                if any(comp.get_custom_primitive_data_index_for_vector_parameter(k)!=i*4
                       for i,k in enumerate(NAMES)):
                    raise ValueError('Wrong primitive data layout')
                clean = changed(before)[0]
                comp.set_custom_primitive_data_float_array(0, data)
                count, distance = changed(before)
                comp.set_custom_primitive_data_float_array(0, [0.]*32)
                cleared = changed(before)[0]
                if clean or cleared:
                    raise ValueError(f'Empty payload changed {mesh.get_name()}')
                if count:
                    visible.add((unit, part, data[3]>0, state>=2))
                # Keep the EDP side fitting in the sample even when Nanite drops it.
                fitting = unit=='edp_mbt_' and index//10%4==1 and state>=2
                if (not count and not fitting) or (state<2 and part and distance>1.5):
                    raise ValueError(f'Missing contact at {h} m on {mesh.get_name()}')
                ue.log(f'PATINA sample {unit} {part} {state} {data[3]} {h} {count} {distance:.2f} {clean} {cleared}')
            if len(visible)!=24:
                raise ValueError(f'Missing component or verdict at {h} m {visible}')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
