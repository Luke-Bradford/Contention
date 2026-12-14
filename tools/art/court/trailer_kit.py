"""Original farm and market trailers. Coordinates in metres, drawbar along +X."""
from dataclasses import dataclass
from math import cos,sin,pi,atan2,hypot
from random import Random
from saloon_kit import box,beam,pipe,lathe
from variation import seed

TAU=2*pi

# Vertex albedo and roughness. Metallic detail uses the high half of alpha.
ENAMEL={
    "Blue":(.059,.189,.178),"BluePale":(.105,.243,.214),"Patch":(.162,.269,.243),
    "Oxide":(.317,.085,.031),"Burnt":(.216,.054,.026),"Ochre":(.44,.193,.037),
    "Frame":(.072,.081,.073),"Strap":(.145,.148,.127),"Green":(.118,.151,.083)}
BOARDS={
    "Bed":(.252,.173,.096),"Grey":(.211,.18,.135),"Spare":(.303,.22,.139),
    "Crate":(.425,.306,.155),"Gold":(.344,.235,.131),"Old":(.169,.134,.089),
    "Faded":(.075,.162,.152),"OchreWood":(.37,.154,.036),"Half":(.255,.097,.034)}
PARTS={
    "Steel":((.176,.155,.119),.62,1),"Zinc":((.364,.328,.249),.5,1),
    "Dark":((.039,.036,.031),.72,1),"Black":((.018,.019,.018),.82,0),
    "Mud":((.055,.045,.033),.91,0),"Rubber":((.027,.026,.024),.84,0),
    "Wire":((.123,.108,.073),.45,1),"White":((.657,.587,.433),.27,0),
    "Stop":((.302,.013,.006),.27,0),"Amber":((.535,.123,.009),.315,0),
    "RedLens":((.508,.025,.008),.21,0),"Honey":((.699,.224,.012),.247,0),
    "Milky":((.384,.336,.236),.33,0),"Plate":((.361,.352,.272),.52,0),
    "Cord":((.27,.235,.169),.84,0),"Canvas":((.074,.107,.097),.9,0),
    "Seam":((.132,.161,.121),.88,0),"Rim":((.388,.326,.228),.51,1)}
SLOTS=("Enamel","Boards","Parts")


@dataclass(frozen=True)
class Body:
    farm:bool
    # x limits of bed, coupling tip, half bed width, deck level, board courses.
    back:float
    head:float
    tip:float
    w:float
    floor:float
    courses:int
    axles:tuple
    tyre:float
    track:float
    clearance:float

    @property
    def centre(self):
        return (self.back+self.head)/2
    @property
    def length(self):
        return self.head-self.back
    @property
    def top(self):
        return self.floor+self.courses*.156+.042
    @property
    def paint(self):
        return "Oxide" if self.farm else "Blue"
    @property
    def posts(self):
        n=4 if self.farm else 3
        return tuple(self.back+.038+(self.length-.076)*j/n for j in range(n+1))


SHOP=Body(False,-2.024,.871,2.087,.774,.834,3,(-.789,),.341,.883,.068)
FARM=Body(True,-2.902,1.56,2.99,1.016,1.007,5,(-1.345,-.308),.419,.868,.037)


