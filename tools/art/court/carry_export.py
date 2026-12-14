"""Fit the two base loads onto the spine of the existing test bodies, keeping all other roles intact."""
from pathlib import Path
from collections import Counter
import sys,json
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from carry_project import TEAMS,UNIFORMS,BUILD,PREVIOUS,read,digest
from carry_shapes import build,old,TAGS,REMOVE
from glove_export import preserve
from seam_export import repair
import export_kit as kit


def fit(body,team,lod,info):
    mesh=body.data
    parts=kit.union_groups(mesh)
    assign=old(team,lod)
    omit=REMOVE[lod] if team=="edp" else set()
    fit=build(team,lod)
    source=mesh.uv_layers[1].data
    if any(v.uv.y<.20 for v in source):
        raise ValueError("Existing garment tags")
    attach=body.vertex_groups["spine_03"].index
    if not (omit|set(assign))<=set(parts.values()):
        raise ValueError("Check source components")
    for i,k in parts.items():
        if k in omit or k in assign:
            if not any(w.group==attach and w.weight>.9999 for w in mesh.vertices[i].groups):
                raise ValueError("Check shoulder weights")
    old_faces=sum(parts[f.vertices[0]] in omit for f in mesh.polygons)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    tagged={bm.verts[i]:assign[k] for i,k in parts.items() if k in assign}
    if omit:
        bmesh.ops.delete(bm,geom=[bm.verts[i] for i,k in parts.items() if k in omit],context="VERTS")
    uv=bm.loops.layers.uv[0]
    skin=bm.verts.layers.deform.verify()
    patch=[bm.verts.new(Vector(p)*.001) for p in fit.points]
    for v,label in zip(patch,fit.labels):
        v[skin][attach]=1.
        tagged[v]=label
    for ids,tex,smooth in fit.faces:
        f=bm.faces.new([patch[i] for i in ids])
        f.material_index=0
        f.smooth=smooth
        for l,t in zip(f.loops,tex):
            l[uv].uv=t
    bm.verts.index_update()
    labels={v.index:t for v,t in tagged.items()}
    start=[v.index for v in patch]
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if (mesh.validate() or len(mesh.uv_layers)!=2 or
            len(mesh.polygons)!=info["original"]-old_faces+len(fit.faces)):
        raise ValueError("Invalid mesh")
    shape=BVHTree.FromPolygons([v.co for v in mesh.vertices],[f.vertices[:] for f in mesh.polygons],all_triangles=True)
    tones={}
    for i,label in labels.items():
        v=mesh.vertices[i]
        occl=kit.occlusion(shape,v.co,v.normal)
        tones[i]=(.54*(1.-.76*occl),TAGS[label])
    colors=mesh.uv_layers[1].data
    counts=Counter()
    for f in mesh.polygons:
        if f.vertices[0] not in tones:
            continue
        if f.material_index or len({labels[v] for v in f.vertices})!=1:
            raise ValueError("Crossed chart")
        for j in f.loop_indices:
            colors[j].uv=tones[mesh.loops[j].vertex_index]
        counts[labels[f.vertices[0]]]+=1
    info.update(lost=old_faces,additions=dict(fit.triangles),tones=dict(counts),
                fixed_vertices=len(start),joined_indices=start,merged=preserve(mesh),repaired=repair(mesh))
    print(team,lod,len(fit.faces),"added",old_faces,"removed",dict(counts),flush=True)


def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    doc={}
    manifest=[HERE/name for name in ("carry_export.py","carry_shapes.py","carry_project.py",
                                     "kit_cloth.py","glove_export.py","seam_export.py","export_kit.py")]
    manifest.extend([PREVIOUS/"report.json",PREVIOUS/"readback.json"])
    baseline=read(PREVIOUS/"report.json")
    for files in (baseline["inputs"],read(PREVIOUS/"readback.json")):
        for k,v in files.items():
            if digest(Path(k))!=v:
                raise ValueError(k)
    for team in TEAMS:
        path=PREVIOUS/(team+".blend")
        pose_file=UNIFORMS/(team+"_poses.json")
        manifest.extend([path,pose_file])
        bpy.ops.wm.open_mainfile(filepath=str(path))
        kit.RIG="Rig_"+team+"_0"
        rig=bpy.data.objects[kit.RIG]
        before=kit.skeleton(rig)
        results=[]
        for lod in range(3):
            body=bpy.data.objects[f"soldier_{team}_0_lod{lod}"]
            mesh=body.data
            row=baseline[team]["lods"][lod]
            info=dict(original=len(mesh.polygons),hands=row["hands"],band=row["band"],seams=row["seams"])
            if lod<2:
                info.update({k:row[k] for k in ("borders","labels","parts")})
            fit(body,team,lod,info)
            target=BUILD/(body.name+".fbx")
            kit.export(rig,body,target)
            if before!=kit.skeleton(rig):
                raise ValueError("Rig changed")
            info.update(triangles=len(mesh.polygons),vertices=len(mesh.vertices),fbx=target.name)
            manifest.append(target)
            results.append(info)
        dest=BUILD/(team+".blend")
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type="NONE"
        bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
        manifest.append(dest)
        doc[team]=dict(lods=results,rig=before)
    doc["inputs"]={str(p):digest(p) for p in manifest}
    (BUILD/"report.json").write_text(json.dumps(doc,indent=1))


if __name__=="__main__":
    run()
