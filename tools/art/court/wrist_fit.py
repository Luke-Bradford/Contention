"""Adjust the wrist and thumb base with the cuff seam and finger weights held fixed."""
from collections import Counter
import sys
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from glove_project import BUILD,UNIFORMS,TEAMS,read
from glove_pattern import frame
from glove_motion import stretch
from sleeve_export import motion,influences
import export_kit as kit
from wrist_relax import optimise


def fit(body,heads,moves):
    mesh=body.data
    roots=kit.union_groups(mesh)
    names,rot,offset,err,clips=moves
    sample=np.concatenate([f[np.linspace(0,len(f)-1,7,dtype=int)] for f in clips.values()]).copy()
    sample[:,:,:3,3]*=10.
    points=np.array([v.co[:] for v in mesh.vertices])*1000
    results={}
    for side in ("l","r"):
        origin,axes=frame(heads,side)
        finger=body.vertex_groups["index_01_"+side].index
        root,={roots[v.index] for v in mesh.vertices if any(w.group==finger and w.weight>.01 for w in v.groups)}
        ids=[i for i,g in roots.items() if g==root]
        remap={v:i for i,v in enumerate(ids)}
        edges=np.asarray([(remap[i],remap[j]) for e in mesh.edges for i,j in [tuple(e.vertices)] if i in remap])
        x,y,z=((points[ids]-origin)@axes).T
        mask=(y>-16.)&(y<75.)
        w=influences(body,ids,names)
        rest=points[ids]@rot+10.*offset
        new=optimise(rest,w,edges,mask,sample)
        # Keep the open cuff seam stationary even on meshes where the
        # lower arm and sleeve are separate parts.
        edges_used=Counter(tuple(sorted(e)) for f in mesh.polygons if f.vertices[0] in remap for e in f.edge_keys)
        seam=[remap[v] for e,n in edges_used.items() if n==1 for v in e]
        if not seam or mask[seam].any() or not np.allclose(w[~mask],new[~mask],atol=1.e-6):
            raise ValueError("Wrist boundary changed")
        if np.max(np.abs(new.sum(1)-1.))>.001 or np.any((new>1.e-6).sum(1)>4):
            raise ValueError("Invalid skin")
        index=np.flatnonzero(mask)
        active=np.flatnonzero((w[index]>0).any(axis=0))
        delta=(new-w)[index][:,active]
        full=np.concatenate(list(clips.values()))[:,active].copy()
        full[:,:,:3,3]*=10.
        shift=np.einsum("tkij,nj->tnki",full[:,:,:3,:3],rest[index])+full[:,None,:,:3,3]
        change=np.linalg.norm(np.einsum("tnki,nk->tni",shift,delta),axis=-1)
        results[side]=dict(vertices=len(index),fixed=len(seam)//2,frames=len(full),
                           travel_mm=float(change.max()),p99_mm=float(np.percentile(change,99.)))
        for j in np.flatnonzero(mask):
            for group in mesh.vertices[ids[j]].groups:
                group.weight=new[j,names.index(body.vertex_groups[group.group].name)]
    return results


def main():
    for team in TEAMS:
        bpy.ops.wm.open_mainfile(filepath=str(BUILD/(team+".blend")))
        for lod in range(3):
            body=bpy.data.objects[f"soldier_{team}_0_lod{lod}"]
            rig=body.find_armature()
            mat=body.matrix_world.inverted()@rig.matrix_world
            heads={b.name:tuple(100*(mat@b.head_local)) for b in rig.data.bones}
            moves=motion(read(UNIFORMS/(team+"_poses.json")),heads)
            prior=stretch(body,moves)["clips"]
            print(team,lod,fit(body,{k:np.asarray(v)*10. for k,v in heads.items()},moves))
            revised=stretch(body,moves)["clips"]
            for k,a in prior.items():
                b=revised[k]
                print(team,lod,k,*(round(v[t],2) for t in ("worst","p99") for v in (a,b)),flush=True)


if __name__=="__main__":
    main()
