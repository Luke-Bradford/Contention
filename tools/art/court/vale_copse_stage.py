"""Preview the supplemental anchors over the original frozen Blender study."""
import json
from pathlib import Path
import sys
import zlib

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vale_proof
from vale_vegetation import terrain_grid


def coords(mesh):
    a = np.empty((len(mesh.vertices), 3), 'f')
    mesh.vertices.foreach_get('co', a.ravel())
    return a


def apply(folder):
    scene = bpy.context.scene
    surface = terrain_grid([coords(o.data) for o in scene.collection.objects
                            if o.name.startswith('Land ')])
    group = bpy.data.collections.new('Vale field and wood edges')
    scene.collection.children.link(group)
    stock = {}
    for prefix in ('Autumn crown', 'Scots pine', 'Thorn and hazel'):
        stock[prefix] = []
        for mesh in sorted(bpy.data.meshes, key=lambda m: m.name):
            if mesh.name.startswith(prefix):
                vertices = coords(mesh)
                w, d, h = np.ptp(vertices, axis=0)
                stock[prefix].append((mesh, .25*(w+d), h, vertices[:, 2].min()))
        if not stock[prefix]:
            raise ValueError('Missing '+prefix)
    for i, row in enumerate(json.loads((folder/'copse.json').read_bytes())['instances']):
        kind = row['asset']
        prefix = {'tree_pine': 'Scots pine', 'shrub_understorey': 'Thorn and hazel'}
        models = stock[prefix.get(kind, 'Autumn crown')]
        mesh, radius, height, base = models[zlib.crc32((kind+str(i)).encode()) % len(models)]
        ob = bpy.data.objects.new('Valeside '+kind, mesh)
        x, y = row['x'], row['y']
        if not (0 <= x < surface.shape[1]-1 and 0 <= y < surface.shape[0]-1):
            raise ValueError('Off the presentation surface')
        u, v = int(x), int(y)
        a, b = x-u, y-v
        z = ((1-a)*(1-b)*surface[v, u]+(1-a)*b*surface[v+1, u]
             +a*(1-b)*surface[v, u+1]+a*b*surface[v+1, u+1])
        scale = row['radius']/radius
        ob.scale = (scale, scale, row['height']/height)
        ob.rotation_euler.z = row['yaw']
        ob.location = (x, y, z-base*ob.scale.z-.025)
        group.objects.link(ob)


if __name__ == '__main__':
    folder = Path(sys.argv[sys.argv.index('--')+1]).resolve()
    out = folder/'preview'
    out.mkdir(exist_ok=True)
    vale_proof.SHOTS.update(row=(871, 501, 112, 40), east=(900, 501, 93, 150),
                            wood=(864, 279, 270, 150))
    apply(folder)
    vale_proof.render(out, ['row', 'east', 'wood'])
