"""CPU-only inspection of the checked Blender asset under a village sky. No game frames."""
from pathlib import Path
import sys
import json
from random import Random
from math import sin,cos,tau
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import build
from rose_project import WORK,BUILD,NAME,FIELD,read,digest
from rose_house import LAYERS,BASE
OUT=WORK/"Studio"
SKY=Path("D:/Contention/tools/cc0/polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr")
SHOTS={
    "Lane":((-16.27,20.13,2.52),(6.61,4.881,4.412),39),
    "Door":((-8.12,4.651,1.91),(.226,3.434,1.965),39),
    "Roof":((-15.711,21.719,16.723),(8.285,4.59,3.039),36),
    "Sills":((.889,15.773,3.519),(5.173,8.,3.593),40),
    "Wing":((29.531,-13.14,2.278),(11.544,4.731,3.849),36),
}


def coat(key,mat):
    tex,span,rough,metal=LAYERS[key]
    mat.use_nodes=True
    nt=mat.node_tree
    node=nt.nodes.new
    link=nt.links.new
    bsdf=nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value=metal
    bsdf.inputs["Roughness"].default_value=rough
    def feed(x,s):
        if isinstance(x,(int,float,tuple)):
            s.default_value=x
        else:
            link(x,s)
    def op(kind,x,y):
        n=node("ShaderNodeMath")
        n.operation=kind
        feed(x,n.inputs[0])
        feed(y,n.inputs[1])
        return n.outputs[0]
    def mix(a,b,k=1.,mode="MIX"):
        n=node("ShaderNodeMixRGB")
        n.blend_type=mode
        for j,x in enumerate((k,a,b)):
            feed(x,n.inputs[j])
        return n.outputs[0]
    def chart(name):
        n=node("ShaderNodeUVMap")
        n.uv_map=name
        return n.outputs[0]
    def xyz(vec):
        n=node("ShaderNodeSeparateXYZ")
        link(vec,n.inputs[0])
        return n.outputs
    def sample(path,uv,data):
        t=node("ShaderNodeTexImage")
        t.image=bpy.data.images.load(str(path),check_existing=True)
        if data:
            t.image.colorspace_settings.name="Non-Color"
        link(uv,t.inputs[0])
        return t.outputs[0]
    def scan(name,kind="Color",uv=None):
        return sample(build.CC0/name/f"{name}_2K-JPG_{kind}.jpg",uv if uv is not None else chart("Metres"),kind!="Color")
    f=node("ShaderNodeVertexColor")
    f.layer_name="Finish"
    colour=f.outputs["Color"]
    if tex:
        normal=node("ShaderNodeNormalMap")
        normal.inputs["Strength"].default_value=.66
        relief=scan(tex,"NormalGL")
        raw=scan(tex)
        if key=="Lime":
            # Two plaster scales share an irregular, address-specific binder field.
            # Breaking up the relief is as important as changing the pigment.
            fader=xyz(sample(BUILD/"Coat.png",chart("Ageing"),True))[0]
            frac=op("MINIMUM",op("ADD",.27,op("MULTIPLY",1.91,fader)),.93)
            other=node("ShaderNodeVectorMath")
            other.operation="SCALE"
            link(chart("Ageing"),other.inputs[0])
            other.inputs["Scale"].default_value=17.23
            raw=mix(raw,scan("Plaster002",uv=other.outputs[0]),frac)
            relief=mix(relief,scan("Plaster002","NormalGL",other.outputs[0]),frac)
            normal.inputs["Strength"].default_value=.41
        link(relief,normal.inputs["Color"])
        link(normal.outputs[0],bsdf.inputs["Normal"])
        tooth=op("MULTIPLY",scan(tex,"Roughness"),rough)
        if key in ("Clay","Lime","Mineral","Brick","Oak"):
            tooth=op("ADD",.564,op("MULTIPLY",.408,tooth))
        link(tooth,bsdf.inputs["Roughness"])
        colour=mix(colour,raw,.86 if key in ("Brick","Lime","Oak") else .572,"MULTIPLY")
    if key in ("Lime","Mineral","Enamel"):
        r,g,_=xyz(sample(BUILD/"Rain.png",chart("Ageing"),True))
        if key=="Lime":
            fade,loss,core=xyz(sample(BUILD/"Coat.png",chart("Ageing"),True))
            colour=mix(colour,scan("Plaster002"),op("MULTIPLY",fade,.38))
            colour=mix(colour,scan("Concrete042A"),loss)
            uv=node("ShaderNodeVectorMath")
            uv.operation="SCALE"
            link(chart("Ageing"),uv.inputs[0])
            uv.inputs["Scale"].default_value=29.
            brick=mix(scan("Bricks105",uv=uv.outputs[0]),(.672,.411,.283,1),1.,"MULTIPLY")
            colour=mix(colour,brick,core)
        colour=mix(colour,(.04,.032,.019,1),op("MULTIPLY",r,.694))
        colour=mix(colour,(.041,.048,.024,1),op("MULTIPLY",g,.731))
    if key=="Glass":
        u,v,_=xyz(chart("Metres"))
        _,seed,_=xyz(chart("Opening"))
        def draw(n):
            return op("MODULO",op("MULTIPLY",seed,n),1.)
        def plus(a,b):
            return op("ADD",a,b)
        def scale(a,b):
            return op("MULTIPLY",a,b)
        drape=plus(op("LESS_THAN",u,plus(.036,scale(draw(13),.315))),
                   op("GREATER_THAN",u,plus(.94,scale(draw(23),-.453))))
        drawcord=scale(op("GREATER_THAN",v,plus(.282,scale(draw(9),.594))),op("GREATER_THAN",draw(5),.711))
        folds=plus(.747,scale(op("COSINE",scale(u,79.),0.),.211))
        shade=mix((.187,.159,.138,1),(.079,.092,.089,1),draw(31))
        colour=mix(colour,shade,scale(folds,scale(drape,op("GREATER_THAN",draw(17),.208))))
        colour=mix(colour,(.167,.147,.123,1),drawcord)
        link(f.outputs["Alpha"],bsdf.inputs["Roughness"])
    link(colour,bsdf.inputs["Base Color"])


