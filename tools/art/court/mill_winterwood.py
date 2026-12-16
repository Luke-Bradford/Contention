"""Dormant fruit, birch, yard and lime trees, and individual sections of laid hedge."""
from math import cos, sin, tau
from random import Random

import numpy as np
from mathutils import Vector

from mill_grove import instance, surface, triangles
from mill_layers import tree_sites, feature_cells
from mill_site import elevations, roots
from vale_geometry import Batch

UP = Vector((0, 0, 1))


def sprig(batch, p, q, radius, slot):
    # Two crossing, tapered faces at twig scale. The trunk and boughs use round sections.
    axis = (q-p).normalized()
    n = axis.orthogonal().normalized()
    for v in (n, n.cross(axis)):
        batch.face((p-v*radius, p+v*radius, q+v*radius*.49, q-v*radius*.49), slot)


def wood(seed, kind, bark):
    rng = Random(seed)
    stem = Batch(bark)
    fruit = kind == 'tree_fruit'
    birch = kind == 'tree_birch'
    lime = kind == 'tree_lime_avenue'
    colour = 3 if birch else rng.choice((0, 1))
    rand = rng.uniform

    def limb(p, direction, length, radius, order):
        axis = direction.normalized()
        bearing = rand(0, tau)
        for j in range(4):
            side = axis.orthogonal().normalized()
            lateral = side*cos(bearing)+side.cross(axis)*sin(bearing)
            bearing += rand(1.94, 3.18)
            lift = -.19 if birch and order > 1 else .086
            axis = (axis+lateral*rand(.06, .32)+UP*lift).normalized()
            q = p+axis*(length*rand(.176, .318))
            r = radius*(1-j*.175)
            tone = colour if order == 0 else 2 if order > 1 else 0
            if r > .019:
                stem.rod(p, q, r, tone, r*.81, sides=6)
            else:
                sprig(stem, p, q, max(.0085, r), tone)
            if order < 3:
                stem_dir = axis*rand(.42, .98)+lateral*rand(.33, 1.27)
                stem_dir += UP*(rand(.17, .52) if not birch or order < 1 else -.65)
                limb(q, stem_dir, length*rand(.36, .67), radius*.49, order+1)
            p = q

    p = Vector((0, 0, -.23))
    for j in range(7):
        a = tau*j/7+rand(-.19, .19)
        radius = rand(.23, .57)
        stem.rod((0, 0, .18), (radius*cos(a), radius*sin(a), -.115), .104, colour, .041, 6)
    for i in range(17):
        t = i/17
        d = .29 if fruit else .15
        q = p+Vector((rand(-d, d), rand(-d, d), .52))
        radius = (.139 if birch else .249 if fruit else .206)*(1-.91*t)
        stem.rod(p, q, radius, colour, radius*.915, 9)
        if i >= (2 if fruit else 5 if not lime else 6):
            angle = 2.403*i+rand(-.33, .33)
            direction = Vector((cos(angle), sin(angle), rand(.36, 1.24) if not fruit else rand(.29, .79)))
            length = rand(3.2, 4.3)*(1-.69*t**2)
            limb(q, direction, length, radius*.54, 0)
        p = q
    obj = stem.make('Dormant '+kind)
    obj.hide_render = True
    return obj.data, max(v.co.z for v in obj.data.vertices)


