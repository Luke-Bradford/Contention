"""Laid clay roof. Source GLB axes are east, up, south. Dimensions in metres."""
from dataclasses import dataclass
from math import sin,cos,hypot,pi
from random import Random

HALF=13.34
SPAN=6.34
CREST=9.912
FOOT=4.82732
RUN=hypot(SPAN,CREST-FOOT)
C,S=SPAN/RUN,(CREST-FOOT)/RUN
ROWS,COLS=28,110
GAUGE=RUN/ROWS
WIDTH=2*HALF/COLS
OX,OZ=-.000015258789,.000030517578
NORTH,SOUTH=-1,1
DARK=(.027,.021,.017)
LATH=(.113,.067,.038)
# Distances along and down the north roof. Each outline is closed around a different tile.
SITES={"Slip":(-6.19,4.98,.791,.64),"Tear":(6.97,1.73,1.258,.966)}
CONTENTS={"Laid":(),"Slip":("Slip",),"Tear":("Tear",),"Both":("Slip","Tear")}


def point(side,x,s,h=0):
    return (x+OX,CREST-s*S+h*C,OZ+side*(s*C+h*S))


def tint(col,value):
    return tuple(c*value for c in col)


def assess(side,x,s):
    """Distance in local radii. Keep the same blemish through all LODs and combinations."""
    if side!=NORTH:
        return None,100.
    candidates=[]
    for key,(u,v,a,b) in SITES.items():
        dx,ds=x-u,s-v
        rim=hypot((dx-.23*ds)/a,ds/b)
        rim+=.083*sin(x*16+s*3)+.129*sin(s*10-x*4)+.088*cos(s*6+x*11)
        candidates.append((rim,key))
    d,k=min(candidates)
    return k,d


@dataclass(frozen=True)
class Piece:
    side:int
    i:int
    row:int
    x:float
    s:float
    colour:tuple
    press:float
    shift:float
    width:float
    wear:float
    site:str
    distance:float

    def condition(self,state):
        if self.site in CONTENTS[state]:
            if self.distance<.81:
                return "lost"
            if self.distance<1.055:
                return "broken"
            if self.distance<1.26:
                return "lift"
        return "set"


def repair_centre(side,address=0):
    """Address 0 is the surveyed farm. A repeat gets its own earlier repair."""
    if address==0:
        return (-3.51,2.68) if side<0 else (4.17,5.31)
    rng=Random(f"clay-repair/{address}/{side}")
    return rng.uniform(-HALF+1.5,HALF-1.5),rng.uniform(1.23,RUN-1.3)


def course(side,i,row,address=0):
    x,s=(i+.5)*WIDTH-HALF,(row+.5)*GAUGE
    rng=Random(12988411+(side+1)*87131+row*COLS+i+address*524287)
    site,d=assess(side,x,s)
    # Most tiles share a kiln batch. A former leak was patched in a stepped group.
    cx,cs=repair_centre(side,address)
    dx=x-cx
    dy=s-cs
    repair=abs(dx+.29*dy)+.62*abs(dy)+rng.uniform(-.28,.28)<.665
    drift=.115*sin(.86*x+.7*s)+.067*sin(s*2.21-.36*x)+.061*cos(2.46*x-s)
    tone=rng.triangular(.72,1.23,.97)+drift
    if rng.random()<.035:
        tone*=rng.choice((.57,1.29))
    grade=rng.triangular(-1.,1.,0)
    col=(.29+.035*grade,.095+.026*grade,.048+.018*grade)
    if repair:
        col=(.363,.123,.059)
        tone=rng.uniform(.91,1.16)
    if address:
        # Different salvage batches without changing the size or profile of the cover.
        tinting=sin(address*19.73)
        col=(col[0]*(1+.17*tinting),col[1]*(1-.081*tinting),col[2]*(1-.109*tinting))
        tone*=.91+.125*cos(address*3.66)
    if side==NORTH:
        tone*=.85
    return Piece(side,i,row,x,s,tint(col,tone),rng.uniform(-.003,.004),rng.uniform(-.004,.004),
                 rng.uniform(.991,.999),rng.random(),site,d)


def pieces(address=0):
    for side in (NORTH,SOUTH):
        for row in range(ROWS):
            for i in range(COLS):
                yield course(side,i,row,address)


