"""Build the pinned truck replacements and sample Bullet on a stationary, level test."""
from hashlib import sha256
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_bake import rigid
from combat_export import array_mesh
from court_fbx import save_json, write_fbx
from vale_break import CUE, FPS, LAND, LAST, MOVING, UNIT, assemble, checked, sites, source
from wreck_lod import arrays, load
from wreck_shape import cluster


def launch(ob, key, rng):
    start = CUE.get(key, CUE['glass'])+1
    hinge = Vector((1.122, -2.68, 1.96))
    pivot = ob.location.copy()
    if key == 'door':
        vel, spin, mass, steps = (.65, .13, -.29), (.53, -.21, 0.), 27., 9
    elif key == 'mirror':
        vel, spin, mass, steps = (3.13, -2.07, .81), (-8., 4., 7.3), 2.6, 3
    else:
        vel = (rng.uniform(3., 6.), rng.uniform(-1.7, 1.8), rng.uniform(-.7, 2.2))
        spin, mass, steps = rng.uniform(-11., 11., 3), .13, 3
    rb = rigid(ob, mass)
    if key.startswith('chip'):
        # The initial shards touch. Keep only shard-ground contacts so adjacent
        # collision margins cannot launch a chip at the solver handoff.
        layer = 1+int(key[4:])
        rb.collision_collections = tuple(i == layer for i in range(20))
        rb.collision_margin = .002
        rb.angular_damping = .9
        rb.restitution = .075
        rb.friction = .84
    rb.kinematic = True
    rb.keyframe_insert('kinematic', frame=start+steps)
    rb.kinematic = False
    rb.keyframe_insert('kinematic', frame=start+steps+1)
    for i in range(steps+1):
        t = i/FPS
        ob.location = pivot+Vector(vel)*t
        ob.rotation_euler = Vector(spin)*t
        if key == 'door':
            angle = -1.17*(i/steps)**1.24
            ob.rotation_euler.z = angle
            ob.location += Matrix.Rotation(angle, 3, 'Z') @ (pivot-hinge)-(pivot-hinge)
        ob.keyframe_insert('location', frame=start+i)
        ob.keyframe_insert('rotation_euler', frame=start+i)
    for curve in ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for keyframe in curve.keyframe_points:
            keyframe.interpolation = 'LINEAR'


def tracks(objects):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, LAST
    sc.render.fps, sc.render.fps_base = FPS, 1.
    sc.frame_set(1)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -.25))
    floor = bpy.context.object
    floor.scale = (80., 80., .5)
    rigid(floor, 0).collision_collections = (True,)*20
    world = sc.rigidbody_world
    world.point_cache.frame_end = LAST
    world.substeps_per_frame = 20
    world.solver_iterations = 24
    rng = np.random.default_rng(916)
    for name in MOVING:
        launch(objects[name], name, rng)
    samples = {name: [] for name in MOVING}
    for frame in range(1, LAST+1):
        sc.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        for key, out in samples.items():
            ob = objects[key]
            pose = ob.evaluated_get(graph).matrix_world.copy()
            low = min((pose @ v.co).z for v in ob.data.vertices)
            # Bake out minor solver penetration. Do not rescue a tunnel or a hover.
            if low < -.025:
                raise ValueError((key, frame, 'under floor', low))
            pose.translation.z -= min(0., low)
            if frame == LAST and low > .04:
                raise ValueError((key, 'not down', low))
            out.append([round(x, 7) for x in (*pose.translation, *pose.to_quaternion())])
    return samples


def corners(mesh):
    p, f, c = mesh
    return np.column_stack((p, c))[f]


