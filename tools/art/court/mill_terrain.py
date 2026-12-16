"""Render-only relief for Mill Lane. Replace the metre faces inside the survey."""
import hashlib
import json
from pathlib import Path

import bmesh
import bpy
import numpy as np

from mill_earth import BEDS, FineGrade, noise, terrain
from mill_grove import instance, surface, triangles
from mill_site import LO, HI, envelope, lane, road, elevations, smooth

RATE = 6


def detail_inputs(scans):
    manifest = json.loads(Path(__file__).with_name('mill_displacements.json').read_bytes())
    for key, record in manifest.items():
        path = scans/key/(key+'_2K-JPG_Displacement.jpg')
        if hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Unexpected displacement '+key)


def replace_ground(scene, h, x, y):
    # Only the ground material is needed. Its projection uses world coordinates.
    removed = 0
    for ob in list(scene.objects):
        if ob.type != 'MESH' or not ob.name.startswith('Land '):
            continue
        bounds = np.asarray(ob.bound_box)[:, :2]
        if np.any(bounds.max(axis=0) <= LO) or np.any(bounds.min(axis=0) >= HI):
            continue
        bm = bmesh.new()
        try:
            bm.from_mesh(ob.data)
            inside = [face for face in bm.faces
                      if all(LO < v < HI for v in face.calc_center_median()[:2])]
            removed += len(inside)
            bmesh.ops.delete(bm, geom=inside, context='FACES')
            bm.to_mesh(ob.data)
            ob.data.update()
        finally:
            bm.free()
    if removed != (HI-LO)**2:
        raise ValueError('Unexpected ground tile coverage')
    size = len(x)
    n = (size-1)**2
    mesh = bpy.data.meshes.new('Mill Lane fine grade')
    z = elevations(h.base, x, y)+h.delta
    points = np.stack((x, y, z), -1).astype('f')
    start = np.arange(size*size, dtype='i').reshape(size, size)[:-1, :-1]
    quad = start[..., None]+np.array([0, 1, size+1, size], dtype='i')
    mesh.vertices.add(size*size)
    mesh.vertices.foreach_set('co', points.ravel())
    mesh.loops.add(4*n)
    mesh.loops.foreach_set('vertex_index', quad.ravel())
    mesh.polygons.add(n)
    mesh.polygons.foreach_set('loop_start', np.arange(0, 4*n, 4, dtype='i'))
    mesh.polygons.foreach_set('use_smooth', np.ones(n, dtype=bool))
    mesh.materials.append(bpy.data.materials['Vale soil'])
    mesh.update(calc_edges=True)
    instance(mesh)


