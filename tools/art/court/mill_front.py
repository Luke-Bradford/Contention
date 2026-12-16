"""Mill Lane shelter, forecourt, gardens and wear for the material study."""
from math import sin, pi
from random import Random

import bmesh
import numpy as np

from mill_grove import surface, triangles, instance
from mill_site import elevations, lane, road
from vale_geometry import Batch
from vale_street import ground


def paint_cars(scene, h):
    for obj in scene.objects:
        if not obj.name.startswith('SM_saloon_parked') or not 487 < obj.location.y < 503:
            continue
        x, y = obj.location[:2]
        obj.data = obj.data.copy()
        if y > 495:
            # Remove the actual removable carrier. Transparent stacked slats
            # would exceed the ray depth and make a black patch on the roof.
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            rack = [i for i, mat in enumerate(obj.data.materials) if mat.name.startswith('Rack')]
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in rack], context='FACES')
            bm.to_mesh(obj.data)
            bm.free()
        obj.location.z = elevations(h, x, y)-.012
        obj.rotation_euler[2] += .055 if y < 495 else pi+.082
        # Trim stores the body shading in R, and the detail colour in RGB.
        for i, old in enumerate(list(obj.data.materials)):
            key = old.name.partition('.')[0]
            paint = (.166, .025, .019) if y < 495 else (.027, .077, .128)
            m = surface(key, paint if key == 'Coachwork' else (.021, .038, .053), .29, .29)
            nodes, link = m.node_tree.nodes, m.node_tree.links.new
            bs = nodes['Principled BSDF']
            if key == 'Windows':
                bs.inputs['Roughness'].default_value = .117
                bs.inputs['Metallic'].default_value = .62
            else:
                vc = nodes.new('ShaderNodeVertexColor')
                vc.layer_name = 'Trim'
                colour = vc.outputs[0]
                if key == 'Coachwork':
                    rgb = nodes.new('ShaderNodeSeparateColor')
                    link(colour, rgb.inputs[0])
                    shading = nodes.new('ShaderNodeVectorMath')
                    shading.operation = 'SCALE'
                    shading.inputs[0].default_value = paint
                    link(rgb.outputs[0], shading.inputs['Scale'])
                    colour = shading.outputs[0]
                    bs.inputs['Coat Weight'].default_value = .49
                link(colour, bs.inputs[0])
            obj.data.materials[i] = m


def stop(b, z, xy, panel=4):
    # The existing pole and bus flag sit at (517.95, 505). Face the bench west.
    x, y = xy
    b.box(x, y, z-.16, 2.32, 4.68, .32, 1)
    for r in (-.76, .76):
        b.box(x+r, y, z+2.31, .08, 4.21, .073, 2)
    for side in (-1, 1):
        v = y+side*1.94
        for dx in (-.83, .83):
            b.box(x+dx, v, z+1.16, .072, .072, 2.32, 2)
            b.box(x+dx, v, z+.07, .153, .153, .14, 3)
        for level in (.28, .37, 1.02, 2.14):
            b.box(x, v, z+level, 1.68, .042, .041, 2)
        b.box(x, v, z+1.21, 1.6, .011, 1.8, panel)
    for j in range(50):
        v = y-2.14+.087*j
        b.box(x, v, z+2.38+.016*(j % 2), 2.13, .087, .022, 5)
    for level in (.28, 1.02, 2.14):
        b.box(x+.82, y, z+level, .044, 3.9, .042, 2)
    for j in range(3):
        b.box(x+.83, y+(j-1)*1.29, z+1.22, .018, 1.264, 1.79, panel)
    for u in (-1.33, .48):
        b.box(x+.38, y+u, z+.21, .47, .061, .42, 2)
    for j in range(4):
        b.box(x+.19+.124*j, y-.42, z+.46, .111, 2.38, .063, 6)
    b.box(x+.735, y+1.16, z+1.39, .103, .93, 1.12, 2)
    b.box(x+.676, y+1.16, z+1.39, .021, .851, 1.011, 7)
    for j in range(12):
        b.box(x+.659, y+1.16, z+1.02+j*.066, .018, .62, .018, 3)
    for s in (-1, 1):
        b.box(x+s*1.045, y, z+2.35, .064, 4.4, .14, 2)


