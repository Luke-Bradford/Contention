"""One irregular flake of laminated glazing, Blender metres. UV0.x marks the chipped edge."""
from pathlib import Path
import sys

NAME = 'SM_WindowFlake'


def flake():
    # Broad faces, an offset bevel and rough edges. 10 x 10 x 1 cm before instance scaling.
    outline = ((-5, -1.6), (-1.3, -5), (3.4, -3.8), (5, 4.8), (2.7, 5), (-3.5, 1.7))
    points = [(x*.01, y*.01, -.005) for x, y in outline]
    points.extend((x*.0091+.001, y*.0091-.001, .005) for x, y in outline)
    faces = [(0, i+1, i) for i in range(1, 5)]
    faces.extend((6, 6+i, 7+i) for i in range(1, 5))
    for i in range(6):
        j = (i+1) % 6
        faces.extend(((i, j, j+6), (i, j+6, i+6)))
    return points, faces


def export(folder):
    import bpy

    path = folder/(NAME+'.fbx')
    if path.exists() or not folder.is_dir():
        raise FileExistsError(path)
    points, faces = flake()
    mesh = bpy.data.meshes.new(NAME)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name='Crushed')
    for face in mesh.polygons:
        # A separate constant per triangle keeps the glass faces smooth.
        for loop in face.loop_indices:
            uv.data[loop].uv = (float(face.index >= 8), .5)
    obj = bpy.data.objects.new(NAME, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True,
                                apply_scale_options='FBX_SCALE_UNITS', bake_anim=False) != {'FINISHED'}:
        raise RuntimeError(path)


if __name__ == '__main__':
    export(Path(sys.argv[sys.argv.index('--')+1]))
