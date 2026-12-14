"""Shape each cuff in its own wrist space. All lengths are millimetres."""
from math import pi, sin, cos, exp
from collections import defaultdict
import numpy as np


def ring(edges,local):
    # Follow the boundary itself. Sorting by polar angle alone can skip
    # a corner on a reduced sleeve where one triangle doubles back.
    graph=defaultdict(list)
    for a,b in edges:
        graph[a].append(b)
        graph[b].append(a)
    if len(graph)<3 or any(len(v)!=2 for v in graph.values()):
        raise ValueError("Open or branched wrist")
    path=[min(graph)]
    while len(path)<len(graph):
        onward=[i for i in graph[path[-1]] if i not in path]
        if not onward:
            raise ValueError("Split wrist")
        path.append(min(onward))
    if path[0] not in graph[path[-1]]:
        raise ValueError("Incomplete border")
    x,_,z=local[path].T
    if np.sum(x*np.roll(z,-1)-z*np.roll(x,-1))<0:
        path.reverse()
    return path


def turns(vertices):
    points=np.asarray(vertices)
    a=np.unwrap(np.arctan2(points[:,2]+4.,points[:,0]+1.))
    if abs(a[-1]-a[0]-2*pi)>pi:
        raise ValueError("Bad wrap")
    return a/(2*pi)


def connect(p,q):
    """Find a closed strip, penalizing inward or thin triangles on uneven hems."""
    n,m=len(p),len(q)
    a,b=turns(p),turns(q)
    vertices=np.concatenate((p,q))
    i,j=np.meshgrid(np.arange(n),n+np.arange(m),indexing="ij")
    paths=np.stack((np.stack((i,(i+1)%n,j),axis=-1),
                    np.stack((i,n+(j-n+1)%m,j),axis=-1)))
    xyz=vertices[paths]
    lengths=np.sum((xyz-np.roll(xyz,1,axis=3))**2,axis=(3,4))
    normal=np.cross(xyz[:,:,:,2]-xyz[:,:,:,0],xyz[:,:,:,1]-xyz[:,:,:,0])
    radial=xyz.mean(axis=3)+[1.,0.,4.]
    radial[:,:,:,1]=0.
    area=np.linalg.norm(normal,axis=-1)
    cosines=(normal*radial).sum(axis=-1)/np.maximum(1.e-8,area*np.linalg.norm(radial,axis=-1))
    score=lengths/np.maximum(area,1.e-8)+5000.*np.maximum(0.,.14-cosines)
    phase=np.r_[a,b][paths]
    spread=phase-phase[:,:,:,:1]
    score[np.ptp(spread-np.round(spread),axis=-1)>.495]=1.e8
    best=None
    for start in range(m):
        if abs((a[0]-b[start]+.5)%1-.5)>.35:
            continue
        costs={(0,0):(0.,[])}
        for x in range(n+1):
            for y in range(m+1):
                if x==y==0:
                    continue
                options=[]
                for choice,u,v in ((0,x-1,y),(1,x,y-1)):
                    if u<0 or v<0:continue
                    cost,steps=costs[u,v]
                    key=choice,u%n,(start+v)%m
                    options.append((cost+score[key],steps+[tuple(paths[key])]))
                costs[x,y]=min(options)
        if best is None or costs[n,m]<best:
            best=costs[n,m]
    if best is None or best[0]>=1.e8:
        raise ValueError("Cannot join these wrist contours")
    return best[1]


def folds(lod,team,side):
    # A bloused sleeve pulls into the wrist band. The fastener overlaps
    # the outer seam. Each arm bunches differently above the constriction.
    rows=(
        [(-68,53,6),(-62,46,4.5),(-59,36,1.5),(-56,36,0),
         (-54,40,0),(-51,41,0),(-28,39,0),(-24,38,0),(-22,33,0)],
        [(-59,47,3),(-51,39,0),(-25,36,0)],
        [(-50,40,0)])[lod]
    count=(20,10,6)[lod]
    phase=(.45 if side=="l" else 2.1)+(.75 if team=="adc" else -.48)
    result=[]
    for y,r,spread in rows:
        row=[]
        for i in range(count):
            a=2*pi*i/count
            pleat=sin(4*a+phase+y*.048)+.47*cos(6*a+phase)
            tab=(0 if y<-55 or y>-23 else 3.6*exp(-((a-1.32)/.52)**4))
            d=r+pleat*spread+tab
            row.append((cos(a)*d-1.+spread*-.26,y+sin(2*a+phase)*(1.+.14*spread),
                        sin(a)*d*.91-4.+spread*-.32))
        result.append(np.asarray(row))
    return result


def shorten(points,border):
    # Pull the covered end of the glove up to the new seam while preserving
    # the original thumb and finger geometry and every joint weight.
    changed=points.copy()
    mask=points[:,1]<0
    changed[mask,1]*=.35
    changed[border,1]=-17.+.034*changed[border,0]
    return changed


def tailor(points):
    # Tuck the original cloth into the new rows without moving the elbow.
    p=points.copy()
    p[:,1]=np.minimum(-73.+(p[:,1]+75.)*.065,p[:,1])
    return p
