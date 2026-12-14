"""Tailor a jacket along its arm joints. The atlas and team marks follow the cloth."""
import bmesh
import numpy as np
from mathutils import Vector
from collections import Counter
from math import exp,sin
from glove_pattern import unit,frame


def fade(x):
    t=max(0.,min(1.,x))
    return t*t*(3.-2.*t)


def contours(body,bm,coat,h,side,lod):
    weights=bm.verts.layers.deform.active
    a,b,c=[h[j+"_"+side] for j in ("upperarm","lowerarm","hand")]
    axis0,axis1=unit(b-a),unit(c-b)
    sign=1 if side=="l" else -1
    upper,lower=[body.vertex_groups[j+"_"+side].index for j in ("upperarm","lowerarm")]
    verts={v for v in coat if v.is_valid and
           (v[weights].get(upper,0.)+v[weights].get(lower,0.))>.19}
    # Split the longest edges only on the close mesh. Follow the curvature of
    # the original sleeve and keep the two sides of each atlas seam independent.
    count=0
    if lod==0:
        bm.normal_update()
        bm.edges.index_update()
        candidates=[]
        for e in sorted({e for v in verts for e in v.link_edges},key=lambda e:e.index):
            if not e.is_manifold or not all(v in verts for v in e.verts):
                continue
            u,v=e.verts
            pt=np.array((u.co+v.co)*500)
            if np.linalg.norm(pt-c)<104. or sign*pt[0]<182. or e.calc_length()<.030:
                continue
            d=v.co-u.co
            lift=(v.normal*d.dot(v.normal)-u.normal*d.dot(u.normal))*.105
            if lift.length>.004:
                lift=lift.normalized()*.004
            priority=d.length*(1.+.27*exp(-np.linalg.norm(pt-b)/98.))
            candidates.append((priority,e,lift))
        for _,e,change in sorted(candidates,key=lambda item:-item[0])[:226]:
            u,v=e.verts
            _,mid=bmesh.utils.edge_split(e,u,.5)
            mid.co+=change
            total=Counter(dict(u[weights]))
            total.update(dict(v[weights]))
            active=[(k,w) for k,w in total.most_common(4) if w>.00001]
            mid[weights].clear()
            for k,w in active:
                mid[weights][k]=w/sum(value for _,value in active)
            verts.add(mid)
            count+=1
        bmesh.ops.triangulate(bm,faces=list({f for v in verts for f in v.link_faces if len(f.verts)>3}))
    bm.normal_update()
    changes=[]
    for v in verts:
        pt=np.array(v.co)*1000.
        # The seam under the arm and the lower cuff should retain their exact fit.
        elbow_dist=np.linalg.norm(pt-b)
        end=fade((np.linalg.norm(pt-c)-99.)/70.)
        reach=fade((sign*pt[0]-155.)/84.)*end
        if reach<.0001:
            continue
        t=float((pt-b)@unit(axis0+axis1))
        along=(pt-b)@(axis1 if t>0 else axis0)
        centre=b+along*(axis1 if t>0 else axis0)
        radial=pt-centre
        radius=np.linalg.norm(radial)
        if radius<28.:continue
        # Reduce the rigid tube around the elbow, preserving room over the
        # joint. The sleeve hangs heavier on its underside.
        elbow=exp(-(t/119.)**2)
        narrow=2.2+7.2*elbow
        fraction=fade((radius-36.)/39.)
        vec=-radial/radius*narrow*fraction
        y=pt[1]-centre[1]
        outer=(pt[0]-centre[0])*sign
        crown=exp(-((t+235.)/59.)**2)
        vec[2]-=crown*(4.+.044*outer)+1.3*elbow
        if not lod:
            # Diagonal folds near the inside of the elbow. The second and
            # third folds taper off on opposite sides of the forearm.
            u=t+.24*y+.31*outer
            press=.77+.23*sin(y*.038+sign)
            relief=0.
            for shift,width,amount in ((-122,15,4),(-101,11,-4.8),(-55,17,5.3),
                                       (-34,12,-5.8),(31,11,-4.7),(52,15,6.3),
                                       (103,13,-5.6),(125,14,5.9),(158,10,-5.4)):
                fold=u+9.*sin(.031*y+sign*1.25+shift*.042)-shift
                relief+=amount*exp(-(fold/width)**2)
            vec+=np.array(v.normal)*press*relief
        changes.append((v,reach*vec))
    for v,delta in changes:
        v.co+=Vector(delta*.001)
    return dict(split=count,tailored=len(changes),peak_mm=max(float(np.linalg.norm(d)) for v,d in changes))
