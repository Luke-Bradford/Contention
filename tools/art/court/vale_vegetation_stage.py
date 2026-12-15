"""Linked foliage preview for the private Brodek Vale Blender scene."""
import hashlib
import json
from pathlib import Path
from random import Random
import math

import bpy
import bmesh
import numpy as np

from vale_vegetation import sprays, terrain_grid


def refine(mesh, seed):
    shrub = mesh.name.startswith('Thorn')
    bm = bmesh.new()
    bm.from_mesh(mesh)
    old = [f for f in bm.faces if f.material_index >= 2 and len(f.verts) == 3]
    if not old:
        raise ValueError(mesh.name)
    triangles = np.array([[tuple(v.co) for v in f.verts] for f in old])
    slots = np.repeat([f.material_index for f in old], 3)
    quads = sprays(triangles, seed, .089 if shrub else .119, 3)
    bmesh.ops.delete(bm, geom=old, context='FACES')
    bm.to_mesh(mesh)
    bm.free()
    n, p, e = len(mesh.vertices), len(mesh.polygons), len(mesh.loops)
    mesh.vertices.add(quads.size//3)
    mesh.loops.add(quads.size//3)
    mesh.polygons.add(len(slots))
    # Preserve trunk and branches, which precede the new outer canopy.
    for attr, coll, extra in (
        ('co', mesh.vertices, quads.ravel()),
        ('vertex_index', mesh.loops, n+np.arange(quads.size//3, dtype='i')),
        ('loop_start', mesh.polygons, e+np.arange(len(slots), dtype='i')*4),
        ('material_index', mesh.polygons, slots.astype('i'))):
        values = np.empty(len(coll)*(3 if attr == 'co' else 1), dtype=extra.dtype)
        coll.foreach_get(attr, values)
        values[-len(extra):] = extra
        coll.foreach_set(attr, values)
    mesh.update(calc_edges=True)
    if len(mesh.polygons) != p+len(quads):
        raise ValueError(mesh.name)


def tuft(name, seed):
    rng = Random(seed)
    m = bpy.data.meshes.new(name)
    verts, faces = [], []
    for i in range(215):
        a, b = rng.random()*math.tau, rng.random()*math.tau
        r = rng.random()**.63
        x, y = math.cos(a)*r, math.sin(a)*r
        z = rng.uniform(.36, 1.1)*(1-.48*r)
        w = rng.uniform(.014, .049)
        dx, dy = math.cos(b)*w, math.sin(b)*w
        j = len(verts)
        verts.extend([(x-dx, y-dy, -.14), (x+dx, y+dy, -.14),
                      (x*1.12+.093+dy, y*1.12+dx, z*.54), (x*1.22+.17, y*1.22, z)])
        faces.extend([(j, j+1, j+2), (j, j+2, j+3)])
    m.from_pydata(verts, [], faces)
    for rgb in ((.095, .116, .032), (.22, .18, .063), (.35, .28, .12), (.125, .139, .05)):
        mat = bpy.data.materials.new(name+' blade')
        mat.diffuse_color = (*rgb, 1)
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs[0].default_value = (*rgb, 1)
        shader.inputs['Roughness'].default_value = .89
        m.materials.append(mat)
    for f in m.polygons:
        f.material_index = rng.choice([0, 0, 1, 1, 2, 3, 3])
    return m


def apply(folder):
    if bpy.data.collections.get('Succession') is not None:
        raise ValueError('Planting already applied. Reopen the original scene.')
    rec = json.loads((folder/'plants.json').read_text(encoding='utf-8'))
    src = Path(bpy.data.filepath).parent/'maps/brodek_vale/map.json'
    if rec['map_sha256'] != hashlib.sha256(src.read_bytes()).hexdigest():
        raise ValueError('Wrong planting plan')
    tiles = []
    for ob in bpy.context.scene.collection.objects:
        if ob.name.startswith('Land '):
            pts = np.empty((len(ob.data.vertices), 3), 'f')
            ob.data.vertices.foreach_get('co', pts.ravel())
            tiles.append(pts)
    h = terrain_grid(tiles)
    stock = {}
    for kind, prefix in [('scrub', 'Thorn and hazel'), ('fruit', 'Autumn crown')]:
        stock[kind] = [m for m in bpy.data.meshes if m.name.startswith(prefix)]
    if not stock['scrub'] or len(stock['fruit']) < 5:
        raise ValueError('Missing Vale hedge or crown sources')
    for kind in ('scrub', 'fruit'):
        for i, mesh in enumerate(stock[kind]):
            refine(mesh, 431+i)
    # Both preview habitats instance the refined autumn crowns at different sizes.
    stock['alder'] = stock['fruit'][2:5]
    stock['grass'] = [tuft('Bent grass', 1), tuft('Sheep fescue', 2)]
    stock['rush'] = [tuft('Rush', 3)]
    group = bpy.data.collections.new('Succession')
    bpy.context.scene.collection.children.link(group)
    for i, row in enumerate(rec['instances']):
        key = row['kind']
        variants = stock[key]
        ob = bpy.data.objects.new(key, variants[i % len(variants)])
        x, y = row['x'], row['y']
        ix, iy = int(x), int(y)
        a, b = x-ix, y-iy
        z = ((1-a)*(1-b)*h[iy, ix]+(1-a)*b*h[iy+1, ix]
             +a*(1-b)*h[iy, ix+1]+a*b*h[iy+1, ix+1])
        ob.location = (x, y, z-.018)
        ob.rotation_euler.z = row['yaw']
        radius, height = {'fruit': (5, 12), 'alder': (5, 12), 'scrub': (2, 2.6)}.get(key, (1, 1))
        ob.scale = (row['radius']/radius, row['radius']/radius, row['height']/height)
        group.objects.link(ob)
