"""Refit sleeve joins without moving fingers or changing the skeleton."""
import numpy as np
from sleeve_export import motion,influences
from glove_pattern import frame
from wrist_relax import optimise


def redistribute(body,heads,clips,lod):
    mesh=body.data
    tags=mesh.uv_layers[1].data
    ids=sorted({i for f in mesh.polygons if tags[f.loop_start].uv.y>.80 for i in f.vertices})
    lookup={k:j for j,k in enumerate(ids)}
    edges=np.array([(lookup[a],lookup[b]) for edge in mesh.edges for a,b in [edge.vertices[:]] if a in lookup and b in lookup])
    points=np.array([mesh.vertices[i].co[:] for i in ids])*1000
    enabled=np.zeros(len(ids),bool)
    for side in ("l","r"):
        o,axes=frame(heads,side)
        x,y,z=((points-o)@axes).T
        enabled|=(y>-59.)&(y<75.)&(x*x+z*z<110**2)
    names,rot,offset,err,states=motion(clips,{k:p*.1 for k,p in heads.items()})
    sample=np.concatenate([a[np.linspace(0,len(a)-1,9,dtype=int)] for a in states.values()])
    sample[:,:,:3,3]*=10.
    skin=influences(body,ids,names)
    new=optimise(points@rot+10.*offset,skin,edges,enabled,sample,steps=128)
    if lod==0:
        new=optimise(points@rot+10.*offset,new,edges,enabled,sample,steps=96)
    change=np.max(abs(new-skin),axis=1)
    if np.any(change[~enabled]>1.e-7) or not np.isfinite(change).all():
        raise ValueError("Protect fingers")
    for j in np.flatnonzero(change>1.e-6):
        for group in mesh.vertices[ids[j]].groups:
            group.weight=new[j,names.index(body.vertex_groups[group.group].name)]
    return dict(adjusted=int((change>1.e-6).sum()),max_weight_change=float(change.max()))
