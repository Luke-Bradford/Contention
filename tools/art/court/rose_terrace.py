"""Shared-mesh street experiment in Cycles. Never writes to the master or the game."""
from pathlib import Path
import sys,json
from random import Random
from math import sin,cos,pi
import bpy,bmesh
from mathutils import Vector
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_row import OUT,BUILD,LOTS,plot,read,SURVEY,digest,indexed,seed
from rose_render import scene_setup,NAME,ground,SKY
from rose_edge import surround

# A short street built expressly for the comparison. The view looks into the gables.
OFFSETS=((1.21,-12.02,0),(0,0,0),(-.76,10.77,0))
VIEWS={
    "Lane":((-29.45,15.34,4.047),(.069,4.896,3.881),30),
    "Along":((-11.294,25.183,2.146),(.624,7.612,4.321),31),
    "Vine":((-8.469,-4.991,1.796),(1.33,-7.846,2.834),37),
    "Gable":((-9.372,7.528,1.896),(.244,4.151,2.612),38),
    "Tin":((-8.409,18.175,1.729),(-.596,14.857,2.714),38),
}
ATTACHMENTS={"hatch":"None/roof/0/light","box":"W/3/box/1","leaves":"W/3/shutters/4",
             "awning":"W/3/porch","screen":"N/2/shutters/5","high":"N/2/box/6","other":"N/2/box/7"}


def split(master,source):
    # The source face attribute survives the bevel. Identify local joinery without
    # approximating by bounds. A shutter and the wall behind can have the same centre.
    labels=source.labels
    def group(tag):
        if tag in ATTACHMENTS.values():
            return next(k for k,v in ATTACHMENTS.items() if v==tag)
        if "/box/" in tag or "/shutters/" in tag:
            return "unused"
        return "main"
    codes=[group(x) for x in labels]
    result={}
    for key in ("main",*ATTACHMENTS):
        bm=bmesh.new()
        bm.from_mesh(master.data)
        attr=bm.faces.layers.int["SourceFace"]
        bmesh.ops.delete(bm,geom=[p for p in bm.faces if codes[p[attr]]!=key],context="FACES")
        assert len(bm.faces)
        mesh=bpy.data.meshes.new("Shared_"+key)
        for mat in master.data.materials:
            mesh.materials.append(mat)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        if mesh.validate() or len(mesh.uv_layers)!=3 or "Finish" not in mesh.color_attributes:
            raise ValueError(key)
        result[key]=mesh
    master.hide_render=True
    master.hide_set(True)
    return result


def linear_field(name,data):
    h,w,_=data.shape
    rgba=np.ones((h,w,4),np.float32)
    rgba[:,:,:3]=data[::-1].astype(np.float32)/255.
    field=bpy.data.images.new(name,w,h,alpha=False,is_data=True)
    field.colorspace_settings.name="Non-Color"
    field.pixels.foreach_set(rgba.ravel())
    field.pack()
    return field


