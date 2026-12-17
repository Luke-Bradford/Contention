"""Blender. Split the battle vehicles into paired knockout and stripped pieces (#1040)."""
import hashlib
import json
from pathlib import Path
import sys
import zlib

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/'unreal')]
import vehicle_states
from combat_export import array_mesh
from combat_sockets import roof_sites
from court_fbx import save_json, write_fbx
from wreck_finish import finish, heat_sources, kit, refine
from wreck_records import PAIRS


def values(items, key, width, dtype='f'):
    result = np.empty(len(items)*width, dtype)
    items.foreach_get(key, result)
    return result.reshape(-1, width)


def geometry(ob, atlas, transform, job, moving, mouths):
    """Resample the part's own camouflage and shading on shorter triangles."""
    mesh = ob.data
    if len(mesh.loops) != 3*len(mesh.polygons) or mesh.color_attributes[0].domain != 'CORNER':
        raise ValueError(ob.name)
    m = np.asarray(transform @ ob.matrix_world)
    verts = values(mesh.vertices, 'co', 3) @ m[:3, :3].T + m[:3, 3]
    points = verts[values(mesh.loops, 'vertex_index', 1, 'i').ravel()]
    uv = values(mesh.uv_layers[0].data, 'uv', 2)
    tint = values(mesh.color_attributes[0].data, 'color', 4)[:, :3]
    faces = refine(np.column_stack((points, uv, tint)).reshape(-1, 3, 8))
    xyz = faces[:, :, :3].reshape(-1, 3)
    uv = faces[:, :, 3:5].reshape(-1, 2)
    ix, iy = np.floor(uv*atlas.shape[1::-1]).astype(int).T
    base = atlas[iy % len(atlas), ix % atlas.shape[1], :3]*faces[:, :, 5:].reshape(-1, 3)
    a, b, c = faces[:, :, :3].transpose(1, 0, 2)
    normal = np.cross(b-a, c-a)
    up = normal[:, 2] / np.maximum(1e-12, np.linalg.norm(normal, axis=1))
    phase = zlib.crc32(job['unit'].encode())/2**32 * np.pi*2
    paint = finish(xyz, base, np.repeat(up, 3), mouths, job['ring_m'][2] + (.7 if moving else 0),
                   job['state'] == 'knocked_out', phase, not moving and ob.name != 'hull')
    if not np.isfinite(paint).all():
        raise ValueError(ob.name)
    return kit(xyz), np.arange(len(xyz)).reshape(-1, 3), paint


def split(source, job):
    from mathutils import Matrix, Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    objs = {ob.name: ob for ob in bpy.context.scene.objects}
    # The old wreck has a turret thrown to a fixed spot and an extra ground quad.
    # Keep its torn deck and running gear. The battle places its own turret and stain.
    stripped = job['state'] == 'knocked_out'
    names = [n for n, ob in objs.items() if ob.type == 'MESH' and n not in ('residue', 'debris')]
    body, turret = vehicle_states.split_names(names)
    if not body or not turret:
        raise ValueError(job)
    ring = Vector(job['ring_m'])
    pose = objs['turret_pose'].matrix_world
    atlas, = [im for im in bpy.data.images if im.name.endswith('_basecolor')]
    pixels = np.empty(len(atlas.pixels), 'f')
    atlas.pixels.foreach_get(pixels)
    atlas = pixels.reshape(atlas.size[1], atlas.size[0], 4)
    groups = []
    for moving, parts in enumerate((body, turret)):
        # Preserve the immobilised model's baked lean and gun pose exactly as vehicle_split does.
        transform = Matrix.Translation(ring) @ pose.inverted() if moving and stripped else Matrix.Identity(4)
        mouths = heat_sources(job['family'], ring, moving, stripped)
        groups.append([geometry(objs[n], atlas, transform, job, moving, mouths) for n in parts])
    return groups


def export(job, folder, source):
    body, turret = split(source, job)
    unit, state = job['unit'], job['state']
    stripped = state == 'knocked_out'
    ring = kit(job['ring_m'])
    hull, head = PAIRS[state]
    xy = heat_sources(job['family'], job['ring_m'], False, stripped)
    length = np.ptp(np.concatenate([v for v, _, _ in body])[:, 1])
    sites = roof_sites(body, length, [(y, -x) for x, y in xy])
    fx = dict(fire=sites[0], smoke=sites[1], hatches=sites)
    p = np.concatenate([v for v, _, _ in turret])
    origin = .5*(p.min(0)+p.max(0)) if stripped else ring
    local = [(v-origin, f, c) for v, f, c in turret]
    bpy.ops.wm.read_factory_settings(use_empty=True)

    def emit(suffix, parts, socket, **extra):
        ob = array_mesh(f'SM_{unit}_{suffix}', parts, 'BurntSteel')
        return write_fbx(ob, folder, state=suffix, unit=unit, turret_ring_m=socket.tolist(), **extra)

    mounts = dict(separation_m=origin.tolist()) if stripped else {}
    lower = emit(hull, body, ring, attach_m=fx, **mounts)
    upper = emit(head, local, ring-origin, mount_m=origin.tolist())
    return lower, upper


def run(handover, root):
    jobs = [j for j in vehicle_states.jobs(json.loads((handover/'manifest.json').read_bytes()))
            if j['lod'] == '0']
    if root.exists():
        raise ValueError('Provide an unused output directory')
    rows = {}
    for job in jobs:
        path = handover/job['source']
        for row in export(job, root/'Vehicles', path):
            name = row['name']
            rows[name] = dict(source=job['source'], source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                              record_sha256=hashlib.sha256((root/'Vehicles'/f'{name}.json').read_bytes()).hexdigest())
            print(name, row['triangles'], row['turret_ring_m'], flush=True)
    save_json(root/'wrecks.json', rows)


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
