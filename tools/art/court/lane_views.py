"""A facade-independent garden layer on the private Mill Lane set."""
from dataclasses import asdict
from pathlib import Path
import json,sys
import bpy
from mathutils import Vector
from random import Random
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from linden_views import scene,SHOTS,STUDIO,read,digest
from rose_row import LOTS,plot
from lane_garden import choose,build
from rose_render import ground
import build as materials

OUT=STUDIO.parent/"Gardens"
SCANS={"Brick":"Concrete034","Stone":"Concrete042A","Mortar":"Concrete042A","Oak":"Wood099","Clay":"Concrete034"}
SHOTS=dict(SHOTS,Gate=((-9.822,6.722,1.565),(-5.41,2.591,1.316),41),
           Rails=((-11.5,18.92,1.684),(-5.81,15.71,1.43),34))


def surface(key,hashes):
    mat=bpy.data.materials.new("Garden "+key)
    mat.use_nodes=True
    nt=mat.node_tree
    colour=nt.nodes.new("ShaderNodeVertexColor")
    colour.layer_name="Tint"
    bsdf=nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value=.854
    col=colour.outputs[0]
    if key in SCANS:
        scan=SCANS[key]
        path=materials.CC0/scan/(scan+"_2K-JPG_Color.jpg")
        hashes[str(path)]=digest(path)
        tex=nt.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(path),check_existing=True)
        tex.projection="BOX"
        tex.projection_blend=.14
        point=nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(point.outputs["Object"],tex.inputs[0])
        mix=nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type="MULTIPLY"
        mix.inputs[0].default_value=.779
        nt.links.new(col,mix.inputs[1])
        nt.links.new(tex.outputs[0],mix.inputs[2])
        col=mix.outputs[0]
        bump=nt.nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value=.008
        nt.links.new(tex.outputs[0],bump.inputs["Height"])
        nt.links.new(bump.outputs[0],bsdf.inputs["Normal"])
    if key in SCANS:
        # Water and soil stain lower courses. Vary the height of the stain in metres.
        separate=nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(point.outputs["Object"],separate.inputs[0])
        noise=nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value=3.72
        noise.inputs["Detail"].default_value=7
        noise.inputs["Roughness"].default_value=.811
        nt.links.new(point.outputs["Object"],noise.inputs[0])
        strength=nt.nodes.new("ShaderNodeMath")
        strength.operation="MULTIPLY_ADD"
        nt.links.new(noise.outputs[0],strength.inputs[0])
        strength.inputs[1].default_value=2.84
        strength.inputs[2].default_value=-.396
        stain=nt.nodes.new("ShaderNodeMath")
        stain.operation="MULTIPLY_ADD"
        nt.links.new(separate.outputs[2],stain.inputs[0])
        stain.inputs[1].default_value=-1.524
        nt.links.new(strength.outputs[0],stain.inputs[2])
        stain.use_clamp=True
        dark=nt.nodes.new("ShaderNodeMixRGB")
        dark.blend_type="MULTIPLY"
        nt.links.new(stain.outputs[0],dark.inputs[0])
        nt.links.new(col,dark.inputs[1])
        dark.inputs[2].default_value=(.224,.216,.117,1)
        col=dark.outputs[0]
    nt.links.new(col,bsdf.inputs["Base Color"])
    return mat


def lot(sc,materials,hashes,settings,start,y,limits):
    m=build(settings,start,y,limits)
    data=bpy.data.meshes.new(settings.address)
    data.from_pydata(m.points,[],[f[0] for f in m.faces])
    for name in m.slots:
        if name not in materials:
            materials[name]=surface(name,hashes)
        data.materials.append(materials[name])
    colours=[]
    for face,record in zip(data.polygons,m.faces):
        face.material_index=record[1]
        colours.extend([(*record[2],1.)]*face.loop_total)
    data.color_attributes.new("Tint","FLOAT_COLOR","CORNER").data.foreach_set("color",np.array(colours,np.float32).ravel())
    if data.validate():
        raise ValueError(settings.address)
    obj=bpy.data.objects.new(settings.address,data)
    sc.collection.objects.link(obj)
    mod=obj.modifiers.new("Worn edges","BEVEL")
    mod.width=.0054 if settings.boundary=="brick" else .0025
    mod.segments=2
    mod.use_clamp_overlap=False
    mod.limit_method="ANGLE"
    mod.angle_limit=1.428
    for ob in sc.objects:
        x0,y0,_=ob.location
        if ob.name.startswith("Winter.") and x0<start and abs(y0-y)<settings.width*.51:
            ob.hide_render=True
        if ob.name.startswith("Paving") and settings.paving!="setts":
            cy=sum(v.co.y for v in ob.data.vertices)/len(ob.data.vertices)
            if abs(cy-y)<1.1:
                ob.hide_render=True
    return dict(settings=asdict(settings),door=[start,y],limits=limits,parts=dict(m.tags))


