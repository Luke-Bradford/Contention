"""Inspect the actual FBX loads with raking light and a woven surface in Cycles."""
import sys,json
from pathlib import Path
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from haul_project import WORK,BUILD,PLAN,prior,read,digest,independent,KINDS
from march_geometry import SWATCH

ROOT=WORK/"Cloth"
FLEET=WORK.parent/"Fleet/Build"


def surface(key,pigment,rigid=False):
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bsdf=nodes.get("Principled BSDF")
    metal=key=="metal"
    bsdf.inputs["Metallic"].default_value=.72 if metal else .15 if rigid else 0.
    bsdf.inputs["Roughness"].default_value=.39 if metal else .56 if rigid else .83
    if not rigid and not metal:
        bsdf.inputs["Sheen Weight"].default_value=.095 if key!="slate" else .145
    geom=nodes.new("ShaderNodeTexCoord")
    def texture(scale,detail,rough):
        n=nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value=scale
        n.inputs["Detail"].default_value=detail
        n.inputs["Roughness"].default_value=rough
        link(geom.outputs["Object"],n.inputs[0])
        return n.outputs["Fac"]
    def mix(a,b,by,op="MIX"):
        n=nodes.new("ShaderNodeMixRGB")
        n.blend_type=op
        for i,value in enumerate((by,a,b)):
            if isinstance(value,(float,tuple)):n.inputs[i].default_value=value
            else:link(value,n.inputs[i])
        return n.outputs[0]
    # Worn lighter patches over compacted, cooler cloth. Thread direction follows UV0.
    dye=tuple((v/255.)**2.2 for v in bytes.fromhex(pigment))
    fleck=texture(156.,3.,.75)
    nap=texture(831.,1.,.5)
    stain=texture(9.,6.,.71)
    field=mix(stain,fleck,.33)
    tint=nodes.new("ShaderNodeValToRGB")
    ramp=tint.color_ramp
    ramp.elements[0].position=.24
    ramp.elements[0].color=tuple(v*.31 for v in dye)+(1.,)
    ramp.elements[1].position=.78
    ramp.elements[1].color=tuple(v*1.92+.027 for v in dye)+(1.,)
    ramp.elements.new(.51).color=(*dye,1.)
    link(field,tint.inputs[0])
    color=tint.outputs[0]
    grain=mix(fleck,nap,.72)
    if not rigid and not metal:
        bands=[]
        for axis,freq in (("X",95.),("Y",147.)):
            n=nodes.new("ShaderNodeTexWave")
            n.bands_direction=axis
            n.inputs["Scale"].default_value=freq
            n.inputs["Distortion"].default_value=1.8
            link(geom.outputs["UV"],n.inputs["Vector"])
            bands.append(n.outputs["Fac"])
        weave=mix(*bands,.5)
        grain=mix(grain,weave,.43)
    link(mix(color,grain,.74,"OVERLAY"),bsdf.inputs["Base Color"])
    bump=nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.00055 if rigid or metal else .0017
    bump.inputs["Strength"].default_value=.48 if rigid or metal else .74
    link(grain,bump.inputs["Height"])
    link(bump.outputs["Normal"],bsdf.inputs["Normal"])
    return mat


def fetch(base,plan,part,record):
    file=base/plan["models"][part][0]["fbx"]
    if digest(file)!=plan["files"][str(file)]:raise ValueError("Changed FBX")
    record[str(file)]=digest(file)
    bpy.ops.import_scene.fbx(filepath=str(file),use_image_search=False)
    ob,=bpy.context.selected_objects
    if len(ob.data.polygons)!=plan["models"][part][0]["triangles"]:raise ValueError("Changed shape")
    return ob


def light(pos,target,color,size,power):
    bpy.ops.object.light_add(type="AREA",location=pos)
    lamp=bpy.context.object
    lamp.rotation_euler=(target-lamp.location).to_track_quat("-Z","Y").to_euler()
    lamp.data.energy=power
    lamp.data.color=color
    lamp.data.size=size


def render():
    independent(ROOT,WORK).mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    inputs={str(HERE/"haul_cloth.py"):digest(HERE/"haul_cloth.py")}
    cab=fetch(prior.BUILD,read(prior.PLAN),"Park",inputs)
    for i,(k,col) in enumerate([("Sand paint","675e43"),("Trim","252523"),("Glazing","526171")]):
        cab.data.materials[i]=surface(k,col,True)
    textile=[surface(k,v) for k,v in SWATCH.items()]
    objects={k:fetch(BUILD,read(PLAN),k,inputs) for k in KINDS.values()}
    objects["Rolls"]=fetch(FLEET,read(FLEET/"loads.json"),"rolls",inputs)
    for obj in objects.values():
        obj.data.materials.clear()
        for mat in textile:obj.data.materials.append(mat)
        layer=obj.data.uv_layers[1].data
        obj.data.uv_layers[0].active_render=True
        for poly in obj.data.polygons:
            poly.material_index=int(layer[poly.loop_start].uv.x*16)
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("Grey winter sky")
    scene.world.use_nodes=True
    sky=scene.world.node_tree.nodes.get("Background")
    sky.inputs[0].default_value=(.36,.51,.72,1.)
    sky.inputs[1].default_value=.54
    bpy.ops.mesh.primitive_plane_add(size=85)
    bpy.context.object.data.materials.append(surface("Gravel","544e41",True))
    centre=Vector((-.37,0.,2.59))
    light((1.34,-3.2,4.61),centre,(1.,.83,.62),.86,710)
    light((-.57,1.1,6.65),centre,(.63,.79,1.),5.,165)
    light((-2.47,1.5,3.06),centre,(1.,.9,.68),2.6,103)
    bpy.ops.object.camera_add(location=(1.80,1.53,4.21))
    scene.camera=bpy.context.object
    scene.camera.rotation_euler=(centre-scene.camera.location).to_track_quat("-Z","Y").to_euler()
    lens=scene.camera.data
    lens.lens=52
    lens.dof.use_dof=True
    lens.dof.focus_distance=(centre-scene.camera.location).length
    lens.dof.aperture_fstop=6.5
    scene.render.engine="CYCLES"
    scene.cycles.samples=14
    scene.cycles.max_bounces=3
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.render.resolution_x=1920
    scene.render.resolution_y=1080
    scene.render.image_settings.file_format="PNG"
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type="NONE"
    results={}
    for key in objects:
        for part,obj in objects.items():
            obj.hide_render=obj.hide_viewport=(part!=key)
        output=ROOT/(key+".png")
        scene.render.filepath=str(output)
        if "--draft" in sys.argv:
            scene.render.resolution_percentage=45
            scene.cycles.samples=4
            scene.render.filepath=str(ROOT/"Study.png")
        elif key=="Camp":bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"Roof.blend"),copy=True)
        bpy.ops.render.render(write_still=True)
        if "--draft" in sys.argv:return
        results[key]=digest(output)
    (ROOT/"look.json").write_text(json.dumps(dict(inputs=inputs,frames=results),indent=1))


render()
