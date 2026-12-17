"""Blender. Preserve the four panel choices when the run 13 wreck body takes over."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from door_export import DOORS, build, hinge, masks, panels, read, vehicle_states
from asset_import_rules import read_record
from combat_export import array_mesh
from court_fbx import save_json, write_fbx
from wreck_export import geometry
from wreck_finish import heat_sources, kit
from wreck_door_mounts import mounts
from wreck_records import PAIRS, records


def load(job, source, cuts):
    path = source/job['source']
    row = cuts[job['unit']+'_'+job['state']+'_lod0']
    if sha256(path.read_bytes()).hexdigest() != row['sha256']:
        raise ValueError(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects = {ob.name: ob for ob in bpy.context.scene.objects if ob.type == 'MESH'}
    faces = read(objects['hull'])
    keep, doors = masks(faces, row)
    return objects, faces, keep, doors, row


def skins(job, source, cuts):
    _, faces, _, doors, row = load(job, source, cuts)
    return {key: panels(faces, mask, row, key, 0) for key, mask in doors.items()}


def paint(job, source, cuts, saved):
    objects, faces, keep, _, _ = load(job, source, cuts)
    body, _ = vehicle_states.split_names(list(objects))
    atlas, = [im for im in bpy.data.images if im.name.endswith('_basecolor')]
    pixels = np.empty(len(atlas.pixels), 'f')
    atlas.pixels.foreach_get(pixels)
    atlas = pixels.reshape(atlas.size[1], atlas.size[0], 4)
    mouths = heat_sources('ltv', job['ring_m'], False, job['state'] == 'knocked_out')
    cabin = objects['hull']
    pins = mounts(cabin.matrix_world)
    mat, = cabin.data.materials

    def shade(ob):
        return geometry(ob, atlas, Matrix.Identity(4), job, False, mouths)

    def set_skin(tris):
        # The existing paint pass identifies hull plates by node name.
        cabin.data = build('skin', tris, mat).data

    set_skin(faces[keep])
    carrier = [shade(objects[n]) for n in body if n not in ('debris', 'residue')]
    pieces = {}
    for key in DOORS:
        pin = hinge(key)
        mount = pins[key]
        for shape, local in saved[key].items():
            panel = local.copy()
            panel[:, :, :3] += pin
            set_skin(panel)
            p, f, c = shade(cabin)
            pieces[key+'_'+shape] = (mount, [(p-mount, f, c)])
    return carrier, pieces


def run(source, wrecks, root):
    if root.exists():
        raise ValueError('Provide an unused output directory')
    if sha256((wrecks/'wrecks.json').read_bytes()).hexdigest() != (
            '46d41b542777818393cb80e9cf1dabe489a48512b155f1b9d58b50f5e9c050b4'):
        raise ValueError('Expected the #1053 wreck release')
    release = records(wrecks, read_record)
    jobs = vehicle_states.jobs(json.loads((source/'manifest.json').read_bytes()))
    cuts = json.loads((HERE/'door_faces.json').read_bytes())
    cuts.update(json.loads((HERE/'wreck_door_faces.json').read_bytes()))
    directory = root/'Vehicles'
    result = {}
    for unit in ('adc_ltv', 'edp_ltv'):
        jobs_by_state = {j['state']: j for j in jobs if j['unit'] == unit and j['lod'] == '0'}
        saved = skins(jobs_by_state['intact'], source, cuts)
        for state, (label, _) in PAIRS.items():
            name = f'SM_{unit}_{label}'
            original = release[name]
            job = jobs_by_state[state]
            if not np.allclose(kit(job['ring_m']), original['turret_ring_m'], atol=.00001):
                raise ValueError(f'Changed turret ring on {name}')
            carrier, pieces = paint(job, source, cuts, saved)
            bpy.ops.wm.read_factory_settings(use_empty=True)

            def emit(suffix, parts, **extra):
                ob = array_mesh(name+'_'+suffix, parts, 'BurntSteel')
                row = write_fbx(ob, directory, state=label, unit=unit, **extra)
                sidecar = directory/(row['name']+'.json')
                result[row['name']] = sha256(sidecar.read_bytes()).hexdigest()

            sockets = {key: original[key] for key in ('turret_ring_m', 'attach_m', 'separation_m')
                       if key in original}
            emit('carrier', carrier, **sockets)
            for suffix, (mount, parts) in pieces.items():
                emit(suffix, parts, mount_m=mount.tolist())
            print('ASH', name, len(result), flush=True)
    if len(result) != 78:
        raise ValueError('Incomplete wreck set')
    save_json(root/'wreck_doors.json', result)


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
