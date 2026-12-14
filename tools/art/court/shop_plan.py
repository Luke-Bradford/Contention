"""Measured Brodek shop exterior. Local origin at the southwest corner until export."""
from dataclasses import asdict
from home_plan import Opening,NORMAL,BASIS,feature
from home_mesh import Mesh

KEY="village_shop"
ORIGIN=(526,494)
PLAN=((0,0),(10,0),(10,6),(18,6),(18,14),(0,14))
# W, N, E, S on the two-storey part. The store shares its party wall.
# (normal, plane coordinate, start, stop, top at start, top at stop, pipe locations)
WALLS={"W":("W",0,0,14,7.94,7.94,(.344,13.68)),
       "S":("S",0,0,10,7.94,7.94,()),
       "E":("E",10,0,14,7.94,7.94,(.31,)),
       "N":("N",14,0,10,7.94,7.94,(9.56,)),
       "stockN":("N",14,10,18,4.41,3.46,()),
       "stockS":("S",6,10,18,4.41,3.46,()),
       "stockE":("E",18,6,14,3.46,3.46,(13.64,))}
# Centroid of the 140 and 64 square metre rectangles. The runtime reflects Y.
PIVOT=tuple((140*a+64*b)/204 for a,b in ((5,14),(7,10)))
# The authored shop uses zero at the finished ground. At this level site
# Battle places the model 10 cm below the survey and the terrain 10 cm above.
GRADE=.20


def local(point):
    x,y,z=point
    return x-PIVOT[0],y-PIVOT[1],z+GRADE


def top(wall,u):
    _,_,a,b,h,j,_=WALLS[wall]
    return h+(j-h)*(u-a)/(b-a)


class Shop:
    key=KEY

    def __init__(self):
        self.data=feature("map.json","features",KEY)
        self.plot=feature("dressing.json","buildings",KEY)
        self.walls={w:[] for w in WALLS}
        for entry in self.plot["entrances"]:
            face=entry["side"]
            axis=0 if face in "NS" else 1
            mid=entry["cell"][axis]*2+1-ORIGIN[axis]
            kind=entry["kind"]
            spec={"shopfront":(2.16,.168,3.08),"door":(1.21,.16,2.511),
                  "entry_window":(1.67,.944,2.667)}[kind]
            self.walls[face].append(Opening(kind,mid,*spec,tuple(entry["cell"])))
        def add(w,kind,mid,width,sill=4.553,head=6.346):
            self.walls[w].append(Opening(kind,mid,width,sill,head))
        for x in (3.15,10.85):
            add("W","display",x,4.6,.54,3.08)
        add("W","flat",2.11,2.187)
        # The map's service drop ends at roughly (526,499,5). Reserve a
        # pier here, clear of the sill and the two display transoms.
        add("W","flat",5.998,1.542)
        add("W","rail",8.633,2.456,4.167)
        add("W","flat",12.029,1.716)
        add("S","high",2,.911,1.739,2.67)
        add("S","flat",2.282,1.741)
        add("S","flat",4.955,1.588)
        add("S","high",8.307,.824,5.21,6.21)
        add("N","flat",2.1,2.096)
        add("N","flat",5,1.714)
        add("N","high",7.934,.943,5.211,6.211)
        add("N","high",7.934,.93,1.655,2.61)
        add("E","flat",2.897,1.984)
        add("E","stair",4.898,1.079,3.005,5.564)
        add("E","high",8.888,1.25,5.303,6.331)
        add("E","flat",11.826,1.801,4.886)
        add("stockN","strip",13.031,3.937,1.974,3.023)
        add("stockS","strip",15.045,3.175,2.005,2.9)
        add("stockE","strip",9.265,3.995,1.843,2.811)
        self.check()

    def check(self):
        if (self.data["polygon"]!=[[ORIGIN[0]+x,ORIGIN[1]+y] for x,y in PLAN]
            or self.plot["front"]!="W" or self.data["height_m"]!=8
            or self.data["construction"]["roof"]!="felt_on_slab"
            or [(v["roof"],v["eaves_m"],v["ridge_m"]) for v in self.plot["parts"]]!=
               [("flat",7.5,8),("mono",3.5,4.5)]):
            raise ValueError("Recheck the shop survey")
        if set((w,o.mid,o.kind) for w,O in self.walls.items() for o in O if o.cell)!={
            ("E",3,"door"),("W",7,"shopfront"),("N",5,"entry_window"),("S",5,"entry_window")}:
            raise ValueError("Map entrances changed")
        for w,rows in self.walls.items():
            _,_,a,b,_,_,pipes=WALLS[w]
            for i,o in enumerate(rows):
                l,r,z,t=o.rect()
                if not a+.44<l<r<b-.44 or not 0<z<t<min(top(w,l),top(w,r))-.158:
                    raise ValueError((w,o))
                if any(l-.123<p<r+.123 for p in pipes):
                    raise ValueError("Pipe crosses opening")
                for other in rows[:i]:
                    L,R,Z,T=other.rect()
                    if min(r,R)+.2>max(l,L) and min(t,T)+.24>max(z,Z):
                        raise ValueError((w,o,other))

    def chart(self,w):
        side,_,a,b,h,t,pipes=WALLS[w]
        return dict(index=list(WALLS).index(w),normal=[*NORMAL[side],0],span=b-a,height=max(h,t),
                    pipes=[x-a for x in pipes],top=[[0,h],[b-a,t]],
                    windows=[dict(kind="door" if o.kind in ("door","shopfront") else "window",
                               x=o.mid-a,width=o.width,sill=o.sill,head=o.head) for o in self.walls[w]])

    def describe(self):
        return dict(data=self.data,plot=self.plot,pivot=[x+y for x,y in zip(ORIGIN,PIVOT)],
                    openings={w:[asdict(o) for o in rows] for w,rows in self.walls.items()})


class ShopMesh(Mesh):
    def __init__(self):
        super().__init__(Shop())
        self.elevation=None
        self.pane_ids={}
        self.details={}

    def begin(self,w,tag):
        self.elevation=w
        self.section(tag,WALLS[w][0] if w else None)

    def p(self,u,z,d):
        n=WALLS[self.elevation][1]
        i,j=NORMAL[self.wall]
        return (n+i*d,u,z) if i else (u,n+j*d,z)

    def face(self,ids,mat,tint):
        super().face(ids,mat,tint)
        data=self.faces[-1]
        self.faces[-1]=(*data[:3],self.elevation,data[4])

    def glass(self,number,mid,z,depth,w,h,tint):
        # Single-sided sheet with outward-facing normal. The material draws both sides.
        k=len(self.points)
        loop=[self.p(mid+u*w/2,z+v*h/2,depth) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.points.extend(loop if self.wall in "ES" else reversed(loop))
        self.window=number
        self.face(range(k,k+4),"Glass",tint)
        self.window=0


def weather_uv(point,w):
    if not w:
        return (.975,.975)
    i=list(WALLS).index(w)
    side,_,a,b,h,t,_=WALLS[w]
    n=0 if BASIS[side][0] else 1
    u=(point[n]-a)/(b-a)
    v=point[2]/max(h,t)
    return ((i%4*1024+16+648*min(1,max(0,u)))/4096,
            (i//4*1024+16+984*(1-min(1,max(0,v))))/2048)
