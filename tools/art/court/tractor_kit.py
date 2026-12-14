"""Small civilian farm tractor. One metre per unit, bonnet towards +X."""
from dataclasses import dataclass
from math import cos,sin,pi
from saloon_kit import box,beam,pipe,lathe
from trailer_kit import PARTS as TRIM
from variation import seed

TAU=2*pi
SIDES=(-1,1)
SLOTS=("Enamel","Parts","Glass")
ENAMEL={"Enamel":(.353,.039,.014),"Tint":(.407,.053,.023),"Scuff":(.222,.030,.011),
        "Ivory":(.493,.423,.305),"Casting":(.066,.071,.057),"Step":(.124,.123,.101),
        "Lid":(.171,.144,.074)}
PARTS={**TRIM,"Grip":((.046,.039,.030),.94,0),"Vinyl":((.071,.044,.022),.719,0),
       "Seat":((.143,.092,.049),.839,0),"Mirror":((.373,.452,.487),.14,1),
       "Cream":((.409,.335,.215),.55,0),"Lens":((.63,.581,.432),.18,0),
       "Soot":((.011,.011,.009),.89,0),"Chrome":((.556,.534,.432),.31,1)}
# Paint pigments in linear space. Repairs may leave one lighter replacement panel.
PAINTS={"Pine":(.054,.137,.081),"Lake":(.041,.124,.195),
        "Wheat":(.481,.248,.046),"Carmine":ENAMEL["Enamel"]}
AXLES=((-1.00,.834,.748,.201),(1.102,.736,.444,.124))
FARM="greybox_01/farm_tractor"
EXAMPLES=(FARM,"greybox_01/holding_7","greybox_01/holding_6")


@dataclass(frozen=True)
class Finish:
    key:str
    paint:str
    repair:bool
    box:bool
    beacon:bool
    weights:bool
    exposure:float
    roof:str
    hatch:bool

    def pigment(self,label):
        if label not in ("Enamel","Tint","Scuff"):
            return ENAMEL[label]
        rgb=PAINTS[self.paint]
        if label=="Tint" and self.repair:
            rgb=tuple(.71*x+.29*y for x,y in zip(rgb,ENAMEL["Ivory"]))
        gain={"Enamel":1.,"Tint":1.107,"Scuff":.642}[label]
        return tuple(gain*(ch*(1-.126*self.exposure)+self.exposure*.031) for ch in rgb)


def finish(key):
    def pick(channel,n=2):
        return seed(key,"tractor/"+channel)%n
    return Finish(key,tuple(PAINTS)[pick("paint",4)],pick("hood",5)==0,
                  bool(pick("box")),bool(pick("lamp")),bool(pick("weight")),pick("wear",100)/99,
                  ("Enamel","Step","Ivory","Ivory")[pick("roof",4)],pick("hatch",4)==2)


