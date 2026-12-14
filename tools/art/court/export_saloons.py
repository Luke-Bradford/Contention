"""Bake the Brodek saloon skin. Pack the trim into vertex colours for one section."""
import sys
from math import sin
from pathlib import Path
import json
import bpy
import bmesh
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from field_mesh import lib,export
from field_readback import check
from saloon_project import STATES,BUILD,digest
import saloon_kit as kit


def finish(obj,key,burn):
    mesh=obj.data
    layers=[s.name for s in obj.material_slots]
    # Skip transparent glazing in the grime pass and use its own glass material.
    lib.unwrap_mask_uv(obj,skip_layers=tuple(x for x in layers if x not in kit.PAINT))
    rounded={"Seat","Apron","Rub","Panel","Enamel"}
    lib.bevel(obj,.004,skip_layers=tuple(x for x in layers if x not in rounded))
    mesh=obj.data
    lib.bake_masks(obj,BUILD/(key+".png"),size=1024,samples=10)
    if not burn:
        # Optional parts must not imprint shadows onto a bare roof.
        carrier=lib.MeshBuilder()
        kit.rack(carrier)
        part=carrier.finish("Rack")
        lib.select_only(obj)
        part.select_set(True)
        bpy.ops.object.join()
        mesh=obj.data
        layers=[s.name for s in obj.material_slots]
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.uv_layers[0].name="Metres"
    mesh.uv_layers.new(name="Cavity",do_init=True)
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    colours=mesh.color_attributes.new(name="Trim",type="FLOAT_COLOR",domain="CORNER")
    uv=mesh.uv_layers[0].data
    slots=["Coachwork","Details"]+([] if burn else ["Windows","Rack"])
    ids=[]
    adjusted=0
    for face in mesh.polygons:
        tag=layers[face.material_index]
        slot=0 if tag in kit.PAINT else 2 if tag=="Pane" else 3 if tag in ("Carrier","Cedar","Tie") else 1
        ids.append(slot)
        axis=max(range(3),key=lambda d:abs(face.normal[d]))
        a,c=((1,2),(0,2),(0,1))[axis]
        points=[mesh.vertices[i].co for i in face.vertices]
        for j,p in zip(face.loop_indices,points):
            if slot==0:
                # Dirt climbs up from sills and behind wheel openings.
                gap=min(abs(p.x-v) for v in kit.AXLES)
                low=max(0.,min(1.,(.624-p.z)*2.2))
                edge=1. if tag=="Arch" else .5 if tag=="Apron" else .18
                if abs(p.y)>.644 and gap<.42:
                    edge=max(edge,.443)
                if burn:
                    edge=max(0.,min(1.,.63+.426*sin(p.x*2.945+p.z*2.57)+.214*sin(p.x*5.722-p.y*4.2)))
                rgba=(kit.PAINT[tag]*.87,low,edge,1)
            elif slot in (1,3):
                colour,rough,metal=kit.TRIM[tag]
                if burn and tag not in ("Black","Soot","Ash"):
                    colour=tuple(.007+x*.153 for x in colour)
                    rough=.866
                    metal=0
                code=.5*metal+rough*.5
                if not burn:
                    code={"Rim":.984,"Tyre":.942,"Tread":.942}.get(tag,code)
                rgba=(*colour,code)
            else:
                rgba=(.243,.291,.312,1)
            colours.data[j].color=rgba
            uv[j].uv=(p[a]/1.42,p[c]/1.42)
    # Tiny bevels can disappear in half precision near a tile boundary. Keep
    # the density by moving the UV origin to the start of just that triangle.
    values=np.empty(len(mesh.loops)*2,np.float32)
    mesh.uv_layers[0].data.foreach_get("uv",values)
    values=values.reshape(-1,3,2)
    values[:,:,1]=1-values[:,:,1]
    t=values.astype(np.float16).astype(np.float64)
    area=np.abs(np.linalg.det(t[:,1:]-t[:,:1]))
    for i in np.flatnonzero(area<1e-9):
        face=mesh.polygons[int(i)]
        coords=values[i]-values[i,0]
        for j,(x,y) in zip(face.loop_indices,coords):
            uv[j].uv=(float(x),1.-float(y))
        adjusted+=1
    mesh.materials.clear()
    for mat in slots:
        mesh.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    mesh.polygons.foreach_set("material_index",ids)
    print(key,slots,adjusted,"precision adjustments",flush=True)


def main():
    records={}
    for state in STATES:
        key="SM_saloon_"+state
        burn=state=="husk"
        lib.reset_scene()
        b=lib.MeshBuilder()
        kit.build(b,burn)
        # Small pressed fittings and rubber bumpers need independent radii.
        for tags,width in (({"Buffer"},.021),({"Housing"},.011),({"Blink","Lens"},.008)):
            edges=[e for e in b.bm.edges if b.slots[e.link_faces[0].material_index] in tags]
            if edges:
                bmesh.ops.recalc_face_normals(b.bm,faces=list(b.bm.faces))
                bmesh.ops.bevel(b.bm,geom=edges,offset=width,segments=2,affect="EDGES",
                                clamp_overlap=True,material=-1)
        obj=b.finish(key)
        finish(obj,key,burn)
        spec=export(obj,key,dict(body="saloon",state=state,mask=key+".png"))
        # Vehicle lookup uses the original long axis. The generic buildings
        # handoff assumes -Y, which would reverse the driveway orientation.
        spec.update(front="+X",bounds_min_m=spec["bounds"][0],bounds_max_m=spec["bounds"][1])
        meta=BUILD/(key+".json")
        meta.write_text(json.dumps(spec,indent=1))
        bad=check(key,spec)
        obj=bpy.data.objects[key]
        assert len(obj.data.color_attributes)==1 and len(obj.data.uv_layers)==2
        records[key]=dict(fbx=digest(BUILD/(key+".fbx")),meta=digest(meta),
                          mask=digest(BUILD/(key+".png")),readback=bad)
    (BUILD/"saloons.json").write_text(json.dumps(records,indent=1))
    assert all(v["readback"]==[{},{}] for v in records.values())
    print("PASS parked and burnt saloon")


main()
