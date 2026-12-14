"""Blender. Two fixed north-wall damage models for the private Battle workshop."""
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import OUT,export
from field_roof import compact_uv
from field_readback import check
from export_village import combine,prepare,variants,fixtures,load,FRONTS,ID
from field_snapshot import digest

MASTER="Granary"


def attached_roof():
    # Copy the roof exactly, including the already baked mask coordinates.
    with bpy.data.libraries.load(str(OUT/(MASTER+".blend")),link=False) as (src,dst):
        dst.objects=[MASTER]
    obj=dst.objects[0]
    bpy.context.collection.objects.link(obj)
    mesh=obj.data
    slots=[m for m in mesh.materials if m.name.startswith("Cap") or m.name=="Pantile"]
    keep=[m.name for m in slots]
    bm=bmesh.new()
    bm.from_mesh(mesh)
    remove=[f for f in bm.faces if mesh.materials[f.material_index].name not in keep]
    bmesh.ops.delete(bm,geom=remove,context="FACES")
    for f in bm.faces:
        f.material_index=keep.index(mesh.materials[f.material_index].name)
    bm.to_mesh(mesh)
    bm.free()
    indices=[p.material_index for p in mesh.polygons]
    mesh.materials.clear()
    for m in slots:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index",indices)
    return obj


def state(number,parts,base,wall,record,master):
    code="Granary_s"+str(number)
    kit=fixtures(base,wall,FRONTS["Ochre"])
    removed=Counter()
    if number==2:
        removed=Counter(f.part for f in kit.faces if f.part=="hood")
        kit.faces[:]=[f for f in kit.faces if f.part!="hood"]
        assert removed["hood"]>100
    infill="Shards" if number==1 else "Breach"
    body=combine(parts["Shell"],parts["Spalled"],parts[infill],kit)
    body.faces[:]=[f for f in body.faces if not f.part.endswith("/plain_tiles")]
    house,info=prepare("Intact",body,record,"LINEAR")
    compact_uv(house.data)
    roof=attached_roof()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    house.select_set(True)
    roof.select_set(True)
    bpy.context.view_layer.objects.active=house
    bpy.ops.object.join()
    bpy.context.view_layer.update()
    assert [m.name for m in house.data.materials]==master["slots"]
    assert len(info["openings"])==29-(number==2)
    spec=export(house,code,dict(building_id=ID,variant="Ochre",mask=master["mask"],tiles=master["tiles"],
               openings=info["openings"],source_sha256=info["source_sha256"],
               centroid_map_m=record["centroid_map_m"],polygon_map_m=record["footprint_map_m"],
               state=number,sections=["Spalled",infill],removed=removed,parent=digest(OUT/(MASTER+".fbx"))))
    spec["name"]=master["name"]+"_s"+str(number)
    (OUT/(code+".json")).write_text(json.dumps(spec,indent=1))
    return spec


def signatures(name):
    """Match every face beyond the two affected areas, including UVs, colour and slot."""
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(name+".blend")))
    mesh=bpy.data.objects[name].data
    mesh.calc_loop_triangles()
    nv=len(mesh.vertices)
    nl=len(mesh.loops)
    vertices=np.empty(nv*3,np.float32)
    mesh.vertices.foreach_get("co",vertices)
    ids=np.empty(nl,np.int32)
    mesh.loops.foreach_get("vertex_index",ids)
    uv=np.empty(nl*2,np.float32)
    channels=[vertices.reshape(nv,3)[ids]]
    for layer in mesh.uv_layers:
        layer.data.foreach_get("uv",uv)
        channels.append(uv.reshape(nl,2).copy())
    rgba=np.empty(nl*4,np.float32)
    mesh.color_attributes["Finish"].data.foreach_get("color",rgba)
    channels.append(rgba.reshape(nl,4))
    per_loop=np.asarray(np.concatenate(channels,axis=1)*1e5).round().astype(np.int32)
    tris=np.array([t.loops[:] for t in mesh.loop_triangles])
    xyz=channels[0][tris]
    # Reject differences outside the lower front even on the same plan.
    # The room extends into the house. The downpipe and upper storey stay put.
    # The new room enclosure ends at 2.89 m, just below the first floor.
    # Apply the tighter limit at the actual exterior plane and its fittings.
    low=xyz[:,:,2].min(axis=1)
    front=xyz[:,:,1].max(axis=1)
    keep=(low>2.90)|(front<.5)|((low>2.77)&(front>=4.33))
    roof=np.array([t.material_index>=8 for t in mesh.loop_triangles])
    material=np.array([t.material_index for t in mesh.loop_triangles],np.int32)
    def keys(mask):
        return Counter((int(m),tuple(sorted(v.tobytes() for v in row))) for m,row in
                       zip(material[mask],per_loop[tris[mask]]))
    return keys(keep),keys(roof)


def main():
    master=json.loads((OUT/(MASTER+".json")).read_bytes())
    base,parts,record=variants()
    building,_,_=load()
    wall=building.ranges[0].walls[2]
    states={f"{MASTER}_s{i}":state(i,parts,base,wall,record,master) for i in (1,2)}
    shell,roof=signatures(MASTER)
    for key,spec in states.items():
        bad=check(key,spec)
        assert bad==[{},{}],bad
        rest,cap=signatures(key)
        print("Protected triangles",key,shell.total(),roof.total(),(shell-rest).total(),(rest-shell).total(),(roof-cap).total(),flush=True)
        assert cap==roof and rest==shell
    (OUT/"states.json").write_text(json.dumps(dict(models=states,protected=shell.total(),roof=roof.total()),indent=1))
    print("PASS",MASTER,"same upper storey, rear, roof, UVs and paint")


if __name__=="__main__":
    main()