def shop(b, z):
    # The measured west wall and the low wing have separate roof heights.
    for y in (488.38, 501.67):
        x = 525.89
        b.rod((x, y, 11.23), (x, y, z+.37), .064, 3, sides=9)
        b.rod((x, y, 11.52), (x-.22, y, 11.32), .075, 3)
        for k in range(5):
            b.box(x, y, 11.73+k*1.45, .145, .16, .081, 0)
    # Gravel roof cover, seams, vent stacks, cowl, condenser and pipe chase.
    for j in range(10):
        b.box(526.35+j*1.022, 495, z+.099, .028, 13.62, .043, 3)
    for dx, dy in [(527.3, 500.1), (529.05, 490.1), (534.5, 491.2)]:
        b.box(dx, dy, z+.16, .74, .71, .1, 0)
        b.rod((dx, dy, z), (dx, dy, z+.83), .16, 3, sides=12)
        b.rod((dx, dy, z+.77), (dx, dy, z+.88), .34, 0, .13, 12)
    b.box(528.3, 497.3, z+.46, 1.4, 2.82, .93, 8)
    for y in (496.65, 497.96):
        b.rod((528.3, y, z+.91), (528.3, y, z+.96), .49, 0, sides=20)
        for j in range(-5, 6):
            b.box(528.3, y+.076*j, z+.97, .97, .029, .03, 3)
    for v in (497., 497.3):
        b.box(530.11, v, z+.25, 2.61, .162, .216, 3)
    # Small bins and planters hug the wall. Leave the crossing to the door free.
    for j in range(3):
        b.box(525.36, 500.6-j*.7, 11.68, .63, .59, .96, 2 if j else 0)
        b.box(525.36, 500.6-j*.7, 12.19, .7, .63, .081, 5 if j else 2)
    for y in (489.37, 497.75):
        b.box(525.3, y, 11.54, .76, 1.87, .49, 1)
        b.box(525.3, y, 11.81, .68, 1.78, .072, 0)
    # Stepped stripe of fabric over the shop entrance.
    for i in range(17):
        y = 492.58+i*.292
        k = 9 if i % 4 else 7
        b.prism([(524.51, y, 13.91), (525.97, y, 14.44), (525.97, y+.292, 14.44),
                 (524.51, y+.292, 13.91)], (0, 0, .038), k)
        b.box(524.51, y+.146, 13.82, .05, .292, .18, k)


def yards(b, h, autumn, parish=False):
    rng = Random(29161)
    # Close-boarded garden fences follow the crown of the lane. Shorter runs and
    # slight differences between individual boards leave worn and missing sections.
    for start, end, y, slope in [(475, 501, 496.43, .024), (442, 464, 497.17, -.014),
                                  (525, 544, 510.5, .12), (480, 500, 467, .038),
                                  (521, 541, 472.6, -.087), (521, 539, 525.8, .041)]:
        prev = None
        for j in range(int((end-start)/.148)):
            x = start+j*.148
            v = y+slope*(x-start)+.09*sin(x*.89)
            z = elevations(h, x, v)
            if j % 14 == 0:
                b.box(x, v, z+(.223 if autumn else .56), .128, .124, .67 if autumn else 1.48, 6)
                if prev:
                    for a in ((.21, .445) if autumn else (.34, .94)):
                        b.rod((prev[0], prev[1], prev[2]+a), (x, v, z+a), .061, 6, sides=4)
                prev = (x, v, z)
            if autumn or rng.random() < .057:
                continue
            length = 1.22+.05*sin(x)+rng.uniform(-.046, .048)
            b.box(x, v-.054, z+length*.49, .127, .044, length, rng.choice((6, 6, 10)))
    if parish:
        return
    for x, y in ((491, 489), (545, 514), (469, 481), (550, 505), (492, 461)):
        for j in range(5):
            yy = y+1.015*j
            z = elevations(h, x, yy)
            b.box(x, yy, z-.026, 6.14, .83, .21, 11)
            for side in (-1, 1):
                b.box(x, yy+side*.42, z+.065, 6.16, .056, .19, 10)
            if j % 3 != 2 and not autumn:
                for i in range(14):
                    u = x-2.82+i*.43
                    for leaf in range(9):
                        a = leaf*2.4
                        size = rng.uniform(.14, .265)
                        b.face([(u, yy, z+.071),
                                (u+size*sin(a-.5), yy+size*sin(a+1.07), z+.233),
                                (u+size*sin(a), yy+size*sin(a+1.57), z+.092+size),
                                (u+size*sin(a+.5), yy+size*sin(a+2.07), z+.233)],
                               rng.choice((12, 12, 13)))


