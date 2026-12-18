"""World-aligned carrier. Blender metres, exported once for both crater sizes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

SIDE = 29
STEP = .25


FILES = ('SM_Rim', 'T_RimFace', 'T_RimRelief', 'T_RimGrade')
BAKE = tuple('Bake/'+s+('.fbx' if s.startswith('SM') else '.png') for s in FILES)
INSTALL = tuple('Install/Content/Bench/Court/Rim/'+s+'.uasset' for s in (*FILES, 'M_Rim'))
MANIFEST = Path(__file__).with_name('rim_release.json')


def check_files(folder, source_only=False):
    pins = json.loads(MANIFEST.read_bytes())['sha256']
    if set(pins)!=set(BAKE+INSTALL):
        raise ValueError('Unexpected rim manifest')
    for name in (BAKE if source_only else BAKE+INSTALL):
        if sha256((folder/name).read_bytes()).hexdigest() != pins.get(name):
            raise ValueError('Incorrect rim input '+name)


def grid():
    # FBX conversion mirrors Y. In UE this diagonal descends with X,
    # like the A-C split in the sim-aligned terrain tile.
    points = [((x-SIDE//2)*STEP, (y-SIDE//2)*STEP, 0.)
              for y in range(SIDE) for x in range(SIDE)]
    faces = []
    for y in range(SIDE-1):
        for x in range(SIDE-1):
            a = y*SIDE+x
            faces.extend(((a, a+1, a+SIDE+1), (a, a+SIDE+1, a+SIDE)))
    return points, faces


def export(folder):
    import bpy

    path = folder/'SM_Rim.fbx'
    if path.exists():
        raise FileExistsError(path)
    points, faces = grid()
    data = bpy.data.meshes.new('SM_Rim')
    data.from_pydata(points, [], faces)
    data.update()
    uv = data.uv_layers.new(name='Plate')
    for loop in data.loops:
        x, y, _ = points[loop.vertex_index]
        uv.data[loop.index].uv = (.5+x/7., .5+y/7.)
    ob = bpy.data.objects.new('SM_Rim', data)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True,
                                apply_scale_options='FBX_SCALE_UNITS', bake_anim=False) != {'FINISHED'}:
        raise RuntimeError(path)


if __name__ == '__main__':
    export(Path(sys.argv[sys.argv.index('--')+1]))
