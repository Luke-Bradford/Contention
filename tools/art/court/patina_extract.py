"""UE stage only. Export the actual triangles on which a wreck can retain an impact."""
import unreal as ue

from ruin_fire_import import asset
from steel_extract import write


def extract(folder):
    folder.mkdir()
    for side in ('adc', 'edp'):
        for state in ('burnt', 'seated', 'disabled', 'disabled_seated', 'turret_off', 'detached'):
            name = side+'_mbt_'+state
            mesh = asset('/Game/Bench/Court/Combat/Wreck13/SM_'+name)
            # ProceduralMeshLibrary sees the reduced Nanite fallback here.
            desc = mesh.get_static_mesh_description(0)
            points, indices = {}, []
            index = ue.TriangleID()
            for i in range(desc.get_triangle_count()):
                index.import_text(f'(IDValue={i})')
                if index.get_editor_property('id_value')!=i:
                    raise ValueError(name)
                for corner in desc.get_triangle_vertex_instances(index):
                    p = desc.get_vertex_position(desc.get_vertex_instance_vertex(corner))
                    indices.append(points.setdefault((p.x, p.y, p.z), len(points)))
            if len(indices)!=desc.get_triangle_count()*3:
                raise ValueError(name)
            write(folder/(name+'.raw'), points, indices)
