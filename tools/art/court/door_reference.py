"""Optional private test. Cast against complete LOD0 assemblies in background Blender."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from door_fit import CM, load
from door_geometry import DOORS
from door_strip import surfaces

PER_CASE = 800


def tree(triangles):
    vertices = triangles.reshape(-1, 3)
    loops = np.arange(len(vertices)).reshape(-1, 3)
    return BVHTree.FromPolygons(vertices.tolist(), loops.tolist(), all_triangles=True)


def assembly(folder, army, data, name):
    m = data['mounts'][name]
    sources = data['files']

    def read(key):
        path = key+'_lod0.fbx'
        return load(folder/path, sources[path])[0]*CM

    carrier = read(name+'_carrier')
    top = load(army/(name+'_turret_lod0.fbx'))[0]*CM+m['turret_cm']
    fixed = tree(np.concatenate((carrier, top)))
    doors = []
    for key in DOORS:
        variants = []
        for skin in ('whole', 'broken', 'bent'):
            part = name[:7]+'_'+key+'_'+skin
            tri = read(part)
            zones = sources[part+'_lod0.fbx']['faces_cm']
            labels = surfaces(tri, zones, skin=='whole')
            variants.append((tree(tri@np.array(m['rotation']).T+m['pins_cm'][key]), labels))
        variants.append((None, None))
        doors.append(variants)
    return fixed, doors


def write(folder, army, output):
    raw = (folder/'doors.json').read_bytes()
    data = json.loads(raw)
    names = ('adc_ltv_intact', 'adc_ltv_damaged', 'edp_ltv_intact', 'edp_ltv_damaged')
    models = [assembly(folder, army, data, name) for name in names]
    rng = np.random.default_rng(916)
    with (output/'contacts.txt').open('x', encoding='utf-8', newline='\n') as stream:
        print(sha256(raw).hexdigest(), PER_CASE, file=stream)
        for index, (fixed, doors) in enumerate(models):
            for side in (-1, 1):
                for front in range(4):
                    for rear in range(4):
                        layers = [(fixed, None)]+[meshes[state] for meshes, state in zip(doors, [front, rear]*2)]
                        for _ in range(PER_CASE):
                            ray = np.array([rng.uniform(-1.28, 1.28), side, rng.uniform(-.11, .11)])
                            mid = np.array([rng.uniform(-250, 120), -side*101., rng.uniform(115, 201)])
                            a, b = mid-99*ray, mid+40*ray
                            axis = ray/np.linalg.norm(ray)
                            best = np.linalg.norm(b-a)
                            kind, key, pos = 'none', 4, np.zeros(3)
                            for k, (mesh, labels) in enumerate(layers):
                                if mesh is None:
                                    continue
                                point, _, face, distance = mesh.ray_cast(a, axis, best)
                                if face is not None and distance < best:
                                    best = distance
                                    kind = 'hardware' if labels is None else labels[face]
                                    key = 4 if kind == 'hardware' else k-1
                                    pos = np.array(point)
                            print(index, side, front, rear, *a, *b, kind, key, *pos, file=stream)


if __name__ == '__main__':
    write(*(Path(k).resolve() for k in sys.argv[sys.argv.index('--')+1:]))