def hedge(seed, mats):
    # Individual canes spring from the base and the laid stems. Keep their tips
    # visible above the denser ivy and privet close to the ground.
    rng = Random(seed)
    b, tips = Batch(mats), []
    rand = rng.uniform
    for i in range(26):
        a = i*2.4
        p = Vector((.24*cos(a), .26*sin(a), -.12))
        reach = rand(.36, .94)
        tall = rand(.88, 2.14)
        d = Vector((reach*cos(a), reach*sin(a), tall))
        for j in range(5):
            q = p+d*.2+Vector((rand(-.117, .117), rand(-.092, .092), rand(-.047, .044)))
            b.rod(p, q, .027-j*.004, i%3, .023-j*.004, 4)
            for _ in range(3):
                v = rand(0, tau)
                k = q+Vector((.235*cos(v), .24*sin(v), rand(.02, .38)))
                sprig(b, q, k, .009, 1)
                for _ in range(2):
                    tip = k+Vector((rand(-.14, .14), rand(-.14, .14), rand(.066, .245)))
                    sprig(b, k, tip, .005, 2)
                    if tip.z < rand(.69, 1.74):
                        tips.append(tuple(tip))
            p = q
    obj = b.make('Hazel stool')
    obj.hide_render = True
    gen = np.random.default_rng(seed)
    c = np.repeat(np.array(tips), 17, axis=0)
    c += gen.normal(0, .081, c.shape)
    a = gen.uniform(0, tau, len(c))
    size = gen.uniform(.03, .075, (len(c), 1))
    v = size*np.column_stack((np.cos(a), np.sin(a), gen.uniform(-.86, .41, len(a))))
    w = size*np.column_stack((-.6*np.sin(a), .6*np.cos(a), gen.uniform(-.5, .5, len(a))))
    ridge = size*np.array((0, 0, .22))
    leaf = np.stack((c-v, c+w, c+v, c-v, c+v, c-w-ridge), axis=1)
    slots = np.repeat(gen.integers(4, 8, len(tips)), 17)
    foliage = triangles('Ivy and privet', leaf, mats, np.repeat(slots, 2))
    return obj.data, foliage


def place(scene, world, h, parish=False):
    # Remove all competing preview vegetation in camera range, including the
    # partly retained green crowns from the earlier look study.
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.data.name.startswith(('Old orchard tree', 'Autumn crown', 'Thorn and hazel')):
            x, y = obj.location[:2]
            if 388 < x < 635 and 380 < y < 645:
                obj.hide_render = True
    colours = ((.079, .051, .032), (.108, .086, .066), (.083, .063, .046), (.376, .34, .302),
               (.026, .047, .019), (.051, .075, .03), (.086, .079, .032), (.119, .067, .029))
    mats = [surface('Bark' if i<4 else 'Retained leaf', c, through=.09 if i>3 else 0.)
            for i, c in enumerate(colours)]
    library = {}
    rand = Random(29345)
    for item in tree_sites(world):
        x, y = item['at']
        kind = item['asset']
        if kind not in ('tree_fruit', 'tree_lime_avenue', 'tree_yard', 'tree_birch'):
            raise ValueError('Check leaf retention for '+kind)
        key = kind, rand.randrange(3)
        if key not in library:
            library[key] = wood(1327+len(library), kind, mats)
        mesh, height = library[key]
        z = elevations(h, x, y)
        scale = item['height_m']/height
        width = scale*(1.34 if kind=='tree_fruit' else .81 if kind=='tree_birch' else 1.08)
        ob = instance(mesh, (x, y, z-.041), (width, width, scale), rand.random()*tau)
        ob['MapID'] = item['id']

    bushes = [hedge(3213+j, mats) for j in range(5)]
    for f, x, y in feature_cells(world):
        if f['type'] != 'hedge':
            continue
        for _ in range(3):
            u, v = x+rand.uniform(-.59, .59), y+rand.uniform(-.59, .59)
            span = rand.uniform(.56, 1.08)
            scale = span, span*rand.uniform(.81, 1.2), rand.uniform(.61, 1.08)
            a = rand.random()*tau
            for mesh in rand.choice(bushes):
                ob = instance(mesh, (u, v, elevations(h, u, v)-.054), scale, a)
                ob['MapID'] = f['id']
                ob['MapCell'] = [x//2, y//2]
    if parish:
        # The planted beds and long grass replace the old rows of off-grid bushes.
        return
    # Ground cover is deliberately below knee level off the mapped lines.
    for x, y, _, stock, a in roots():
        if stock < 3 or rand.random() > .59:
            continue
        for mesh in rand.choice(bushes):
            instance(mesh, (x, y, elevations(h, x, y)-.046), (.52, .42, .182), a)
