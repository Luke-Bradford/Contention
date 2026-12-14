"""Private CPU look development stage, in metres."""
from pathlib import Path
from mathutils import Vector
import bpy

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2]/"Saved/Court/Field/Prototype"
CC0 = Path("D:/Contention/tools/cc0")
ARMY = Path("D:/Contention/work/assets-r13-army/textures")


def start(width, height, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUT.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 24
    scene.render.use_persistent_data = True
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new("Open sky")
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    sky = tree.nodes.new("ShaderNodeTexEnvironment")
    sky.image = bpy.data.images.load(str(CC0/"polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr"))
    tree.links.new(sky.outputs[0], tree.nodes['Background'].inputs[0])
    tree.nodes['Background'].inputs[1].default_value = .52
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    return scene


def light(location, target, size, energy, colour=(1., .91, .79)):
    bpy.ops.object.light_add(type='AREA', location=location)
    light = bpy.context.object
    light.rotation_euler = (Vector(target)-light.location).to_track_quat('-Z','Y').to_euler()
    light.data.shape = 'DISK'
    light.data.size, light.data.energy, light.data.color = size, energy, colour


def aim(location, target, lens):
    cam = bpy.context.scene.camera
    cam.location = location
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.lens = lens
    return cam


def surface(name, rgb=(.17, .16, .15), rough=.75):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.)
    bsdf.inputs['Roughness'].default_value = rough
    return mat, mat.node_tree, bsdf


def texture(tree, path, data=False):
    node = tree.nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(str(path), check_existing=True)
    if data:
        node.image.colorspace_settings.name = "Non-Color"
    return node


def normal(tree, bsdf, path, strength):
    node = texture(tree, path, True)
    bump = tree.nodes.new("ShaderNodeNormalMap")
    bump.inputs[0].default_value = strength
    tree.links.new(node.outputs[0], bump.inputs[1])
    tree.links.new(bump.outputs[0], bsdf.inputs['Normal'])


def block(centre, size, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
    ob = bpy.context.object
    ob.dimensions = size
    ob.data.materials.append(material)
    return ob


def still(name):
    bpy.context.scene.render.filepath = str(OUT/(name+".png"))
    bpy.ops.render.render(write_still=True)
