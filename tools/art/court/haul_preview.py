"""Examine attachment and folds under a neutral sky before the full Battle comparison."""
import sys,math
from pathlib import Path
import bpy
from mathutils import Vector
from math import radians
sys.path.insert(0,str(Path(__file__).resolve().parent))
from haul_project import BUILD,PLAN,read,digest,KINDS
from march_geometry import SWATCH


def view(name,plan):
    path=BUILD/plan["models"][name][0]["fbx"]
    if digest(path)!=plan["files"][str(path)]:raise ValueError("Unexpected model")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False)
    model,=bpy.context.scene.objects
    model.data.materials.clear()
    for key,col in SWATCH.items():
        mat=bpy.data.materials.new(key)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value=tuple((v/255.)**2.2 for v in bytes.fromhex(col))+(1.,)
        shader.inputs["Roughness"].default_value=.81 if key!="metal" else .51
        model.data.materials.append(mat)
    channel=model.data.uv_layers[1].data
    for poly in model.data.polygons:
        poly.material_index=int(16*channel[poly.loop_start].uv.x)
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("Overcast")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value=(.6,.72,.89,1.)
    bpy.ops.mesh.primitive_cube_add(location=(-.37,0,2.288),scale=(.51,.79,.057))
    ground=bpy.context.object
    ground.data.materials.append(model.data.materials[2])
    bevel=ground.modifiers.new("Radius","BEVEL")
    bevel.width=.025
    bevel.segments=4
    bpy.ops.object.light_add(type="AREA",location=(1.,.8,4.96))
    lamp=bpy.context.object
    lamp.data.energy=251
    lamp.data.size=1.55
    lamp.data.color=(1.,.90,.76)
    centre=Vector((-.37,0.,2.587))
    lamp.rotation_euler=(centre-lamp.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.camera_add(location=(1.62,1.11,3.85))
    scene.camera=bpy.context.object
    scene.camera.rotation_euler=(centre-scene.camera.location).to_track_quat("-Z","Y").to_euler()
    scene.camera.data.lens=54
    scene.render.engine="CYCLES"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.render.resolution_x=1080
    scene.render.resolution_y=675
    scene.render.image_settings.file_format="PNG"
    scene.render.filepath=str(BUILD/(name+".png"))
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type="NONE"
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/(name+".blend")),copy=True)
    bpy.ops.render.render(write_still=True)


for key in KINDS.values():
    view(key,read(PLAN))
