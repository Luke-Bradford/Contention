"""Blender 5.3. Cut surviving light vehicles into a carrier and four exchangeable panels."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/'unreal')]
import vehicle_states
from court_fbx import save_json
from door_geometry import DOORS, hinge, masks, panels, surfaces
from wreck_export import values

CM = np.array([100., -100., 100.])


def read(ob):
    m = ob.data
    col, = m.color_attributes
    if col.domain != 'CORNER' or len(m.loops) != len(m.polygons)*3:
        raise ValueError(ob.name)
    ids = values(m.loops, 'vertex_index', 1, 'i').ravel()
    return np.column_stack((values(m.vertices, 'co', 3)[ids], values(m.corner_normals, 'vector', 3),
                            values(m.uv_layers[0].data, 'uv', 2), values(col.data, 'color', 4))
                           ).reshape(-1, 3, 12)


def build(name, faces, mat, motion=None):
    data = np.asarray(faces, 'f').reshape(-1, 12)
    if not np.isfinite(data).all():
        raise ValueError(name)
    m = bpy.data.meshes.new(name)
    # Share identical corners without welding a hard edge or the reverse skin.
    _, unique, indices = np.unique(data.view('V48'), return_index=True, return_inverse=True)
    m.from_pydata(data[unique, :3].tolist(), [], indices.reshape(-1, 3).tolist())
    m.materials.append(mat)
    m.uv_layers.new(name='UVMap').data.foreach_set('uv', data[:, 6:8].flatten())
    col = m.color_attributes.new(name='Color', type='FLOAT_COLOR', domain='CORNER')
    col.data.foreach_set('color', data[:, 8:].flatten())
    m.normals_split_custom_set(data[:, 3:6].tolist())
    if motion is None:
        motion = np.zeros((len(data), 4), 'f')
    for label, pair in (('Pivot', motion[:, :2]), ('Anim', motion[:, 2:])):
        m.uv_layers.new(name=label).data.foreach_set('uv', pair.flatten())
    ob = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(ob)
    return ob


def assemble(meshes, body, cut, mat):
    """Preserve #634 wheel pivots and spin. Leave pre-scattered fragments and oil behind."""
    parts, motion = [], []
    for name in body:
        if name in ('residue', 'debris'):
            continue
        ob = meshes[name]
        if list(ob.data.materials) != [mat]:
            raise ValueError(name)
        transform = np.array(ob.matrix_world)
        f = cut if name == 'hull' else read(ob)
        f[:, :, :3] = f[:, :, :3] @ transform[:3, :3].T + transform[:3, 3]
        f[:, :, 3:6] = f[:, :, 3:6] @ transform[:3, :3].T
        parts.append(f)
        attr = np.zeros((len(f)*3, 4), 'f')
        if vehicle_states.motion_kind(name) == 'wheel':
            bounds = np.asarray(ob.bound_box) @ transform[:3, :3].T
            attr[:, :2] = transform[[0, 2], 3]
            attr[:, 2] = np.ptp(bounds, axis=0)[[0, 2]].max()*.5
        motion.append(attr)
    return build('carrier', np.concatenate(parts), mat, np.concatenate(motion))


def write(ob, path):
    if len(ob.data.uv_layers) != 3 or len(ob.data.color_attributes) != 1:
        raise ValueError(ob.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    result = bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, apply_scale_options='FBX_SCALE_UNITS',
                                      colors_type='SRGB', mesh_smooth_type='OFF', bake_anim=False)
    if result != {'FINISHED'}:
        raise RuntimeError(path)
    p = values(ob.data.vertices, 'co', 3)*CM
    return dict(sha256=sha256(path.read_bytes()).hexdigest(), triangles=len(ob.data.polygons),
                bounds_cm=[p.min(0).tolist(), p.max(0).tolist()])