def wheel(b,i,s,lod):
    x,track,r,w=AXLES[i]
    y,z=s*track,r+.029
    n=(40,24,12)[lod] if i==0 else (32,20,12)[lod]
    def turn(shape,mat):
        lathe(b,x,y,z,s,[(a*r,d*w) for a,d in shape],mat,n)
    def disc(a,d,q,mat,count=n):
        b.tube((x,y+s*a*w,z),(x,y+s*d*w,z),q*r,mat,count)
    if lod==2:
        turn([(.475,-.91),(1.,-.91),(1.,.91),(.475,.91)],"Rubber")
        disc(-.905,.903,.49,"Dark")
        disc(.89,.94,.546,"Cream")
        disc(.93,1.06,.244,"Dark",8)
        return
    outer=.941 if i==0 else .952
    tyre=[(.503,-.67),(.691,-1),(.865,-.952),(outer,-.69),(outer,.69),
          (.865,.952),(.693,1),(.506,.698)]
    if lod==0:
        tyre[1:2]=[(.583,-.905),(.691,-1),(.787,-.993)]
        tyre[-2:-1]=[(.787,.993),(.693,1),(.581,.905)]
    turn(tyre,"Rubber")
    if not lod:
        for ring,depth in ((.823,.982),(.68,1.),(.647,.992)):
            turn([(ring,depth-.063),(ring+.011,depth-.03),
                  (ring+.008,depth+.01),(ring,depth+.01)],"Black")
    # Opposing swept cleats taper into each shoulder. Centre the ground
    # contact on a pair of bars rather than floating over a gap.
    if i==0:
        for j in range(19):
            for h in SIDES:
                t=-pi/2+j*TAU/19
                rings=[]
                for d,da,top in ((.009,0,1.),(.682,.147,.989),(.971,.199,.863))[:3-lod]:
                    rings.append([(x+r*q*cos(t+a+da),y+s*w*h*d,z+r*q*sin(t+a+da))
                                  for a,q in ((-.049,top-.084),(-.033,top),(.035,top),(.053,top-.085))])
                b.loft(rings,"Grip" if (j+h)%6 else "Mud")
    else:
        for d in (-.51,0,.51):
            turn([(.933,d-.144),(.995,d-.101),(1,d+.097),(.933,d+.151)],"Grip")
    # Pressed dish, rolled lip and stepped central hub.
    if not lod:
        turn([(.442,-.724),(.526,-.75),(.545,.824),(.569,.854),(.566,.906),
              (.52,.915),(.48,.83),(.47,.324),(.397,.292),(.261,.682),
              (.156,.732),(.154,.624),(.347,.14),(.445,.118)],"Cream")
        turn([(.445,.295),(.474,.304),(.473,.389),(.447,.36)],"Steel")
    else:
        turn([(.414,-.7),(.552,-.72),(.568,.897),(.503,.87),(.467,.26),(.418,.251)],"Cream")
        disc(.22,.45,.426,"Cream",14)
    disc(-.66,.253,.469,"Dark",16)
    disc(.198,.784,.235,"Steel",16)
    disc(.71,1.032,.148,"Dark",12)
    if not lod:
        disc(.99,1.081,.118,"Steel",12)
        for j in range(8):
            t=j*pi/4
            dx,dz=.193*r*cos(t),.193*r*sin(t)
            b.tube((x+dx,y+s*w*.763,z+dz),(x+dx,y+s*w*.914,z+dz),.014 if not i else .011,"Zinc",6)
            if not i:
                a=t+.13
                b.tube((x+.374*r*cos(a),y+s*w*.26,z+.374*r*sin(a)),
                       (x+.374*r*cos(a),y+s*w*.487,z+.374*r*sin(a)),.021,"Dark",6)


def wing(b,s,lod):
    x,y,z=-1.,s*.842,.778
    sweep=(18,9,5)[lod]
    def arc(t,r,d):
        return (x+r*cos(t),y+s*d,z+r*sin(t))
    def strip(a,d,ra,rd,mat):
        b.loft([[arc(t,r,w) for r,w in [(ra,a),(rd,a),(rd,d),(ra,d)]]
                for t in (.19+2.209*j/sweep for j in range(sweep+1))],mat)
    strip(-.244,.245,.81,.846,"Enamel")
    if lod<2:
        strip(.223,.252,.754,.817,"Scuff")
        strip(.235,.253,.742,.758,"Steel")
    for xx in (-1.52,-.59):
        beam(b,(xx,.546*s,1.017),(xx,.733*s,1.482 if xx>-.9 else 1.399),.065,.05,"Dark")
    box(b,(-1.652,y,1.416),(.146,.283,.118),"Dark")
    box(b,(-1.73,y,1.418),(.042,.159,.092),"RedLens")
    if lod<2:
        box(b,(-1.73,y+.104*s,1.418),(.04,.071,.09),"Amber")
        pipe(b,[(-1.525,y-.16*s,1.41),(-1.6,y,1.48),(-1.673,y,1.453)],.023,"Steel")
        if not lod:
            for k in range(7):
                t=.294+k*.326
                b.tube(arc(t,.808,.238),arc(t,.808,.266),.012,"Zinc",6)
