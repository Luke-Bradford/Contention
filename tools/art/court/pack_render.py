"""Three repeated packs under one light. Run in background Blender."""
from pathlib import Path
import math,sys,json
import bpy
from mathutils import Vector
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from kit_project import SOURCE,WORK,digest
from pack_choices import DYES,KEYS,model,choose

OUT=WORK/"Packs"
OUT.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.samples=18
scene.cycles.max_bounces=4
scene.cycles.use_denoising=True
scene.render.resolution_x=1920
scene.render.resolution_y=1080
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.image_settings.color_mode="RGB"
scene.view_settings.view_transform="AgX"
scene.view_settings.look="AgX - Medium High Contrast"
scene.view_settings.exposure=.12
world=bpy.data.worlds.new("Open shade")
scene.world=world
world.use_nodes=True
world.node_tree.nodes.get("Background").inputs[0].default_value=(.28,.34,.42,1)
sources=[SOURCE/"textures"/("adc_kit_"+suffix+".png") for suffix in ("BaseColor","Normal","ORM")]


def material(name):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    tree=m.node_tree
    p=tree.nodes.get("Principled BSDF")
    return m,p,tree.nodes.new,tree.links.new


def fabric():
    m,p,node,link=material("Washed canvas")
    textures=[]
    for path in sources:
        tex=node("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(path),check_existing=True)
        if path!=sources[0]:
            tex.image.colorspace_settings.name="Non-Color"
        textures.append(tex.outputs[0])
    channel=node("ShaderNodeVertexColor")
    channel.layer_name="Fabric"
    mul=node("ShaderNodeMixRGB")
    mul.blend_type="MULTIPLY"
    mul.inputs[0].default_value=1.
    link(textures[0],mul.inputs[1])
    link(channel.outputs[0],mul.inputs[2])
    # Fibre-scale contrast over the old atlas, including the narrow tape UVs.
    detail=node("ShaderNodeTexNoise")
    detail.inputs["Scale"].default_value=204.
    detail.inputs["Detail"].default_value=3.
    grain=node("ShaderNodeValToRGB")
    grain.color_ramp.elements[0].position=.225
    grain.color_ramp.elements[0].color=(.29,.27,.25,1)
    grain.color_ramp.elements[1].position=.76
    grain.color_ramp.elements[1].color=(1.19,1.18,1.16,1)
    link(detail.outputs["Fac"],grain.inputs[0])
    thread=node("ShaderNodeMixRGB")
    thread.blend_type="MULTIPLY"
    thread.inputs[0].default_value=.94
    link(mul.outputs[0],thread.inputs[1])
    link(grain.outputs[0],thread.inputs[2])
    link(thread.outputs[0],p.inputs["Base Color"])
    normal=node("ShaderNodeNormalMap")
    link(textures[1],normal.inputs["Color"])
    normal.inputs["Strength"].default_value=.74
    noise=node("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=680.
    bump=node("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.00095
    bump.inputs["Strength"].default_value=.64
    link(normal.outputs[0],bump.inputs["Normal"])
    link(noise.outputs["Fac"],bump.inputs["Height"])
    link(bump.outputs["Normal"],p.inputs["Normal"])
    split=node("ShaderNodeSeparateColor")
    link(textures[2],split.inputs["Color"])
    link(split.outputs[1],p.inputs["Roughness"])
    link(split.outputs[2],p.inputs["Metallic"])
    p.inputs["Sheen Weight"].default_value=.075
    return m


def backdrop():
    m,p,node,link=material("Slate")
    noise=node("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=165.
    noise.inputs["Detail"].default_value=6
    fine=node("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value=1800.
    ramp=node("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position=.25
    ramp.color_ramp.elements[1].position=.76
    ramp.color_ramp.elements[0].color=(.038,.043,.044,1)
    ramp.color_ramp.elements[1].color=(.121,.126,.125,1)
    link(noise.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs["Base Color"])
    p.inputs["Roughness"].default_value=.89
    bump=node("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.00084
    link(fine.outputs["Fac"],bump.inputs["Height"])
    link(bump.outputs[0],p.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=16)
    bpy.context.object.data.materials.append(m)


def create(key,spec,x,yaw,mat):
    m=model(spec["load"])
    geom=bpy.data.meshes.new(key)
    z0=min(p[2] for p in m.points)
    pts=[(a*.001,(b-220)*.001,(z-z0)*.001) for a,b,z in m.points]
    geom.from_pydata(pts,[],[ids for ids,_,_ in m.faces])
    assert not geom.validate()
    geom.polygons.foreach_set("use_smooth",[s for _,_,s in m.faces])
    uvs=np.asarray([uv for _,uv,_ in m.faces],np.float32)
    # Drift within atlas cells only. Never touch their margins.
    uvs[:,:,0]+=(spec["offset"]-.5)*.018
    geom.uv_layers.new(name="Atlas").data.foreach_set("uv",uvs.ravel())
    attr=geom.color_attributes.new(name="Fabric",type="FLOAT_COLOR",domain="POINT")
    gain={"runner":1.6,"buckle":.6,"cinch":.66,"tail":.81,"lash":.87,
          "bar tack":2.3,"loops":.86,"label":.47,"mark":2.75,"shroud":.84,
          "zip":.63,"repair edge":.76,"lid":1.17,"bellows":.87,"blanket":.95}
    accents={"blanket":(.63,.83,.94),"tie":(.27,.26,.19),"selvage":(.51,.57,.49),
             "repair":(.65,.57,.4),"tag":(1.83,.8,.15),"slider":(.33,.37,.4)}
    for i,((a,b,z),label) in enumerate(zip(m.points,m.labels)):
        tint=accents.get(label,DYES[spec["dye"]])
        mud=spec["dust"]*math.exp(-max(0,z-z0)/76)*(.75+.25*math.sin(.15*a+.05*z))
        k=1.52*gain.get(label,1.)*(1-.46*math.exp(-max(0,z-z0)/60))
        salt=1+.38*math.sin(b*.24+a*.31)
        attr.data[i].color=tuple(k*(c*(1-mud)+t*salt*mud) for c,t in zip(tint,(.42,.28,.16)))+(1.,)
    geom.materials.append(mat)
    geom.update()
    o=bpy.data.objects.new(key,geom)
    scene.collection.objects.link(o)
    o.location=(x,0,-.0028)
    o.rotation_euler.z=yaw
    return o


def orient(o,at):
    o.rotation_euler=(Vector(at)-o.location).to_track_quat("-Z","Y").to_euler()


def lamp(name,pos,energy,size,colour):
    lamp=bpy.data.lights.new(name,"AREA")
    lamp.energy=energy
    lamp.shape="DISK"
    lamp.size=size
    lamp.color=colour
    o=bpy.data.objects.new(name,lamp)
    scene.collection.objects.link(o)
    o.location=pos
    orient(o,(0,0,.18))


def main():
    backdrop()
    lamp("Window",(1.07,.48,1.18),66,.72,(1,.90,.77))
    lamp("Sky",(-.97,.6,.95),22,1.24,(.61,.76,1))
    lamp("Edge",(-.5,-.72,.98),65,.73,(1,.91,.8))
    bpy.ops.object.camera_add(location=(0,2.28,.84))
    cam=scene.camera=bpy.context.object
    cam.data.lens=63
    orient(cam,(0,.02,.212))
    group=choose(KEYS)
    mat=fabric()
    plain=dict(group[KEYS[2]],dust=.15,offset=.5)
    assert plain["load"]=="plain"
    items=[]
    for name in ("mixed","repeat"):
        for item in items:
            item.hide_render=True
            item.hide_set(True)
        items=[]
        for key,x,yaw in zip(KEYS,(.414,0,-.404),(-.32,.10,.36)):
            o=create(key,group[key] if name=="mixed" else plain,x,yaw,mat)
            items.append(o)
        scene.render.filepath=str(OUT/(name+".png"))
        bpy.ops.render.render(write_still=True)
    for o in items:
        bpy.data.objects.remove(o,do_unlink=True)
    for ob in scene.objects:
        ob.hide_set(False)
        ob.hide_render=False
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Packs.blend"),compress=True)
    paths=[*sources,*(HERE/file for file in ("pack_render.py","pack_choices.py","kit_cloth.py","variation.py")),
           *(OUT/file for file in ("Packs.blend","repeat.png","mixed.png"))]
    (OUT/"choices.json").write_text(json.dumps(dict(group=group,files={str(p):digest(p) for p in paths}),indent=1))
    print("PASS packs",group)


if __name__=="__main__":
    main()