def signs_of_use(b, g, h, autumn):
    rng = Random(1123)
    # Fragment the edges and omit sections of the old paint on the running surface.
    for start in (() if autumn else range(437, 580, 6)):
        for j in range(16):
            y = start+j*.147
            if rng.random() < .096 or abs(y-501) < 4.2:
                continue
            x = road(y)+.026*sin(.74*y)
            width = rng.uniform(.052, .084)
            p = []
            for dx, dy in ((-width, 0), (width, 0), (width, .147), (-width, .147)):
                u = x+dx+road(y+dy)-road(y)
                p.append((u, y+dy, g(u, y+dy)+.082))
            b.face(p, rng.choice((14, 14, 15)))
    # Tar repairs to long cracks, including branches that cross the wheel path.
    for _ in range(16):
        y = rng.uniform(442, 573)
        dx = rng.uniform(-2.1, 2.1)
        prior = None
        direction = rng.uniform(-.15, .15)
        for j in range(rng.randint(9, 31)):
            y += rng.uniform(.08, .23)
            dx += rng.uniform(-.123, .123)+direction
            if abs(dx) > 2.68:
                break
            x = road(y)+dx
            w = rng.uniform(.006, .018)
            z = g(x, y)+.083-.003*abs(dx)
            row = [(x-w, y, z), (x+w, y, z)]
            if prior:
                b.face(prior+row[::-1], 0)
            prior = row
    for y in (487.36, 492.93, 495.23, 500.97):
        for i in range(15):
            x = 519.2+i*.22
            if rng.random() < .12:
                continue
            b.box(x, y, elevations(h, x, y)+.018, .209, .079, .012, 14)


def litter(h):
    """Last season's leaves, stones and small wildflowers along the gravel lip."""
    rng = np.random.default_rng(1824)
    x = rng.uniform(451, 507, 14500)
    y = lane(x)+rng.choice((-1, 1), len(x))*rng.normal(1.82, .68, len(x))
    v = rng.uniform(467, 539, 9900)
    u = road(v)+rng.choice((-3.82, 5.39), len(v))+rng.normal(0, .42, len(v))
    x = np.concatenate((x, u))
    y = np.concatenate((y, v))
    z = elevations(h, x, y)+rng.uniform(.01, .057, len(x))
    p = np.column_stack((x, y, z))
    off = rng.normal(0, .026, (len(p), 3))
    side = np.column_stack((off[:, 1], -off[:, 0], np.zeros(len(p))))
    faces = np.stack((p-off, p+side, p+off, p-off, p+off, p-side), axis=1)
    colours = [(.34, .23, .071), (.216, .093, .032), (.24, .195, .143), (.084, .057, .026)]
    mats = [surface('Leaf litter', c) for c in colours]
    instance(triangles('Late leaves', faces, mats, np.repeat(rng.integers(0, 4, len(p)), 2)))


