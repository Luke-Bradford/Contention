"""Three parked examples. Compare repetition with fixed per-vehicle choices under the same sky."""
from pathlib import Path
from dataclasses import asdict
import sys,json
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from field_mesh import lib
from tractor_kit import finish,EXAMPLES,PARTS,ENAMEL
from tractor_cab import build
from tractor_project import WORK,BUILD,digest
from rose_render import SKY,ground
from build import CC0

OUT=WORK/"Row"
POSITIONS=((-1.31,-3.95,.091),(.81,0,.205),(2.811,3.89,.075))
EYES={"Three":((14.67,-8.14,7.51),(.741,-.06,1.081),44),
      "Blue":((5.38,-3.524,2.931),(.802,0,1.376),37)}


def coat(mat,tag,f):
    mat.use_nodes=True
    nt=mat.node_tree
    bsdf=nt.nodes["Principled BSDF"]
    if tag=="Glass":
        for k,v in (("Base Color",(.584,.679,.681,1)),("Transmission Weight",.96),("Roughness",.081),
                    ("IOR",1.38),("Alpha",.45)):
            bsdf.inputs[k].default_value=v
        return
    enamel=tag in ENAMEL
    colour,rough,metal=(f.pigment(tag),.492,.15) if enamel else PARTS[tag]
    bsdf.inputs["Metallic"].default_value=metal
    bsdf.inputs["Roughness"].default_value=rough
    def link(a,c):
        nt.links.new(a,c)
    def mix(a,c,fac,mode="MIX"):
        node=nt.nodes.new("ShaderNodeMixRGB")
        node.blend_type=mode
        for i,v in enumerate((fac,a,c)):
            if isinstance(v,(float,tuple)):
                node.inputs[i].default_value=v
            else:
                link(v,node.inputs[i])
        return node.outputs[0]
    coords=nt.nodes.new("ShaderNodeTexCoord")
    noise=nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=5.2
    noise.inputs["Detail"].default_value=7
    link(coords.outputs["Object"],noise.inputs[0])
    grain=noise.outputs["Fac"]
    shift=nt.nodes.new("ShaderNodeVectorMath")
    shift.operation="ADD"
    shift.inputs[1].default_value=(f.exposure*3.,.92*f.exposure,.29)
    link(coords.outputs["Object"],shift.inputs[0])
    tex=nt.nodes.new("ShaderNodeTexImage")
    tex.image=bpy.data.images.load(str(CC0/"Metal064/Metal064_2K-JPG_Color.jpg"),check_existing=True)
    tex.projection="BOX"
    tex.projection_blend=.16
    link(shift.outputs[0],tex.inputs[0])
    base=mix((*colour,1),grain,.561,"MULTIPLY")
    base=mix(base,tex.outputs[0],.41 if enamel else .172,"MULTIPLY")
    if enamel:
        ramp=nt.nodes.new("ShaderNodeValToRGB")
        link(grain,ramp.inputs[0])
        ramp.color_ramp.elements[0].position=.638-.031*f.exposure
        ramp.color_ramp.elements[1].position=.754
        base=mix(base,tex.outputs[0],ramp.outputs[0])
    bump=nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.002
    bump.inputs["Strength"].default_value=.328 if enamel else .23
    link(tex.outputs[0],bump.inputs["Height"])
    link(bump.outputs[0],bsdf.inputs["Normal"])
    link(base,bsdf.inputs["Base Color"])


def body(f):
    b=lib.MeshBuilder()
    build(b,0,f)
    ob=b.finish(f.key.split("/")[-1])
    layers=[m.name for m in ob.data.materials]
    lib.bevel(ob,.0045,skip_layers=[k for k in layers if k not in ENAMEL])
    for j,k in enumerate(layers):
        mat=bpy.data.materials.new(ob.name+" "+k)
        coat(mat,k,f)
        ob.data.materials[j]=mat
    return ob


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    lib.reset_scene(6)
    ground("Earth",-100,-100,100,100,.04)
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new("Overcast")
    sc.world.use_nodes=True
    nt=sc.world.node_tree
    hdr=nt.nodes.new("ShaderNodeTexEnvironment")
    hdr.image=bpy.data.images.load(str(SKY))
    nt.links.new(hdr.outputs[0],nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value=.77
    sun=bpy.data.objects.new("Sun",bpy.data.lights.new("Sun","SUN"))
    sun.rotation_euler=Vector((-.41,-.685,.574)).to_track_quat("Z","Y").to_euler()
    sun.data.energy=2.4
    sun.data.angle=.085
    sun.data.color=(1,.87,.697)
    bpy.context.collection.objects.link(sun)
    cam=bpy.data.objects.new("Study",bpy.data.cameras.new("Study"))
    bpy.context.collection.objects.link(cam)
    sc.camera=cam
    sc.render.engine="CYCLES"
    sc.cycles.device="CPU"
    sc.cycles.samples=14
    sc.cycles.use_denoising=True
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=2
    sc.render.resolution_x=1920
    sc.render.resolution_y=1080
    sc.render.image_settings.file_format="PNG"
    sc.view_settings.view_transform="AgX"
    sc.view_settings.look="AgX - Medium High Contrast"
    sc.view_settings.exposure=.21
    sc.render.resolution_percentage=100
    sc.cycles.transparent_max_bounces=12
    sc.cycles.transmission_bounces=8
    sc.cycles.max_bounces=10
    looks=[finish(k) for k in EXAMPLES]
    models=[body(f) for f in looks]
    original=[ob.data for ob in models]
    for ob,(x,y,a) in zip(models,POSITIONS):
        ob.location=(x,y,0)
        ob.rotation_euler.z=a
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Three.blend"),compress=True)
    report=dict(choices=list(map(asdict,looks)),poses=POSITIONS,views=EYES,
                source=digest(BUILD/"checked.json"),script=digest(Path(__file__)),pics={})
    for mode in ("Varied","Repeat"):
        for i,ob in enumerate(models):
            ob.data=original[i if mode=="Varied" else 0]
        for label,(eye,point,lens) in EYES.items():
            cam.location=eye
            cam.rotation_euler=(Vector(point)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
            cam.data.lens=lens
            path=OUT/(mode+label+".png")
            sc.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            report["pics"][path.name]=digest(path)
    (OUT/"row.json").write_text(json.dumps(report,indent=1))
    print("PASS three parked tractor examples")


if __name__=="__main__":
    main()
