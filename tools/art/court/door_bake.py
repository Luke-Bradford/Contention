"""Blender 5.3. Bake the eight cosmetic contact shapes from the private bent panels."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bmesh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from door_fit import CM, load
from door_geometry import DOORS
from door_mass import profile


def bake(folder, out):
    source = (folder/'doors.json').read_bytes()
    files = json.loads(source)['files']
    rows = ['// doors.json SHA-256 '+sha256(source).hexdigest(), '#pragma once',
            '#include "door_flight.h"', 'namespace CourtDoor', '{']
    for unit in ('adc_ltv', 'edp_ltv'):
        for key in DOORS:
            name = unit+'_'+key
            levels = []
            for lod in range(3):
                filename = f'{name}_bent_lod{lod}.fbx'
                faces, _ = load(folder/filename, files[filename])
                levels.append(faces*CM)
            centre = files[name+'_bent_lod0.fbx']['rest']['centre_cm']
            points = np.unique(np.vstack(levels).reshape(-1, 3).round(3), axis=0)
            mesh = bmesh.new()
            try:
                verts = [mesh.verts.new(p) for p in points]
                bmesh.ops.convex_hull(mesh, input=verts)
                hull = [v.co[:] for v in verts if v.link_faces]
                value = profile(centre, levels[0], hull, key)
                rows.append(f'inline constexpr Shape {name}{value};')
            finally:
                mesh.free()
    rows.append('}')
    with (out/'door_profiles.h').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(rows)+'\n')


if __name__ == '__main__':
    bake(*(Path(k).resolve() for k in sys.argv[sys.argv.index('--')+1:]))
