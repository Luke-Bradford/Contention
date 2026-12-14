"""Re-render the saved unequal street. Override only object material slots."""
from pathlib import Path
from math import radians,sin,cos
import json,sys

import bpy,bmesh
from mathutils import Vector,Matrix
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from street_weather import OUT,STREET,read,digest,validate,row,CHANNELS
from street_lots import lots
from rose_terrace import linear_field
from street_fittings import settings


def tile_origin(mat,offset):
    # Only continuous plaster. Keep the brick courses, window charts and drainage registered.
    nt=mat.node_tree
    count=0
    for n in list(nt.nodes):
        if n.type!="TEX_IMAGE" or not n.image.name.startswith("Plaster"):continue
        if n.extension!="REPEAT":raise ValueError("Non-tileable plaster")
        edge,=n.inputs[0].links
        shift=nt.nodes.new("ShaderNodeVectorMath")
        shift.operation="ADD"
        shift.inputs[1].default_value=(*offset,0.)
        nt.links.new(edge.from_socket,shift.inputs[0])
        nt.links.new(shift.outputs[0],n.inputs[0])
        count+=1
    if count!=6:raise ValueError("Plaster map count")
    return count


def split_porch(mesh):
    # The letterbox, lid, slot and card are the only faces below this clear gap.
    parts=[]
    for box in (False,True):
        bm=bmesh.new()
        bm.from_mesh(mesh)
        if any(min(v.co.z for v in f.verts)<1.73<max(v.co.z for v in f.verts) for f in bm.faces):
            raise ValueError("Letterbox joined to the awning")
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if (f.calc_center_median().z<1.73)!=box],context="FACES")
        m=bpy.data.meshes.new("Letterbox" if box else "Bare awning")
        for mat in mesh.materials:m.materials.append(mat)
        bm.to_mesh(m)
        bm.free()
        m.update()
        if m.validate() or not m.polygons or "Finish" not in m.color_attributes:
            raise ValueError("Porch attributes")
        if box:
            lo,hi=(tuple(minmax(v.co[i] for v in m.vertices) for i in range(3)) for minmax in (min,max))
            np.testing.assert_allclose([lo,hi],[[-9.56631,-.40434,1.2075],[-9.33031,-.01434,1.638]],atol=.0001)
        parts.append(m)
    if sum(len(m.polygons) for m in parts)!=len(mesh.polygons):raise ValueError("Missing faces")
    return parts


def paint_box(mat,colour):
    # Retain the dark mouth and ivory name card. Give only the pressed body and lid a new glaze.
    if colour=="Red":return mat
    tint={"Blue":(.068,.132,.172),"Green":(.045,.103,.069)}[colour]
    mat=mat.copy()
    nt=mat.node_tree
    finish=next(n for n in nt.nodes if n.type=="VERTEX_COLOR").outputs[0]
    targets=[e.to_socket for e in finish.links]
    split=nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(finish,split.inputs[0])
    test=nt.nodes.new("ShaderNodeMath")
    test.operation="GREATER_THAN"
    nt.links.new(split.outputs[0],test.inputs[0])
    test.inputs[1].default_value=.15
    mix=nt.nodes.new("ShaderNodeMixRGB")
    nt.links.new(test.outputs[0],mix.inputs[0])
    nt.links.new(finish,mix.inputs[1])
    mix.inputs[2].default_value=(*tint,1.)
    if not targets:raise ValueError("No enamel")
    for target in targets:nt.links.new(mix.outputs[0],target)
    return mat


def post(lot,parts,fit):
    if lot.house.canopy!="Tin":return
    no=str(lot.no)
    porch=bpy.data.objects["Bank Mixed "+no+" awning"]
    if porch.data.name!="Shared_awning":raise ValueError(porch.name)
    porch.data=parts[0]
    if not fit:return
    item=porch.copy()
    group,=porch.users_collection
    group.objects.link(item)
    item.data=parts[1]
    item.name="Letterbox "+no
    item.matrix_world=porch.matrix_world@Matrix.Translation((0.,fit["y"],fit["z"]))
    zinc,=[s for s in item.material_slots if s.material.name.endswith(" Zinc")]
    zinc.link="OBJECT"
    zinc.material=paint_box(zinc.material,fit["colour"])
    # Thin painted numerals on the inset card, local X along the frontage and Y up.
    text=bpy.data.curves.new("No "+no,"FONT")
    text.body=no
    text.align_x=text.align_y="CENTER"
    text.size=.061
    ink=bpy.data.materials.new("Ink "+no)
    ink.diffuse_color=(.055,.047,.032,1.)
    text.materials.append(ink)
    sign=bpy.data.objects.new("Number "+no,text)
    group.objects.link(sign)
    sign.matrix_world=item.matrix_world@Matrix(((0,0,-1,-9.5325),(-1,0,0,-.20934),(0,1,0,1.457),(0,0,0,1)))