def finish(master,p):
    with np.load(OUT/(p.name+".npz")) as f:
        maps={key:linear_field(p.name+"_"+key,f[key]) for key in ("Rain","Coat")}
    result=[]
    for mat in master.data.materials:
        kind=mat.name
        copy=mat.copy()
        copy.name=p.name+" "+kind
        result.append(copy)
        nt=copy.node_tree
        nodes=nt.nodes
        link=nt.links.new
        for node in list(nodes):
            if node.type=="TEX_IMAGE" and node.image.name.split(".")[0] in maps:
                node.image=maps[node.image.name.split(".")[0]]
        def multiply(colour,tint):
            k=nodes.new("ShaderNodeMixRGB")
            k.blend_type="MULTIPLY"
            k.inputs[0].default_value=1.
            link(colour,k.inputs[1])
            k.inputs[2].default_value=(*tint,1)
            return k.outputs[0]
        if kind in ("Lime","Enamel","Clay"):
            # Tint the substrate before weathering, leaving exposed masonry alone.
            colour=next(n for n in nodes if n.type=="VERTEX_COLOR").outputs[0]
            recipients=[e.to_socket for e in colour.links]
            shade=multiply(colour,{"Lime":p.paint,"Clay":p.tile,"Enamel":p.wood}[kind])
            if kind=="Lime":
                # The ivory surrounds and the horizontal string courses are lime too.
                sep=nodes.new("ShaderNodeSeparateXYZ")
                link(colour,sep.inputs[0])
                bright=nodes.new("ShaderNodeMath")
                bright.operation="GREATER_THAN"
                bright.inputs[1].default_value=.53
                link(sep.outputs[1],bright.inputs[0])
                mix=nodes.new("ShaderNodeMixRGB")
                link(bright.outputs[0],mix.inputs[0])
                link(shade,mix.inputs[1])
                link(colour,mix.inputs[2])
                shade=mix.outputs[0]
            for output in recipients:
                link(shade,output)
        if kind=="Glass":
            chart=next(n for n in nodes if n.type=="UVMAP" and n.uv_map=="Opening")
            sep=next(iter(chart.outputs[0].links)).to_node
            recipients=[edge.to_socket for edge in sep.outputs[1].links]
            plus=nodes.new("ShaderNodeMath")
            plus.operation="ADD"
            plus.inputs[1].default_value=p.room_offset
            link(sep.outputs[1],plus.inputs[0])
            for slot in recipients:
                link(plus.outputs[0],slot)
        if kind in ("Enamel","Lime","Glass"):
            # Patchy fading, worn painted edges and dust under the eaves.
            geo=nodes.new("ShaderNodeNewGeometry")
            noise=nodes.new("ShaderNodeTexNoise")
            link(geo.outputs["Position"],noise.inputs[0])
            noise.inputs["Scale"].default_value=8.6 if kind=="Enamel" else 2.9
            noise.inputs["Roughness"].default_value=.76
            noise.inputs["Detail"].default_value=6.
            graded=nodes.new("ShaderNodeValToRGB")
            link(noise.outputs[0],graded.inputs[0])
            a,b=graded.color_ramp.elements
            a.position=.258
            a.color=(.231,.198,.152,1)
            b.position=.573
            bsdf=nodes.get("Principled BSDF")
            socket=bsdf.inputs["Base Color"]
            mix=nodes.new("ShaderNodeMixRGB")
            mix.blend_type="MULTIPLY"
            mix.inputs[0].default_value=.677 if kind=="Enamel" else .343
            link(socket.links[0].from_socket,mix.inputs[1])
            link(graded.outputs[0],mix.inputs[2])
            link(mix.outputs[0],socket)
    return result


def make_object(name,mesh,collection,position):
    obj=bpy.data.objects.new(name,mesh)
    obj.location=position
    collection.objects.link(obj)
    return obj


def kit(source,p):
    yield "main",Vector()
    for key,numbers,root in (("box",p.planters,50),("leaves",p.shutters,53)):
        a=source.panes[root]
        for no in numbers:
            b=source.panes[no]
            yield key,Vector((0,a["x"]-b["x"],b["sill"]-a["sill"]))
    if p.canopy=="Tin":
        yield "awning",Vector()
    if p.lights:
        yield "hatch",Vector((-.432 if p.lights==1 else 0,0,0))
    if p.canopy=="Gable":
        yield "high",Vector()
        yield "other",Vector()
    if p.canopy!="Open":
        yield "screen",Vector()


