"""Separate the actual Motorpool cab parts, bake rigid body motion and export static meshes."""
from hashlib import sha256
from math import pi
from pathlib import Path
from random import Random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_rules import FPS, END, HIT, partition, check, split_pane
from court_fbx import save_json, write_fbx

# Pinned polygon order and slot assignments. A re-authored cab needs a fresh mapping.
TOPOLOGY = "30f6f438b9f9a6af75978a00b0d03af2a800a14648520cf05901530f12a8d4f5"
SLOTS = ('DustPaint', 'Rubber', 'DarkSteel', 'Canvas', 'Glazing', 'Underside')
ROT = Matrix.Rotation(-pi/2, 4, 'Z')


def separate(source, name, keep):
    bm = bmesh.new()
    bm.from_mesh(source.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context='FACES')
    mesh = source.data.copy()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if len(mesh.polygons) != len(keep) or not mesh.uv_layers:
        raise ValueError(name)
    obj = bpy.data.objects.new('Break '+name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if name not in ('frame', 'crushed'):
        centre = sum((Vector(p) for p in obj.bound_box), Vector())/8
        mesh.transform(Matrix.Translation(-centre))
        obj.location = centre
    return obj



def broken_edges(source, damaged):
    """Leave a chipped fringe of the near windscreen, retaining the glass UVs."""
    face = source.data.polygons[467]
    uv = source.data.uv_layers.active.data
    points = [source.data.vertices[i].co.copy() for i in face.vertices]
    tex = [uv[i].uv.copy() for i in face.loop_indices]
    middle, centre = sum(points, Vector())/4, sum(tex, Vector((0, 0)))/4
    bm = bmesh.new()
    bm.from_mesh(damaged.data)
    layer = bm.loops.layers.uv.active
    rng = Random(1864)
    for j in range(4):
        k = (j+1) % 4
        for i in range(12):
            a, b = i/12, (i+1)/12
            d = rng.uniform(.025, .24) * (1.9 if i in (0, 11) else 1.)
            t = (a+b)*.5
            verts = (points[j].lerp(points[k], a), points[j].lerp(points[k], b),
                     points[j].lerp(points[k], t).lerp(middle, d))
            coords = (tex[j].lerp(tex[k], a), tex[j].lerp(tex[k], b),
                      tex[j].lerp(tex[k], t).lerp(centre, d))
            tri = bm.faces.new([bm.verts.new(p) for p in verts])
            tri.material_index = 4
            for loop, st in zip(tri.loops, coords, strict=True):
                loop[layer].uv = st
    bm.to_mesh(damaged.data)
    bm.free()


def wear(damaged):
    """Baked dirt and abrasion weights at the crush, for the worn paint material."""
    mesh = damaged.data
    layer = mesh.color_attributes.new(name='Wear', type='FLOAT_COLOR', domain='POINT')
    rng = Random(440)
    for v, row in zip(mesh.vertices, layer.data, strict=True):
        x, y, z = v.co
        proximity = max(0., 1.-((x-2.79)**2*.54+(y+.91)**2*.85+(z-2.72)**2*.46)**.5)
        row.color = (min(.94, proximity*rng.uniform(.95, 2.25)), 0, 0, 1)
    paint = mesh.materials[0].copy()
    mesh.materials[0] = paint
    tree = paint.node_tree
    base = tree.nodes['Principled BSDF'].inputs['Base Color']
    mix = tree.nodes.new('ShaderNodeMixRGB')
    if base.is_linked:
        tree.links.new(base.links[0].from_socket, mix.inputs[1])
    else:
        mix.inputs[1].default_value = base.default_value
    mix.inputs[2].default_value = (.018, .012, .008, 1.)
    attr = tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name = layer.name
    red = tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(attr.outputs[0], red.inputs[0])
    tree.links.new(red.outputs[0], mix.inputs[0])
    tree.links.new(mix.outputs[0], base)


def cab(scene):
    source = scene.objects['Hauler | Formed cab and ladder frame']
    rows = [(tuple(f.vertices), f.material_index) for f in source.data.polygons]
    if sha256(repr(rows).encode()).hexdigest() != TOPOLOGY:
        raise ValueError('Cab topology changed. Remap the seams before export.')
    source.hide_render = True
    sections = partition(rows)
    parts = {name: separate(source, name, ids) for name, ids in sections.items()}
    # The opening is the original doorway. Buckle the surrounding roof and pillar
    # together with the trim and leave the near windscreen bay open.
    damaged = separate(source, 'crushed', sections['frame']-{467})
    broken_edges(source, damaged)
    for v in damaged.data.vertices:
        x, y, z = v.co
        bend = max(0., 1.-abs(x-2.83)/1.27)*max(0., min(1., -y*1.32))*max(0., z-1.8)
        v.co += Vector((-.16, .24, -.36))*bend
    damaged.data.update()
    wear(damaged)
    parts['crushed'] = damaged
    bpy.context.view_layer.update()
    return parts


def flecks(window):
    # Cut the actual convex window polygon in its own coordinates. No squares.
    mesh = window.data
    polygon = [tuple(mesh.vertices[i].co) for i in mesh.polygons[0].vertices]
    mat = bpy.data.materials.new('Fracture')
    mat.use_nodes = True
    bs = mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (.067, .081, .091, 1)
    bs.inputs['Metallic'].default_value = .63
    bs.inputs['Roughness'].default_value = .18
    bs.inputs['Transmission Weight'].default_value = .38
    shards = []
    for index, cell in enumerate(split_pane(polygon)):
        centre = sum(map(Vector, cell), Vector())/len(cell)
        points = [Vector(p)-centre for p in cell]
        n = len(points)
        geo = bpy.data.meshes.new('Shard')
        geo.from_pydata(points+[v+Vector((0, .009, 0)) for v in points], [],
                        [list(range(n)), list(reversed(range(n, 2*n)))] +
                        [(i, i+n, (i+1) % n+n, (i+1) % n) for i in range(n)])
        geo.materials.append(mat)
        chip = bpy.data.objects.new('Glass %02d' % index, geo)
        bpy.context.scene.collection.objects.link(chip)
        chip.location = window.location+centre
        shards.append(chip)
    return shards


def rigid(obj, mass):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.rigidbody.object_add()
    rb = obj.rigid_body
    rb.type = 'ACTIVE' if mass else 'PASSIVE'
    rb.collision_shape = 'CONVEX_HULL' if mass else 'BOX'
    rb.use_margin = True
    rb.collision_margin = .003
    rb.friction = .69
    rb.restitution = .22
    if mass:
        rb.mass = mass
        rb.angular_damping = .22
        rb.linear_damping = .08
        rb.use_deactivation = True
    return rb


def throw(obj, start, velocity, spin, mass, swing=False):
    """Hand off the short authored swing to Bullet on the last keyed pose."""
    origin = obj.location.copy()
    hinge = Vector((3.48, -1.28, 2.36))
    rb = rigid(obj, mass)
    count = 8 if swing else 3
    rb.kinematic = True
    rb.keyframe_insert('kinematic', frame=start+count)
    rb.kinematic = False
    rb.keyframe_insert('kinematic', frame=start+count+1)
    for i in range(count+1):
        t = i/FPS
        obj.location = origin+Vector(velocity)*t
        obj.rotation_euler = Vector(spin)*t
        if swing:
            yaw = 1.24*(i/count)**1.24
            obj.rotation_euler.z = yaw
            obj.location += Matrix.Rotation(yaw, 3, 'Z') @ (origin-hinge)-(origin-hinge)
        obj.keyframe_insert('location', frame=start+i)
        obj.keyframe_insert('rotation_euler', frame=start+i)
    for curve in obj.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'


def sample(scene, parts, shards):
    scene.frame_start = 1
    scene.frame_end = END
    scene.render.fps = FPS
    scene.render.fps_base = 1.
    scene.frame_set(1)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -.125))
    floor = bpy.context.object
    floor.scale = (60, 60, .25)
    floor.hide_render = True
    rigid(floor, 0)
    world = scene.rigidbody_world
    world.point_cache.frame_end = END
    world.substeps_per_frame = 16
    world.solver_iterations = 24
    throw(parts['mirror'], HIT['mirror'], (.98, -3.5, .94), (6., -7., 4.), 3.)
    throw(parts['arch'], HIT['arch'], (-1.42, -4.65, .86), (-4., 1.2, 2.3), 13.)
    throw(parts['door'], HIT['door'], (.68, -.74, -.32), (-.87, -.29, 0), 23., True)
    rng = Random(916)
    for obj in shards:
        throw(obj, HIT['glass'], (rng.uniform(-2, 2), rng.uniform(-5, -1.7), rng.uniform(-.3, 2.7)),
              [rng.uniform(-13, 13) for _ in range(3)], .05)
    tracks = {ob: [] for ob in [parts[k] for k in ('door', 'arch', 'mirror')]+shards}
    for frame in range(1, END+1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        for ob, track in tracks.items():
            matrix = ob.evaluated_get(graph).matrix_world.copy()
            # Thin glass may briefly tunnel through a solver substep. Correct
            # the exported sample once rather than simulate fragments at runtime.
            if ob in shards:
                low = min((matrix @ v.co).z for v in ob.data.vertices)
                matrix.translation.z -= min(low, 0.)
            track.append(matrix)
    bpy.ops.rigidbody.world_remove()
    for ob, track in tracks.items():
        ob.animation_data_clear()
        ob.matrix_world = track[0]
    scene.frame_set(1)
    return tracks

def encode(mat):
    pos, q, _ = (ROT @ mat @ ROT.inverted()).decompose()
    return [round(a, 6) for a in (*pos, q.x, q.y, q.z, q.w)]


def build(court):
    src = court/'Field/Motorpool/Yard/adc_logistics.blend'
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    parts = cab(scene)
    shards = flecks(parts['glass'])
    tracks = sample(scene, parts, shards)
    baked = {}
    for k in ('mirror', 'arch', 'door'):
        ob = parts[k]
        clearance = [min((m @ v.co).z for v in ob.data.vertices) for m in tracks[ob]]
        if min(clearance) < -.001 or clearance[-1] > .012:
            raise ValueError('Check ground contact for '+k)
        baked[k] = [encode(m) for m in tracks[ob]]
        print(k, len(baked[k]), baked[k][0], baked[k][-1])
    check(baked)
    return scene, parts, shards, tracks

def export(court, dest):
    _, parts, shards, tracks = build(court)
    dest.mkdir(parents=True, exist_ok=False)
    records = {}
    materials = [bpy.data.materials.new(name) for name in SLOTS]
    for name, obj in parts.items():
        origin = encode(obj.matrix_world)
        mesh = obj.data
        mesh.transform(ROT)
        obj.matrix_world = Matrix.Identity(4)
        obj.name = 'SM_adc_logistics_cab_'+name
        ids = sorted({p.material_index for p in mesh.polygons})
        indices = [ids.index(p.material_index) for p in mesh.polygons]
        mesh.materials.clear()
        for i in ids:
            mesh.materials.append(materials[i])
        for face, slot in zip(mesh.polygons, indices, strict=True):
            face.material_index = slot
        mesh.update()
        rec = write_fbx(obj, dest, unit='adc_logistics', part=name)
        records[name] = dict(mesh=obj.name, bind=origin, sha256=rec['sha256'],
                             triangles=rec['triangles'], slots=rec['slots'])
    poses = {k: [encode(mat) for mat in tracks[parts[k]]] for k in ('door', 'arch', 'mirror')}
    check(poses)
    for k, rows in poses.items():
        if records[k]['bind'] != rows[0]:
            raise ValueError('Bind pose mismatch '+k)
    path = dest/'motion.json'
    save_json(path, dict(fps=FPS, first_frame=1, poses=poses))
    data = dict(unit='adc_logistics', front='-Y', units='metres', presentation_only=True,
                transform='xyz qx qy qz qw', parts=records, study_frames=HIT,
                motion_sha256=sha256(path.read_bytes()).hexdigest(), shard_count=len(shards))
    save_json(dest/'bodywork.json', data)


if __name__ == '__main__':
    court, dest = sys.argv[sys.argv.index('--')+1:]
    export(Path(court).resolve(), Path(dest).resolve())
