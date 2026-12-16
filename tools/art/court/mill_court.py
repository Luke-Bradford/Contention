"""One fitted house beside the western garden. All coordinates are metres."""
from math import sin, pi
from random import Random

import bpy
from mathutils.bvhtree import BVHTree

from mill_grove import surface
from vale_geometry import Batch
from mill_site import elevations


def pantiles():
    """Project onto only the existing tile bed. Keep the chimney and all apertures."""
    obj = bpy.context.scene.objects['west_3']
    mesh = obj.data
    slot, = [i for i, m in enumerate(mesh.materials) if m.name.startswith('ClayTile')]
    vertices = [obj.matrix_world @ v.co for v in mesh.vertices]
    faces = [tuple(f.vertices) for f in mesh.polygons if f.material_index == slot]
    roof = BVHTree.FromPolygons(vertices, faces)

    def z(x, y):
        hit = roof.ray_cast((x, y, 24), (0, 0, -1))[0]
        if hit and hit.z > 17:
            return hit.z
        # The original eave and the area under the chimney have gaps.
        return 20.67-.692*abs(x-498)-.18*sin(pi*(y-441.66)/12.68)**2

    palette = [(.171, .053, .023), (.215, .066, .031), (.281, .094, .041),
               (.327, .133, .057), (.183, .093, .058), (.109, .061, .037)]
    b = Batch([surface('Fired clay', colour) for colour in palette])
    rng = Random(84834)
    for sign, span in [(-1, 4.0), (1, 4.318)]:
        for i in range(16):
            top = 498+sign*span*i/16
            low = 498+sign*(span*(i+1)/16+.017)
            for j in range(58):
                y = 441.676+j*.218
                # Vary whole fired batches and individual tiles within the course.
                wet = sin(j*.29+.3*i)+.7*sin(j*.6-i*.87)+rng.uniform(-.7, .7)
                k = rng.choice((4, 5, 1)) if wet > 1.41 else rng.choice((0, 1, 1, 2, 2, 2, 3))
                lift = rng.uniform(.03, .049)
                prior = None
                for offset, rise in [(0, .031), (.056, .041), (.126, .004), (.205, .003), (.219, .019)]:
                    v = y+offset
                    row = [(top, v, z(top, v)+lift+rise), (low, v, z(low, v)+lift+.031+rise)]
                    if prior:
                        face = [prior[0], prior[1], row[1], row[0]]
                        b.face(face if sign > 0 else face[::-1], k)
                        b.face([prior[1], row[1], (low, v, row[1][2]-.062),
                                (low, prior[1][1], prior[1][2]-.062)], 0)
                    prior = row
    for i in range(35):
        y = 441.68+i*.361
        b.rod((498, y, z(498, y)+.055), (498, y+.37, z(498, y+.37)+.05),
              .151, rng.choice((0, 1, 2)), .122, 12)
    b.make('West 3 clay courses')


def front(h, autumn=False):
    pantiles()
    rng = Random(775)
    colours = [(.057, .107, .087), (.081, .139, .115), (.15, .112, .076),
               (.089, .051, .027), (.04, .048, .046), (.089, .147, .022),
               (.29, .316, .064), (.436, .077, .063), (.462, .394, .301)]
    b = Batch([surface('Garden finish', rgb) for rgb in colours])
    # Green louvred shutters on the two gable windows and their upper pair.
    for x in (495.92, 500.08):
        for z in (12.66, 15.46):
            for side in (-1, 1):
                u = x+.815*side
                b.box(u, 441.936, z+.586, .48, .069, 1.24, 0)
                for j in range(12):
                    b.box(u, 441.898, z+.079+j*.089, .41, .047, .066, 1)
                for level in (.135, 1.035):
                    b.box(u, 441.864, z+level, .47, .037, .047, 4)
            if z < 13:
                b.box(x, 441.759, z-.09, 1.31, .32, .242, 2)
                for _ in range(0 if autumn else 79):
                    u = x+rng.uniform(-.61, .61)
                    y = rng.uniform(441.56, 441.91)
                    b.rod((u, y, z-.1), (u+.034, y+.065, z+rng.uniform(.03, .21)),
                          .013, rng.choice((5, 5, 5, 6, 7)), .061, 5)
    # Downspouts, apron and boots at the corners.
    for y in (442.21, 453.73):
        b.rod((502.098, y, 11.876), (502.098, y, 17.47), .071, 4, sides=9)
        b.rod((502.098, y, 17.47), (502.41, y, 17.57), .074, 4)
        b.rod((502.09, y, 11.69), (502.09, y, 12.24), .099, 4)
        for level in range(12, 18):
            b.box(502.086, y, level+.14, .172, .16, .041, 1)
    # Slabs alongside the gable, worn towards the drive.
    for i in range(21):
        x = 486.2+i*.776
        y = 441.46+rng.uniform(-.032, .032)
        b.box(x, y, elevations(h, x, y)-.033, .755, .92, rng.uniform(.148, .21), 2 if i == 6 else 8)
    for i in range(8 if autumn else 6):
        j = i-2 if autumn else i
        slab_y = 438.54+j*.448
        slab_x = 499.05+.082*min(j, 0)
        offset = -.021+.023*min(j, 0)
        b.box(slab_x, slab_y, elevations(h, slab_x, slab_y)+offset, .745, .424, .12, 8)
    b.make('Street front joinery')
