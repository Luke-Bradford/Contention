"""Measured openings on the last two unmapped building meshes. Coordinates in map metres."""
from dataclasses import asdict,dataclass
import json
from pathlib import Path

DATA=Path(__file__).resolve().parents[3]/"data/maps/greybox_01"
# Short wall axis along map Y. Long wall axis along X. Positive depth points outdoors.
NORMAL={"E":(1,0),"N":(0,1),"W":(-1,0),"S":(0,-1)}
BASIS={"E":(0,1),"N":(1,0),"W":(0,1),"S":(1,0)}
CHART=tuple(NORMAL)
KEYS=("village_cottage","village_barn")


@dataclass(frozen=True)
class Opening:
    kind:str
    mid:float
    width:float
    sill:float
    head:float
    cell:tuple=()

    def rect(self):
        return (self.mid-self.width/2,self.mid+self.width/2,self.sill,self.head)


def feature(path,field,key):
    return next(a for a in json.loads((DATA/path).read_bytes())[field] if a["id"]==key)


class Plan:
    def __init__(self,key):
        if key not in KEYS:
            raise ValueError(key)
        self.key=key
        self.barn=key==KEYS[1]
        feature_row=feature("map.json","features",key)
        dressing=feature("dressing.json","buildings",key)
        self.polygon=feature_row["polygon"]
        self.construction=feature_row["construction"]
        self.front=dressing["front"]
        part,=dressing["parts"]
        if part["polygon"]!=self.polygon or part["roof"]!="gable":
            raise ValueError("Resurvey gable")
        (x,y),(r,b),(s,t),(u,v)=self.polygon
        if not (x==u and y==b and r==s and t==v and x<r and y<t):
            raise ValueError("Resurvey plan")
        self.centre=((x+r)*.5,(y+t)*.5)
        self.half=((r-x)*.5,(t-y)*.5)
        self.eaves=part["eaves_m"]
        self.ridge=part["ridge_m"]
        self.pitch=(self.ridge-self.eaves)/self.half[1]
        self.entry=dressing["entrances"]
        self.walls={side:[] for side in CHART}
        # Each indexed cell centre gives a station along the wall, even when the
        # cell itself is just outside. Never centre a door by eye on the elevation.
        for e in self.entry:
            side=e["side"]
            axis=0 if side in "NS" else 1
            station=e["cell"][axis]*2+1-self.centre[axis]
            size={"door":(1.015,.177,2.255),"big_door":(3.36,.072,3.528),
                  "entry_window":(1.204,.94,2.27) if not self.barn else (1.29,.86,2.019)}[e["kind"]]
            self.walls[side].append(Opening(e["kind"],station,*size,tuple(e["cell"])))
        self.pipes={side:[] for side in CHART}
        if self.barn:
            if (self.half,self.eaves,self.ridge,self.front,self.construction.get("upper_from_m"))!=((6.,4.),4,7,"W",2.5):
                raise ValueError("Resurvey barn")
            for wall,positions in (("N",(-4.217,2.94)),("S",(-4.14,3.653)),("E",(2.17,))):
                for c in positions:
                    self.walls[wall].append(Opening("light",c,1.197,1.382,2.064))
            self.pipes["N"]=[5.51]
        else:
            if (self.half,self.eaves,self.ridge,self.front)!=((4.5,3.5),3.5,7,"E"):
                raise ValueError("Resurvey cottage")
            for wall,items in (("E",[(1.676,1.183),(-2.253,.653)]),
                               ("S",[(1.761,1.62)]),("N",[(1.93,1.278)]),("W",[(1.979,.855)])):
                for c,width in items:
                    self.walls[wall].append(Opening("window",c,width,1.347 if width<.8 else .94,2.27))
            for side in "EW":
                self.walls[side].append(Opening("attic",0,.764,4.061,5.135))
            self.pipes["S"]=[-4.09]
            self.pipes["N"]=[4.045]
        self.check()

    def span(self,side):
        return 2*self.half[0 if side in "NS" else 1]

    def point(self,side,u,z,d=0):
        n,t=NORMAL[side],BASIS[side]
        return tuple(n[i]*(self.half[i]+d)+t[i]*u for i in (0,1))+(z,)

    def top(self,side,u):
        return self.ridge-abs(u)*self.pitch if side in "EW" else self.eaves

    def check(self):
        if len(self.entry)!=4 or set(e["side"] for e in self.entry)!=set(CHART):
            raise ValueError("Need four distinct entry faces")
        for side,openings in self.walls.items():
            for j,o in enumerate(openings):
                a,b,l,r=o.rect()
                if not (-self.span(side)*.5<a<b<self.span(side)*.5 and 0<=l<r<min(self.top(side,s) for s in (a,b))):
                    raise ValueError((side,o))
                for other in openings[:j]:
                    p,q,m,n=other.rect()
                    if min(b,q)>max(a,p) and min(n,r)>max(l,m):
                        raise ValueError("Overlapping openings")
                if any(a-.1<pipe<b+.1 for pipe in self.pipes[side]):
                    raise ValueError("Pipe crosses opening")

    def chart(self,side):
        length=self.span(side)
        half=length*.5
        high=self.ridge if side in "EW" else self.eaves
        return dict(index=CHART.index(side),span=length,height=high,normal=list(NORMAL[side])+[0],
                    top=[(x+half,self.top(side,x)) for x in (-half,0,half)],
                    windows=[dict(x=o.mid+half,width=o.width,sill=o.sill,head=o.head,
                                  kind="door" if "door" in o.kind else "window") for o in self.walls[side]],
                    pipes=[x+half for x in self.pipes[side]])

    def describe(self):
        return dict(id=self.key,centre=self.centre,polygon=self.polygon,front=self.front,
                    eaves=self.eaves,ridge=self.ridge,construction=self.construction,
                    openings={s:[asdict(o) for o in self.walls[s]] for s in CHART})
