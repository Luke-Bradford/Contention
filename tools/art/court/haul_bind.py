"""Refit the two simpler roof straps against the exact strip of the bag they cover."""
from math import sin,cos,pi
from itertools import groupby
import numpy as np
from march_geometry import Bundle
from haul_form import build as original


def clipped(shell,lo,hi):
    # Vertices inside the strip and all edge intersections with either boundary.
    v=shell.reshape(-1,3)
    w=np.roll(shell,-1,axis=1).reshape(-1,3)
    hits=[v[(v[:,0]>=lo)&(v[:,0]<=hi)]]
    for x in lo,hi:
        keep=(v[:,0]<x)&(w[:,0]>x)
        a=v[keep]
        offset=w[keep]-a
        hits.append(a+offset*((x-a[:,0])/offset[:,0])[:,None])
    return np.concatenate(hits)


def strap(shell,current,lod):
    low,high=current[:,0].min(),current[:,0].max()
    centre=(low+high)*.5
    width=(high-low)/cos(pi/4)**.27
    # The reduced levels have four points per cross section, two repeat rings and two caps.
    n=(len(current)-2)//4-2
    assert n==(20 if lod==1 else 12)
    pts=clipped(shell,low,high)
    left,right=[pts[abs(pts[:,0]-x)<.0001,1].max() for x in (low,high)]
    # Reduce the cross-slope of a bulging bag before fitting. Restore it at the crown.
    base=pts[:,1].min()
    height=(left+right)*.5-base
    gradient=(right-left)/(high-low)
    def shear(x,y):
        return gradient*(x-centre)*np.clip((y-base)/height,0.,1.)
    section=pts[:,[2,1]]
    section[:,1]-=shear(pts[:,0],pts[:,1])
    planes=[]
    directions=range(0,360,18) if lod==1 else (0,44,86,118,144,165,180,195,216,242,274,316)
    for angle in directions:
        a=sin(angle*pi/180)
        b=-cos(angle*pi/180)
        planes.append((a,b,float((section@[a,b]).max())+1.2))
    path=[]
    for (a,b,c),(p,q,r) in zip(planes[-1:]+planes[:-1],planes):
        d=a*q-b*p
        path.append((float(centre),(a*r-p*c)/d,(c*q-r*b)/d))
    tape=Bundle(lod)
    tape.ribbon("webbing",path+path[:2],float(width),"welt",7)
    assert len(tape.points)==len(current)
    return [(x,float(y+shear(x,y)),z) for x,y,z in tape.points]


def build(name,lod):
    obj=original(name,lod)
    if lod==0:return obj
    points=np.array(obj.points)
    tris=np.array([tri for tri,_,_ in obj.faces])
    start=0
    for label,group in groupby(obj.labels):
        end=start+sum(1 for _ in group)
        if label in ("holdall","wool roll","waxed cover"):
            shell=points[tris[(tris[:,0]>=start)&(tris[:,0]<end)]]
            n=3 if label=="waxed cover" else 2
        if label=="webbing":
            for ids in np.split(np.arange(start,end),n):
                obj.points[ids[0]:ids[-1]+1]=strap(shell,points[ids],lod)
        start=end
    return obj


if __name__=="__main__":
    from haul_fit import gaps,summary,KINDS
    for k in KINDS.values():
        for level in (1,2):
            print(k,level,*map(float,summary(gaps(k,level,build))))
