"""Metric layout of the November street. Blender axes, +Y along the road."""
import json
import math
from pathlib import Path
import fog_back
import random

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/"Saved/Court/Fog"
REGISTER=json.loads((HERE/"fog.json").read_text())
PLAN={row['id']:row for row in REGISTER['objects']}
TONE={
    "BurntBrick":(.21,.108,.074), "Gable":(.455,.306,.149), "Precast":(.31,.296,.263),
    "Night":(.021,.025,.032), "Slate":(.147,.14,.129), "Coping":(.29,.29,.267),
    "Soot":(.047,.047,.043), "Steps":(.19,.175,.14), "Tar":(.062,.061,.064),
    "Flag":(.177,.164,.15),"Turf":(.079,.075,.042), "Glass":(.047,.052,.065),
    "Straw":(.115,.094,.076),"Cloth":(.095,.09,.066),"Pipe":(.113,.102,.092),
    "Bark":(.069,.056,.047), "Plank":(.16,.116,.093),"Sash":(.51,.493,.439),
    "Rain":(.034,.032,.029),"Leaf":(.278,.176,.056),"Mould":(.095,.092,.061),
    "Rust":(.128,.065,.038),"Ash":(.45,.431,.38),"Dust":(.253,.212,.162)
}


def origin(row):
    # The left end is the near corner for the western slab, the right end for the terrace.
    a=math.radians(row["yaw"])
    w,d=row["size"]
    side=1 if row["yaw"]<0 else -1
    x,y=row["front"]
    return x+.5*(side*w*math.cos(a)+d*math.sin(a)), y+.5*(-side*w*math.sin(a)+d*math.cos(a))


def flat(m,key):
    row=PLAN[key]
    w,d=row["size"]
    a,b=w/2,d/2
    top=row["eave"]
    m.group="Wall"
    m.box("BurntBrick" if key=="east" else "Precast",-a,-b,-.25,a,b,top)
    if key=="west":
        m.box("Gable",-a-.025,-b,.55,-a+.01,b,top)
        for i in (1,2,4,5,8,9,13,14,15):
            x=-a+i*3.0
            m.box("Coping",x,-b-1.08,3.48,x+2.98,-b,top)
        m.box("Slate",-a,-b,top,a,b,top+.11)
    else:
        hip(m,a,b,top,row["ridge"])


def hip(m,a,b,z,ridge):
    a+=.27
    b+=.27
    m.group="Hip"
    for s in (-1,1):
        for points in ([(-a,-b,z),(a,-b,z),(a-b,0,ridge),(-a+b,0,ridge)],
                       [(a,-b,z),(a,b,z),(a-b,0,ridge)]):
            m.solid("Slate",[(x*s,y*s,h) for x,y,h in points],.144)
    for x,y,h in flues():
        m.box("BurntBrick",x-.54,y-.39,z-.24,x+.54,y+.39,h)
        m.box("Coping",x-.609,y-.442,h,x+.609,y+.442,h+.101)


def flues():
    for i in range(10):
        x=26.42-i*5.96
        yield x,-1.97,15.43+.09*(i%3)
        if 0<i<9 and i%3!=1:
            yield x-1.1,2.3,15.53


def strip(m,key):
    m.group=key
    if key in ("road","crossing"):
        a,b,c,d=PLAN[key]["bounds"]
        m.box("Tar",a,c,-.265,b,d,0)
    elif key=="garden":
        m.box("Turf",-390,-244,-1,391,580,-.133)
        m.box("Turf",-28,-8,-.18,-1.72,107,.069)
    elif key=="footpath":
        m.box("Flag",-1.72,-30,-.16,2.16,107.97,.11)
    elif key=="pavement":
        m.box("Flag",10,-30,-.16,15.25,107.97,.11)
        m.box("Flag",15.25,27.53,-.16,34,30.72,.115)


def fixtures(m):
    m.group="Lamps"
    for x,y in PLAN["lamps"]["posts"]:
        m.rod("Pipe",(x,y,0),(x,y,8.29),.086,10)
        for k in range(6):
            def at(i):
                t=i*math.pi/12
                return x-1.37*(1-math.cos(t)),y,8.29+1.28*math.sin(t)
            m.rod("Pipe",at(k),at(k+1),.045)
        m.rod("Pipe",at(6),(x-2.72,y,9.57),.041)
        m.rod("Coping",(x-2.35,y,9.57),(x-3.37,y,9.69),.153,8)


def line(m):
    m.group="Walkers"
    for x,y in PLAN["column"]["people"]:
        m.rod("Cloth",(x,y,.33),(x,y,1.57),.226,9)
        m.rod("Soot",(x,y,1.56),(x,y,1.82),.141,8)


def trees():
    r=random.Random(355)
    for key,row in PLAN.items():
        for i,(x,y,h) in enumerate(row.get("trees",())):
            kind=("maple","maple_young","poplar","maple")[i%4]
            yield key,kind,x,y,h,r.randint(0,359)
        for x,y,count in row.get("rows",()):
            for i in range(count):
                yield key,r.choice(("poplar","maple","maple_young")),x+i*5.96,y+r.uniform(0,12),r.uniform(10.2,19.7),i*103%360


    for x in (-61,-33,-24,35,40,61):
        for y in range(9,104,9):
            yield "horizon",r.choice(("poplar","maple","maple_young")),x+r.uniform(-1.62,1.59),y+r.uniform(-2,2),r.uniform(7.9,15.3),r.randrange(360)


def model(m,key,blockout):
    if key in fog_back.LOTS:
        return fog_back.backdrop(m,key,blockout)
    if not blockout:
        import fog_detail
        return fog_detail.model(m,key)
    if key in ("west","east"):
        flat(m,key)
    elif key=="column":
        line(m)
    elif key=="lamps":
        fixtures(m)
    else:
        strip(m,key)


PARTS=("east","west","footpath","pavement","garden","road","crossing","lamps","column",*fog_back.LOTS)
