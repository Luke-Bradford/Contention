"""Five specific courtyard plots, in metres. The same panel kit serves three addresses."""
from dataclasses import dataclass
from random import Random
from variation import seed
from sky_fittings import loggia, casement, hatch, door, downpipe
from sky_roofs import deck, pitch


@dataclass(frozen=True)
class Part:
    length: float
    floors: int
    south: str
    north: str


@dataclass(frozen=True)
class Plot:
    name: str
    xy: tuple
    original: str
    yaw: int
    width: float
    depth: float
    rise: float
    pigment: tuple
    age: float
    wings: tuple
    ends: tuple
    accent: str
    brick: bool=False

    @property
    def address(self):
        return "tram/court/"+self.name

    def roll(self,group):
        return Random(seed(self.address,group))

    @property
    def tint(self):
        rng=self.roll("limewash")
        return tuple(round(v*rng.uniform(.96,1.04),4) for v in self.pigment)

    def walls(self):
        # Side 0 looks down local -Y, the remaining sides run counterclockwise.
        a=-self.width/2
        for i,part in enumerate(self.wings):
            b=a+part.length
            for side,left,right,pattern in ((0,a,b,part.south),(2,-b,-a,part.north)):
                yield Wall(i,side,left,right,self.depth/2,0,part.floors,pattern)
            for side,index,dist in ((1,i+1,b),(3,i-1,-a)):
                outer=index<0 or index==len(self.wings)
                start=0 if outer else self.wings[index].floors
                if start>=part.floors:
                    continue
                pattern=self.ends[side==3] if outer else "----"
                yield Wall(i,side,-self.depth/2,self.depth/2,dist,start,part.floors,pattern)
            a=b


@dataclass(frozen=True)
class Wall:
    wing: int
    side: int
    a: float
    b: float
    distance: float
    start: int
    stop: int
    layout: str

    @property
    def key(self):
        return f"wing{self.wing}/face{self.side}"

    @property
    def span(self):
        return (self.b-self.a)/len(self.layout)


# H = stair, L = loggia, R = narrow balcony, W = room, K = kitchen,
# P = service window, - = sealed end. Site and section are architectural decisions.
LOTS=(
    Plot("Court",(-26,45),"Exchange",180,36,13,2.94,(.52,.61,.48),1.18,
         (Part(19.5,8,"WKHWWL","LLHWKL"),Part(16.5,5,"WHKLW","LWHWL")),("-PK-","---P"),"Petrol"),
    Plot("Crown",(-7,79),"Estate",0,22,14,2.9,(.86,.62,.31),1.29,
         (Part(22,11,"LWKHKWL","WWLKLLW"),),("-PP-","W--K"),"Oxide"),
    Plot("Foundry",(13,39),"Weavers",180,27,12,3.24,(.69,.62,.54),1.09,
         (Part(27,4,"WKWRHWKW","RWHWWRHW"),),("-WK-","W--W"),"Petrol",True),
    Plot("Canal",(48,44),"Estate",90,22,14,2.98,(.51,.59,.63),.96,
         (Part(9.6,6,"WHL","KWW"),Part(12.4,9,"LKHL","WLKW")),("LHWW","-KK-"),"Faded"),
    Plot("Cooperative",(-71,41),"Estate",-90,22,14,3.06,(.73,.51,.43),1.21,
         (Part(22,7,"RWHWLWW","WHWWRHK"),),("W-K-","WWLL"),"Petrol"),
)
LOTS=tuple(sorted(LOTS,key=lambda p:p.name))
PLINTH=.48


def opening(p,w,lane,row):
    # A ribbon of balconies wraps the top storey of the taller block.
    use=w.layout[lane]
    if use in "LR" and row==0:
        use="W"
    if p.name=="Crown" and row==w.stop-1 and w.side==0 and use=="W":
        use="L"
    return use