def build(court, dest):
    path, src = source(court)
    _, mesh = load(path, src)
    groups = assemble(mesh)
    groups['wheels_far'] = [cluster(*groups['wheels'][0], .095)]
    shards = groups.pop('shards')
    dest.mkdir(parents=True, exist_ok=False)
    rows = {}
    for name, parts in groups.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pivot = np.zeros(3)
        if name in MOVING:
            p = np.vstack([g[0] for g in parts])
            pivot = .5*(p.max(0)+p.min(0))
        ob = array_mesh('SM_edp_contact_'+name, [(p-pivot, t, c) for p, t, c in parts], 'ContactPaint')
        before = corners(arrays(ob.data))
        row = write_fbx(ob, dest, unit=UNIT, part=name, bind_m=pivot.tolist())
        bpy.ops.wm.read_factory_settings(use_empty=True)
        file = dest/(row['name']+'.fbx')
        bpy.ops.wm.fbx_import(filepath=str(file), import_colors='LINEAR', use_anim=False)
        obj, = bpy.context.scene.objects
        if (obj.name != row['name'] or obj.data.materials.keys() != row['slots']
                or not np.allclose(obj.matrix_world, np.eye(4), atol=1e-5)):
            raise ValueError('Changed FBX '+name)
        result = arrays(obj.data)
        np.testing.assert_allclose(before, corners(result), atol=2e-5, rtol=0.)
        print('CHECKED', name, row['triangles'], flush=True)
        rows[name] = row

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects, chips = {}, {}
    for key in MOVING:
        if key.startswith('chip'):
            p, f, c = shards[int(key[4:])]
            pivot = p.mean(0)
            chips[key] = dict(bind_m=pivot.tolist(), points_m=(p-pivot).tolist(),
                              triangles=f.tolist(), rgb=c.tolist())
            # Give Bullet volume without altering the exported two-sided glass.
            parts = [(p-pivot+[dx, 0., 0.], f, c) for dx in (-.005, .005)]
        else:
            pivot = np.array(rows[key]['bind_m'])
            parts = [(p-pivot, f, c) for p, f, c in groups[key]]
        objects[key] = array_mesh(key, parts, 'ContactPaint')
        objects[key].location = pivot
    samples = tracks(objects)
    motion = dest/'movement.json'
    save_json(motion, dict(fps=FPS, frames=LAST, cues=CUE, glass=chips, xyz_wxyz=samples))
    save_json(dest/'contact.json', dict(unit=UNIT, hull_sha256=src['sha256'], parts=rows, sites=sites(),
                                      movement_sha256=sha256(motion.read_bytes()).hexdigest()))


def verify(folder):
    """Probe the rendered side through both cab skins after an independent reimport."""
    kit, motion = checked(folder)
    trees, points = {}, {}
    for key, row in kit['parts'].items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = folder/(row['name']+'.fbx')
        bpy.ops.wm.fbx_import(filepath=str(path), import_colors='LINEAR', use_anim=False)
        obj, = bpy.context.scene.objects
        xyz, faces, _ = arrays(obj.data)
        if (len(faces) != row['triangles'] or not np.allclose(obj.matrix_world, np.eye(4), atol=1e-5)
                or obj.name != row['name'] or obj.data.materials.keys() != row['slots']):
            raise ValueError(key)
        points[key] = xyz
        trees[key] = BVHTree.FromPolygons(xyz+row['bind_m'], faces, all_triangles=True)
    for name in ('mirror', 'door', 'pane'):
        point = Vector(kit['sites'][name]['local_m'])
        hit = trees[name].ray_cast((1.55, point.y, point.z), (-1., 0., 0.), .62)[0]
        if hit is None or (point-hit).length > .0001:
            raise ValueError(('Wrong surface', name, hit))
        print('SURFACE', name, tuple(hit), flush=True)
    # Short probes stop before the opposite side. At 2.56 m the buckled
    # roof must fill the top of the window. At 2.4 m it must stay open.
    probes = (({'door'}, -1.84, 1.76, .62), ({'pane'}, -1.91, 2.4, .62),
              ({'pane', 'burnt'}, -1.91, 2.56, .62), ({'mirror'}, -2.58, 2.49, .41))
    for expected, y, z, distance in probes:
        hits = {key for key, tree in trees.items()
                if tree.ray_cast((1.55, y, z), (-1., 0., 0.), distance)[0] is not None}
        if hits != expected:
            raise ValueError(('Unexpected geometry', expected, hits))
        print('APERTURE', sorted(hits), y, z, distance, flush=True)
    for name, samples in motion['xyz_wxyz'].items():
        if name in motion['glass']:
            points[name] = motion['glass'][name]['points_m']
        minimum, end = 100., 100.
        first = None
        verts = [Vector(p) for p in points[name]]
        for i, row in enumerate(samples):
            matrix = Matrix.Translation(row[:3]) @ Quaternion(row[3:]).to_matrix().to_4x4()
            end = min((matrix @ p).z for p in verts)
            minimum = min(minimum, end)
            if first is None and end <= .015:
                first = i
        if first != LAND[name] or minimum < -.0001 or end > .04:
            raise ValueError((name, minimum, end))
        print('GROUND', name, first, minimum, end, flush=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if args[0] == 'verify':
        verify(Path(args[1]).resolve())
    else:
        build(*(Path(s).resolve() for s in args))
