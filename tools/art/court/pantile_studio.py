"""Render three barns at fixed positions in Blender. Same ground, sun, sky and camera."""
from pathlib import Path
import sys,json
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pantile_project import WORK,BUILD,read,digest
from rose_render import SKY,ground
from build import CC0,make_material
from field_mesh import lib

ROW=WORK/"Row"


def surface(name,colour,rough=.76,metal=0.):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    p=mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*colour,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metal
    return mat


def clay(lot,mesh):
    mat=surface("Fired clay "+str(lot),(.2,.1,.03))
    graph=mat.node_tree
    make=graph.nodes.new
    link=graph.links.new
    p=graph.nodes["Principled BSDF"]
    col=make("ShaderNodeVertexColor")
    col.layer_name=mesh.color_attributes[0].name
    def texture(path,j):
        uv=make("ShaderNodeUVMap")
        uv.uv_map=mesh.uv_layers[j].name
        t=make("ShaderNodeTexImage")
        t.image=bpy.data.images.load(str(path),check_existing=True)
        t.image.colorspace_settings.name="Non-Color"
        link(uv.outputs[0],t.inputs[0])
        return t.outputs[0]
    mask=texture(BUILD/("ClayWear.png" if lot==0 else f"ClayWear_{lot}.png"),0)
    channels=make("ShaderNodeSeparateColor")
    link(mask,channels.inputs[0])
    def mix(a,b,k,op="MIX"):
        node=make("ShaderNodeMixRGB")
        node.blend_type=op
        for i,v in enumerate((k,a,b)):
            if isinstance(v,tuple):
                node.inputs[i].default_value=(*v,1)
            else:
                link(v,node.inputs[i])
        return node.outputs[0]
    base=mix(col.outputs[0],(.374,.339,.331),channels.outputs[0],"MULTIPLY")
    base=mix(base,(.038,.053,.022),channels.outputs[1])
    base=mix(base,(.241,.227,.127),channels.outputs[2])
    link(base,p.inputs["Base Color"])
    normal=make("ShaderNodeNormalMap")
    normal.uv_map=mesh.uv_layers[1].name
    normal.inputs["Strength"].default_value=.48
    link(texture(CC0/"Concrete034/Concrete034_2K-JPG_NormalGL.jpg",1),normal.inputs["Color"])
    link(normal.outputs[0],p.inputs["Normal"])
    return mat


def planks(lot,mesh):
    mat=surface("Silvered boards "+str(lot),(.2,.1,.03),.812)
    graph=mat.node_tree
    make,link=graph.nodes.new,graph.links.new
    shader=graph.nodes["Principled BSDF"]
    xy=make("ShaderNodeSeparateXYZ")
    uv=make("ShaderNodeUVMap")
    uv.uv_map=mesh.uv_layers[0].name
    link(uv.outputs[0],xy.inputs[0])
    def wire(x,to):
        if isinstance(x,(float,int,tuple)):
            to.default_value=x
        else:
            link(x,to)
    def op(k,x,y=0.):
        m=make("ShaderNodeMath")
        m.operation=k
        wire(x,m.inputs[0])
        wire(y,m.inputs[1])
        return m.outputs[0]
    along=op("MULTIPLY",xy.outputs[0],8.)
    board=op("FLOOR",along)
    offset=op("ADD",board,lot*19.73)
    rnd=make("ShaderNodeTexWhiteNoise")
    rnd.noise_dimensions="1D"
    link(offset,rnd.inputs["W"])
    fac=rnd.outputs["Value"]
    chart=make("ShaderNodeCombineXYZ")
    link(op("ADD",op("MULTIPLY",xy.outputs[1],.596),fac),chart.inputs[0])
    link(op("ADD",xy.outputs[0],op("MULTIPLY",fac,.58)),chart.inputs[1])
    raw=make("ShaderNodeTexImage")
    raw.image=bpy.data.images.load(str(CC0/"Wood098/Wood098_2K-JPG_Color.jpg"),check_existing=True)
    link(chart.outputs[0],raw.inputs[0])
    shade=op("ADD",.422,op("MULTIPLY",.71,fac))
    seam=op("MINIMUM",op("MULTIPLY",op("FRACT",along),13.),1.)
    shadow=op("MULTIPLY",shade,op("ADD",.247,op("MULTIPLY",seam,.753)))
    hue={0:(1.01,.86,.76),6:(.592,.613,.631),2:(1.012,.723,.493)}[lot]
    def tint(val,t):
        m=make("ShaderNodeMixRGB")
        m.blend_type="MULTIPLY"
        m.inputs[0].default_value=1.
        wire(val,m.inputs[1])
        wire(t,m.inputs[2])
        return m.outputs[0]
    link(tint(tint(raw.outputs[0],shadow),(*hue,1)),shader.inputs["Base Color"])
    return mat


