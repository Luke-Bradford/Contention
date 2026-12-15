"""Apply the grade in memory to the existing private Vale study. Never save over it."""
import hashlib
import json
from zipfile import ZipFile
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_landform import sample, survey
from vale_plan import OUT, read


def apply(folder):
    with ZipFile(folder/'grade.zip') as bundle:
        rec = json.loads(bundle.read('grade.json'))
        raw = bundle.read('grade.rg32f')
    if hashlib.sha256(raw).hexdigest() != rec['sha256']:
        raise ValueError('Grade checksum mismatch')
    grid = np.frombuffer(raw, '<f4').reshape(rec['side'], rec['side'], 2)
    source = Path(bpy.data.filepath).parent/'maps/brodek_vale/map.json'
    world = read(source)
    if hashlib.sha256(source.read_bytes()).hexdigest() != rec['map_sha256']:
        raise ValueError('Rebuild the grade for this scene')

    def shift(x, y):
        z, w = sample(grid, x, y).T
        return (z-survey(x, y, world['relief']))*w

    scene = bpy.context.scene
    water = bpy.data.materials['Pond']
    substrate = bpy.data.materials['Field | open.003']
    for ob in scene.collection.objects:
        if not (ob.name.startswith('Land ') or ob.name in ('Headlands and lanes', 'Churchyard and gardens')):
            continue
        mesh = ob.data
        co = np.empty((len(mesh.vertices), 3), 'f')
        mesh.vertices.foreach_get('co', co.ravel())
        co[:, 2] += shift(*co[:, :2].T)
        mesh.vertices.foreach_set('co', co.ravel())
        # Old pond faces become substrate below a separate level water surface.
        slot = mesh.materials.find(water.name)
        if ob.name.startswith('Land ') and slot >= 0:
            mesh.materials[slot] = substrate
        mesh.update()
    props = [o for o in scene.objects if o.type == 'MESH' and
             (o.name.startswith(('SM_saloon_', 'SM_prop_')) or
              (o.users_collection and scene.collection not in o.users_collection))]
    xy = np.array([o.location[:2] for o in props], 'f')
    for ob, dz in zip(props, shift(*xy.T)):
        ob.location.z += float(dz)
    poly = next(t['polygon'] for t in world['terrain'] if t['id'] == 'mill_pond')
    x, y = zip(*poly)
    mesh = bpy.data.meshes.new('Level water')
    mesh.from_pydata([(a, b, 0) for a, b in ((min(x)-4, min(y)-4), (max(x)+4, min(y)-4),
                                             (max(x)+4, max(y)+4), (min(x)-4, max(y)+4))], [], [(0, 1, 2, 3)])
    mesh.materials.append(water)
    scene.collection.objects.link(bpy.data.objects.new('Mill pond', mesh))


if __name__ == '__main__':
    from vale_proof import render, SHOTS
    apply(OUT/'Organic')
    render(OUT/'Organic'/'landform', list(SHOTS))
