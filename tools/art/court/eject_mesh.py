"""Blender 5.3. A single rigid-fragment batch per hit, modelled at rest in art metres."""
import json
from pathlib import Path
import sys

import numpy as np


def mesh(paths, earth):
    rng = np.random.default_rng(916 if earth else 904)
    points, tris, pins, times = [], [], [], []
    for x, y, radius, delay, duration in paths:
        # Flatter flakes on asphalt. Each piece has a broad underside and a chipped crown.
        angle = rng.uniform(-.26, .26, 5)+rng.uniform(0, 6.28)+np.arange(5)*np.pi*.4
        span = rng.uniform(.71, 1.19, 5)*radius
        top = radius*rng.uniform(.9, 1.7)*(1. if earth else .46)
        base = len(points)
        for j in range(2):
            for a, r in zip(angle, span):
                s = r*rng.uniform(.48, .96) if j else r
                points.append((x+s*np.cos(a), y+s*np.sin(a), top*rng.uniform(.48, .91) if j else 0.))
        points.append((x+radius*.19, y-radius*.15, top))
        pins.extend([(x/16+.5, y/16+.5)]*11)
        times.extend([(delay, 1.-duration*.4)]*11)
        for i in range(5):
            a, b = base+i, base+(i+1)%5
            tris.extend(((a, b, b+5), (a, b+5, a+5), (a+5, b+5, base+10)))
        tris.extend((base, base+j+1, base+j) for j in (1, 2, 3))
    return points, tris, pins, times


def export(folder):
    import bpy

    for cue in ('road', 'verge'):
        paths = json.loads((folder/(cue+'.json')).read_bytes())
        name = 'SM_'+cue
        target = folder/(name+'.fbx')
        if target.exists():
            raise FileExistsError(target)
        points, tris, pins, times = mesh(paths, cue == 'verge')
        data = bpy.data.meshes.new(name)
        data.from_pydata(points, [], tris)
        data.update()
        for label, mapping in [('Landing', pins), ('Flight', times)]:
            uv = data.uv_layers.new(name=label)
            for loop in data.loops:
                uv.data[loop.index].uv = mapping[loop.vertex_index]
        ob = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(ob)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        result = bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True,
                                          apply_scale_options='FBX_SCALE_UNITS', bake_anim=False)
        if result != {'FINISHED'}:
            raise RuntimeError(target)


if __name__ == '__main__':
    export(Path(sys.argv[sys.argv.index('--')+1]))
