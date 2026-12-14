"""A longer row of the same surveyed gable. Stable choices on numbered parcels."""
from functools import lru_cache
from dataclasses import dataclass
from random import Random
from rose_row import FINISH,Plot,plot,OUT
from variation import seed

WORK=OUT/"Bank"
STREET="study/bank"
LOTS=tuple(range(31,40))

WALLS=tuple((name,wall) for name,wall,_,_ in FINISH)+(
    ("Ash",(.746,1.176,1.373)),("Madder",(.909,.775,.681)),
    ("Straw",(1.038,1.466,1.171)),("Umber",(.608,.823,.751)))
# Include dark fired tile as well as the faded red clay.
ROOFS=((.73,.653,.53),(.357,.378,.361),(.24,.342,.437),(.52,.77,.87),(1.19,.84,.718))
WOOD=tuple(frame for _,_,_,frame in FINISH)+((.313,.329,.332),(.924,.821,.673))


@lru_cache(maxsize=8192)
def spaced(street,no,channel,n,reach=1):
    """Resolve nearby conflicts in permanent priority order on the intact lane.

    An address can depend only on higher-ranked neighbours, never on which
    houses are drawn or even present. Reserve a choice for missing lots too.
    """
    if reach<1 or n<2*reach+1:
        raise ValueError("Insufficient choices")
    def priority(i):
        return seed(f"{street}/{i}",channel+"/priority"),i
    here=priority(no)
    blocked={spaced(street,i,channel,n,reach) for i in range(no-reach,no+reach+1)
             if priority(i)>here}
    address=f"{street}/{no}"
    return min((i for i in range(n) if i not in blocked),
               key=lambda i:seed(address,f"{channel}/choice/{i}"))


@dataclass(frozen=True)
class Parcel:
    no:int
    position:tuple
    weather:int
    stack_x:float
    boarded:bool
    dormer_x:float
    wide:bool
    house:Plot


def resolve(no,street=STREET):
    address=f"{street}/{no}"
    def draw(k):
        return Random(seed(address,k))
    def tint(values,key):
        factor=draw(key).uniform(.864,1.086)
        return tuple(round(v*factor,4) for v in values)
    name,base=WALLS[spaced(street,no,"lime",len(WALLS),2)]
    boarded=spaced(street,no,"attic",3)==1
    stack_x=(1.754,5.478,8.736,10.591)[spaced(street,no,"flue",4)]
    loft=spaced(street,no,"loft",3)==1
    wide=loft and draw("width").random()>.48
    dormer=(3.059 if stack_x>4.85 else 5.124) if loft else 0.
    clay=ROOFS[spaced(street,no,"tile",len(ROOFS))]
    timber=draw("joinery").choice(WOOD)
    porch=("Tin","Open","Gable")[spaced(street,no,"entry",3)]
    # Use only checked positions on the west face. The trained vine and its
    # wires take the shutter clearance. Leave the door and the drain free.
    shutters=() if porch=="Open" else draw("shutters").choice(((),(52,54),(53,),(54,),(52,)))
    boxes=draw("boxes")
    sites=[k for k in (50,51,52,54) if k not in shutters]
    if porch=="Open":
        sites=[51]
    planters=tuple(sorted(boxes.sample(sites,boxes.randrange(min(len(sites),2)+1))))
    p=Plot(address,name,tint(base,"paint"),tint(clay,"kiln"),tint(timber,"wood"),
           shutters,planters,porch,porch=="Open",0 if loft else draw("skylight").choice((0,0,1,2)),
           draw("rooms").uniform(.04,.96),draw("age").uniform(.92,1.26))
    # Vary depth and distance along the street inside fixed cadastral bays.
    pos=(round(draw("setback").uniform(-1.26,2.74),3),
         round((no-35)*12.5+draw("offset").uniform(-1.08,1.08),3),0.)
    return Parcel(no,pos,17+spaced(street,no,"weather",3),stack_x,boarded,dormer,wide,p)


def row(control=False):
    result=[]
    for no in LOTS:
        lot=resolve(no)
        if control:
            key=17+(no-LOTS[0])%3
            lot=Parcel(no,lot.position,key,9.842,False,0.,False,plot(key))
        result.append(lot)
    return result
