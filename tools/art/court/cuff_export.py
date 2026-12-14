"""Close the sleeve at its own glove border, preserving finger and thumb weights."""
from pathlib import Path
from collections import defaultdict,Counter
import sys,json
import bpy,bmesh
import numpy as np
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cuff_project import TEAMS,UNIFORMS,BUILD,PREVIOUS,read,digest
from cuff_pattern import ring,turns,connect,folds,shorten,tailor
from glove_pattern import frame
from cuff_arm import contours
from cuff_brim import adjust
from cuff_fit_skin import redistribute
from glove_export import preserve
from seam_export import repair
import export_kit as kit


def seam(body,bm,buckets,base,xyz,h,team,lod,side):
    origin,ax=frame(h,side)
    initial=(xyz-origin)@ax
    distances=np.linalg.norm(initial,axis=1)
    near=sorted((ids for ids in buckets.values() if distances[ids].min()<151.),key=len,reverse=True)
    coat,hand,*parts=near
    if len(parts)!=(0 if lod==2 else 2) or any(distances[ids].max()>110. for ids in parts):
        raise ValueError("Unexpected wrist pieces")
    original={base[i]:i for i in coat+hand if distances[i]<345.}
    def border(verts):
        return [(original[a],original[b]) for e in {e for v in verts if v.is_valid and v in original for e in v.link_edges}
                if e.is_boundary for a,b in (e.verts[:],) if a in original and b in original]
    index={i:base[i] for i in coat+hand}
    drop={i for i in coat if initial[i,1]>(-64 if lod==0 else -24) and distances[i]<150}
    glove=ring(border([index[i] for i in hand]),initial)
    old=border([index[i] for i in coat])
    removed=[base[i] for i in sorted(drop)+sum(parts,[])]
    bmesh.ops.delete(bm,geom=removed,context="VERTS")
    hem=ring(border([index[i] for i in coat if i not in drop]),initial)
    local=initial.copy()
    local[hem]=tailor(local[hem])
    local[hand]=shorten(local[hand],[hand.index(i) for i in glove])
    for i in hand+hem:
        index[i].co=Vector(origin+ax@local[i])*.001
    # Connect each open edge with the same vertex, including at a UV split.
    weights=bm.verts.layers.deform.verify()
    fore=body.vertex_groups["lowerarm_"+side].index
    wrist=body.vertex_groups["hand_"+side].index
    def bind(v,t):
        v[weights].clear()
        v[weights][fore]=1.-t
        if t:v[weights][wrist]=t
    layers=[([index[i] for i in hem],local[hem])]
    for contour in folds(lod,team,side):
        verts=[]
        for p in contour:
            v=bm.verts.new(Vector(origin+ax@p)*.001)
            bind(v,max(0.,min(.05,(p[1]+43.)*.0019)))
            verts.append(v)
        layers.append((verts,contour))
    layers.append(([index[i] for i in glove],local[glove]))
    uv,wash=bm.loops.layers.uv[0],bm.loops.layers.uv[1]
    rows=[]
    for j,((a,p),(b,q)) in enumerate(zip(layers,layers[1:])):
        u,v=turns(p),turns(q)
        pts=a+b
        ts=np.r_[u,v]
        for tri in connect(p,q):
            face=bm.faces.new([pts[i] for i in tri])
            face.smooth=True
            face.material_index=0
            phase=ts[list(tri)]
            phase=phase-np.round(phase-phase[0])
            phase=phase-np.floor(phase.mean())
            if np.ptp(phase)>.60:
                raise ValueError(("Twisted join",side,lod,phase))
            for l,i,t in zip(face.loops,tri,phase):
                level=(j+int(i>=len(a)))/(len(layers)-1)
                l[uv].uv=(.625+.144*(t-.5),.026+.198*level)
                l[wash].uv=(.34 if level<.30 or level>.91 else .49,.805)
            rows.append(face)
    a,b=layers[0][0][:2]
    edge=bm.edges.get((a,b))
    if not edge.is_contiguous:
        for f in rows:
            f.normal_flip()
    if any(not e.is_manifold or not e.is_contiguous for f in rows for e in f.edges):
        raise ValueError(("Open or inverted cuff",side,lod))
    return dict(old_open=len(glove)+len(old),shirt=len(hem),glove=len(glove),faces=len(rows),
                rings=len(layers)-2,trim=sum(map(len,parts)),lost=len(drop),closed=True)


def fit(body,team,lod,info):
    mesh=body.data
    rig=body.find_armature()
    matrix=body.matrix_world.inverted()@rig.matrix_world
    heads={b.name:np.array(matrix@b.head_local)*1000 for b in rig.data.bones}
    xyz=np.array([v.co[:] for v in mesh.vertices])*1000.
    buckets=defaultdict(list)
    roots=kit.union_groups(mesh)
    for i,k in roots.items():
        buckets[k].append(i)
    if team=="edp":
        info["brim"]=adjust(body,lod,buckets,roots,xyz)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    base=list(bm.verts)
    info["seams"]={s:seam(body,bm,buckets,base,xyz,heads,team,lod,s) for s in ("l","r")}
    coat,=[vs for vs in buckets.values() if len(vs) in ((1659,),(521,495),(180,181))[lod]]
    info["arms"]={s:contours(body,bm,[base[i] for i in coat],heads,s,lod) for s in ("l","r")}
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if mesh.validate() or len(mesh.uv_layers)!=2:
        raise ValueError("Corrupt mesh")
    info["wrist"]=redistribute(body,heads,read(UNIFORMS/(team+"_poses.json")),lod)
    info.update(merged=preserve(mesh),repaired=repair(mesh))
    print(team,lod,info["seams"],len(mesh.polygons)-info["original"],flush=True)


def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    doc={}
    manifest=[HERE/name for name in ("cuff_export.py","cuff_project.py","cuff_brim.py","cuff_fit_skin.py","wrist_relax.py","cuff_arm.py","cuff_pattern.py","glove_pattern.py",
                                  "glove_export.py","seam_export.py","export_kit.py")]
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
