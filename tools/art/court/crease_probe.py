"""Reopen the fixed finishes against the installed driving and wreck kits, in a blank private project."""
from math import atan, degrees, isfinite, radians, tan
from statistics import median

import unreal as ue

from crease import bindings, records
from crease_check import camera, outside, screen
import crease_import as kit
from eject_gpu import R, asset, blank_stage

VEHICLES = '/Game/Units/Vehicles'
WRECKS = VEHICLES+'/Combat/Wreck13'


def run(plates, folder):
    world, actors = blank_stage()
    kit.run(plates, folder, verify=True)
    table = records(plates.read_bytes())
    panels = []
    for name, side, key in bindings():
        wreck = side == 'char'
        mesh = asset((WRECKS if wreck else VEHICLES)+'/Doors/'+name)
        finish = asset(kit.ROOT+'/MI_'+name[3:])
        panels.append((mesh, finish, 1 if '_neg_' in key else -1, wreck))
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

    width, height = 164, 128
    target = R.create_render_target2d(world, width, height)
    created = []

    def spawn(kind):
        actor = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(actor)
        return actor

    def sample(mat):
        comp.set_material(0, mat)
        lens.capture_scene()
        values = [p.r+p.g+p.b for p in R.read_render_target_raw(world, target, False)]
        if len(values) != width*height or not isfinite(sum(values)):
            raise ValueError('Invalid base colour')
        return values

    try:
        eye = spawn(ue.SceneCapture2D)
        lens = eye.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target,
                             capture_source=ue.SceneCaptureSource.SCS_BASE_COLOR).items():
            lens.set_editor_property(key, val)
        door = spawn(ue.StaticMeshActor)
        comp = door.static_mesh_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        counts = {}
        for mesh, finish, sign, wreck in panels:
            name = mesh.get_name()
            door.set_actor_location_and_rotation(ue.Vector(80., 0., 103.),
                                                 ue.Rotator(yaw=-90. if wreck else 0.), False, True)
            comp.set_material(0, None)
            comp.set_static_mesh(mesh)
            for h in (40, 150):
                p = camera(h)
                distance = 100*(h-1.)/tan(p)
                eye.set_actor_location_and_rotation(ue.Vector(0., sign*distance, 100*h),
                                                    ue.Rotator(pitch=-degrees(p), yaw=-sign*90.), False, True)
                quad = screen(table[name], h, sign, wreck)
                base = sample(mesh.get_material(0))
                other = sample(finish)
                back = sample(mesh.get_material(0))
                delta = [b-a for a, b in zip(base, other)]
                changed = [i for i, v in enumerate(delta) if abs(v) > .01]
                spill = [i for i in changed if outside(i%width+.5-width/2, i//width+.5-height/2, quad, 2.)]
                if base != back or not changed or spill:
                    raise ValueError((name, h, base != back, len(changed), len(spill)))
                counts.setdefault((wreck, h), []).append(len(changed))
        for key, row in sorted(counts.items()):
            ue.log(f'CREASE {key} count {len(row)} min {min(row)} median {median(row)} max {max(row)}')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup')
        finally:
            R.release_render_target2d(target)
