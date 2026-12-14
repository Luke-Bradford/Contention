"""District composition test in metres. The plan is independent of the Brodek data."""
import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Lot:
    x: float
    y: float
    span: float
    depth: float
    floors: int
    family: str
    q: int = 0

    def bounds(self):
        w,d = (self.depth,self.span) if self.q%2 else (self.span,self.depth)
        return self.x-w/2,self.y-d/2,self.x+w/2,self.y+d/2


XS = (-603,-472,-330,-163,0,152,310,476,614)
YS = (-433,-266,-128,0,155,274,440,582,727)


def plan(seed=702):
    """Different patterns of tenure. Preserve street walls along the spine and yards behind."""
    rng = random.Random(seed)
    buildings=[]
    plots=[]
    for i,(x,endx) in enumerate(zip(XS,XS[1:])):
        a,b = x+(23 if x==0 else 11),endx-(23 if endx==0 else 11)
        for j,(y,endy) in enumerate(zip(YS,YS[1:])):
            c,d = y+11,endy-11
            w,h=b-a,d-c
            if (i,j)==(4,3):
                kind="court"
            elif (i,j) in ((3,4),(2,2),(5,6)):
                kind="park"
            elif i in (0,7) or (i in (1,6) and j in (1,2,6,7)):
                kind="villas"
            elif (i,j) in ((3,3),(3,6),(5,5),(4,7),(4,1),(2,3)):
                kind="estate"
            elif (i,j) in ((4,4),(5,2),(2,4),(5,3),(3,1)):
                kind="towers"
            elif i==1 or (i==5 and j==0):
                kind="depot"
            else:
                kind=rng.choice(("court","estate","perimeter","perimeter","villas","towers"))
            plots.append((a,b,c,d,kind))

            def add(u,v,span,depth,floors,family,q=0):
                buildings.append(Lot(a+u,c+v,span,depth,floors,family,q))

            if kind=="estate":
                # A continuous L-shaped range with two different storey heights.
                f=rng.choice([5,7,8,9])
                add(10,h/2,h-6,14,f,"panel",3)
                add((w+19)/2,h-10,w-27,14,f-1,"panel",0)
                add(w-18,20,21,17,rng.choice((4,6,10)),"slab",2)
                add(w*.46,8,31,6,1,"garages")
            elif kind=="towers":
                for k,(u,v) in enumerate(((18,18),(w-19,25),(27,h-27),(w-32,h-21))):
                    add(u,v,rng.choice([22,26,31]),rng.choice([14,16,19]),rng.choice([7,9,11,13]),"slab",(k+i+j)%4)
                add(.52*w,h/2,26,12,1,"shops",2)
            elif kind=="court":
                first=(i,j)==(4,3)
                add(16,10,21,12,4,"twelve" if first else "brick")
                add(54,10,43,13,4,"brick")
                add(w-16,16,24,12,3,"brick",1)
                add(11,h*.5,44,13,4,"brick",3)
                add(w-12,h*.5,36,13,5,"panel",1)
                add(37,h-11,60,13,4,"brick",2)
                add(w-25,h-11,34,12,2,"shops",2)
                add(w*.47,h*.61,41,6,1,"garages")
            elif kind=="perimeter":
                for v,q in ((11,0),(h-11,2)):
                    add(.24*w,v,.44*w,14,rng.choice((3,4,5)),"brick",q)
                    add(.75*w,v,.42*w,14,rng.choice((3,4)),"shops" if q==0 and i%2 else "brick",q)
                add(w-11,h/2,h-48,13,4,"panel",1)
                add(11,h/2,h-53,13,3,"brick",3)
                add(w*.51,h*.48,32,7,1,"garages")
            elif kind=="depot":
                for k in range(3):
                    add(18+k*(w-36)/2,h*.41,h*.68,23,rng.choice([1,2]),"hall",1)
                add(.5*w,h-13,w*.64,14,2,"shops",2)
            elif kind=="villas":
                for k in range(4):
                    for l in (0,1,2):
                        add(w*(k+.5)/4+rng.uniform(-3,3),h*(l+.5)/3+rng.uniform(-4,4),16,12,2,"villa",rng.randrange(4))
    return buildings,plots


def conflicts(lots):
    for i,a in enumerate(lots):
        x,y,r,t=a.bounds()
        for b in lots[:i]:
            u,v,p,q=b.bounds()
            if min(r,p)>max(x,u) and min(t,q)>max(y,v):
                yield a,b


