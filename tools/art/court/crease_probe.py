"""Reopen the fixed finishes against the installed driving and wreck kits, in a blank private project."""
from math import atan, degrees, isfinite, radians, tan
from statistics import median

import unreal as ue

from crease import bindings, paint_width, records
from crease_check import blocked, camera, outside, screen
import crease_import as kit
from eject_gpu import R, asset, blank_stage

VEHICLES = '/Game/Units/Vehicles'
WRECKS = VEHICLES+'/Combat/Wreck13'

# Test both sides of the diagonal, a scrape across it and a second pit.
# Signed radii in cm. These exercise the shader, independent of weapon selection.
MARKS = ((.24, .23, .24, -5.), (.69, .48, .21, 7.), (.28, .76, -.41, -4.), (.88, .29, 1.1, 4.))


def run(plates, folder, *, scored_root=None):
    world, actors = blank_stage()
    kit.run(plates, folder, verify=True)
    if scored_root is not None:
        kit.run(plates, folder, verify=True, scored_root=scored_root)
    table = records(plates.read_bytes())
    panels = []
    for name, side, key in bindings():
        wreck = side == 'char'
        mesh = asset((WRECKS if wreck else VEHICLES)+'/Doors/'+name)
        finish = asset(kit.ROOT+'/MI_'+name[3:])
        scored = asset(scored_root+'/MI_'+name[3:]) if scored_root is not None else None
        panels.append((mesh, finish, scored, paint_width(key), 1 if '_neg_' in key else -1, wreck))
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
        counts, hits = {}, {}
        for mesh, finish, scored, span, sign, wreck in panels:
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
                if scored is None:
                    continue
                # Clearing a pooled component must leave the original
                # fold, including on all three wreck bodies.
                comp.set_custom_primitive_data_float_array(0, [0.]*32)
                if sample(scored) != other:
                    raise ValueError(('Changed empty panel', name, h))
                for i in range(4, 8):
                    if comp.get_custom_primitive_data_index_for_vector_parameter(kit.NAMES[i]) != 4*i:
                        raise ValueError((name, kit.NAMES[i]))
                pack = [v for point in table[name] for v in (*point, 0.)]+[0.]*16
                pack[3] = span
                previous, changes = other, []
                for i, mark in enumerate(MARKS):
                    pack[16+i*4:20+i*4] = mark
                    comp.set_custom_primitive_data_float_array(0, pack)
                    current = sample(scored)
                    changes.append(sum(abs(x-y) > .01 for x, y in zip(previous, current)))
                    previous = current
                touched = [j for j, (x, y) in enumerate(zip(other, previous)) if abs(x-y) > .01]
                if h == 40 and not min(changes):
                    # Never require a strike to show through a fitting. A
                    # hidden centre can still leave part of a long scrape.
                    verts, indices, *_ = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
                    xyz = [(p.x, p.y, p.z) for p in verts]
                    for n, (u, v, _, _) in zip(changes, MARKS):
                        if not n and not blocked(table[name], h, sign, wreck, u, v, xyz, indices):
                            raise ValueError(('Missing exposed strike', name, h, changes))
                if (not touched or
                        any(outside(j%width+.5-width/2, j//width+.5-height/2, quad, 2.) for j in touched)):
                    raise ValueError(('Missing or misplaced strikes', name, h, changes))
                comp.set_custom_primitive_data_float_array(0, [0.]*32)
                if sample(scored) != other:
                    raise ValueError(('Stale paint', name, h))
                hits.setdefault((wreck, h), []).extend(changes)
        for key, row in sorted(hits.items()):
            ue.log(f'SCORED {key} visible {sum(x > 0 for x in row)} of {len(row)}, median {median(row)}')
        for key, row in sorted(counts.items()):
            ue.log(f'CREASE {key} count {len(row)} min {min(row)} median {median(row)} max {max(row)}')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup')
        finally:
            R.release_render_target2d(target)