def detail(p,coll,offset):
    from home_mesh import Mesh,mul
    m=Mesh(None)
    def at(y,z,x):
        return (-x,y,z)
    wood=(.173,.123,.081)
    metal=(.114,.095,.076)
    if p.canopy=="Gable":
        for sign in (-1,1):
            y=3+.854*sign
            m.box(at(y,1.374,1.46),(.127,.137,2.35),"Fir",wood)
            m.box(at(y,.356,1.46),(.216,.203,.32),"Block",(.373,.351,.277))
            m.box(at(y,2.491,.832),(1.655,.161,.162),"Fir",wood)
            for x in (.164,1.46):
                m.beam(at(y,2.564,x),at(3.,3.136,x),.117,.128,"Fir",wood)
            m.beam(at(y,1.856,1.46),at(y,2.489,.906),.099,.11,"Fir",wood)
            m.beam(at(y,2.017,1.46),at(3+sign*.356,2.484,1.46),.081,.078,"Fir",wood)
            for j in range(8):
                u=.014+.207*j
                m.beam(at(3.,3.215,u+.096),at(3+sign*1.107,2.474,u+.096),.203,.083,
                       "Sheet",mul(metal,.972+.111*sin(3.63*j)))
                m.beam(at(3.,3.269,u),at(3+sign*1.107,2.528,u),.019,.033,"Sheet",metal)
            m.beam(at(3.-sign*.049,3.239,1.674),at(3+sign*1.107,2.462,1.674),.068,.152,"Fir",wood)
            for y1,z1 in ((y,2.431),(y,2.562),(y,2.678),(3+sign*.368,2.491)):
                m.tube(at(y1,z1,1.531),at(y1,z1,1.57),.015,"Sheet",(.025,.017,.011),10)
        m.tube(at(3.,3.28,.012),at(3.,3.28,1.701),.052,"Sheet",metal)
        m.prism([at(y,z,1.718) for y,z in ((2.874,3.193),(3,3.324),(3.126,3.193),(3,3.047))],
                (-.026,0,0),"Sheet",(.112,.107,.104))
        m.tube(at(3.,3.157,1.743),at(3.,3.157,1.759),.019,"Sheet",(.035,.03,.026),10)
        m.box(at(3,2.501,1.428),(.141,1.784,.148),"Fir",wood)
        m.box(at(3,.212,.932),(1.948,2.021,.063),"Block",(.246,.232,.195))
    if p.trained_vine:
        rng=Random(seed(p.address,"woodbine"))
        # Dormant climbing stems, fibre ties, wire and two courses of trained leaders.
        for z in (1.071,1.884,2.58,3.344,5.394):
            left,right=(4.02,5.867) if z<2.5 else (.664,7.047)
            for y in (left,right):
                m.tube(at(y,z,.01),at(y,z,.128),.014,"Sheet",metal)
            m.tube(at(left,z,.115),at(right,z,.115),.0037,"Sheet",metal,5)
        def vine(pt,end,r,n,fork):
            a=pt
            phase=rng.uniform(-pi,pi)
            strength=.072 if fork else .019
            for j in range(1,n+1):
                t=j/n
                b=tuple(x+(y-x)*t+strength*sin(pi*t)*(sin(14*t+phase+k)+.326*sin(27*t+k*3.1)
                        +rng.uniform(-.14,.14))*w for k,(x,y,w) in enumerate(zip(pt,end,(1.,.74,.333))))
                brown=mul((.133,.072,.032),rng.uniform(.565,1.27))
                m.tube(at(*a),at(*b),r*(1-.59*t),"Twigs",brown,6)
                if fork and rng.random()<.336:
                    length=rng.uniform(.052,.472)
                    tip=(b[0]+rng.uniform(-.441,.441),b[1]+length,b[2]+rng.uniform(-.056,.078))
                    vine(b,tip,r*.285,8,0)
                    for _ in range(rng.randrange(4)):
                        vine(tip,(tip[0]+rng.uniform(-.239,.253),tip[1]+rng.uniform(.054,.28),tip[2]),.0024,5,0)
                a=b
            return a
        for axis in (4.904,5.487):
            last=(axis,.194,.148)
            left=axis<5
            for z,e in zip((2.584,3.338,5.394),(.915,.342,2.088) if left else (7.308,7.619,7.121)):
                last=vine(last,(axis+rng.uniform(-.108,.082),z,.145),.086/z,round(7*(z-last[1]))+5,1)
                vine(last,(e,z+rng.uniform(-.079,.093),.182),.017,25,1)
        # A worn porch lamp and a wall box remain by the unroofed door.
        m.box(at(2.181,1.457,.087),(.173,.277,.314),"Sheet",(.162,.113,.057))
        m.box(at(2.181,1.588,.107),(.203,.308,.053),"Sheet",metal)
        m.box(at(3,2.414,.133),(.234,.081,.081),"Sheet",metal)
        m.tube(at(3,2.313,.218),at(3,2.449,.218),.067,"Block",(.72,.662,.534),12)
        m.tube(at(3,2.42,.218),at(3,2.454,.218),.108,"Sheet",metal,12)
    if not m.faces:
        return
    data=bpy.data.meshes.new(p.name+" fittings")
    data.from_pydata(m.points,[],[f[0] for f in m.faces])
    for name in m.slots:
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        nt=mat.node_tree
        pigment=nt.nodes.new("ShaderNodeVertexColor")
        pigment.layer_name="Tint"
        bsdf=nt.nodes.get("Principled BSDF")
        col=pigment.outputs[0]
        if name in ("Fir","Sheet","Block"):
            import build
            tex=nt.nodes.new("ShaderNodeTexImage")
            scan={"Fir":"Wood099","Sheet":"Metal064","Block":"Concrete042A"}[name]
            tex.image=bpy.data.images.load(str(build.CC0/scan/(scan+"_2K-JPG_Color.jpg")),check_existing=True)
            tex.projection="BOX"
            point=nt.nodes.new("ShaderNodeTexCoord")
            nt.links.new(point.outputs["Object"],tex.inputs[0])
            mix=nt.nodes.new("ShaderNodeMixRGB")
            mix.blend_type="MULTIPLY"
            mix.inputs[0].default_value=.84
            nt.links.new(col,mix.inputs[1])
            nt.links.new(tex.outputs[0],mix.inputs[2])
            col=mix.outputs[0]
            bump=nt.nodes.new("ShaderNodeBump")
            bump.inputs["Distance"].default_value=.007
            nt.links.new(tex.outputs[0],bump.inputs["Height"])
            nt.links.new(bump.outputs[0],bsdf.inputs["Normal"])
        nt.links.new(col,bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value=.86 if name!="Sheet" else .553
        bsdf.inputs["Metallic"].default_value=.45 if name=="Sheet" else 0
        data.materials.append(mat)
    colours=[]
    for face,record in zip(data.polygons,m.faces):
        face.material_index=record[1]
        colours.extend([(*record[2],1.)]*face.loop_total)
    data.color_attributes.new("Tint","FLOAT_COLOR","CORNER").data.foreach_set("color",np.array(colours,np.float32).ravel())
    if data.validate():
        raise ValueError("Fittings")
    obj=make_object(data.name,data,coll,offset)
    mod=obj.modifiers.new("Worn edges","BEVEL")
    mod.width=.005 if p.canopy=="Gable" else .001
    mod.segments=2
    mod.use_clamp_overlap=False
    mod.limit_method="ANGLE"
    mod.angle_limit=1.39


def main(args):
    data=read(OUT/"plots.json")
    if (data["recipe"]!=digest(HERE/"rose_row.py") or data["model"]!=digest(BUILD/"checked.json")
        or any(digest(OUT/(key+".npz"))!=v["maps"] for key,v in data["plots"].items())):
        raise ValueError("Rebake the individual plots")
    sc=scene_setup()
    master=bpy.data.objects[NAME]
    source=indexed(read(SURVEY/"walls.json"))
    shared=split(master,source)
    mats={p.name:finish(master,p) for p in map(plot,LOTS)}
    turf=[ob for ob in sc.objects if ob.name.startswith("Winter")]
    for j,(x,y,z) in enumerate(OFFSETS):
        if not y:
            continue
        ground("Paving",-22,y+2.123,.074+x,y+3.91,.217)
        ground("Earth",x-.34,y-.34,20.38+x,8.33+y,.203)
        for o in turf:
            if -.93<o.location.y<8.951 and -3.302<o.location.x<21:
                twin=o.copy()
                twin.location+=Vector((x,y,z))
                sc.collection.objects.link(twin)
    planting=surround(sc,turf)
    batches={}
    for key in ("Repeated","Mixed"):
        coll=bpy.data.collections.new(key)
        sc.collection.children.link(coll)
        for no,loc in zip(LOTS,OFFSETS):
            p=plot(no if key=="Mixed" else LOTS[-1])
            for label,shift in kit(source,p):
                ob=make_object(f"{no} {p.name} {label}",shared[label],coll,master.location+Vector(loc)+shift)
                for slot,material in zip(ob.material_slots,mats[p.name]):
                    slot.link="OBJECT"
                    slot.material=material
            detail(p,coll,Vector(loc))
        batches[key]=coll
    counts={}
    for key,c in batches.items():
        same=[o for o in c.objects if o.data==shared["main"]]
        if len(same)!=3 or len({o.material_slots[0].material.name for o in same})!=(3 if key=="Mixed" else 1):
            raise ValueError("Expected three instances with object overrides")
        counts[key]=[o.name for o in c.objects]
    sc.cycles.use_denoising=True
    sc.cycles.seed=413
    sc.render.use_persistent_data=True
    draft="draft" in args
    sc.render.resolution_percentage=50 if draft else 100
    sc.cycles.samples=5 if draft else 20
    if not draft:
        for key,c in batches.items():
            c.hide_render=c.hide_viewport=key!="Mixed"
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"MillLane.blend"),compress=True)
        report=dict(plots=digest(OUT/"plots.json"),scene=digest(OUT/"MillLane.blend"),objects=counts,
                    render=digest(Path(__file__)),sky=digest(SKY),studio=digest(HERE/"rose_render.py"),
                    offsets=OFFSETS,base=shared["main"].name,planting=planting,edge=digest(HERE/"rose_edge.py"))
        (OUT/"scene.json").write_text(json.dumps(report,indent=1))
    for arg in args:
        if arg=="draft":
            continue
        pose,batch=arg.split("_")
        for key,c in batches.items():
            c.hide_render=c.hide_viewport=key!=batch
        eye,target,f=VIEWS[pose]
        cam=sc.camera
        cam.location=eye
        cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=f
        bpy.context.view_layer.update()
        dest=OUT/(arg+("_draft" if draft else "")+".png")
        sc.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        if not draft:
            row=dict(eye=eye,target=target,focal=f,seed=sc.cycles.seed,samples=sc.cycles.samples,
                     kit=batch,scene=digest(OUT/"scene.json"),frame=digest(dest))
            dest.with_suffix(".json").write_text(json.dumps(row,indent=1))
        print("SAVED",dest,flush=True)


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:])
