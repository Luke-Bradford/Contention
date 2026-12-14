"""Shape and skin the two cloth layers directly under the existing hip belt."""
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from sleeve_export import motion,influences
from fabric_skin import pose
from sleeve_skin import smooth
import export_kit as kit

BELT={"adc":(3042,503),"edp":(3102,519)}
CLOTH={"adc":((7902,9211),(1349,1841)),
       "edp":((9382,10691),(1592,2065))}


def locate(body,team,lod):
    mesh=body.data
    roots=kit.union_groups(mesh)
    center=1002. if team=="adc" else 968.
    ys=-24. if team=="adc" else -26.
    back=BELT[team][lod]
    fabrics=set(CLOTH[team][lod])
    band=[]
    folds=[]
    for f in mesh.polygons:
        root=roots[f.vertices[0]]
        if root==back:
            band.append(f.vertices[:])
        elif root in fabrics:
            folds.append(f.vertices[:])
    return center,ys,np.array(band),np.array(folds)


def cinch(body,team,lod,amount=1.):
    center,ys,band,folds=locate(body,team,lod)
    mesh=body.data
    pelvis=body.vertex_groups["pelvis"].index
    rx=(188. if team=="adc" else 181.)-8.*lod
    ry=154.-4.*lod
    delta=[]
    for i in np.unique(folds):
        v=mesh.vertices[i]
        x,y,z=v.co*1000
        # Grip the hem to the pelvis. Release gradually up to the lower ribs.
        d=max(0.,z-center)
        if d>=118. or abs(x)>241. or y>166.:
            continue
        fall=smooth((118.-d)/53.)*amount
        r=np.hypot(x/rx,(y-ys)/ry)
        f=1.-fall*max(0.,1.-1./max(.001,r))
        new=Vector((x*f,ys+(y-ys)*f,z))
        delta.append((v.co*1000.-new).length)
        v.co=new*.001
        weights={w.group:w.weight for w in v.groups}
        if pelvis not in weights and fall>.999:
            for w in v.groups:
                w.weight=0.
            body.vertex_groups["pelvis"].add([int(i)],1.,"REPLACE")
        elif pelvis in weights:
            for w in v.groups:
                w.weight=w.weight*(1.-fall)+fall*(w.group==pelvis)
    return max(delta)


def check(body,team,lod,doc,quick=False):
    center,ys,band,folds=locate(body,team,lod)
    rig=body.find_armature()
    mat=body.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(mat@b.head_local)) for b in rig.data.bones}
    names,rot,offset,err,clips=motion(doc,heads)
    mesh=body.data
    xyz=np.array([v.co[:] for v in mesh.vertices])
    active=abs(xyz[:,2]-center*.001)<.18
    folds=folds[active[folds].any(1)]
    ids,tri=np.unique(folds,return_inverse=True)
    tri=tri.reshape(-1,3)
    points=xyz[ids]*100@rot+offset
    w=influences(body,ids,names)
    idx=np.argsort(-w,axis=1)[:,:4]
    weights=np.take_along_axis(w,idx,axis=1)
    strap=BVHTree.FromPolygons(xyz.tolist(),band.tolist(),all_triangles=True)
    payload={}
    for name,frames in clips.items():
        overlaps=[]
        for frame in (frames[::14] if quick else frames):
            rel=np.linalg.inv(frame[names.index("pelvis")])@frame
            pts=(pose(points,idx,weights,rel)-offset)@rot.T*.01
            shell=BVHTree.FromPolygons(pts.tolist(),tri.tolist(),all_triangles=True)
            overlaps.append(len(strap.overlap(shell)))
        payload[name]=dict(frames=len(overlaps),hits=sum(i>0 for i in overlaps),peak=max(overlaps))
    return payload