def open_strips(start,end,across,width,obstacles,vertical=False):
    """Leave a margin at each facade when running footways and parking strips."""
    ranges=[(start,end)]
    for x,y,u,v in obstacles:
        if vertical:
            x,y,u,v=y,x,v,u
        if v<across-width/2 or y>across+width/2:
            continue
        ranges=[(a,b) for p,q in ranges for a,b in ((p,min(q,x-1.5)),(max(p,u+1.5),q)) if b-a>3]
    return ranges


def residential(m,lot,seed):
    """Mid-distance facade. Separate casements, returns, parapets and balcony silhouettes."""
    r=random.Random(seed)
    w,d,n,f=lot.span,lot.depth,lot.floors,lot.family
    if f=="hall":
        return warehouse(m,lot,r)
    if f=="garages":
        return garages(m,lot,r)
    box=m.box
    pitch = f=="brick" and r.random()<.81
    parapet = r.uniform(.42,.98)
    z0=.47
    top=n*3+z0
    wall=r.choice(["Sand","Silt","Cream","Mint","Limestone","Silt"])
    if f=="brick":
        wall=r.choice(["Brick","Brick","Brick","Umber","Limestone"])
    accent=r.choice(["Limestone","Silt","Ochre","Petrol","Dust","Iron"])
    trim=r.choice(["Stone","Lime","Tin","Stone"])
    m.group="Envelope"
    box("Base",-w/2,-d/2,.015,w/2,d/2,z0)
    box(wall,-w/2,-d/2,z0,w/2,d/2,top)
    for side in range(4):
        length,dep=(w,d) if not side%2 else (d,w)
        bays=max(3,round(length/r.choice([2.78,3.09,3.32])))
        dx=length/bays
        m.frame(side,dep/2)
        m.group="Elevation"+str(side)
        if side%2 and f in ("brick","panel"):
            for j in (-.44,.44):
                box("Base",length*j-.065,-.137,.25,length*j+.065,0,top)
            if f=="panel":
                box(accent,-length*.42,-.045,z0,length*.42,0,top)
                for i in range(n):
                    z=z0+3*i
                    box("Base",-length/2,-.062,z,length/2,0,z+.042)
            continue
        stride=r.randint(4,6)
        offset=r.randint(0,stride-1)
        for j in range(bays):
            x=-length/2+dx*(j+.5)
            stair=j%stride==offset and side%2==0
            balcony=(j+1)%stride==offset and side%2==0
            if f=="slab" and j in (0,bays-1):
                balcony=True
            if stair and f!="brick":
                box(accent,x-dx*.475,-.176,z0,x+dx*.475,-.002,top)
            if j%stride==0:
                u=x-dx*.46
                box("Base",u-.049,-.107,.19,u+.049,0,top)
            paneW=dx*(.63 if not stair else .39)
            for i in range(n):
                z=z0+3*i
                if (stair or f=="shops") and i==0:
                    hw=dx*(.46 if f=="shops" else .332)
                    box("Smoke",x-hw,-.218,.074,x+hw,-.004,z+2.28)
                    box(trim,x-.045,-.237,.06,x+.045,-.22,z+2.27)
                    box("Stone",x-hw-.22,-1.5,z+2.31,x+hw+.22,.01,z+2.51)
                    box("Base",x-hw,-.88,.03,x+hw,.01,.24)
                    if f=="shops":
                        box(accent,x-dx/2,-.37,z+2.33,x+dx/2,-.14,z+2.785)
                    continue
                deck=balcony and i>0 and f!="shops"
                glazed=deck and r.random()<(.67 if f!="brick" else .31)
                y=-1.14 if glazed else -.22 if stair else -.031
                b=z+(.904 if not stair else .24)
                h=z+(2.37 if not stair else 1.97)
                a=x-(dx*.453 if glazed else paneW/2)
                e=2*x-a
                sash=r.choice([trim,trim,trim,"Base","Iron"])
                box(sash,a-.061,y-.016,b-.085,e+.061,y+.031,h+.073)
                pane=r.choice(["Dark","Dark","Smoke","Glint","Pane","Sheer","Pane","Glint","Smoke"])
                if r.random()<.018:
                    pane="Candle"
                box(pane,a,y-.038,b,e,y-.01,h)
                box(sash,x-.043,y-.062,b,x+.043,y-.03,h)
                if r.random()<.48:
                    box(r.choice(["Linen","Drape","Stone"]),a,y-.054,h-r.uniform(.21,1.18),x-.055,y-.036,h)
                if not glazed and not stair:
                    box("Tin",a-.094,y-.161,b-.096,e+.094,y+.033,b-.051)
                if deck:
                    v=dx*.462
                    box("Stone",x-v,-1.24,z-.139,x+v,.02,z+.047)
                    box(r.choice([accent,"Base","Stone","Petrol","Limestone"]),x-v,-1.18,z,x+v,-1.042,b)
                    for u in (x-v,x+v):
                        box("Stone",u-.044,-1.18,z,u+.044,.005,h+.18 if glazed else b)
                    box("Iron",x-v,-1.22,b-.015,x+v,-1.1,b+.047)
                    if i==n-1 and glazed:
                        box("Zinc",x-v,-1.22,h+.126,x+v,0,h+.239)
                if r.random()<.074:
                    box("Stone",x+.05,-.53,b-.62,x+.82,.018,b-.155)
        if f=="panel":
            for i in range(n):
                box("Base",-length/2,-.055,z0+3*i,length/2,0,z0+3*i+.049)
    m.group="Roof"
    m.frame(0)
    if pitch:
        roof=r.choice(["Slate","Zinc","Tile","Base","Slate"])
        h=top+d*r.uniform(.184,.28)
        L=w/2+.31
        D=d/2+.31
        for sign in (1,-1):
            m.solid(roof,[(sign*x,sign*y,z) for x,y,z in ((-L,-D,top),(L,-D,top),(L-D,0,h),(-L+D,0,h))],.131)
            m.solid(roof,[(sign*x,sign*y,z) for x,y,z in ((L,-D,top),(L,D,top),(L-D,0,h))],.131)
        box("Zinc",-L+D,-.088,h-.06,L-D,.088,h+.077)
        for k in range(1,round(w/6)):
            x=-w/2+k*6
            y=r.choice([-1.85,2.49])
            z=h+r.uniform(.16,.96)
            box("Brick",x-.61,y-.46,top,x+.61,y+.46,z)
            box("Stone",x-.715,y-.54,z,x+.715,y+.54,z+.14)
    else:
        box(r.choice(["Pitch","Slate","Base"]),-w/2,-d/2,top,w/2,d/2,top+.118)
        for side in range(4):
            width,depth=(w,d) if not side%2 else (d,w)
            m.frame(side,depth/2)
            box(wall,-width/2,0,top,width/2,.245,top+parapet)
            box("Tin",-width/2,-.05,top+parapet,width/2,.3,top+parapet+.074)
        m.frame(0)
        for j in range(max(1,round(w/24))):
            x=w*((.5+j)/max(1,round(w/24))-.5)
            y=r.uniform(-1.1,1.9)
            box("Stone",x-1.91,y-1.48,top,x+1.91,y+1.48,top+2.34)
            box("Iron",x-2.02,y-1.61,top+2.34,x+2.02,y+1.61,top+2.53)
        for _ in range(round(w/4)):
            x=r.uniform(-w*.458,w*.458)
            y=r.choice([-4.12,4.11])
            h=top+r.uniform(.61,1.61)
            box("Base",x-.43,y-.37,top,x+.43,y+.37,h)
            box("Zinc",x-.49,y-.405,h,x+.49,y+.405,h+.117)