def ground_material(scans, green, masks, parish=False):
    mat = bpy.data.materials['Vale soil']
    new, link = mat.node_tree.nodes.new, mat.node_tree.links.new
    bs = mat.node_tree.nodes['Principled BSDF']
    world = new('ShaderNodeNewGeometry').outputs['Position']

    def vector(mode, a, b):
        op = new('ShaderNodeVectorMath')
        op.operation = mode
        link(a, op.inputs[0])
        if isinstance(b, tuple):
            op.inputs[1].default_value = b
        else:
            link(b, op.inputs[1])
        return op.outputs[0]

    def mix(a, b, w, blend='MIX'):
        node = new('ShaderNodeMixRGB')
        node.blend_type = blend
        for i, src in enumerate((w, a, b)):
            if isinstance(src, (float, tuple)):
                node.inputs[i].default_value = src
            else:
                link(src, node.inputs[i])
        return node.outputs[0]

    origin = vector('SUBTRACT', world, (LO, LO, 0))
    uv = vector('MULTIPLY', origin, (1/(HI-LO),)*3)

    def field(name, array):
        size = len(array)
        img = bpy.data.images.new(name, width=size, height=size, alpha=True, float_buffer=True)
        img.colorspace_settings.name = 'Non-Color'
        img.alpha_mode = 'CHANNEL_PACKED'
        img.pixels.foreach_set(array.ravel())
        tex = new('ShaderNodeTexImage')
        tex.image = img
        tex.extension = 'CLIP'
        link(uv, tex.inputs[0])
        return tex.outputs[0], tex.outputs['Alpha']

    grass, fade = field('Mill sward', green)
    channels, _ = field('Mill wear', masks)
    split = new('ShaderNodeSeparateColor')
    link(channels, split.inputs[0])
    soil, gravel, wet = split.outputs
    noise = new('ShaderNodeTexNoise')
    link(world, noise.inputs[0])
    noise.inputs['Scale'].default_value = .63
    noise.inputs['Detail'].default_value = 3.
    bend = vector('MULTIPLY', noise.outputs[1], (.75, .75, 0))
    warp = vector('ADD', world, bend)

    def pair(key, repeat, angle):
        mapping = new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = (1/repeat,)*3
        mapping.inputs['Rotation'].default_value[2] = angle
        link(warp, mapping.inputs[0])
        result = []
        for name in ('Color', 'Displacement'):
            path = scans/key/(key+'_2K-JPG_'+name+'.jpg')
            tex = new('ShaderNodeTexImage')
            tex.image = bpy.data.images.load(str(path), check_existing=True)
            if name == 'Displacement':
                tex.image.colorspace_settings.name = 'Non-Color'
            link(mapping.outputs[0], tex.inputs[0])
            result.append(tex.outputs[0])
        return result

    blade, turf_z = pair('Grass004', 2.61, .56)
    loam, mud_z = pair('Ground109', 3.59, -.25)
    grit, stone_z = pair('Gravel043', 2.92, 1.39)
    if parish:
        # Cross-fade dissimilar projections before combining the materials.
        season = new('ShaderNodeTexNoise')
        link(world, season.inputs[0])
        season.inputs['Scale'].default_value = .28
        season.inputs['Detail'].default_value = 3.8
        weight = new('ShaderNodeMapRange')
        link(season.outputs[0], weight.inputs[0])
        weight.inputs[1].default_value, weight.inputs[2].default_value = .32, .67

        def scatter(colour, height, key, repeat, angle):
            alt, alt_z = pair(key, repeat, angle)
            return mix(colour, alt, weight.outputs[0]), mix(height, alt_z, weight.outputs[0])

        blade, turf_z = scatter(blade, turf_z, 'Grass004', 3.93, -1.17)
        loam, mud_z = scatter(loam, mud_z, 'Ground109', 2.32, .89)
        grit, stone_z = scatter(grit, stone_z, 'Gravel043', 4.26, -.54)
    grain = mix(mix(turf_z, mud_z, soil), stone_z, gravel)
    turf = mix(grass, blade, .19)
    pigment = mix(mix(turf, loam, soil), grit, gravel)
    pigment = mix(pigment, grain, .32 if parish else .54, 'OVERLAY')
    pigment = mix(pigment, (.26, .24, .19, 1), wet, 'MULTIPLY')
    colour, rough, normal = (bs.inputs[k] for k in ('Base Color', 'Roughness', 'Normal'))
    outer = colour.links[0].from_socket
    if parish:
        # The old background field was sunlit summer yellow. Carry the cooler
        # autumn wash into the peripheral ground visible in the aerial frame.
        outer = mix(outer, (.084, .087, .047, 1.), .44)
        outer = mix(outer, (.76, .81, .85, 1.), 1., 'MULTIPLY')
    link(mix(outer, pigment, fade), colour)
    damp = mix((.86,)*4, (.14,)*4, wet)
    link(mix(rough.links[0].from_socket, damp, fade), rough)
    bump = new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = .076
    bump.inputs['Strength'].default_value = .83
    link(grain, bump.inputs['Height'])
    link(mix(normal.links[0].from_socket, bump.outputs[0], fade), normal)


def apply(scene, base, scans, autumn=False, parish=False):
    # Two texture samples per mesh interval and a vertex at each metre seam.
    count = (HI-LO)*RATE
    axis = np.linspace(LO, HI, count+1, dtype='f')
    x, y = np.meshgrid(axis, axis)
    delta, _, _ = terrain(x, y, parish)
    grade = FineGrade(base, delta)
    replace_ground(scene, grade, x, y)
    size = count*2
    axis = LO+(np.arange(size, dtype='f')+.5)*(HI-LO)/size
    colours = np.empty((size, size, 4), 'f')
    masks = np.empty_like(colours)
    band_height = size//(2*RATE)
    for start in range(0, size, band_height):
        band = slice(start, start+band_height)
        x, y = np.meshgrid(axis, axis[band])
        _, colours[band, :, :3], masks[band] = terrain(x, y, parish)
        # The southern gate is only two metres from the boundary. Carry the
        # wheel bed to it and taper the colour over the last metre there.
        gate = smooth(9., 2., abs(x-495))*smooth(444., 438., y)
        colours[band, :, 3] = np.maximum(envelope(x, y), gate*smooth(LO, LO+1.2, y))
    if autumn:
        from mill_autumn import dormant_ground
        dormant_ground(colours, masks)
    heights = None
    if parish:
        from mill_parish import resurface
        from mill_masonry import borders
        heights, planting = resurface(colours, masks)
        borders(grade, planting)
    ground_material(scans, colours, masks, parish)
    tie_in(scene)
    sow(grade, masks, autumn, heights)
    if not autumn:
        beds(grade)
    road_grit(scene)
    return grade


