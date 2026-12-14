"""Raise the brow of the EDP cap in the original local space. Leave the head and eyes alone."""
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import numpy as np


def lift(pts):
    x,y,z=pts.T
    u=np.clip((-y-65.)/100.,0.,1.)
    rise=u*u*(3.-2.*u)*np.clip((1740.-z)/99.,0.,1.)*35.
    return pts+np.stack((np.zeros_like(rise),rise*.32,rise),axis=1)


def adjust(body,lod,buckets,roots,xyz):
    band=(344,59,None)[lod]
    trim=(961,159,49)[lod]
    face=(7229,1077,246)[lod]
    groups=[{0,*([787,844] if not lod else [])},{trim}]+([{band}] if band is not None else [])
    eyes=[xyz[buckets[r]].mean(0) for r in ((13747,13795),(2910,2945),(924,937))[lod]]
    mesh=body.data
    parts=[[f.vertices[:] for f in mesh.polygons if roots[f.vertices[0]] in g] for g in [*groups,{face}]]
    def inspect():
        trees=[BVHTree.FromPolygons(xyz.tolist(),p,all_triangles=True) for p in parts]
        hits=[len(t.overlap(trees[0])) for t in trees[1:]]
        if any(n==0 for n in hits[:-1]):
            raise ValueError("Detached front trim")
        blocked=[sum(any(t.ray_cast(Vector(eye),Vector((0.,-1.,e/20.)))[0] is not None
                     for t in trees[:-1]) for e in range(32)) for eye in eyes]
        return dict(blocked=blocked,overlap=hits)
    before=inspect()
    selected=sorted(i for r in set.union(*groups) for i in buckets[r])
    head=body.vertex_groups["head"].index
    if not all(any(g.group==head and g.weight>.999 for g in mesh.vertices[i].groups) for i in selected):
        raise ValueError("Mixed helmet influences")
    xyz[selected]=lift(xyz[selected])
    for i in selected:
        mesh.vertices[i].co=Vector(xyz[i])*.001
    after=inspect()
    if after["overlap"][-1]>before["overlap"][-1] or max(after["blocked"])>17:
        raise ValueError((before,after))
    return dict(before=before,after=after)