def wheel(b,body,x,s):
    farm=body.farm
    r=body.tyre
    z=r+body.clearance
    y=body.track*s
    side=.132 if farm else .098
    hub=.527*r
    def turn(profile,mat,n=32):
        lathe(b,x,y,z,s,profile,mat,n)
    def disc(d1,d2,radius,mat,n=20,dx=0,dz=0):
        b.tube((x+dx,y+s*d1,z+dz),(x+dx,y+s*d2,z+dz),radius,mat,n)
    # Rounded casing, protruding bead, narrow raised stripe, broad flat crown.
    turn([(r*q,side*a) for q,a in ((.519,-.77),(.61,-.99),(.76,-1),(.885,-.95),
          (.956,-.82),(.979,-.695),(.979,.695),(.956,.82),(.882,.964),(.74,1),
          (.652,.977),(.565,.89),(.519,.771))],"Rubber")
    for q in (.62,.843):
        turn([(q*r,.928*side),((q+.018)*r,.975*side),((q+.014)*r,1.004*side),
              (q*r,1.007*side)],"Mud" if q<.7 else "Black",28)
    # Short opposing tread blocks. The field tyres have lugs and an open centre.
    n=24 if farm else 34
    for j in range(n):
        for u in (-1,1):
            a=(j+u*.123)*TAU/n
            box(b,(x+r*.985*cos(a),y+u*side*.37,z+r*.985*sin(a)),
                (.031 if farm else .016,side*.944,.046 if farm else .03),
                "Mud" if (j+u*3)%13==0 else "Rubber",(u*(.46 if farm else .23),-a,0.))
    disc(-side*.71,side*.28,hub*.988,"Black",24)
    turn([(hub*radius,side*depth) for radius,depth in
          ((.72,.48),(.928,.61),(.949,.79),(1.019,.86),(1.026,.971),
           (.992,1.01),(.928,.962),(.876,.756),(.746,.693))],"Rim")
    # Dish with recessed vents, stepped spindle and lug pattern.
    turn([(.31*hub,.44*side),(.76*hub,.48*side),(.815*hub,.64*side),
          (.73*hub,.694*side),(.528*hub,side*.867),(.317*hub,side*.88)],"Rim")
    disc(.37*side,side*1.01,hub*.336,"Steel",14)
    disc(.986*side,1.146*side,hub*.26,"Dark",12)
    disc(side*1.13,side*1.19,hub*.223,"Steel",12)
    for i in range(6 if farm else 5):
        d=TAU/(6 if farm else 5)
        a=i*d+.88*x
        for pos,rad,lo,hi,mat in ((a,.431,.849,.989,"Dark"),(a+.5*d,.706,.68,.734,"Black")):
            disc(lo*side,hi*side,hub*(.069 if mat=="Dark" else .118),mat,8,
                 hub*rad*cos(pos),hub*rad*sin(pos))
    box(b,(x,y-s*.17,z+.038),(.173,.095,.151),"Dark")
    for j in range(3):
        h=z+.071+.017*j
        for u in (-1,1):
            beam(b,(x,y-s*.213,h),(x+.445*u,y-s*.213,h+.093-.017*j),.062,.016,"Steel")
    if not farm:
        # Formed mudguard with a rolled edge and a flexible rear flap.
        path=[(x+dx,y,z+dz) for dx,dz in ((-.476,.083),(-.397,.254),(-.251,.383),
                                            (-.18,.411),(.186,.411),(.263,.391),(.424,.215),(.47,.084))]
        for p,q in zip(path,path[1:]):
            beam(b,p,q,.263,.025,"Strap")
        pipe(b,[(a,v+s*.128,h-.006) for a,v,h in path],.015,"Zinc")
        box(b,(x-.474,y,z-.069),(.021,.234,.316),"Black",(0,-.063,0))


def frame(b,t):
    z=t.floor
    c=t.centre
    for s in (-1,1):
        box(b,(c,s*.54,z-.157),(t.length-.12,.1,.175),"Frame")
        box(b,(c,s*.54,z-.244),(t.length-.11,.125,.012),"Dark")
        for x in t.axles:
            wheel(b,t,x,s)
            for u in (-1,1):
                box(b,(x+u*.412,s*.661,z-.221),(.062,.109,.19),"Frame")
                b.tube((x+u*.412,s*.518,z-.192),(x+u*.412,s*.697,z-.192),.036,"Dark")
        coupling=(t.tip-.197,s*.021,.492)
        beam(b,(t.head-.58,s*.524,z-.189),coupling,.086,.109,"Frame")
        beam(b,(t.head-.139,s*.474,z-.157),coupling,.044,.036,"Strap")
    for x in t.axles:
        h=t.tyre+t.clearance
        b.tube((x,-t.track,h),(x,t.track,h),.076,"Dark",12)
    for x in t.posts:
        box(b,(x,0,z-.108),(.095,t.w*2,.127),t.paint)
    b.tube((t.tip-.314,0,.49),(t.tip-.036,0,.49),.059,"Zinc",12)
    box(b,(t.tip-.064,0,.484),(.122,.138,.063),"Steel")
    beam(b,(t.tip-.089,0,.549),(t.tip-.214,0,.633),.027,.031,"Zinc")
    b.tube((t.tip-.24,-.049,.636),(t.tip-.24,.049,.636),.026,"Dark")
    # Landing leg supports the unhitched drawbar.
    x=t.tip-.358
    b.tube((x,.089,.612),(x,.089,.207),.044,"Steel")
    # Seat the shoe in the local yard. The grocer uses a gravel apron.
    shoe=t.clearance+(.006 if t.farm else .023)
    b.tube((x,.089,.211),(x,.089,shoe),.031,"Zinc")
    box(b,(x,.089,shoe),(.208,.165,.018),"Dark")
    pipe(b,[(x,.089,.60),(x,.089,.669),(x,.178,.669),(x,.178,.73)],.012,"Dark")
    pipe(b,[(t.head-.2,-.405,z-.188),(t.head+.39,-.242,.506),
            (t.tip-.235,-.081,.453),(t.tip-.173,-.098,.338),(t.tip-.026,-.066,.364),
            (t.tip-.061,-.043,.461)],.012,"Black")