def earth():
    ground("Earth",-100,-100,100,100,.022)
    nt=bpy.data.materials["Earth"].node_tree
    make,link=nt.nodes.new,nt.links.new
    shader=nt.nodes["Principled BSDF"]
    original=shader.inputs["Base Color"].links[0].from_socket
    pos=make("ShaderNodeNewGeometry").outputs["Position"]
    patches=make("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value=.125
    patches.inputs["Detail"].default_value=8.
    patches.inputs["Roughness"].default_value=.729
    link(pos,patches.inputs["Vector"])
    ramp=make("ShaderNodeValToRGB")
    dark,pale=ramp.color_ramp.elements
    dark.position=.288
    dark.color=(.027,.024,.02,1.)
    pale.position=.701
    pale.color=(.179,.154,.114,1.)
    lichen=ramp.color_ramp.elements.new(.382)
    lichen.color=(.051,.056,.033,1.)
    link(patches.outputs[0],ramp.inputs[0])
    grains=make("ShaderNodeMixRGB")
    grains.blend_type="MULTIPLY"
    grains.inputs[0].default_value=.617
    link(ramp.outputs[0],grains.inputs[1])
    link(original,grains.inputs[2])
    link(grains.outputs[0],shader.inputs["Base Color"])


def barn(row,materials):
    lot=row["lot"]
    file=ROW/f"Lot{lot}.glb" if lot else BUILD/"Laid0.glb"
    bpy.ops.import_scene.gltf(filepath=str(file))
    ob,=[o for o in bpy.context.selected_objects if o.type=="MESH"]
    ob.name="Farm "+str(lot)
    slots=ob.data.materials
    names=[m.name.split(".")[0] for m in slots]
    if len(slots)!=8 or "ClayTile" not in names or len(ob.data.polygons)!=185714:
        raise ValueError(("Check intact structure",names,len(ob.data.polygons)))
    materials=dict(materials,TimberBoard=planks(lot,ob.data))
    for i,k in enumerate(names):
        slots[i]=clay(lot,ob.data) if k=="ClayTile" else materials[k]
    ob.location.y=row["y"]
    return ob


def cowl(x,y,large,materials):
    """Slatted wooden ventilator on stepped flashing with a cap and folded eaves."""
    dark,wood,zinc=materials
    parts=[]
    def panel(dx,dy,z,a,b,c,mat,angle=0.,axis=0):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x+dx,y+dy,z))
        part=bpy.context.object
        part.dimensions=(a,b,c)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        part.rotation_euler[axis]=angle
        part.data.materials.append(mat)
        m=part.modifiers.new("Fold","BEVEL")
        m.width=.007
        m.segments=2
        parts.append(part)
    w=.87 if large else .52
    d=.628 if large else .433
    n=9 if large else 6
    top=10.15+n*.122
    frame=wood if large else zinc
    panel(0,0,9.8,2*w,2*d,.72,frame)
    panel(0,0,(10.1+top)*.5,2*w-.065,2*d-.072,top-10.1,dark)
    for side in (-1,1):
        panel(0,side*(d+.047),9.78-.424*d,2*w+.156,.382,.034,zinc,-side*.677)
        for sign in (-1,1):
            panel(side*(w-.037),sign*(d-.037),(9.71+top)*.5,.106,.106,top-9.71,frame)
        for j in range(n):
            z=10.16+j*.122
            panel(0,side*d,z,2*w-.121,.06,.11,frame,side*.55)
            panel(side*w,0,z,.06,2*d-.12,.11,frame,-side*.55,1)
        length=d+.158
        panel(0,side*length*.5,top+.148,2*w+.336,1.046*length,.063,zinc,-side*.298)
        panel(0,side*length,top+.115-.152*length,2*w+.314,.041,.119,frame)
    panel(0,0,top+.176+.152*length,2*w+.365,.123,.062,zinc)
    return parts