def cover(mesh,p,lod,state):
    """Each tile has a lifted lip and raised roll. Detail decimates within the same cell."""
    flag=p.condition(state)
    if flag=="lost":
        return
    broken=flag=="broken"
    lift=flag=="lift"
    side,x,s=p.side,p.x,p.s
    jitter=sin(p.i*3.245+p.row*1.75)
    half=WIDTH*.5*p.width
    toe=s+GAUGE*.5+p.shift+.008
    tip=toe+(.073+.043*jitter if lift else 0)
    head=s-GAUGE*.5-.004
    offset=p.press+.0018*sin(.411*x)
    if p.row==0:
        head=.065
    if p.row==ROWS-1:
        tip+=.008
    if lod==0:
        shape=((0,.004,.74),(.166,.0,.98),(.46,-.002,1.),(.689,.004,.91),
               (.836,.021,.97),(.935,.026,1.),(1,.019,.72))
    elif lod==1:
        shape=((0,.003,.77),(.442,-.001,1.),(.872,.021,.963),(1,.012,.69))
    else:
        shape=((0,.0,.83),(1,.0,.946))
    top,front=[],[]
    for k,h,shade in shape:
        u=x+(k*2-1)*half
        end=tip+p.shift*(k-.5)
        if broken:
            # A separate, repeatable fracture profile for each address. Reverse
            # the shear on some fragments and vary both depth and chip position.
            t=k if cos(p.i*21.03-p.row*7.07)>0 else 1-k
            base=.205+.082*sin(p.i*6.67-p.row*5.18)
            rake=.35+.127*cos(p.i*5.75+p.row*7.8)
            end=head+(base+rake*t+.097*sin(t*19+5*jitter))*GAUGE
        elif not lod:
            end-=.006*(2*k-1)**6
            if p.wear>.875 and k<.242:
                end-=.016*(1-k*4.)
        bottom=-.012+h+offset
        high=bottom+.024+(.045+.021*jitter*(1-k) if lift else 0)
        top.append((u,head,bottom,shade*.598))
        front.append((u,end,high,shade))
    def quad(a,b,c,d,colour):
        mesh.face(side,(a,b,c,d),colour)
    for j in range(len(top)-1):
        a,b=top[j:j+2]
        d,c=front[j:j+2]
        quad(a,b,c,d,p.colour)
        if lod<2 or flag!="set" or p.row==ROWS-1:
            col=(.385,.172,.084) if broken else tint(p.colour,.64)
            low=lambda v:(v[0],v[1]+.001,v[2]-(.019 if not lift else .026),.496)
            quad(d,c,low(c),low(d),col)
    if not lod or p.i in (0,COLS-1) or p.distance<1.91:
        for idx in (0,-1):
            a,b=top[idx],front[idx]
            drop=lambda t:(t[0],t[1],t[2]-.016,.37)
            seq=(a,b,drop(b),drop(a))
            mesh.face(side,seq if not idx else seq[::-1],tint(p.colour,.487))


def lining(mesh,side,state,lod):
    # Plain felt over the pre-existing soffit. No daylight leak into the closed barn.
    for k in range(19):
        x0,x1=(HALF*(2*n/19-1) for n in (k,k+1))
        col=tint(DARK,1+.096*sin(k*41))
        mesh.face(side,[(x0,0,-.063,.7),(x1,0,-.063,.7),(x1,RUN,-.063,1),(x0,RUN,-.063,1)],col,sheltered=True)
    # Short boards stay attached over the exposed areas. The broken edges share the tile IDs.
    for row in range(ROWS):
        s=(row+.38)*GAUGE
        for i in range(0,COLS,5):
            x=(i+2.5)*WIDTH-HALF
            site,d=assess(side,x,s)
            if d>3.25:
                continue
            broken=site=="Tear" and site in CONTENTS[state] and abs(s-SITES[site][1])<.26 and d<.91
            left,right=x-2.5*WIDTH+.002,x+2.5*WIDTH-.002
            spans=[(left,right)] if not broken else [(left,x-.24),(x+.19,right)]
            for a,b in spans:
                col=tint(LATH,.956+.21*sin(x+4*s))
                h=-.037
                q=[(a,s-.029,h,.56),(b,s-.029,h,.63),(b,s+.029,h,1.),(a,s+.029,h,.91)]
                mesh.face(side,q,col,sheltered=True)
                if lod<2:
                    mesh.face(side,[q[3],q[2],(b,s+.029,-.063,.55),(a,s+.029,-.063,.55)],tint(col,.78),sheltered=True)


def ridge(mesh,lod):
    # Terracotta half-round caps, lapped over the next unit along the long axis.
    count=71
    for j in range(count):
        x0,x1=(HALF*(2*n/count-1) for n in (j,j+1))
        col=tint((.265,.081,.043),.897+.24*cos(27*j))
        steps=(5,3,1)[lod]
        for side in (NORTH,SOUTH):
            def edge(x,r):
                for a in range(steps+1):
                    t=pi*.445*a/steps
                    out=(.171+r)*sin(t)
                    z=CREST-.039+(.111+r)*cos(t)
                    yield (x,(CREST-z)*S+out*C,(z-CREST)*C+out*S,1-.27*(a/steps)**2)
            a=list(edge(x0,.013))
            b=list(edge(x1,0))
            for k in range(steps):
                mesh.face(side,[a[k],b[k],b[k+1],a[k+1]],col)
            for j0 in (0,1):
                if (j0 and j!=count-1) or (not j0 and j and lod==2):
                    continue
                cap=(b if j0 else a)
                low=lambda v:(v[0],v[1]+.022*S,v[2]-.022*C,.5)
                for k in range(steps):
                    q=(cap[k],cap[k+1],low(cap[k+1]),low(cap[k]))
                    mesh.face(side,q[::-1] if j0 else q,tint(col,.644))
