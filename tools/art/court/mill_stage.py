"""Private Blender 5.3 study. Keep both #915 cameras and leave the source scene on disk."""
import hashlib
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from game_camera import config
from mill_site import LO, HI, PLAN, fields, relief
from mill_grove import grow, verge
from vale_plan import height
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


def render(scene, folder, samples, width):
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
    for name, (x, y, metres, pitch) in PLAN['views'].items():
        focus = Vector((x, y, height(x, y)))
        cam.location = focus+Vector((0, -metres/math.tan(math.radians(pitch)), metres))
        cam.rotation_euler = (focus-cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(folder/(name+'.png'))
        bpy.ops.render.render(write_still=True)


def main(out, scans, draft):
    if hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest() != PLAN['source_sha256']:
        raise ValueError('Open the original ValeOrganic.blend')
    out.mkdir(exist_ok=False)
    scene = bpy.context.scene
    h = sculpt(scene)
    ground(scans)
    light(scene)
    grow(h)
    verge(h)
    render(scene, out, 5 if draft else 24, 1152 if draft else 1920)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    main(Path(args[0]).resolve(), Path(args[1]).resolve(), '--draft' in args)