def ruts(mat,shoulder):
    nt=mat.node_tree
    point=nt.nodes.new("ShaderNodeTexCoord")
    separate=nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(point.outputs["Object"],separate.inputs[0])
    def noise(scale):
        n=nt.nodes.new("ShaderNodeTexNoise")
        nt.links.new(point.outputs["Object"],n.inputs[0])
        n.inputs["Scale"].default_value=scale
        n.inputs["Detail"].default_value=7
        n.inputs["Roughness"].default_value=.824
        return n.outputs[0]
    def op(kind,a,b=0.,clamp=False):
        n=nt.nodes.new("ShaderNodeMath")
        n.operation=kind
        for i,k in enumerate((a,b)):
            if isinstance(k,float):
                n.inputs[i].default_value=k
            else:
                nt.links.new(k,n.inputs[i])
        n.use_clamp=clamp
        return n.outputs[0]
    asphalt=nt.nodes["Principled BSDF"].inputs["Base Color"]
    x=op("ADD",separate.outputs[0],11.937)
    jitter=op("MULTIPLY",op("SUBTRACT",noise(.226),.5),.96)
    dist=op("ABSOLUTE",op("ADD",x,jitter))
    track=op("ABSOLUTE",op("SUBTRACT",dist,.81))
    grit=op("MULTIPLY",op("SUBTRACT",noise(2.318),.5),2.724)
    wear=op("ADD",op("SUBTRACT",.77,op("MULTIPLY",track,2.21)),grit,True)
    edge=op("ADD",op("MULTIPLY",op("SUBTRACT",op("ABSOLUTE",x),1.826),1.46),grit,True)
    col=asphalt.links[0].from_socket
    for fac,colour in ((1.,(.26,.266,.276,1)),(wear,(.36,.343,.289,1)),(edge,(2.34,1.942,1.402,1))):
        mix=nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type="MULTIPLY"
        if isinstance(fac,float):
            mix.inputs[0].default_value=fac
        else:
            nt.links.new(fac,mix.inputs[0])
        nt.links.new(col,mix.inputs[1])
        mix.inputs[2].default_value=colour
        col=mix.outputs[0]
    nt.links.new(col,asphalt)
    for n in shoulder.node_tree.nodes:
        if n.type=="MIX_RGB" and n.blend_type=="MULTIPLY":
            n.inputs[2].default_value=(.221,.207,.194,1)


def lane(sc,rows):
    rng=Random(4218)
    # Short footpaths meet a narrow paved road across the frontage.
    walk=next(ob for ob in sc.objects if ob.name.startswith("Paving") and not ob.hide_render)
    for v in walk.data.vertices:
        if v.co.x<-9.485:
            v.co.x=-9.485
    uv=walk.data.uv_layers.active.data
    for k,loop in enumerate(walk.data.loops):
        x,y,_=walk.data.vertices[loop.vertex_index].co
        uv[k].uv=(x/2.7,y/2.7)
    walk.data.update()
    surfaces=[]
    for name,a,b,z in (("Earth",-14.842,-8.992,.206),("Road",-14.413,-9.46,.222)):
        before=set(sc.objects)
        ground(name,a,-29,b,29,z)
        obj,=set(sc.objects)-before
        surfaces.append(obj.data.materials[0])
    ruts(*reversed(surfaces))
    for ob in sc.objects:
        if ob.name.startswith("Winter") and -14.45<ob.location.x<-9.42:
            ob.hide_render=True
    tufts=list({o.data for o in sc.objects if o.name.startswith("Winter.")})
    tufts.sort(key=lambda m:m.name)
    def tuft(x,y,scale):
        obj=bpy.data.objects.new("Wall grass",rng.choice(tufts))
        obj.location=(x,y,.199)
        obj.rotation_euler.z=rng.random()*6.283
        obj.scale=(scale+.17,scale+.17,scale)
        sc.collection.objects.link(obj)
    for _ in range(1350):
        x,y=-14.445-rng.expovariate(1.34),rng.uniform(-17,24)
        tuft(x,y,rng.uniform(.108,.94))
    for row in rows:
        a,b=row["limits"]
        x,y=row["door"]
        g=row["settings"]
        for _ in range(390):
            s=rng.uniform(.196,.766)*(.61+.38*rng.random())
            p=x-g["setback"]
            u,v=rng.uniform(-9.424,x-.36),rng.uniform(a,b)
            shift=rng.choice((-1,1))
            if rng.random()<.45:
                u=p+shift*(.13+min(1.162,rng.expovariate(4)))
            elif rng.random()<.71:
                v=y+shift*(.514*g["width"]+rng.expovariate(6))
            else:
                u=-9.47+rng.expovariate(5)
            if abs(v-y)<g["width"]*.48 or u<-9.529:
                continue
            tuft(u,v,s)


def render(args):
    OUT.mkdir(exist_ok=True,parents=True)
    sc,house,door=scene()
    hashes={str(HERE/f):digest(HERE/f) for f in ("lane_views.py","lane_garden.py","home_mesh.py","variation.py","linden_views.py")}
    mats={}
    sites=[(1.21,-9.004,(-13.036,-2.491)),(door.x,door.y,(-1.78,9.18)),(-.76,13.786,(9.577,19.663))]
    result=[lot(sc,mats,hashes,choose(plot(k).address),*place) for k,place in zip(LOTS,sites,strict=True)]
    lane(sc,result)
    bpy.context.view_layer.update()
    draft="draft" in args
    sc.render.resolution_percentage=50 if draft else 100
    sc.cycles.samples=5 if draft else 20
    sc.render.use_persistent_data=True
    if not draft:
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Gardens.blend"),compress=True)
        record=dict(lots=result,house=digest(STUDIO/"Lane.json"),sources=hashes,scene=digest(OUT/"Gardens.blend"))
        (OUT/"layout.json").write_text(json.dumps(record,indent=1))
    for k in args:
        if k=="draft":
            continue
        eye,target,f=SHOTS[k]
        cam=sc.camera
        cam.location=eye
        cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=f
        bpy.context.view_layer.update()
        dest=OUT/(k+("_draft" if draft else "")+".png")
        sc.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        if not draft:
            row=dict(eye=eye,target=target,focal=f,seed=sc.cycles.seed,samples=sc.cycles.samples,
                     layout=digest(OUT/"layout.json"),frame=digest(dest))
            dest.with_suffix(".json").write_text(json.dumps(row,indent=1))
        print("SAVED",k,flush=True)


if __name__=="__main__":
    render(sys.argv[sys.argv.index("--")+1:])