def replace_fields(data):
    checks={}
    parts=split_porch(bpy.data.meshes["Shared_awning"])
    for lot in row():
        fit=settings(lot)
        post(lot,parts,fit["box"])
        no=str(lot.no)
        src=data["houses"][no]["settings"]["source"]
        obj=bpy.data.objects["Bank Mixed "+no+" main"]
        geom=obj.data
        with np.load(OUT/(no+".npz")) as arrays:
            maps={name:linear_field("Address "+no+" "+name,arrays[name]) for name in CHANNELS}
        links={}
        for slot in obj.material_slots:
            mat=slot.material
            if not mat.node_tree:continue
            nodes=mat.node_tree.nodes
            feeds=[n for n in nodes if n.type=="TEX_IMAGE" and n.image.name.endswith(("_Rain","_Coat"))]
            if not feeds:continue
            if slot.link!="OBJECT":raise ValueError("Shared material binding")
            local=mat.copy()
            kind=mat.name.split()[-1]
            local.name="Limewash "+no+" "+kind
            for n in feeds:
                source,name=n.image.name.split("_")
                if source!=src or not n.outputs[0].is_linked:raise ValueError(n.image.name)
                local.node_tree.nodes[n.name].image=maps[name]
                links.setdefault(kind,[]).append(name)
            if kind=="Lime":count=tile_origin(local,fit["offset"])
            slot.material=local
        if obj.data!=geom:raise ValueError("Lost shared geometry")
        checks[no]=dict(mesh=geom.name,fit=fit,tiles=count,links={k:sorted(v) for k,v in links.items()},
                        images={k:im.name for k,im in maps.items()})
    return checks


def camera(key):
    if key in ("Row","Approach","Gate"):
        return read(STREET/(key+".json"))
    p,=[p for p in lots() if str(p.number)==key]
    # Stand in the same relation to each front door, irrespective of the house bearing.
    a=radians(p.angle)
    def local(x,y,z):
        return [round(p.door[0]+x*cos(a)-y*sin(a),6),round(p.door[1]+x*sin(a)+y*cos(a),6),z]
    return dict(eye=local(-3.56,1.93,1.395),target=local(0,1.91,1.108),lens=33.,seed=465,samples=12)


def capture(keys,draft,control):
    fields=OUT/"fields.json"
    data=read(fields)
    validate(data)
    bpy.ops.wm.open_mainfile(filepath=str(STREET/"Plots.blend"))
    links={} if control else replace_fields(data)
    sc=bpy.context.scene
    sc.cycles.device="CPU"
    sc.render.use_persistent_data=True
    sc.render.resolution_percentage=40 if draft else 100
    for key in keys:
        ref=camera(key)
        cam=sc.camera
        cam.location=ref["eye"]
        cam.rotation_euler=(Vector(ref["target"])-Vector(ref["eye"])).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=ref["lens"]
        sc.cycles.samples=2 if draft else ref["samples"]
        sc.cycles.seed=ref["seed"]
        name=key+("_shared" if control else "")+("_draft" if draft else "")
        path=OUT/(name+".png")
        sc.render.filepath=str(path)
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        rec=dict(eye=list(cam.location),target=ref["target"],lens=cam.data.lens,
                 samples=sc.cycles.samples,seed=sc.cycles.seed,frame=digest(path),
                 fields=digest(fields),script=digest(Path(__file__)),fittings=digest(HERE/"street_fittings.py"),links=links)
        path.with_suffix(".json").write_text(json.dumps(rec,indent=1))
        print("Street",name,flush=True)


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    capture([k for k in args if k not in ("draft","control")],"draft" in args,"control" in args)