def resting(tris):
    """Nearest supporting hull face to an area-weighted sheet centre, in Unreal centimetres."""
    import bmesh

    a, b, c = tris.transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
    centre = np.average(tris.mean(1), axis=0, weights=area)
    points = np.unique(tris.reshape(-1, 3), axis=0)
    hull = bmesh.new()
    try:
        verts = [hull.verts.new(p) for p in points]
        skin = bmesh.ops.convex_hull(hull, input=verts)['geom']
        hull.normal_update()
        planes = []
        for face in skin:
            if isinstance(face, bmesh.types.BMFace):
                normal = np.array(face.normal)
                distance = np.dot(normal, np.array(face.verts[0].co)-centre)
                if distance > 0:
                    planes.append((distance, normal))
        d, down = min(planes, key=lambda plane: plane[0])
    finally:
        hull.free()
    contact = centre+d*down
    if np.max((points-contact) @ down) > .02 or abs(down[1]) < .8:
        raise ValueError('Invalid resting face')
    return dict(centre_cm=centre.tolist(), up=(-down).tolist(), contact_cm=contact.tolist())


def load_body(source, row):
    if sha256(source.read_bytes()).hexdigest() != row['sha256']:
        raise ValueError(f'New topology, remap before exporting {source}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    for material in bpy.data.materials:
        material.use_nodes = False
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)
    meshes = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}
    body, _ = vehicle_states.split_names(list(meshes))
    carrier = meshes['hull']
    mat, = carrier.data.materials
    if mat.name != 'ltv_vehicle':
        raise ValueError(mat.name)
    f = read(carrier)
    keep, doors = masks(f, row)
    return meshes, body, mat, f, keep, doors


def export_job(job, source, row, out, files):
    meshes, body, mat, f, keep, doors = load_body(source, row)
    pose = np.array(meshes['hull'].matrix_world)
    unit, lod = job['unit'], int(job['lod'])
    joined = assemble(meshes, body, f[keep], mat)
    name = f"{unit}_{job['state']}_carrier_lod{lod}.fbx"
    files[name] = write(joined, out/name)
    mirror = np.diag([1., -1., 1.])
    anchors = dict(turret_cm=vehicle_states.ring_unreal_cm(job['ring_m']),
                   rotation=(mirror @ pose[:3, :3] @ mirror).tolist(), pins_cm={})
    for key in DOORS:
        pin = hinge(key)
        anchors['pins_cm'][key] = ((pose[:3, :3] @ pin+pose[:3, 3])*CM).tolist()
        if job['state'] == 'intact':
            for shape, data in panels(f, doors[key], row, key, lod).items():
                name = f'{unit}_{key}_{shape}_lod{lod}.fbx'
                files[name] = write(build(name[:-4], data, mat), out/name)
                if lod == 0:
                    zones = surfaces(data, key, shape == 'whole')
                    files[name]['faces_cm'] = {k: (tri*CM).tolist() for k, tri in zones.items()}
                if shape == 'bent' and lod == 0:
                    files[name]['rest'] = resting(data[:, :, :3]*CM)
    return anchors


def run(handover, root):
    if root.exists():
        raise ValueError('Provide an unused output directory')
    cuts = json.loads((HERE/'door_faces.json').read_bytes())
    jobs = vehicle_states.jobs(json.loads((handover/'manifest.json').read_bytes()))
    files, mounts = {}, {}
    for job in jobs:
        if job['family'] != 'ltv' or job['state'] not in ('intact', 'damaged'):
            continue
        key = job['unit']+'_'+job['state']
        tag = key+'_lod'+job['lod']
        record = export_job(job, handover/job['source'], cuts.pop(tag), root, files)
        if mounts.setdefault(key, record) != record:
            raise ValueError(f'Inconsistent pivots in {tag}')
        print('DOOR', tag, len(files), flush=True)
    if cuts or len(files) != 84:
        raise ValueError('Incomplete vehicle set')
    save_json(root/'doors.json', dict(mounts=mounts, files=files))


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
