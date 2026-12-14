"""Three fictional plots in a Blender street test, all sharing one source house."""
from dataclasses import dataclass,asdict
from random import Random
import numpy as np
from variation import seed
from rose_project import HERE,WORK,SURVEY,BUILD,digest,read
from rose_house import House,shell,openings,reveal
from rose_roof import covering,skylight,porch

OUT=WORK/"Row"
# Permanent cadastral numbers. Never use an array index in a camera draw list.
STREET="study/mill_lane"
LOTS=(17,18,19)
# Multipliers for the same warm salmon base, terracotta roof and painted joinery.
FINISH=(
    ("Ochre",(.947,1.291,.947),(.78,.667,.573),(.625,.433,.258)),
    ("Lichen",(.521,1.018,1.105),(.897,1.067,1.173),(.334,.522,.467)),
    ("Chalk",(1.036,1.607,2.019),(.491,.627,.772),(.477,.565,.628)),
)


@dataclass(frozen=True)
class Plot:
    address:str
    name:str
    paint:tuple
    tile:tuple
    wood:tuple
    shutters:tuple
    planters:tuple
    canopy:str
    trained_vine:bool
    lights:int
    room_offset:float
    age:float


def plot(no,street=STREET):
    # A short ordered frontage spaces out major repeats. Fine details are keyed
    # only by lot, with independent sequences for materials, rooms and dressing.
    address=f"{street}/{no}"
    def draw(key):
        return Random(seed(address,key))
    style=(seed(street,"finish")+no)%len(FINISH)
    name,paint,tile,wood=FINISH[style]
    def tint(values,key):
        factor=draw(key).uniform(.917,1.064)
        return tuple(round(v*factor,4) for v in values)
    foliage=draw("boxes")
    planter=(tuple(foliage.sample((50,51,52,54),2)),(51,),())[style]
    # Retain access past the front step, sills and corner drain.
    return Plot(address,name,tint(paint,"paint"),tint(tile,"tile"),tint(wood,"timber"),
                ((52,54),(),(53,))[style],planter,("Tin","Open","Gable")[style],
                style==1,(1,0,2)[style],draw("rooms").uniform(.04,.96),draw("age").uniform(.92,1.26))


class Labelled(House):
    def __init__(self,doc):
        self.labels=[]
        super().__init__(doc)

    def face(self,ids,mat,tint):
        self.labels.append(self.tag)
        super().face(ids,mat,tint)


def indexed(doc):
    m=Labelled(doc)
    for i,w in enumerate(m.rows):
        shell(m,i)
        for k,o in enumerate(openings(w)):
            reveal(m,i,o,k)
    for i in range(2):
        covering(m,i)
    skylight(m,3.233,2.294)
    skylight(m,7.447,2.277)
    porch(m)
    return m


def bake_fields():
    import json
    from wall_weather import bake
    OUT.mkdir(exist_ok=True,parents=True)
    survey=read(SURVEY/"walls.json")
    manifest={}
    for no in LOTS:
        p=plot(no)
        rain,coat=bake(survey,"Granary",address=p.address)
        rain=np.rint(np.clip(rain.astype(np.float32)*p.age,0,255)).astype(np.uint8)
        # Keep both maps linear. Blender consumes arrays directly.
        path=OUT/(p.name+".npz")
        np.savez_compressed(path,Rain=rain,Coat=coat)
        manifest[p.name]=dict(settings=asdict(p),maps=digest(path))
        print("BAKED",p.name,p.address,flush=True)
    info=dict(plots=manifest,model=digest(BUILD/"checked.json"),recipe=digest(HERE/"rose_row.py"))
    (OUT/"plots.json").write_text(json.dumps(info,indent=1))


if __name__=="__main__":
    bake_fields()
