"""Running boards in local mm. Folded lips, drain apertures and raised treads."""
import numpy as np
from math import pi,cos,sin

RAIL,EDGE,STEP,BOLT,PAD,AMBER,BOOT,DARK=range(11,19)
CENTRES=(-873,0,873)
CUTS=tuple(x*d for d in (-1,1) for x in (126,312,498,684))


class Form:
    def __init__(self,level):
        self.level=level
        self.p=[]
        self.f=[]
        self.k=[]

    def tri(self,a,b,c,kind):
        self.f.append((a,b,c))
        self.k.append(kind)

    def quad(self,a,b,c,d,kind):
        self.tri(a,b,c,kind)
        self.tri(a,c,d,kind)

    def ring(self,pts):
        start=len(self.p)
        self.p.extend(pts)
        return list(range(start,len(self.p)))

    def link(self,a,b,kind):
        if len(a)!=len(b):raise ValueError("Ring size")
        for i in range(len(a)):
            self.quad(a[i-1],a[i],b[i],b[i-1],kind)

    def solid(self,points,lower,upper,kind,axis=2):
        def layer(v):
            return self.ring([np.roll([x,y,v],(axis+1)%3) for x,y in points])
        a,b=layer(lower),layer(upper)
        self.link(a,b,kind)
        for i in range(2,len(a)):
            self.tri(a[0],a[i],a[i-1],kind)
            self.tri(b[0],b[i-1],b[i],kind)

    def box(self,x,y,z,l,w,h,kind,bevel=0):
        self.solid(outline(x,y,l,w,bevel),z-h/2,z+h/2,kind)

    def bolt(self,x,z,y):
        self.solid([(z+10*cos(i*pi/3),x+10*sin(i*pi/3)) for i in range(6)],y,y+9,BOLT,1)

    def vent(self,x):
        # Front and back connected by an open slot with a rolled edge.
        def rect(length,height,rad,y):
            return self.ring([(a,y,b) for a,b in outline(x,870,length,height,rad)])
        def border(y):
            return self.ring([(a+x,y,b+870) for a,b in
                         ((-93,-35),(93,-35),(93,-16),(93,16),(93,35),(-93,35),(-93,16),(-93,-16))])
        outer=border(1200)
        inner=border(1186)
        edge=rect(144,38,11,1200)
        throat=rect(136,30,9,1195)
        back=rect(136,30,9,1186)
        self.link(edge,outer,RAIL)
        self.link(throat,edge,EDGE)
        self.link(back,throat,DARK)
        self.link(inner,back,DARK)
        self.link(outer,inner,RAIL)

    def build(self):
        lod=self.level
        if lod==2:
            self.box(0,1095,868,1968,211,82,RAIL)
            return
        self.box(0,1090,907,1978,218,12,STEP,10)
        self.box(0,1187,834,1966,27,9,EDGE,4)
        self.box(0,1050,910,1966,19,29,RAIL,4)
        if lod==0:
            for x in CUTS:self.vent(x)
            self.box(0,1193,870,66,14,70,RAIL)
        else:
            self.box(0,1193,870,1554,14,70,RAIL)
        for d in (-1,1):
            self.box(d*882,1193,870,210,14,70,RAIL)
            self.box(d*983,1090,870,12,194,70,RAIL)
            self.box(d*881,1203,870,118,10,42,PAD,3)
            self.box(d*881,1210,870,90,6,26,AMBER,2)
            if lod==0:
                self.bolt(d*801,870,1199)
                self.bolt(d*959,870,1199)
        for x in CENTRES:
            self.box(x,1045,817,74,294,32,DARK,8)
            self.box(x,1174,862,68,27,79,DARK)
            self.box(x,975,847,74,67,90,DARK)
        if lod==0:
            self.bolt(0,870,1199)
            for j in range(3):
                for i in range(24):
                    x=-925+i*79+(j%2)*32
                    y=1084+44*j
                    offset=7 if j%2 else -7
                    def pad(z,l,w):
                        return self.ring([(x-l,y,z),(x-offset,y-w,z),(x+l,y,z),(x+offset,y+w,z)])
                    a=pad(912,32,14)
                    b=pad(921,23,8)
                    self.link(a,b,BOOT)
                    self.quad(*b,BOOT)
                    self.quad(*reversed(a),BOOT)

    def geometry(self):
        self.build()
        p=np.asarray(self.p,dtype=float)
        if not (np.max(abs(p[:,0]))<=1000 and p[:,1].min()>=890 and p[:,1].max()<=1220
                and p[:,2].min()>=790 and p[:,2].max()<=930):
            raise ValueError("Keep the step inside its local envelope")
        f=np.asarray(self.f,dtype=int)
        tags=np.asarray(self.k,dtype=int)
        return (np.vstack([p,p*[1,-1,1]])*.001,
                np.vstack([f,f[:,::-1]+len(p)]),np.tile(tags,2))


def outline(x,y,l,w,r=0):
    a,b=l/2,w/2
    if r<0 or r>=min(a,b):raise ValueError("Chamfer")
    corners=((-a,-b),(a,-b),(a,b),(-a,b))
    if r:
        corners=((-a+r,-b),(a-r,-b),(a,-b+r),(a,b-r),(a-r,b),(-a+r,b),(-a,b-r),(-a,-b+r))
    return [(u+x,v+y) for u,v in corners]


def old_parts(s,n,lo,hi,lod):
    low=np.rint(lo*1000).astype(int)
    high=np.rint(hi*1000).astype(int)
    if low[1]<0:low[1],high[1]=-high[1],-low[1]
    x,y,z=low
    X,Y,Z=high
    if s==0:
        return n==(60 if lod<2 else 12) and (x,y,z,X,Y,Z)==(-1150,996,803,1110,1186,905)
    if s!=1:return False
    if n==12:
        return (x,y,z,X,Y,Z) in {
            (-1092,1165,836,1086,1201,912),(-1070,1050,898,1066,1192,916),
            (-1082,1192,836,-978,1210,874),(944,1192,836,1048,1210,874)}
    return n==2 and lod==0 and (y,z,Y,Z)==(1075,917,1167,917) and -1050<=x<X<=1080
