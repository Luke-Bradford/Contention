"""Bake original outbuilding kits with the art pipeline and export importer records."""
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"pipeline")]
import assetlib as lib
from field_kit import COUNTS,FINISH,assemble
OUT=HERE.parents[2]/"Saved/Court/Field/Build"


def metric(obj,offset=(0,0,0)):
    mesh=obj.data
    first=mesh.uv_layers[0]
    first.name="Metres"
    mesh.uv_layers.new(name="Mask",do_init=True)
    uv=mesh.uv_layers[0].data
    for face in mesh.polygons:
        major=max(range(3),key=lambda d:abs(face.normal[d]))
        a,c=((1,2),(0,2),(0,1))[major]
        mat=mesh.materials[face.material_index].name
        span=FINISH[mat][1]
        for i in face.loop_indices:
            p=mesh.vertices[mesh.loops[i].vertex_index].co
            uv[i].uv=((p[a]+offset[a])/span,(p[c]+offset[c])/span)
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True


def pack(b,key,mask_size,shift=(0,0,0)):
    t=time.time()
    obj=b.finish(key)
    lib.unwrap_mask_uv(obj,skip_layers=("Wire","Gap"))
    layers=[s.name for s in obj.material_slots]
    thin=tuple(s for s in layers if s.endswith("Thin"))
    lib.bevel(obj,.006,skip_layers=("Wire","Bolt","Tar","Metal","Lead","Gap",*thin))
    # Collapse temporary bevel groups back into the same draw sections.
    names=[s.removesuffix("Thin") for s in layers]
    final=list(dict.fromkeys(names))
    idx=[final.index(names[p.material_index]) for p in obj.data.polygons]
    obj.data.materials.clear()
    for layer in final:
        obj.data.materials.append(bpy.data.materials.get(layer) or bpy.data.materials.new(layer))
    obj.data.polygons.foreach_set("material_index",idx)
    lib.bake_masks(obj,OUT/(key+".png"),size=mask_size,samples=6)
    metric(obj,shift)
    print("Baked",key,round(time.time()-t,1),flush=True)
    return obj


def export(obj,key,extra):
    lib.select_only(obj)
    mesh=obj.data
    mesh.calc_loop_triangles()
    polys=list(mesh.loop_triangles)
    assert all(t.area>1e-11 for t in polys),key
    obj.name=key
    mesh.name=key
    bounds=[list(obj.bound_box[j]) for j in (0,6)]
    assert obj.location.length<1e-6 and min(obj.dimensions)>.2
    spec=dict(name=key,size=list(obj.dimensions),bounds=bounds,pivot_m=list(obj.location),
              units="metres",front="-Y",triangles=len(polys),slots=[m.name for m in mesh.materials],**extra)
    bpy.ops.export_scene.fbx(filepath=str(OUT/(key+".fbx")),use_selection=True,mesh_smooth_type="FACE",
                  axis_forward="-Y",axis_up="Z",apply_scale_options="FBX_SCALE_NONE",bake_anim=False,
                  embed_textures=False,path_mode="STRIP",colors_type="LINEAR")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+".blend")),compress=True)
    (OUT/(key+".json")).write_text(json.dumps(spec,indent=1))
    print("Exported",key,len(polys),[round(x,3) for x in obj.dimensions],flush=True)
    return spec


def props():
    OUT.mkdir(exist_ok=True,parents=True)
    specs={}
    for kind,total in COUNTS.items():
        for n in range(total):
            lib.reset_scene()
            name=f"SM_prop_{kind}_{n}"
            b=lib.MeshBuilder()
            assemble(b,kind,n)
            obj=pack(b,name,768 if kind=="garage" else 512)
            specs[name]=export(obj,name,dict(asset=kind,variant=n,mask=name+".png"))
    (OUT/"props.json").write_text(json.dumps(specs,indent=1))
    print("PASS baked and exported",len(specs))


if __name__=="__main__":
    props()