def garages(m,l,r):
    m.group="Lockups"
    bays=round(l.span/3.4)
    for i in range(bays):
        a=l.span*(i/bays-.5)
        b=a+l.span/bays
        h=r.uniform(2.34,2.58)
        m.box("Base",a,-2.83,0,b,2.83,h)
        m.box(r.choice(["Petrol","Oxide","Base","Slate"]),a+.14,-2.9,.12,b-.14,-2.82,h-.19)
        m.box(r.choice(["Oxide","Silt","Tin","Zinc"]),a,-3,h,b,3,h+.112)


def warehouse(m,l,r):
    m.group="Workshop"
    w,d,h=l.span/2,l.depth/2,4+l.floors*2
    m.box("Silt",-w,-d,0,w,d,h)
    for side in range(4):
        a,b=(w,d) if side%2==0 else (d,w)
        m.frame(side,b)
        for i in range(int(a/2.8)):
            x=-a+3+i*5.6
            m.box("Dust",x-2.54,-.045,h-2.38,x+2.54,.03,h-.74)
            if i%3==0:
                m.box("Iron",x-2,-.084,.08,x+2,.03,h-2.67)
    m.frame(0)
    for k in range(4):
        y=-d+k*d/2
        m.solid("Zinc",[(-w,y,h),(w,y,h),(w,y+d/2,h+1.74),(-w,y+d/2,h+1.74)],.13)
        m.box("Smoke",-w,y+d/2-.12,h,w,y+d/2,h+1.69)
