"""Splice reduced cloth layers onto a copy of the signed ADC 0 rig."""
from pathlib import Path
from collections import defaultdict
import json,sys
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
import export_kit as base
from loads_project import BUILD,SCRIPTS,kit,NAME,digest,read
from loads_cloth import make,CHOICES,NAMES,MAIN

ORIGINAL=kit.BUILD/(NAME+".blend")


def dress(obj,m,lod):
    old=obj.data
    n=lod["base_vertices"]
    nf=lod["retained"]
    assert all(max(f.vertices)<n if f.index<nf else min(f.vertices)>=n for f in old.polygons)
    kept=list(old.polygons)[:nf]
    points=[tuple(v.co) for v in list(old.vertices)[:n]]+[tuple(x*.001 for x in p) for p in m.points]
    faces=[tuple(f.vertices) for f in kept]+[tuple(i+n for i in ids) for ids,_,_ in m.faces]
    src_uv=np.empty((len(old.loops),2),np.float32)
    src_wear=src_uv.copy()
    old.uv_layers[0].data.foreach_get("uv",src_uv.ravel())
    old.uv_layers[1].data.foreach_get("uv",src_wear.ravel())
    weights=[[(obj.vertex_groups[g.group].name,g.weight) for g in v.groups] for v in list(old.vertices)[:n]]
    mesh=bpy.data.meshes.new(m.kind+"_"+str(m.level))
    mesh.from_pydata(points,[],faces)
    assert not mesh.validate()
    for slot in old.materials:
        mesh.materials.append(slot)
    mesh.polygons.foreach_set("use_smooth",[f.use_smooth for f in kept]+[f[2] for f in m.faces])
    mesh.polygons.foreach_set("material_index",[f.material_index for f in kept]+[0]*len(m.faces))
    groups=list(obj.vertex_groups.keys())
    obj.data=mesh
    for name in groups:
        if name not in obj.vertex_groups:
            obj.vertex_groups.new(name=name)
    for i,groups in enumerate(weights+[[(name,1.)] for name in m.bones]):
        for name,w in groups:
            obj.vertex_groups[name].add([i],w,"REPLACE")
    coords=np.array([uv for _,uv,_ in m.faces],np.float32).reshape(-1,2)
    coords[:,0]+=(CHOICES[m.kind]["offset"]-.5)*.018
    primary=np.vstack((src_uv[:nf*3],coords))
    mesh.uv_layers.new(name="UVMap",do_init=False).data.foreach_set("uv",primary.ravel())
    mesh.update()
    bpy.context.view_layer.update()
    base.finish(mesh,[None]*n+m.labels)
    wear=np.empty_like(primary)
    mesh.uv_layers[1].data.foreach_get("uv",wear.ravel())
    wear[:nf*3]=src_wear[:nf*3]
    # Wet soil gathers in the lower folds, leaving shoulders and face alone.
    for i,loop in enumerate(list(mesh.loops)[nf*3:],nf*3):
        label=m.labels[loop.vertex_index-n]
        if label=="shroud":
            h=mesh.vertices[loop.vertex_index].co.z
            soil=min(1,max(0,(1.17-h)/.112))*CHOICES[m.kind]["dust"]
            wear[i,1]-=.38*soil
            wear[i,0]*=1-.41*soil
    mesh.uv_layers[1].data.foreach_set("uv",wear.ravel())
    sheet=np.zeros_like(primary)
    sheet[:nf*3,1]=.5
    sheet[nf*3:]=np.asarray([m.bake_uv(i) for i in range(len(m.faces))]).reshape(-1,2)
    assert 0<=sheet.min() and sheet.max()<1,(sheet.min(),sheet.max())
    mesh.uv_layers.new(name="Shell",do_init=False).data.foreach_set("uv",sheet.ravel())
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.update()
    assert min(f.area for f in list(mesh.polygons)[nf:])>1.e-10
    return dict(vertices=len(points),triangles=len(faces),base_vertices=n,retained=nf,added=dict(m.triangles),
                fbx=f"adc_{m.kind}_{m.level}.fbx",lod=m.level)


def joined(mesh,m,n):
    groups=defaultdict(list)
    part=base.union_groups(mesh)
    for f in mesh.polygons:
        i=f.vertices[0]
        groups[part[i] if i>=n else -1].append(f.vertices[:])
    trees={}
    for key,faces in groups.items():
        ids=sorted({v for f in faces for v in f})
        local={v:i for i,v in enumerate(ids)}
        trees[key]=BVHTree.FromPolygons([mesh.vertices[i].co for i in ids],
                 [[local[j] for j in f] for f in faces],all_triangles=True,epsilon=.00007)
    linked={-1}
    while True:
        new={i for i in trees if i not in linked and any(trees[i].overlap(trees[j]) for j in linked)}
        if not new:
            break
        if linked=={-1}:
            direct=[m.labels[i-n] for i in new]
            assert direct.count("yoke")==2 and ("bag" in direct or "shroud" in direct),direct
        linked.update(new)
    loose=[(i-n,m.labels[i-n]) for i in trees if i not in linked]
    print("FIT",m.kind,m.level,len(trees)-1,"loose",loose,flush=True)
    return len(trees)-1,loose


def main():
    sources=read(BUILD/"bakes.json")["inputs"]
    for path,sha in sources.items():
        assert digest(Path(path))==sha,path
    files=[ORIGINAL,kit.BUILD/"kit.json",SCRIPTS/"export_loads.py",SCRIPTS/"export_kit.py",BUILD/"bakes.json"]
    for p in files[:2]:
        assert read(kit.WORK/"sources.json")[str(p)]==digest(p)
    specs={}
    loose=[]
    for key in NAMES:
        bpy.ops.wm.open_mainfile(filepath=str(ORIGINAL))
        rig=bpy.data.objects[base.RIG]
        bones=base.skeleton(rig)
        specs[key]=[]
        saved=BUILD/(key+".blend")
        for i,lod in enumerate(read(kit.BUILD/"kit.json")["lods"]):
            obj=bpy.data.objects[base.LOD[i]]
            m=make(key,i)
            spec=dress(obj,m,lod)
            specs[key].append(spec)
            path=BUILD/spec["fbx"]
            base.export(rig,obj,path)
            assert bones==base.skeleton(rig)
            files.append(path)
        bpy.ops.wm.save_as_mainfile(filepath=str(saved),compress=True,relative_remap=False)
        files.append(saved)
        bpy.ops.wm.open_mainfile(filepath=str(saved))
        for i,spec in enumerate(specs[key]):
            mesh=bpy.data.objects[base.LOD[i]].data
            spec["joined"],errors=joined(mesh,make(key,i),spec["base_vertices"])
            loose.extend(errors)
        print(key,[s["triangles"] for s in specs[key]],flush=True)
    assert not loose,loose
    sources.update({str(path):digest(path) for path in files})
    (BUILD/"rigged.json").write_text(json.dumps(dict(inputs=sources,meshes=specs,choices=CHOICES),indent=1))


if __name__=="__main__":
    main()
