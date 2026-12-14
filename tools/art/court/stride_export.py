"""Fit one-piece boots below the knees. Preserve original garment charts and rig."""
from pathlib import Path
import sys,json
import numpy as np
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stride_project import TEAMS,UNIFORMS,BUILD,PREVIOUS,read,digest
from stride_boot import build,TAGS,location,ramp
from glove_export import preserve
from seam_export import repair
import export_kit as kit


def fit(body,team,lod,info,row):
    mesh=body.data
    parts=kit.union_groups(mesh)
    xyz=np.array([v.co[:] for v in mesh.vertices])*1000.
    labels=np.array([parts.get(i,-1) for i in range(len(xyz))])
    original=set()
    bands=set()
    pants=set()
    for root in set(parts.values()):
        pts=xyz[labels==root]
        lo,hi=pts.min(0),pts.max(0)
        if hi[2]<240:original.add(root)
        if 375<lo[2]<448 and hi[2]<470 and hi[1]-lo[1]>125:bands.add(root)
        if hi[2]>850 and lo[2]<110:pants.add(root)
    if len(pants)!=1 or len(bands)!=(4 if lod<2 else 0) or len(original)!=(82,14,7 if team=="adc" else 14)[lod]:
        raise ValueError("Lower leg source")
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    skin=bm.verts.layers.deform.verify()
    uv=bm.loops.layers.uv[0]
    tone=bm.loops.layers.uv[1]
    groups={g.name:g.index for g in body.vertex_groups}
    carry=[bm.verts[i] for i in row["joined_indices"]]
    remove=[v for v in bm.verts if labels[v.index] in original|bands or (not v.link_edges and v.co.z<.25)]
    lower=[]
    for v in bm.verts:
        if labels[v.index] not in pants:continue
        x,y,z=xyz[v.index]
        if z>284:continue
        side=1 if x>0 else -1
        cx,cy,_=location(team,side,0.,0.,191.)
        t=ramp(135.,249.,z)
        tuck=.51+.49*t
        h=z+76.*(1.-ramp(62.,222.,z))
        v.co=Vector([cx+(x-cx)*tuck,cy+(y-cy)*tuck,h])*.001
        if z<191.:
            suffix="_l" if side==1 else "_r"
            v[skin].clear()
            v[skin][groups["calf"+suffix]]=1.
        lower.append(v)
    bmesh.ops.delete(bm,geom=remove,context="VERTS")
    lost=info["original"]-len(bm.faces)
    boot={}
    for side,suffix in ((1,"l"),(-1,"r")):
        m=build(team,side,lod)
        verts=[bm.verts.new(Vector(p)*.001) for p in m.points]
        for v,w in zip(verts,m.influences):
            for name,a in zip(("foot","ball","calf"),w):
                if a>1.e-6:
                    v[skin][groups[name+"_"+suffix]]=a
        for (indices,coords,smooth),tag in zip(m.faces,m.materials,strict=True):
            f=bm.faces.new([verts[i] for i in indices])
            f.material_index=0
            f.smooth=smooth
            for loop,p in zip(f.loops,coords):
                loop[uv].uv=p
                loop[tone].uv=(.54,TAGS[tag])
        boot[suffix]=verts
    bm.verts.index_update()
    info.update(lost=lost,removed_bands=len(bands),lower=[v.index for v in lower],
                boots={k:[v.index for v in group] for k,group in boot.items()},
                additions=dict(m.triangles),joined_indices=[v.index for v in carry],
                tones=row["tones"],fixed_vertices=row["fixed_vertices"])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if mesh.validate() or len(mesh.polygons)!=info["original"]-lost+2*len(m.faces):
        raise ValueError("Lower leg topology")
    shape=BVHTree.FromPolygons([v.co for v in mesh.vertices],[f.vertices[:] for f in mesh.polygons],all_triangles=True)
    indices=set(info["boots"]["l"]+info["boots"]["r"])
    wash={}
    for i in indices:
        v=mesh.vertices[i]
        wash[i]=.54*(1.-.70*kit.occlusion(shape,v.co,v.normal))
    colors=mesh.uv_layers[1].data
    for j,l in enumerate(mesh.loops):
        if l.vertex_index in indices:
            colors[j].uv.x=wash[l.vertex_index]
    info.update(merged=preserve(mesh),repaired=repair(mesh))
    print(team,lod,lost,"removed",len(m.faces)*2,"added",len(lower),"tucked",flush=True)


def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    doc={}
    manifest=[HERE/name for name in ("stride_export.py","stride_boot.py","stride_project.py","canvas_project.py",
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
            fit(body,team,lod,info,row)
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
