"""Only the mapped western farm. Follow the gameplay grid when drawing the thin yard surface."""
from pathlib import Path
from apron_project import BASE,MAP,DRESSING,read
from allotment_survey import surface
from tractor_project import site
from trailer_project import placement

MANIFEST=Path("D:/Contention/work/assets-r20-map01-buildings/manifest.json")
ORIGIN=(206,384)
DOORS={"farm_barn":[[234,369],[221,376],[208,369],[221,364]],
       "farm_shed":[[190,365],[183,370],[178,365],[183,362]],
       "farmhouse":[[192,403],[183,408],[176,403],[187,400]]}
TRACKS={"track_farm":([[510,512],[380,500],[260,420],[212,392]],0),
        "gate_farm":([[260,420],[236,406]],1),
        "path_farmhouse":([[212,392],[187,398]],0)}


def line_cells(a,b):
    """Walk a line of cell centres. Include both neighbours when it touches a corner."""
    x,y=[k//2 for k in a]
    u,v=[k//2 for k in b]
    nx,ny=abs(x-u),abs(y-v)
    sx,sy=1 if x<u else -1,1 if y<v else -1
    yield x,y
    i=j=0
    while i<nx or j<ny:
        dx=(2*i+1)*ny
        dy=(2*j+1)*nx
        if dx==dy:
            yield x+sx,y
            yield x,y+sy
        if dx<=dy:
            i+=1
            x+=sx
        if dx>=dy:
            j+=1
            y+=sy
        yield x,y


def survey():
    data,plan=read(BASE/MAP),read(BASE/DRESSING)
    terrain={k["id"]:k for k in data["terrain"]}
    props={k["id"]:k for k in data["features"]}
    tractor=site(data,plan)
    trailer=placement(data,plan)["farm_trailer"]
    models={m["id"]:m for m in read(MANIFEST)["buildings"]}
    for k,d in DOORS.items():
        if (models[k]["footprint_map_m"]!=props[k]["polygon"] or
            [m["opening_center_map_m"] for m in models[k]["entrances"]]!=d):
            raise ValueError("Resurvey "+k)
    if (data["id"]!="greybox_01" or plan["seed"]!=244 or
        terrain["garden_farm"]["polygon"]!=[[166,410],[202,410],[202,420],[166,420]] or
        any(min(x for x,y in r["crest"])-r["half_width_m"]<250 for r in data["relief"])):
        raise ValueError("Moved farm or terrain changed")
    farm,=[a for a in plan["areas"] if a["id"]=="farm"]
    counts={r["asset"]:r.get("count",r.get("cover_pct")) for r in farm["items"]}
    if counts.get("tyre")!=6 or counts.get("mud_yard")!=100 or counts.get("puddle")!=12:
        raise ValueError("Check farm dressing")
    # A 2 m corner can undulate only if all four neighbours lack hard ground.
    soft={(x,y) for x in range(83,101) for y in range(205,210)}
    for k,(points,width) in TRACKS.items():
        r=terrain[k]
        if r["class"]!="track" or points!=r["line"] or width!=r["half_width_cells"]:
            raise ValueError("Recheck "+k)
        for a,b in zip(points,points[1:]):
            for x,y in line_cells(a,b):
                soft.update((x+i,y+j) for i in range(-width,width+1) for j in range(-width,width+1))
    return dict(address=data["id"]+"/farmyard",tractor=tractor,trailer=trailer,doors=DOORS,
                soft=sorted([list(p) for p in soft if 82<=p[0]<=123 and 174<=p[1]<=210]),
                footprints={k:props[k]["polygon"] for k in DOORS})


def ground(info):
    soft=frozenset(tuple(q) for q in info["soft"])
    return lambda x,y:surface(soft,x,y)


def terrain_check(directory,keys):
    sample=ground(survey())
    for k in keys:
        cam=read(directory/(k+".json"))
        x,y=cam["eye_sim_m"]
        if 168<x<245 and 352<y<418:
            error=abs(.1+sample(x,y)-cam["eye_z_m"]+cam["height_above_ground_m"])
            if error>.002:
                raise ValueError((k,"terrain mismatch",error))