def ground(mat,x0,y0,x1,y1,z):
    mesh=bpy.data.meshes.new(mat)
    coords=[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]
    mesh.from_pydata(coords,[],[[0,1,2,3]])
    material=build.make_material(mat)
    node=material.node_tree.nodes["Principled BSDF"]
    for old in tuple(node.inputs["Roughness"].links):
        material.node_tree.links.remove(old)
    node.inputs["Roughness"].default_value=.834
    mesh.materials.append(material)
    span=build.block.SURFACES[mat][1]
    uv=mesh.uv_layers.new()
    for i,(x,y,_) in enumerate(coords):
        uv.data[i].uv=(x/span,y/span)
    bpy.context.collection.objects.link(bpy.data.objects.new(mat,mesh))


def verge():
    # The original village grasses are instances in this lighting study.
    # They are never attached to the house or added to the game data.
    rng=Random(4651)
    turf=[]
    for i in range(3):
        name=f"SM_grass_{i}"
        with bpy.data.libraries.load(str(FIELD/"Build"/(name+".blend")),link=False) as (_,dst):
            dst.objects=[name]
        obj=dst.objects[0]
        mat=obj.data.materials[0]
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value=[(.139,.123,.061,1),(.226,.147,.057,1),(.198,.226,.11,1)][i]
        bsdf.inputs["Roughness"].default_value=.87
        turf.append(obj.data)
    for j in range(3240):
        if j<1350:
            side=rng.randrange(3)
            gap=.085+1.14*rng.random()**2
            x,y=[(-gap,rng.uniform(0,8)),(rng.uniform(0,20),8+gap),(rng.uniform(0,20),-gap)][side]
        else:
            x,y=rng.uniform(-9,24),rng.uniform(-4,16)
        if (0<=x<=20 and 0<=y<=8) or (x<0 and 2.031<y<4.016):
            continue
        h=rng.uniform(.17,.974)*(.687+.276*cos(x*2+y*1.76)+.095*sin(4*y))
        obj=bpy.data.objects.new("Winter",rng.choice(turf))
        obj.location=(x,y,.201)
        obj.rotation_euler.z=rng.random()*tau
        obj.scale=(h+.181,h+.181,h)
        bpy.context.collection.objects.link(obj)


def scene_setup():
    bpy.ops.wm.open_mainfile(filepath=str(BUILD/(NAME+".blend")))
    obj=bpy.data.objects[NAME]
    meta=read(BUILD/(NAME+".json"))
    obj.location=(*[x-y for x,y in zip(meta["centroid_map_m"],BASE)],0)
    for mat in obj.data.materials:
        coat(mat.name,mat)
    ground("Grass",-187,-207,197,193,.2)
    ground("Earth",-.34,-.34,20.38,8.33,.203)
    ground("Paving",-22,2.123,.074,3.91,.217)
    verge()
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new("Overcast")
    sc.world.use_nodes=True
    nt=sc.world.node_tree
    hdr=nt.nodes.new("ShaderNodeTexEnvironment")
    hdr.image=bpy.data.images.load(str(SKY))
    nt.links.new(hdr.outputs[0],nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value=.77
    sun=bpy.data.objects.new("Sun",bpy.data.lights.new("Sun","SUN"))
    sun.rotation_euler=Vector((-.64,.341,.529)).to_track_quat("Z","Y").to_euler()
    sun.data.energy=2.4
    sun.data.angle=.085
    sun.data.color=(1,.87,.697)
    bpy.context.collection.objects.link(sun)
    cam=bpy.data.objects.new("Study",bpy.data.cameras.new("Study"))
    bpy.context.collection.objects.link(cam)
    sc.camera=cam
    sc.render.engine="CYCLES"
    sc.cycles.device="CPU"
    sc.cycles.samples=16
    sc.cycles.max_bounces=4
    sc.cycles.use_denoising=True
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=2
    sc.render.resolution_x=1920
    sc.render.resolution_y=1080
    sc.render.image_settings.file_format="PNG"
    sc.view_settings.view_transform="AgX"
    sc.view_settings.look="AgX - Medium High Contrast"
    sc.view_settings.exposure=.21
    return sc


def main(args):
    OUT.mkdir(exist_ok=True,parents=True)
    for path,sha in read(BUILD/"checked.json").items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    s=scene_setup()
    draft="draft" in args
    s.render.resolution_percentage=50 if draft else 100
    if draft:
        s.cycles.samples=5
    cam=s.camera
    for key in args:
        if key=="draft":
            continue
        eye,centre,lens=SHOTS[key]
        cam.location=eye
        cam.rotation_euler=(Vector(centre)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=lens
        out=OUT/(key+("_draft" if draft else "")+".png")
        s.render.filepath=str(out)
        bpy.ops.render.render(write_still=True)
        if not draft:
            meta=dict(eye=eye,centre=centre,lens=lens,frame=digest(out),sky=digest(SKY),
                      model=digest(BUILD/"checked.json"),studio=digest(Path(__file__)),samples=s.cycles.samples)
            out.with_suffix(".json").write_text(json.dumps(meta,indent=1))
        print("RENDER",out,flush=True)


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:])
