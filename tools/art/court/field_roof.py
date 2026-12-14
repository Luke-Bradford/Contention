"""Fit two roof treatments to one verified Battle house without moving the eaves."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import lib,OUT,pack,export
from roof_kit import CENTRE,SELECTION,additions,covering
from export_village import combine,prepare,variants,fixtures,load,FRONTS,ID


def clay(key):
    vertices=[]
    faces=[]
    colour=[]
    uv=[]
    for points,tint in covering(key):
        faces.append(tuple(range(len(vertices),len(vertices)+4)))
        for x,y,z in points:
            vertices.append((x-CENTRE[0],y-CENTRE[1],z))
            colour.extend((*tint,1.))
            uv.extend(((x-CENTRE[0])/1.7,z/1.36))
    mesh=bpy.data.meshes.new("Pantile")
    mesh.from_pydata(vertices,[],faces)
    if mesh.validate():
        raise ValueError(key)
    mesh.uv_layers.new(name="Metres").data.foreach_set("uv",uv)
    for name in ("Ageing","Opening"):
        mesh.uv_layers.new(name=name,do_init=False)
    mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set("color",colour)
    mesh.materials.append(bpy.data.materials.new("Pantile"))
    obj=bpy.data.objects.new("Pantile",mesh)
    bpy.context.collection.objects.link(obj)
    return obj,len(faces)//8


def compact_uv(mesh):
    # Translate whole polygons by integer repeats in UE UV space. This keeps the
    # exact sampled phase while preserving millimetre bevels in half precision.
    layer=mesh.uv_layers[0].data
    coords=np.empty(len(mesh.loops)*2,np.float32)
    layer.foreach_get("uv",coords)
    uv=coords.reshape(-1,2)
    uv[:,1]=1-uv[:,1]
    starts=np.empty(len(mesh.polygons),np.int32)
    mesh.polygons.foreach_get("loop_start",starts)
    counts=np.diff(np.r_[starts,len(uv)])
    centres=np.add.reduceat(uv.astype(np.float64),starts,axis=0)/counts[:,None]
    uv-=np.repeat(np.rint(centres),counts,axis=0)
    uv[:,1]=1-uv[:,1]
    layer.foreach_set("uv",coords)


def fit(key,front,body,record):
    house,info=prepare("Intact",body,record,"LINEAR")
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.render.threads_mode,scene.render.threads="FIXED",12
    b=lib.MeshBuilder()
    additions(b,key)
    b.move(0,Matrix.Translation((-CENTRE[0],-CENTRE[1],0)))
    cap=pack(b,"Cap"+key,768)
    cap.data.uv_layers[1].name="Ageing"
    cap.data.uv_layers.new(name="Opening",do_init=False)
    for m in cap.data.materials:
        m.name="Cap"+m.name
    pans,n=clay(key)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (house,cap,pans):
        obj.select_set(True)
    bpy.context.view_layer.objects.active=house
    bpy.ops.object.join()
    bpy.context.view_layer.update()
    mesh=house.data
    assert [u.name for u in mesh.uv_layers]==["Metres","Ageing","Opening"]
    assert mesh.color_attributes["Finish"].domain=="CORNER"
    order=info["slots"]+sorted(m.name for m in mesh.materials if m.name.startswith("Cap"))+["Pantile"]
    assert len(order)==len(set(order))==len(mesh.materials)
    indices=[order.index(mesh.materials[p.material_index].name) for p in mesh.polygons]
    assert len(set(indices))==len(order)
    mesh.materials.clear()
    for name in order:
        mesh.materials.append(bpy.data.materials[name])
    mesh.polygons.foreach_set("material_index",indices)
    compact_uv(mesh)
    np.testing.assert_allclose([list(house.bound_box[i]) for i in (0,6)],info["bounds"],atol=.001)
    spec=export(house,key,dict(building_id=ID,variant=front,mask="Cap"+key+".png",tiles=n,
                 openings=info["openings"],source_sha256=info["source_sha256"],
                 centroid_map_m=record["centroid_map_m"],polygon_map_m=record["footprint_map_m"]))
    spec["name"]="SM_"+ID
    (OUT/(key+".json")).write_text(json.dumps(spec,indent=1))
    return spec


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    base,parts,record=variants()
    building,_,_=load()
    np.testing.assert_allclose(record["centroid_map_m"],CENTRE,atol=.00002)
    shell=combine(parts["Shell"],parts["Pier"],parts["Casement"])
    count=len(shell.faces)
    shell.faces[:]=[f for f in shell.faces if not f.part.endswith("/plain_tiles")]
    assert count-len(shell.faces)==10080,(count,len(shell.faces))
    reports=[]
    for key,front in SELECTION.items():
        decor=fixtures(base,building.ranges[0].walls[2],FRONTS[front])
        reports.append(fit(key,front,combine(shell,decor),record))
    assert reports[0]["slots"]==reports[1]["slots"]
    print("PASS matching slots",reports[0]["slots"])


if __name__=="__main__":
    main()