def panels(m,p,w):
    m.frame(w.side,w.distance)
    wall="Kiln" if p.brick else "OchreWash"
    b=m.box
    top=PLINTH+w.stop*p.rise
    m.group="Facing"+str(w.side)
    if not w.start:
        b("Plinth",w.a,-.055,.014,w.b,.28,PLINTH)
        b("Dust",w.a,-.094,PLINTH-.081,w.b,.043,PLINTH)
    for row in range(w.start,w.stop):
        bottom=PLINTH+row*p.rise
        ceiling=bottom+p.rise
        if not p.brick:
            b("Dust",w.a,.021,bottom-.005,w.b,.145,bottom+.045)
        for lane in range(len(w.layout)):
            key=f"{w.key}/{row}/{lane}"
            use=opening(p,w,lane,row)
            lo=w.a+lane*w.span
            hi=lo+w.span
            centre=(lo+hi)*.5
            stair=use=="H"
            entry=stair and row==0
            balcony=use in "LR"
            mat="OldPatch" if stair else wall
            if use=="-" or (use=="P" and row%3==0):
                window=None
            else:
                width={"L":1.92,"W":1.86,"K":1.28,"R":1.74,"P":.62,"H":1.52}.get(use,1.42)
                if entry:
                    width=1.89
                elif stair:
                    width=1.32
                elif p.brick and use=="W":
                    width=1.52
                x0=centre-width/2
                x1=centre+width/2
                z0=bottom+(.011 if entry else .072 if balcony else .26 if stair else 1.32 if use=="P" else .885)
                z1=bottom+(2.55 if entry or stair else 2.62 if p.brick else 2.33)
                window=(x0,x1,z0,z1)
            shift=0 if p.brick else .014
            # The panel outline is a real recessed joint. Each window is cut into
            # the skin, with a return on all four sides to the setback frame.
            y=0 if p.brick else p.roll(key+"/joint").uniform(-.008,.009)
            bottom_edge=bottom if entry or p.brick else bottom+.024
            if not p.brick and lane:
                m.face("Dust",lo-.023,lo+.023,.026,bottom,ceiling)
            left=lo+(shift if lane else 0)
            right=hi-(shift if lane+1<len(w.layout) else 0)
            if not window:
                m.face(mat,left,right,y,bottom_edge,ceiling)
            else:
                m.face(mat,left,x0,y,bottom_edge,ceiling)
                m.face(mat,x1,right,y,bottom_edge,ceiling)
                m.face(mat,x0,x1,y,bottom_edge,z0)
                m.face(mat,x0,x1,y,z1,ceiling)
                m.reveal(mat,x0,x1,y,.178,z0,z1)
                m.register(key,w,window,use)
                if entry:
                    door(m,p,centre,z0,z1,width)
                else:
                    casement(m,p,key,window,use)
                    if balcony:
                        loggia(m,p,key,centre,w.span,bottom,ceiling,use=="R",row==w.stop-1)
                    elif use=="K" and p.roll(key+"/plant").random()<.245:
                        hatch(m,centre+.31,z0-.62)
                    if p.brick:
                        b("OldPatch",x0-.126,-.079,z1,x1+.126,.17,z1+.17)
            if stair and not p.brick:
                for x in (lo+.082,hi-.082):
                    b(p.accent,x-.065,-.177,bottom,x+.065,.046,ceiling)
            if not p.brick and row>0 and use in "-WK" and p.roll(key+"/repair").random()<.088:
                # Replacement on the spandrel between the sill and joint.
                patch=p.roll(key+"/skim")
                start=lo+patch.uniform(.14,.93)
                stop=hi-patch.uniform(.16,.97)
                z=bottom+patch.uniform(.28,.66)
                m.quad("OldPatch",[(start,-.017,bottom+.052),(stop,-.017,bottom+.076),
                                    (stop-.028,-.017,z),(start+.03,-.017,z-.037)])
        if p.brick and row in (0,w.stop-1):
            b("OldPatch",w.a,-.124,ceiling-.23,w.b,.038,ceiling-.102)
    if not p.brick:
        b("OchreWash",w.a,-.014,top,w.b,.165,top+.49)
        b("Lip",w.a-.032,-.087,top+.467,w.b+.032,.197,top+.552)
    for lane in range(len(w.layout)+1):
        if lane in (0,len(w.layout)):
            x=w.a+.163 if lane==0 else w.b-.165
            if w.side%2:
                continue
        elif (p.brick and lane==3) or (not p.brick and lane>1 and w.layout[lane-1:lane+1]=="WK"):
            x=w.a+lane*w.span
        else:
            continue
        downpipe(m,x,top+.07,PLINTH+w.start*p.rise if w.start else .18)


def build(m,p):
    m.frame(0)
    for w in p.walls():
        panels(m,p,w)
    m.frame(0)
    a=-p.width/2
    for i,part in enumerate(p.wings):
        b=a+part.length
        z=PLINTH+part.floors*p.rise
        m.group="Deck"+str(i)
        m.box("Dust",a+.246,-p.depth/2+.246,.03,b-.246,p.depth/2-.246,z-.049)
        if p.brick:
            pitch(m,p,a,b,z)
        else:
            deck(m,p,i,a,b,z,part)
        a=b
    m.frame(0)