def tie_in(scene):
    """Use the same world-space wheel and gravel masks on both sides of the join."""
    for name in ('Headlands and lanes', 'SM_ValeStreet'):
        obj = scene.objects[name]
        mesh = obj.data
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            soil = mesh.materials.find('Vale soil')
            remove = []
            for face in bm.faces:
                slot = mesh.materials[face.material_index].name.partition('.')[0]
                if slot not in ('Shoulder', 'Field | track'):
                    continue
                x, y, _ = obj.matrix_world @ face.calc_center_median()
                if not (LO+1 < x < HI-1 and LO+1 < y < HI-1):
                    continue
                # The old walk ribbons and circular turning heads cross a
                # changed grade. Their worn footprints are in the soil now.
                if slot == 'Field | track' or len(face.verts) == 3:
                    remove.append(face)
                elif abs(x-road(y)) < 8.4:
                    if soil < 0:
                        mesh.materials.append(bpy.data.materials['Vale soil'])
                        soil = len(mesh.materials)-1
                    face.material_index = soil
            if remove:
                bmesh.ops.delete(bm, geom=remove, context='FACES')
            bm.to_mesh(mesh)
            mesh.update()
        finally:
            bm.free()


def sow(h, masks, autumn, heights=None):
    """Grass, dry stalks and flowers rooted in the same cover as the ground shader."""
    rng = np.random.default_rng(29431)
    shades = [(.051, .124, .021), (.105, .183, .028), (.147, .232, .046),
              (.219, .276, .067), (.349, .279, .081), (.48, .379, .144)]
    if autumn:
        shades = [(.08, .081, .039), (.111, .114, .052), (.17, .155, .069),
                  (.234, .206, .093), (.27, .226, .11), (.31, .252, .134)]
    grasses = [surface('Sward', rgb, through=.24) for rgb in shades]
    flowers = [surface('Meadow', rgb) for rgb in
               ((.69, .58, .368), (.74, .72, .639), (.67, .402, .024))]
    for j in range(6):
        x, y = rng.uniform(LO+.4, HI-.4, (2, 116000))
        a = ((x-LO)*len(masks)/(HI-LO)).astype(int)
        b = ((y-LO)*len(masks)/(HI-LO)).astype(int)
        cover = masks[b, a, 3]
        verge = np.minimum(abs(x-road(y)), abs(y-lane(x))+np.where(x<509, 0, 50))
        site = (abs(x-road(y))>3.58) & ((x<road(y)) | (abs(x-road(y))>5.28))
        ok = (rng.random(len(x)) < cover*np.where(verge<6, 2.95, .86)) & site
        x, y, cover = x[ok], y[ok], cover[ok]
        tall = np.where(verge[ok]<6, .39, .223)
        if heights is not None:
            tall = heights[b[ok],a[ok]]
        size = (.036+tall*cover)*rng.uniform(.68, 1.35, len(x))
        pale = rng.uniform(0, 4., len(x))
        if heights is None:
            pale += .58*np.sin(y*.65+x*.44)
        else:
            pale += .92*noise(x, y, 2.93, 77)
        count = 10
        length = np.repeat(size, count)*rng.uniform(.52, 1.22, len(size)*count)
        a = rng.uniform(0, 2*np.pi, len(length))
        p, q = np.cos(a), np.sin(a)
        u = np.repeat(x, count)+p*(.042+length*.42)
        v = np.repeat(y, count)+q*(.04+length*.42)
        base = np.column_stack((u, v, elevations(h, u, v)-.012))
        top = base+np.column_stack((.46*p+.24, .49*q, .73+.32*q*q))*length[:, None]
        edge = np.column_stack((-q, p, np.zeros(len(q))))*rng.uniform(.008, .023, (len(q), 1))
        slots = np.clip(np.repeat(pale, count)+rng.normal(.08, .94, len(q)), 0, 5).astype('i')
        blades = np.stack((base-edge, base+edge, top), axis=1)
        instance(triangles('Clumps', blades, grasses, slots))
        # Groups of seed heads and occasional blooms at taller sites.
        if autumn:
            continue
        chosen = np.flatnonzero((length>.165) & (rng.random(len(q)) < .021))
        centre = top[chosen]
        arm = rng.uniform(.009, .03, (len(chosen), 1))
        dx, dy = arm*(1., .34, .14), arm*(-.34, 1., .26)
        heads = np.stack((centre-dx, centre-dy, centre+dx, centre+dx, centre+dy, centre-dx), axis=1)
        colour = rng.choice(3, len(chosen), p=[.62, .29, .09])
        instance(triangles('Seed and flower', heads, flowers, np.repeat(colour, 2)))


