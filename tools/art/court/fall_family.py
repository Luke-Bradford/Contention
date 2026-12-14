"""Check the same house, finishes and surviving window IDs across the five states."""
from fall_project import WORK,BUILD,SITES,PACKAGES,TRIAL,PLANTS,GABLE,SITE,location,read,digest
from rose_fit import corners


def sequence(records):
    if len(records)!=5:
        raise ValueError("Require the whole family")
    intact=records[0]
    previous=intact
    for i,r in enumerate(records):
        if r["state"]!=i or r["name"]!=SITES[i] or r["building_id"]!=SITE:
            raise ValueError("Wrong building or state")
        for k in ("pivot_m","units","front","polygon_map_m","centroid_map_m","source_sha256","construction","walls_cm"):
            if r[k]!=intact[k]:
                raise ValueError("House moved or changed construction at "+k)
        if not 0<r["triangles"]<200000:
            raise ValueError("Review source detail")
        active=r["openings"]
        if (len(active)!=(29,27,22,15,0)[i] or not active.keys()<=previous["openings"].keys()
            or any(v!=intact["openings"][k] for k,v in active.items())):
            raise ValueError("Opening identity changed")
        # A stage with only bare sills never runs the plant fitting step.
        pots={k:{"triangles":0,**v} for k,v in r["planting"].items()}
        if pots!={k:v for k,v in intact["planting"].items() if k in active}:
            raise ValueError("Check the surviving planters")
        walls=r["render_area_m2"]
        cover=r["roof_area_m2"]
        if (walls.keys()!=intact["render_area_m2"].keys() or len(cover)!=(4 if i<4 else 0)
            or any(v<=0 or v>previous["render_area_m2"][k] for k,v in walls.items())
            or any(v<=0 or v>previous["roof_area_m2"][k] for k,v in enumerate(cover))
            or i and sum(cover)>=sum(previous["roof_area_m2"])):
            raise ValueError("Lost surfaces returned")
        if i<4 and (cover[2:]!=intact["roof_area_m2"][2:] or any(
            walls[k]!=intact["render_area_m2"][k] for k in ("4","5","6"))):
            raise ValueError("Wing should be standing")
        previous=r


def family():
    models=[read(BUILD/(k+".json")) for k in SITES]
    sequence(models)
    data=read(WORK/"packages.json")
    original=read(WORK/"base.json")
    if (data["inputs"]!=original["inputs"] or original["info"]!={SITES[0]:data["info"][SITES[0]]}
        or original["files"]!={GABLE:data["files"][GABLE]}):
        raise ValueError("Unequal starting houses")
    ref=read(PLANTS/"packages.json")
    source=ref["bindings"][GABLE]
    materials=dict(zip(source["slots"],source["materials"],strict=True))
    house=location()
    for key,r in zip(PACKAGES,models,strict=True):
        info=data["info"][r["name"]]
        slots=r["slots"]
        bind=info["bindings"]
        sockets=corners(house["polygon"],r["centroid_map_m"])
        if (r["construction"]!=house["construction"] or r["polygon_map_m"]!=house["polygon"]
            or info["walls_cm"]!=sockets or r["walls_cm"]!=sockets or sockets!=ref["walls_cm"][GABLE]
            or bind["slots"]!=slots or bind["materials"]!=[materials[s] for s in slots]
            or not bind["nanite"] or info["windows"]!=sorted(map(int,r["openings"]))
            or digest(TRIAL/key)!=data["files"][key]):
            raise ValueError("Check imported model "+r["name"])
        print(r["name"],len(info["windows"]),"windows",r["triangles"],"source triangles",
              bind["triangles"],"fallback triangles")
    return models
