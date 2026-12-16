"""Linked, branching deciduous trees and tall verge plants for the Mill Lane study."""
from math import cos, sin, tau
import bpy
from mathutils import Vector
import numpy as np

from mill_site import road, lane, roots, elevations
from vale_geometry import Batch


def surface(label, rgb, rough=.76, metal=0., through=0.):
    m = bpy.data.materials.new(label)
    m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = nodes.get('Principled BSDF')
    bs.inputs[0].default_value = (*rgb, 1)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if through:
        thin = nodes.new('ShaderNodeBsdfTranslucent')
        thin.inputs[0].default_value = (*rgb, 1)
        mix = nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = through
        link(bs.outputs[0], mix.inputs[1])
        link(thin.outputs[0], mix.inputs[2])
        link(mix.outputs[0], nodes['Material Output'].inputs[0])
    return m


def triangles(name, faces, materials, slots):
    """Bulk-load independent triangles, avoiding millions of Python face objects."""
    pts = np.ascontiguousarray(faces, dtype='f').reshape(-1, 3)
    n = len(pts)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(n)
    mesh.vertices.foreach_set('co', pts.ravel())
    mesh.loops.add(n)
    mesh.loops.foreach_set('vertex_index', np.arange(n, dtype='i'))
    mesh.polygons.add(n//3)
    mesh.polygons.foreach_set('loop_start', np.arange(0, n, 3, dtype='i'))
    for mat in materials:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index', np.asarray(slots, dtype='i').ravel())
    mesh.update()
    return mesh


def instance(mesh, pos=(0, 0, 0), scale=(1, 1, 1), angle=0.):
    ob = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.scale, ob.rotation_euler[2] = pos, scale, angle
    return ob


def crown(idx, bark):
    """Stock is ten metres for trees, two for hedgerow bushes."""
    rng = np.random.default_rng(73512+idx)
    bush = idx >= 3
    slim = idx == 2
    height = 2. if bush else 10.
    base = [(.083, .16, .046), (.183, .233, .059), (.046, .121, .052),
            (.063, .132, .018), (.166, .239, .037), (.199, .128, .032)][idx]
    leaves = [surface('Leaf', np.array(base)*k, through=.31)
              for k in (.41, .68, .9, 1.14, 1.57)]
    amber = (.283, .131, .037) if idx in (1, 5) else (.25, .239, .079)
    leaves.append(surface('Turning leaf', amber, through=.38))
    tree = Batch([bark])
    buds = []
    up = Vector((0, 0, 1))
    rand = rng.uniform

    def branch(start, direction, length, radius, order):
        point = start
        d = direction.normalized()
        for j in range(3):
            step = (d+Vector(rng.normal(0, .117, 3))+up*.088).normalized()
            q = point+step*(length/3)
            tree.rod(point, q, radius*(1-.235*j), 0, radius*(.765-.235*j), sides=5 if order else 8)
            if order < 3:
                for _ in range(2 if j == 2 else 1):
                    angle = rand(0, tau)
                    side = Vector((cos(angle), sin(angle), rand(-.41, .56)))
                    new = .71*step+side*(.51 if slim else 1.06)+up*(.66 if slim else .25)
                    branch(q, new, length*rand(.38, .63), radius*.38, order+1)
            else:
                buds.append(tuple(q))
            point, d = q, step

    foot = Vector((0, 0, -.032*height))
    if bush:
        for k in range(5):
            a = k*2.4
            branch(foot, Vector((cos(a), sin(a), rand(.6, 2))), rand(.71, 1.3), .036, 1)
    else:
        for k in range(7):
            a = 2.4*k
            tree.rod((0, 0, .38), (.39*cos(a), .39*sin(a), -.26), .113, 0, .024)
        for k in range(14):
            t = k/14
            p = Vector((.13*sin(k*.6), .17*sin(k*.5), .01+k*.63))
            tree.rod(foot, p, .152-.122*t, 0, .143-.122*t, sides=10)
            if k >= 4:
                a = k*2.4+rand(-.34, .34)
                out = (.43 if slim else 1.)*(1-.48*t)
                d = Vector((cos(a)*out, sin(a)*out, rand(.36, .92)))
                branch(p, d, rand(2.4, 3.6)*(1-.61*t), .125*(1-.73*t), 0)
            foot = p

    wood = tree.make('Mill branches')
    wood.hide_render = True
    # Every terminal twig carries a spray. A folded leaf has a bright and a
    # shaded half even under overcast light. Colour varies by spray and leaf.
    n = 33 if bush else 82
    c = np.repeat(np.array(buds), n, axis=0)
    count = len(c)
    d = rng.normal(0, .127 if bush else .222, (count, 3))
    c += d
    a = rng.uniform(0, tau, count)
    size = rand(.03, .083, (count, 1))*(.6 if bush else .61)
    mid = np.column_stack((np.cos(a), np.sin(a), rand(-.91, .68, count)))*size
    width = np.column_stack((-np.sin(a), np.cos(a), rand(-.9, .9, count)))*size*.56
    tip = c+mid
    tip[:, 2] -= size[:, 0]*.33
    edge = c-width
    edge[:, 2] -= size[:, 0]*.18
    verts = np.stack((c-mid, edge, tip, c-mid, tip, c+width), axis=1)
    hues = np.repeat(rng.integers(0, 4, len(buds)), n)+rng.integers(0, 2, count)
    hues[rng.random(count) < (.11 if idx == 1 else .032)] = 5
    leaf = triangles('Mill foliage', verts, leaves, np.repeat(hues, 2))
    return wood.data, leaf, np.percentile(tip[:, 2], 99.95)


def grow(h):
    bark = surface('Bark', (.078, .047, .027))
    library = [crown(i, bark) for i in range(6)]
    for x, y, height, stock, angle in roots():
        wood, leaf, nominal = library[stock]
        scale = height/nominal
        span = scale*(1.22 if stock >= 3 else 1.41 if stock == 2 else 1.87)
        rise = scale*(1. if stock >= 3 else 1.22)
        for mesh in (wood, leaf):
            instance(mesh, (x, y, elevations(h, x, y)-.18), (span, span, rise), angle)


def verge(h):
    rng = np.random.default_rng(44315)
    mats = [surface('Verge', rgb, through=.19) for rgb in
            [(.094, .171, .029), (.154, .234, .041), (.287, .286, .086),
             (.378, .268, .11), (.065, .128, .025), (.51, .426, .208)]]
    beds = []
    # Short and long blades in patches on the wall side and under the fence.
    y = rng.uniform(439, 579, 20600)
    u = rng.choice([-1, 1], len(y))*rng.gamma(2., .67, len(y))
    x = road(y)+u+np.where(u < 0, -3.32, 5.13)
    ok = (((u < 0) & (np.abs(y-lane(x)) > 2.9) & (np.abs(y-471) > 2.2)
           & (np.abs(y-533) > 2) & (np.abs(y-561) > 2.2) & (np.abs(y-437) > 2))
          | ((u >= 0) & ((y < 485) | (y > 508)) & (np.abs(y-521) > 2.6)
             & (np.abs(y-481) > 2.6) & (np.abs(y-563) > 3.9) & (np.abs(y-443) > 2.4)))
    beds.append((x[ok], y[ok]))
    x = rng.uniform(436, 507.6, 25500)
    y = lane(x)+rng.choice([-1, 1], len(x))*(1.56+rng.gamma(2.3, .66, len(x)))
    beds.append((x, y))
    x = rng.uniform(436, 505, 6800)
    beds.append((x, 509+rng.normal(-.44, .53, len(x))))
    for x, y in beds:
        n = 17
        damp = .5+.5*np.cos(.92*y-.38*x+np.sin(y*1.48))
        length = rng.uniform(.09, .35, len(x))*(.76+.64*damp)
        radius = np.repeat(length, n)
        a = rng.uniform(0, tau, len(radius))
        p, q = np.cos(a), np.sin(a)
        u = np.repeat(x, n)+radius*p*.43
        v = np.repeat(y, n)+radius*q*.43
        floor = np.column_stack((u, v, elevations(h, u, v)-.019))
        bend = np.column_stack((p*.54+.16, q*.5, rng.uniform(.52, 1.47, len(p))))
        edge = np.column_stack((-q, p, np.zeros_like(q)))*rng.uniform(.008, .024, (len(p), 1))
        face = np.stack((floor-edge, floor+edge, floor+radius[:, None]*bend), axis=1)
        colour = rng.choice(6, len(p), p=[.17, .27, .22, .07, .22, .05])
        instance(triangles('Wild oat and fescue', face, mats, colour))