def beds(h):
    rng = np.random.default_rng(18412)
    mats = [surface('Allotment', c, through=.14) for c in
            ((.065, .137, .033), (.14, .211, .059), (.228, .312, .097),
             (.052, .154, .058), (.34, .29, .086), (.31, .38, .12))]
    for i, (x0, y0, x1, y1, slope, spacing) in enumerate(BEDS):
        if i in (2, 6):
            continue
        # Young plants follow the same gently curving drills as the soil.
        x, y = np.meshgrid(np.arange(x0-3., x1+3., spacing), np.arange(y0+.4, y1-.4, .26))
        offset = np.round((x+.11*y)/spacing)*spacing-x-.11*y
        x += offset[0]-.11*(y-y[0])
        y += slope*(x-(x0+x1)/2)
        x = x.ravel().astype('f')
        y = y.ravel().astype('f')
        ok = (x>x0+.4) & (x<x1-.4) & (rng.random(len(x))>.16)
        x, y = x[ok], y[ok]
        x -= .09*noise(x, y, 3.1, 46)+.027*noise(x, y, 1.15, 207)
        size = (.14+.08*(i%3))*rng.uniform(.47, 1.27, len(x))
        size *= .91+.42*noise(x, y, 2.7, 28)
        centre = np.repeat(np.column_stack((x, y, elevations(h, x, y)-.018)), 9, axis=0)
        radius = np.repeat(size, 9)*rng.uniform(.56, 1.09, len(centre))
        a = np.arange(len(centre))*2.4
        outward = radius[:, None]*np.column_stack((np.cos(a), np.sin(a), rng.uniform(.57, 1.86, len(a))))
        side = radius[:, None]*np.column_stack((-.32*np.sin(a), .32*np.cos(a), .29*np.ones(len(a))))
        tip = centre+outward
        mid = centre+.61*outward
        leaves = np.stack((centre, mid-side, tip, tip, mid+side, centre), axis=1)
        slots = rng.choice([i%4, i%4+1, i%4+2], len(a), p=(.57, .32, .11))
        instance(triangles('Vegetable drills', leaves, mats, np.repeat(slots, 2)))


def road_grit(scene):
    """Small gravel fans washed off the lane, and debris caught along the kerb."""
    from mathutils.bvhtree import BVHTree
    obj = scene.objects['SM_ValeStreet']
    mesh = obj.data
    slots = {i for i, m in enumerate(mesh.materials)
             if m and m.name.partition('.')[0] in ('Metalling', 'Binder', 'Vale soil')}
    if not slots:
        raise ValueError('No street materials for gravel projection')
    tree = BVHTree.FromPolygons([obj.matrix_world @ v.co for v in mesh.vertices],
                                [tuple(f.vertices) for f in mesh.polygons if f.material_index in slots])
    rng = np.random.default_rng(2215)
    mats = [surface('Road grit', c) for c in
            ((.059, .052, .041), (.243, .188, .16), (.143, .121, .089), (.379, .32, .218))]
    y = rng.uniform(441, 571, 19200)
    patches = .54+.23*np.sin(y*.83)+.19*np.sin(y*1.43)+.17*np.cos(y*3.3)
    y = y[rng.random(len(y)) < patches]
    x = road(y)+rng.choice([-1., 1.], len(y))*(2.92-rng.gamma(1.2, .129, len(y)))
    x = np.concatenate((x, rng.normal(509., 1.03, 3200)))
    y = np.concatenate((y, rng.normal(501., 1.97, 3200)))
    hit = [tree.ray_cast((u, v, 18.), (0, 0, -1))[0] for u, v in zip(x, y)]
    points = np.asarray([tuple(p) for p in hit if p is not None]).reshape(-1, 3)
    if not len(points):
        raise ValueError('No gravel projections hit the Mill Lane street')
    size = rng.uniform(.005, .031, (len(points), 1))
    p = points+size*(0., 0., .12)
    side, edge, tip = size*(1., .28, 0.), size*(.2, .78, 0.), p+size*(.16, .14, .63)
    faces = np.stack((p-side, p-edge, tip, p-edge, p+side, tip, p+side, p+edge, tip,
                      p+edge, p-side, tip), axis=1)
    instance(triangles('Washed gravel', faces, mats, np.repeat(rng.integers(0, 4, len(p)), 4)))