def cottage(b, h, autumn):
    # Small cold frame and a timber lean-to against the gable of west_4.
    z = elevations(h, 478., 482.)
    for y in (479., 480.91, 482.82, 484.73):
        b.box(476.76, y, z+.96, .127, .127, 2.24, 6)
        b.rod((476.63, y, z+2.06), (480.08, y, z+2.78), .083, 6, sides=4)
    for j in range(39):
        y = 478.84+j*.159
        p = [(476.52, y, z+2.16), (480.09, y, z+2.9),
             (480.09, y+.159, z+2.9), (476.52, y+.159, z+2.16)]
        b.prism(p, (0, 0, .022 if j % 2 else .041), 5)
    for j in range(2 if autumn else 9):
        b.box(478.21, 479., z+.167+j*.199, 3.47, .12, .184, 6 if j % 4 else 10)
    if autumn:
        # A low empty cold frame cannot be mistaken for a shelter.
        for v in (489.6, 491.1):
            b.box(496.2, v, elevations(h, 496.2, v)+.14, 3.1, .087, .38, 10)
        for u in (494.68, 497.72):
            b.box(u, 490.35, elevations(h, u, 490.35)+.14, .087, 1.5, .38, 10)
        return
    x, y = 496.2, 491.
    z = elevations(h, x, y)
    for side in (-1, 1):
        for i in range(7):
            v = y-2.25+i*.75
            b.box(x+side*1.26, v, z+.81, .061, .061, 1.82, 3)
            b.rod((x+side*1.26, v, z+1.71), (x, v, z+2.41), .038, 3)
        b.box(x+side*1.26, y, z+.83, .018, 4.51, 1.71, 4)
        b.box(x+side*1.26, y, z+1.71, .065, 4.58, .08, 3)
        b.prism([(x, y-2.26, z+2.4), (x+side*1.26, y-2.26, z+1.69),
                 (x+side*1.26, y+2.26, z+1.69), (x, y+2.26, z+2.4)], (0, 0, .012), 4)
    b.box(x, y, z+2.4, .084, 4.6, .089, 3)


def puddles(h):
    # Trace the shallows in two ruts. The verge follows a slope, so keep
    # each patch short along the fall line and cut the perimeter into mud.
    water = surface('Wheel rut water', (.047, .04, .032), .095, .32)
    edge = surface('Saturated soil', (.052, .032, .018), .34)
    batch = Batch([water, edge])
    rng = Random(613)
    for x, y, rx, ry in [(502.85, 500.18, .69, .197), (500.94, 502.18, .38, .15),
                          (496.73, 500.25, .93, .183), (509.18, 491.79, .19, 1.21),
                          (508.61, 506.51, .23, .76)]:
        for k in (1, 0):
            rim = []
            for i in range(32):
                a = i*pi/16
                r = (1.24 if k else 1.)*rng.uniform(.79, 1.09)
                u, v = x+sin(a)*rx*r, y-sin(a+pi/2)*ry*r
                rim.append((u, v, elevations(h, u, v)+(.015 if k else .024)))
            centre = (x, y, elevations(h, x, y)+(.015 if k else .024))
            for i, point in enumerate(rim):
                batch.face([centre, rim[i-1], point], k)
    batch.make('Shallow ruts')


def apply(scene, h, world, autumn=False, parish=False):
    g = ground(world)
    paint_cars(scene, h)
    colours = [(.026, .023, .021), (.25, .22, .18), (.021, .073, .062), (.24, .246, .23),
               (.17, .25, .23), (.084, .133, .106), (.139, .069, .031), (.508, .441, .302),
               (.277, .268, .255), (.153, .049, .026), (.251, .165, .09), (.067, .03, .014),
               (.07, .143, .041), (.239, .315, .066), (.39, .365, .292), (.219, .203, .174)]
    mats = [surface('Mill finish', colour, .38 if i in (2, 3, 4, 5) else .78,
                    .51 if i == 3 else 0.) for i, colour in enumerate(colours)]
    bs = mats[4].node_tree.nodes['Principled BSDF']
    bs.inputs['Transmission Weight'].default_value = .58
    bs.inputs['Alpha'].default_value = .39
    bs.inputs['Roughness'].default_value = .114
    b = Batch(mats)
    xy = (519.4, 504.2)
    if autumn:
        from mill_layers import shelter
        xy = shelter(world)
        # Give the mapped structure its own mesh so damage can retire it.
        shell = Batch(mats)
        stop(shell, elevations(h, *xy)+.16, xy, panel=5)
        shell.make('Mill shelter')['MapID'] = 'bus_stop'
    else:
        stop(b, elevations(h, *xy)+.16, xy)
    shop(b, scene.objects['vale_shop'].location.z+7.5)
    yards(b, h, autumn, parish)
    cottage(b, h, autumn)
    puddles(h)
    signs_of_use(b, g, h, autumn)
    b.make('Mill shop and gardens')
    litter(h)
