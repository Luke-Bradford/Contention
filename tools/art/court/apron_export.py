"""Editable floor dressing and a single fitted tyre slot for the independent Battle scene."""
from pathlib import Path
import sys,json
from math import floor
import bpy,bmesh
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import field_mesh as art
from field_mesh import lib
from bloom_export import precision
from apron_project import BUILD,GROUND,TYRE,digest,read
from apron_survey import ORIGIN,ground,survey
from apron_kit import scatter,spare,RUBBER,RIM,STRAW

SLOTS={GROUND:["Silt","Stubble"],TYRE:["Tyre","Wheel"]}
OFFSET=.004


def bed(b,info):
    sample=ground(info)
    verts={}
    for x in range(168,245,2):
        for y in range(352,419,2):
            verts[x,y]=b.bm.verts.new((x-ORIGIN[0],y-ORIGIN[1],sample(x,y)+OFFSET))
    for x in range(168,244,2):
        for y in range(352,418,2):
            if x<202 and y>=410:
                continue
            b._faces([verts[x,y],verts[x+2,y],verts[x+2,y+2],verts[x,y+2]],
                     [(0,1,2),(0,2,3)],"Silt")
    bmesh.ops.delete(b.bm,geom=[v for v in verts.values() if not v.link_faces],context="VERTS")
    scatter(b,sample)


def pack(o,key):
    data=o.data
    layers=[m.name for m in data.materials]
    if key==TYRE:
        lib.unwrap_mask_uv(o)
        lib.bake_masks(o,BUILD/"Bead.png",size=512,samples=10)
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    data.update()
    if key==GROUND:
        data.uv_layers.new(name="Yard")
    else:
        data.uv_layers[0].name="Metric"
        data.uv_layers.new(name="Wear",do_init=True)
    data.uv_layers.active_index=0
    data.uv_layers[0].active_render=True
    colours=data.color_attributes.new(name="Shade",type="FLOAT_COLOR",domain="CORNER")
    uv=data.uv_layers[0].data
    ids=[]
    swatch=dict(**STRAW,**RUBBER,**RIM,Silt=(1.,1.,1.))
    for face in data.polygons:
        tag=layers[face.material_index]
        slot=int(tag!="Silt") if key==GROUND else int(tag in RIM)
        ids.append(slot)
        normal=max(range(3),key=lambda d:abs(face.normal[d]))
        a,c=((1,2),(0,2),(0,1))[normal]
        colour=swatch[tag]
        start=data.vertices[data.loops[face.loop_start].vertex_index].co
        for j in face.loop_indices:
            p=data.vertices[data.loops[j].vertex_index].co
            if tag=="Silt":
                uv[j].uv=((p.x+ORIGIN[0]-166)/80,(p.y+ORIGIN[1]-344)/80)
                rgba=(1.,1.,1.,1.)
            else:
                # Centre very small triangles to avoid UV precision loss at map scale.
                if key==GROUND:
                    u,v=(p[a]-start[a])*3,(p[c]-start[c])*3
                    shade=.54+.46*min(1,max(.0,p.z*8))
                else:
                    u,v=p[a]*2+.497*p[normal],p[c]*2+.389*p[normal]
                    shade=.68+.32*min(1.,p.z*4.2)
                uv[j].uv=u,1-v
                rgba=(*(shade*q for q in colour),1.)
            colours.data[j].color=rgba
    data.materials.clear()
    for label in SLOTS[key]:
        data.materials.append(bpy.data.materials.get(label) or bpy.data.materials.new(label))
    data.polygons.foreach_set("material_index",ids)
    data.update()
    precision(data)


def contact(data,info):
    sample=ground(info)
    verts={i for f in data.polygons if f.material_index==0 for i in f.vertices}
    worst=0
    for i in verts:
        p=data.vertices[i].co
        worst=max(worst,abs(p.z-OFFSET-sample(p.x+ORIGIN[0],p.y+ORIGIN[1])))
    for f in data.polygons:
        if f.material_index:
            continue
        p=f.center
        worst=max(worst,abs(p.z-OFFSET-sample(p.x+ORIGIN[0],p.y+ORIGIN[1])))
    if worst>.0001:
        raise ValueError("Check apron height "+str(worst))
    return dict(samples=len(verts),max_error_m=worst,clearance_m=OFFSET)


def main():
    art.OUT=BUILD
    details=read(BUILD/"field.json")
    info=survey()
    if any(details[k]!=v for k,v in info.items()):
        raise ValueError("Resurvey farm")
    inputs=details["inputs"]
    for filename,sha in inputs.items():
        if digest(Path(filename))!=sha:
            raise ValueError("Rebake "+filename)
    sources=[Path(lib.__file__).resolve(),BUILD/"field.json",BUILD/"Bead.png",
             *(HERE/(k+".py") for k in ("apron_kit","apron_export","apron_project","field_mesh",
                                         "saloon_kit","bloom_export"))]
    for key in (GROUND,TYRE):
        lib.reset_scene(4)
        b=lib.MeshBuilder()
        if key==GROUND:
            bed(b,info)
        else:
            spare(b)
        o=b.finish(key)
        pack(o,key)
        if key==GROUND:
            extra=dict(address=info["address"],origin=ORIGIN,fit=contact(o.data,info))
        else:
            extra=dict(sink=.05,wear="Bead.png")
        bpy.context.view_layer.update()
        spec=art.export(o,key,extra)
        lib.reset_scene(4)
        bpy.ops.import_scene.fbx(filepath=str(BUILD/(key+".fbx")),colors_type="LINEAR")
        mesh,=[ob.data for ob in bpy.context.scene.objects if ob.type=="MESH"]
        precision(mesh)
        if key==GROUND:
            print(contact(mesh,info))
        if (len(mesh.loop_triangles)!=spec["triangles"] or len(mesh.uv_layers)!=(1 if key==GROUND else 2)
                or [m.name for m in mesh.materials]!=SLOTS[key] or len(mesh.color_attributes)!=1):
            raise ValueError("FBX readback "+key)
        sources.extend(BUILD/(key+s) for s in (".json",".blend",".fbx"))
    inputs.update({str(p):digest(p) for p in sources})
    (BUILD/"checked.json").write_text(json.dumps(inputs,indent=1))
    print("PASS apron and spare FBXs")


if __name__=="__main__":
    main()
