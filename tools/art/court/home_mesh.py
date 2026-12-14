"""Convex pieces for the two peripheral buildings, in metres about the map centroid."""
from collections import Counter
from math import sqrt,pi,sin,cos
from random import Random
from variation import seed
from home_plan import NORMAL,BASIS,CHART

# Source, texture repeat in metres, linear base colour, roughness multiplier, metallic.
SURFACES={
    "Render":("Plaster007",2.715,(.578,.574,.507),.92,0),
    "Brick":("Bricks105",1.265,(.684,.497,.414),.98,0),
    "Stone":("Concrete042A",1.45,(.846,.799,.729),1,0),
    "Ash":("Wood099",1.73,(.445,.369,.298),.99,0),
    "Paint":("Wood098",1.27,(.182,.327,.346),.87,0),
    "Sheet":("Metal064",2.276,(.412,.425,.414),.95,.57),
    "Iron":("Metal064",1.344,(.144,.148,.152),1,.65),
    "Tile":("Concrete034",1.915,(.738,.342,.213),.91,0),
    "Gap":(None,1,(.012,.011,.01),.965,0),
    "Glass":(None,1,(.028,.035,.041),.21,0)
}
WHITE=(1.,1.,1.)


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def mul(a,b):
    return tuple(x*b for x in a)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def cross(a,b):
    x,y,z=a
    u,v,w=b
    return y*w-z*v,z*u-x*w,x*v-y*u


def unit(a):
    return mul(a,1/sqrt(dot(a,a)))


class Mesh:
    def __init__(self,plan):
        self.plan=plan
        self.points=[]
        self.faces=[]
        self.slots=[]
        self.instances={}
        self.tags=Counter()
        self.wall=None
        self.tag="shell"
        self.window=0

    def roll(self,key):
        return Random(seed("greybox_01/"+self.plan.key,key))

    def section(self,tag,side=None):
        self.wall=side
        self.tag=(side+"/" if side else "")+tag
        self.window=0

    def face(self,ids,mat,tint):
        if mat not in self.slots:
            self.slots.append(mat)
        if isinstance(tint,(float,int)):
            tint=mul(WHITE,tint)
        self.tags[self.tag]+=len(ids)-2
        self.faces.append((tuple(ids),self.slots.index(mat),tint,self.wall,self.window))

    def prism(self,loop,delta,mat,tint=WHITE):
        ring=list(loop)
        perp=cross(sub(ring[1],ring[0]),sub(ring[2],ring[0]))
        sign=dot(perp,delta)
        if abs(sign)<1e-12:
            raise ValueError((self.tag,mat,loop))
        if sign<0:
            ring.reverse()
        k=len(self.points)
        n=len(ring)
        self.points+=ring+[add(v,delta) for v in ring]
        self.face(range(k+n-1,k-1,-1),mat,tint)
        self.face(range(k+n,k+n*2),mat,tint)
        for j in range(n):
            a,b=k+j,k+(j+1)%n
            self.face((a,b,b+n,a+n),mat,tint)

    def box(self,p,size,mat,tint=WHITE):
        x,y,z=p
        a,b,c=mul(size,.5)
        if min(size)<=0:
            raise ValueError((self.tag,size))
        self.prism([(x+a*i,y+b*j,z-c) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],(0,0,2*c),mat,tint)

    def beam(self,a,b,w,d,mat,tint=WHITE,axis=(0,0,1)):
        line=sub(b,a)
        side=mul(unit(cross(line,axis)),w*.5)
        out=mul(unit(cross(line,side)),d*.5)
        self.prism([add(a,add(mul(side,i),mul(out,j))) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],line,mat,tint)

    def tube(self,a,b,r,mat,tint=WHITE,n=8):
        line=sub(b,a)
        x=unit(cross(line,(1,0,0) if abs(unit(line)[2])>.9 else (0,0,1)))
        y=unit(cross(line,x))
        self.prism([add(a,add(mul(x,r*cos(2*pi*k/n)),mul(y,r*sin(2*pi*k/n)))) for k in range(n)],line,mat,tint)

    def p(self,u,z,d):
        return self.plan.point(self.wall,u,z,d)

    def board(self,u,z,d,w,h,t,mat,tint=WHITE):
        self.box(self.p(u,z,d),(w,t,h) if self.wall in "NS" else (t,w,h),mat,tint)

    def stripe(self,a,b,d,width,depth,mat,tint=WHITE):
        self.beam(self.p(*a,d),self.p(*b,d),width,depth,mat,tint,(*NORMAL[self.wall],0))

    def wall_prism(self,loop,start,end,mat,tint=WHITE):
        self.prism([self.p(u,z,start) for u,z in loop],mul((*NORMAL[self.wall],0),end-start),mat,tint)

    def uv_chart(self,point,side):
        if side is None:
            return (.99,.99)
        u=dot(BASIS[side],point[:2])/self.plan.span(side)+.5
        v=point[2]/(self.plan.ridge if side in "EW" else self.plan.eaves)
        i=CHART.index(side)
        return (i%2*.5+(8+324*min(1,max(0,u)))/1024,
                i//2*.5+(500-492*min(1,max(0,v)))/1024)

    def pane(self,o):
        self.window=len(self.instances)+1
        self.instances[self.window]=(self.wall,o,self.roll(self.tag+"/linen").uniform(.05,.95))
        # The panes have solid returns with a separate dark surround in the same reveal.
        self.board(o.mid,(o.sill+o.head)/2,-.205,o.width-.076,o.head-o.sill-.079,.024,"Glass")
        self.window=0
