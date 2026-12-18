"""Export the two Run 13 tanks from a blank UE stage. Centimetres, little endian."""
import unreal as ue

from ruin_fire_import import asset
from steel_table import pack

VEHICLES = '/Game/Units/Vehicles/SM_'


def write(path, points, indices):
    data = pack(points,indices)
    with path.open('xb') as f:
        f.write(data)


def turret(folder, name, desc):
    sections = [({},[]),({},[])]
    pivots = set()
    index = ue.TriangleID()
    for i in range(desc.get_triangle_count()):
        index.import_text(f'(IDValue={i})')
        if index.get_editor_property('id_value')!=i:
            raise ValueError('Triangle index')
        corners = desc.get_triangle_vertex_instances(index)
        kinds = [desc.get_vertex_instance_uv(c,2).x for c in corners]
        if len(corners)!=3 or min(kinds)!=max(kinds) or kinds[0]>.01:
            raise ValueError('Non-rigid turret triangle')
        pitched = kinds[0]<-.5
        points, ids = sections[int(pitched)]
        for corner in corners:
            v = desc.get_vertex_position(desc.get_vertex_instance_vertex(corner))
            ids.append(points.setdefault((v.x,v.y,v.z),len(points)))
            if pitched:
                pivot = desc.get_vertex_instance_uv(corner,1)
                pivots.add((pivot.x*100.,pivot.y*100.))
    ue.log(f'STEEL {name} triangles {[len(ids)//3 for _,ids in sections]} pivots {sorted(pivots)[:6]}')
    if len(pivots)!=1:
        raise ValueError('Expected a single trunnion')
    write(folder/(name+'.raw'),*sections[0])
    write(folder/(name.replace('Turret','Gun')+'.raw'),*sections[1])
    return next(iter(pivots))


def extract(folder):
    folder.mkdir()
    pivots = {}
    for side in ('adc','edp'):
        for suffix in ('','_Damaged'):
            prefix = side+'_mbt_'
            name = prefix+'Hull'+suffix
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
            if len(indices)!=count*3:
                raise ValueError(f'{name} expected {count} triangles, got {len(indices)//3}')
            ue.log(f'STEEL {name} triangles={count} vertices={len(points)}')
            write(folder/(name+'.raw'),points,indices)
            name = prefix+'Turret'+suffix
            pivots[name] = turret(folder,name,asset(VEHICLES+name).get_static_mesh_description(0))
    with (folder/'trunnions.txt').open('x', encoding='ascii', newline='\n') as f:
        for name, (x,z) in pivots.items():
            f.write(f'{name} {x:.17g} {z:.17g}\n')
