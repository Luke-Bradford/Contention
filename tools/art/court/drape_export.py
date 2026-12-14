"""Replace whole groups of rigid pockets on the two private test bodies."""
from pathlib import Path
import json,sys
import bpy,bmesh
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from drape_project import BUILD,PREVIOUS,TEAMS,digest,read
from drape_cloth import pockets,BACK,CUT,TAGS,ANCHOR
from drape_waist import cinch,check as belt_check
from vest_clearance import measure
from drape_project import UNIFORMS
from front_trim import check as trim
from march_export import connected
from seam_export import repair
from glove_export import preserve
import export_kit as kit


def fit(body,team,lod,info):
    m=body.data
    assembly=pockets(team,lod)
    lo,hi=CUT[team][lod]
    roots=kit.union_groups(m)
    back=BACK[team][lod]
    anchor=ANCHOR[team][lod]
    remove={i for i,k in roots.items() if lo<=i<hi or k==back}
    if not lod:
        pieces=trim(body)
        if not all(lo<=k<hi for k in pieces):
            raise ValueError("Stitching outside cut")
        info.update(stitches=len(pieces),floating=sum(not v["before"] for v in pieces.values()))
    if any((lo<=i<hi)!=(lo<=j<hi) for i,j in roots.items()):
        raise ValueError("Cut connected garment")
    attach=body.vertex_groups["spine_03"].index
    for i,k in roots.items():
        if k==anchor or i in remove:
            if not any(w.group==attach and w.weight>.9999 for w in m.vertices[i].groups):
                raise ValueError("Mixed weights")
    support=[f.vertices[:] for f in m.polygons if roots[f.vertices[0]]==anchor]
    xyz=np.array([v.co[:] for v in m.vertices])
    count,lost=connected(assembly,xyz,np.asarray(support))
    if lost:
        raise ValueError(("Unsupported",team,lod,lost))
    old=sum(f.vertices[0] in remove for f in m.polygons)
    bm=bmesh.new()
    bm.from_mesh(m)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.verts[i] for i in sorted(remove)],context="VERTS")
    uv,wash=bm.loops.layers.uv[0],bm.loops.layers.uv[1]
    deform=bm.verts.layers.deform.verify()
    new=[bm.verts.new(Vector(p)*.001) for p in assembly.points]
    for v in new:
        v[deform][attach]=1.
    for ids,tex,soft in assembly.faces:
        f=bm.faces.new([new[i] for i in ids])
        f.smooth=soft
        f.material_index=0
        # End fans use a radial UV chart. Suppress longitudinal thread there.
        local=[tuple(((a*4.)%1.-.5)/.882 for a in corner) for corner in tex]
        d2=sorted(x*x+y*y for x,y in local)
        cap=d2[0]<1.e-10 and abs(d2[1]-.2025)<.0001 and abs(d2[2]-.2025)<.0001
        for l,i,st in zip(f.loops,ids,tex):
            l[uv].uv=st
            l[wash].uv=(.5,TAGS[assembly.labels[i]]+(.0025 if cap else 0.))
    bm.verts.index_update()
    marked={v.index:i for i,v in enumerate(new)}
    bm.to_mesh(m)
    bm.free()
    m.update()
    if m.validate() or len(m.uv_layers)!=2 or len(m.polygons)!=info["original"]-old+len(assembly.faces):
        raise ValueError("Surface assembly")
    shape=BVHTree.FromPolygons([v.co for v in m.vertices],[f.vertices[:] for f in m.polygons],all_triangles=True)
    tones={}
    for k,i in marked.items():
        v=m.vertices[k]
        if (v.co*1000.-Vector(assembly.points[i])).length>.001:
            raise ValueError("Check indexing")
        ao=kit.occlusion(shape,v.co,v.normal)
        tones[k]=.52*(1.-.75*ao)
    finish=m.uv_layers[1].data
    for l in m.loops:
        if l.vertex_index in tones:
            finish[l.index].uv.x=tones[l.vertex_index]
    info.update(removed=old,parts=count,labels=dict(assembly.triangles),merged=preserve(m),repaired=repair(m))
    print(team,lod,"removed",old,"added",len(assembly.faces),"attached",count,flush=True)


def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    doc={}
    manifest=[HERE/name for name in ("drape_export.py","drape_cloth.py","drape_project.py","front_trim.py",
                                     "drape_waist.py","vest_clearance.py","kit_cloth.py","export_kit.py","march_export.py","glove_export.py","seam_export.py")]
    manifest.extend([PREVIOUS/"report.json",PREVIOUS/"readback.json"])
    baseline=read(PREVIOUS/"report.json")
    for files in (baseline["inputs"],read(PREVIOUS/"readback.json")):
        for k,v in files.items():
            if digest(Path(k))!=v:
                raise ValueError(k)
    for team in TEAMS:
        path=PREVIOUS/(team+".blend")
        pose_file=UNIFORMS/(team+"_poses.json")
        clips=read(pose_file)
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
            info=dict(original=len(mesh.polygons),hands=row["hands"],band=row["band"])
            if lod<2:
                info["borders"]=row["borders"]
                info["loose"]=belt_check(body,team,lod,clips)
                info["draw_mm"]=cinch(body,team,lod)
                info["tucked"]=belt_check(body,team,lod,clips)
                print(team,lod,"belt",*(sum(r["hits"] for r in info[p].values()) for p in ("loose","tucked")),flush=True)
                fit(body,team,lod,info)
                info["underlay"]=measure(body,team,lod,apply=True)
                if info["underlay"]["tucked"]["visible"]:
                    raise ValueError("Check inner ribbon")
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
