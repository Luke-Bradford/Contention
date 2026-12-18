"""UE staging. Export rendered LOD 0 indices for the two Run 13 tanks."""
from array import array
import struct
import sys

import unreal as ue

from ruin_fire_import import asset

VEHICLES = '/Game/Units/Vehicles/SM_'


def extract(folder):
    if sys.byteorder!='little' or array('f').itemsize!=4 or array('I').itemsize!=4:
        raise ValueError('Expected little endian float32 and uint32')
    folder.mkdir()
    for side in ('adc','edp'):
        for part in ('Hull','Turret'):
            for suffix in ('','_Damaged'):
                name = side+'_mbt_'+part+suffix
                mesh = asset(VEHICLES+name)
                points = {}
                indices = []
                for section in range(mesh.get_num_sections(0)):
                    raw, ids = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,section)[:2]
                    if not raw or not ids or len(ids)%3 or min(ids)<0 or max(ids)>=len(raw):
                        raise ValueError('Invalid LOD section')
                    mapping = [points.setdefault((p.x,p.y,p.z),len(points)) for p in raw]
                    indices.extend(mapping[i] for i in ids)
                count = mesh.get_static_mesh_description(0).get_triangle_count()
                if not count or len(indices)!=count*3:
                    raise ValueError(f'{name} expected {count} triangles, got {len(indices)//3}')
                ue.log(f'STEEL {name} triangles={count} vertices={len(points)} '
                       f'height={min(p[2] for p in points):.1f}..{max(p[2] for p in points):.1f}')
                with (folder/(name+'.raw')).open('xb') as f:
                    f.write(struct.pack('<II',len(points),len(indices)))
                    array('f',(a for p in points for a in p)).tofile(f)
                    array('I',indices).tofile(f)
