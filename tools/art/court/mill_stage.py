"""Private Blender 5.3 study. Keep both #915 cameras and leave the source scene on disk."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from game_camera import config, framing
from mill_site import LO, HI, PLAN, fields, relief
from mill_grove import grow, verge
import mill_front
import mill_finish
import mill_court
from vale_plan import height
from vale_baseline import POSES
from vale_proof import SHOTS
from vale_vegetation import terrain_grid


def sculpt(scene):
    tiles = []
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith('Land '):
            vertices = obj.data.vertices
            pts = np.empty((len(vertices), 3), 'f')
            vertices.foreach_get('co', pts.ravel())
            pts[:, 2] += relief(pts[:, 0], pts[:, 1])
            vertices.foreach_set('co', pts.ravel())
            obj.data.update()
            tiles.append(pts)
        elif obj.data.name.startswith(('Old orchard tree', 'Autumn crown', 'Thorn and hazel',
                                       'Bent grass', 'Sheep fescue')):
            x, y = obj.location[:2]
            if LO+1 < x < HI-1 and LO+1 < y < HI-1:
                if obj.data.name.startswith('Autumn crown') and obj.dimensions.z < 6:
                    continue
                if obj.data.name.startswith('Thorn and hazel') and abs(y-501) > 5:
                    continue
                obj.hide_render = True
    return terrain_grid(tiles)


def ground(root):
    mat = bpy.data.materials['Vale soil']
    tree = mat.node_tree
    make, link = tree.nodes.new, tree.links.new
    bs = tree.nodes['Principled BSDF']
    old = bs.inputs[0].links[0].from_socket
    point = make('ShaderNodeNewGeometry').outputs['Position']

    def scale(vector, value):
        node = make('ShaderNodeVectorMath')
        node.operation = 'SCALE'
        link(vector, node.inputs[0])
        node.inputs['Scale'].default_value = value
        return node.outputs[0]

    def mix(src, colour, factor, blend='MIX'):
        node = make('ShaderNodeMixRGB')
        node.blend_type = blend
        for n, arg in enumerate((factor, src, colour)):
            if isinstance(arg, (tuple, float)):
                node.inputs[n].default_value = arg
            else:
                link(arg, node.inputs[n])
        return node.outputs[0]

    def scan(key, repeat):
        slot = make('ShaderNodeTexImage')
        slot.image = bpy.data.images.load(str(root/key/(key+'_2K-JPG_Color.jpg')), check_existing=True)
        link(scale(point, 1/repeat), slot.inputs[0])
        return slot.outputs[0]

    # Store a metre-registered, linear field in the scene, including a border
    # of zero weight so the original study survives beyond this one block.
    size = 1536
    axis = LO+(np.arange(size, dtype='f')+.5)*(HI-LO)/size
    grid = fields(*np.meshgrid(axis, axis))
    image = bpy.data.images.new('Mill surfaces', width=size, height=size, float_buffer=True, alpha=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.pixels.foreach_set(grid.astype('f').ravel())
    field = make('ShaderNodeTexImage')
    field.image = image
    field.extension = 'CLIP'
    origin = make('ShaderNodeVectorMath')
    origin.operation = 'SUBTRACT'
    link(point, origin.inputs[0])
    origin.inputs[1].default_value = (LO, LO, 0)
    link(scale(origin.outputs[0], 1/(HI-LO)), field.inputs[0])
    split = make('ShaderNodeSeparateColor')
    link(field.outputs[0], split.inputs[0])
    soil, gravel, wet = split.outputs
    old_grass = mix(old, (.71, .99, .77, 1), 1., 'MULTIPLY')
    grass = mix(old_grass, scan('Grass004', 3.25), .15)
    shade = make('ShaderNodeTexNoise')
    link(point, shade.inputs[0])
    shade.inputs['Scale'].default_value = .067
    shade.inputs['Detail'].default_value = 3.1
    grass = mix(grass, mix((.62, .75, .76, 1), (1.18, 1.14, 1.07, 1), shade.outputs[0]),
                1., 'MULTIPLY')
    earth = mix(grass, scan('Ground109', 4.2), soil)
    earth = mix(earth, scan('Gravel043', 3.16), gravel)
    earth = mix(earth, (.28, .23, .19, 1), wet, 'MULTIPLY')
    link(mix(old, earth, field.outputs['Alpha']), bs.inputs[0])
    rough = bs.inputs['Roughness']
    link(mix(rough.links[0].from_socket, (.25, .25, .25, 1), wet), rough)


def light(scene):
    sun = scene.objects['Sun']
    sun.rotation_euler = (.945, .05, -.91)
    sun.data.energy = 3.63
    sun.data.angle = .054
    sun.data.color = (1., .958, .892)
    sky = scene.world.node_tree.nodes['Background']
    sky.inputs['Strength'].default_value = .26
    scene.view_settings.exposure = .53
    scene.view_settings.look = 'AgX - Medium High Contrast'


def render(scene, folder, samples, width, h=None, parish=False):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.use_denoising = True
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = width, width*9//16
    scene.render.image_settings.file_format = 'PNG'
    scene.world.mist_settings.start = 100
    scene.world.mist_settings.depth = 2290
    cam = scene.camera
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.type = 'PERSP'
    cam.data.clip_end = 4000
    cam.data.dof.use_dof = False
    cam.data.lens = 18/math.tan(math.radians(config()[2]/2))
    views = {}

    def frame(name):
        path = folder/(name+'.png')
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        if not path.stat().st_size:
            raise ValueError('Empty render '+name)
        if h is not None:
            projection = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),
                                                x=scene.render.resolution_x, y=scene.render.resolution_y)
            views[name] = dict(matrix=np.asarray(projection @ cam.matrix_world.inverted()).tolist(),
                               sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def village(name, suffix=''):
        x, y, metres, pitch = PLAN['views'][name]
        focus = Vector((x, y, height(x, y)))
        cam.location = focus+Vector((0, -metres/math.tan(math.radians(pitch)), metres))
        cam.rotation_euler = (focus-cam.location).to_track_quat('-Z', 'Y').to_euler()
        frame(name+suffix)

    for name in PLAN['views']:
        village(name)

    # One separate 40 m oblique view of the gables, matching #925's street front.
    x, y, yaw, metres = SHOTS['plots']
    bands, _, fov = config()
    distance, cam.data.lens, _ = framing(metres, bands, fov)
    a = math.radians(yaw)
    focus = Vector((x, y, height(x, y)))
    cam.location = focus+Vector((-distance*math.cos(a), -distance*math.sin(a), metres))
    cam.rotation_euler = (focus-cam.location).to_track_quat('-Z', 'Y').to_euler()
    frame('plots-40')
    if parish:
        from mill_dusk import night, lit
        scene.cycles.samples = 5 if width<1920 else 16
        scene.render.resolution_x, scene.render.resolution_y = (960, 540) if width<1920 else (1440, 810)
        for setup, suffix in ((night, '-dark'), (lit, '-lit')):
            setup(scene)
            for name in PLAN['views']:
                village(name, suffix)
    if h is not None:
        from mill_layers import save_grid
        save_grid(folder, views, h)


def main(out, scans, draft, terrain=False, autumn=False, parish=False):
    autumn = autumn or parish
    terrain = terrain or autumn
    if not out.parent.is_dir():
        raise FileNotFoundError(out.parent)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    if any(tuple(pose) != tuple(POSES.get(name, ())) for name, pose in PLAN['views'].items()):
        raise ValueError('The study cameras differ from the Battle baseline')
    if hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest() != PLAN['source_sha256']:
        raise ValueError('Open the original ValeOrganic.blend')
    source = Path(bpy.data.filepath).parent
    world = (source/'StreetPass/maps/brodek_vale/map.json').read_bytes()
    study = json.loads((HERE/'vale_study.json').read_bytes())
    if hashlib.sha256(world).hexdigest() not in (study['map_sha256_crlf'], study['map_sha256_lf']):
        raise ValueError('Vale map differs from the study')
    for name, record in json.loads((HERE/'mill_scans.json').read_bytes()).items():
        path = scans/name/(name+'_2K-JPG_Color.jpg')
        if hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Unexpected scan '+name)
    scene = bpy.context.scene
    for name in ('Sun', 'SM_ValeStreet', 'vale_shop', 'west_3'):
        if name not in scene.objects:
            raise ValueError('Missing Vale study object '+name)
    if 'Vale soil' not in bpy.data.materials or scene.camera is None:
        raise ValueError('The study needs Vale soil and an active camera')
    if terrain:
        import mill_terrain
        mill_terrain.detail_inputs(scans)
        for name in ('Headlands and lanes', 'SM_ValeStreet'):
            if name not in scene.objects or scene.objects[name].type != 'MESH':
                raise ValueError('Missing terrain mesh '+name)
    if autumn:
        import mill_autumn
        import mill_winterwood
        from mill_layers import survey_hash
        if survey_hash() != study['map_sha256_lf']:
            raise ValueError('The current map and the staged survey must match')
        mill_autumn.validate(scans)
    survey = json.loads(world)
    h = sculpt(scene)
    if terrain:
        h = mill_terrain.apply(scene, h, scans, autumn, parish)
    else:
        ground(scans)
    light(scene)
    if autumn:
        mill_winterwood.place(scene, survey, h, parish)
    else:
        grow(h)
    if not terrain:
        verge(h)
    mill_front.apply(scene, h, survey, autumn, parish)
    mill_finish.apply(scene, scans)
    mill_court.front(h, autumn)
    if autumn:
        mill_autumn.apply(scene, h, scans, survey)
    if parish:
        from mill_masonry import boundary
        boundary(scene, h, survey)
    with TemporaryDirectory(dir=out.parent, prefix='.mill-') as scratch:
        pending = Path(scratch)/'frames'
        pending.mkdir()
        samples = (6 if draft else 24) if parish else (10 if draft else 36)
        render(scene, pending, samples, 1440 if draft else 1920, h if autumn else None, parish)
        if parish:
            from mill_layers import check_night
            from mill_review import SHOTS as review_shots
            check_night(pending, review_shots)
        if out.exists() or out.is_symlink():
            raise FileExistsError(out)
        pending.rename(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('scans', type=Path)
    parser.add_argument('--draft', action='store_true')
    parser.add_argument('--terrain', action='store_true')
    parser.add_argument('--autumn', action='store_true')
    parser.add_argument('--parish', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    main(args.out.absolute(), args.scans.resolve(), args.draft, args.terrain, args.autumn, args.parish)