def main():
    lib.reset_scene(5)
    config=read(ROW/"lots.json")
    for path,sha in config["files"].items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    earth()
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new("Farm")
    sc.world.use_nodes=True
    nt=sc.world.node_tree
    hdr=nt.nodes.new("ShaderNodeTexEnvironment")
    hdr.image=bpy.data.images.load(str(SKY))
    nt.links.new(hdr.outputs[0],nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value=.65
    def obj(k,data):
        o=bpy.data.objects.new(k,data)
        sc.collection.objects.link(o)
        return o
    sun=obj("Sun",bpy.data.lights.new("Sun","SUN"))
    sun.rotation_euler=Vector((.581,.767,.654)).to_track_quat("Z","Y").to_euler()
    sun.data.energy=3.24
    sun.data.angle=.058
    sun.data.color=(1.,.875,.731)
    cam=obj("Study",bpy.data.cameras.new("Study"))
    sc.camera=cam
    sc.render.engine="CYCLES"
    sc.cycles.device="CPU"
    sc.cycles.samples=15
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=4
    sc.render.resolution_x=1920
    sc.render.resolution_y=1080
    sc.render.image_settings.file_format="PNG"
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform="AgX"
    sc.view_settings.look="AgX - Medium High Contrast"
    sc.view_settings.exposure=.26
    mats={k:surface(k,t) for k,t in dict(LimeRender=(.391,.334,.246),TimberBoard=(.162,.096,.052),
           FiredBrick=(.224,.078,.04),CastMineral=(.212,.195,.159),PaintedJoinery=(.483,.429,.328),
           ProfileSheet=(.174,.162,.159),OpaqueGlazing=(.015,.023,.031)).items()}
    mats.update(FiredBrick=make_material("Brick"),CastMineral=make_material("Stone"))
    attachments=(surface("Shade",(.016,.011,.009)),surface("Weathered",(.145,.087,.056)),
                 surface("Zinc",(.216,.242,.247),.493,.527))
    models=[barn(row,mats) for row in config["rows"]]
    original=[m.data for m in models]
    extra=[]
    for row in config["rows"]:
        for x in row["vents"]:
            extra.extend(cowl(x,row["y"],row["lot"]==2,attachments))
    report=dict(script=digest(Path(__file__)),lots=digest(ROW/"lots.json"),pics={})
    for mode in ("Repeat","Address"):
        for i,ob in enumerate(models):
            ob.data=original[i if mode=="Address" else 0]
        for ob in extra:
            ob.hide_render=mode=="Repeat"
        for label,(eye,target,lens) in config["cameras"].items():
            cam.location=eye
            cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
            cam.data.type="ORTHO" if label=="Row" else "PERSP"
            cam.data.ortho_scale=lens
            cam.data.lens=lens
            path=ROW/(mode+label+".png")
            sc.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            report["pics"][path.name]=digest(path)
    (ROW/"studio.json").write_text(json.dumps(report,indent=1))
    print("PASS three barn roofs")


if __name__=="__main__":
    main()
