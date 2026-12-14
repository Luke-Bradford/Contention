"""Private Battle prop trial. Two trailer slots, no level or data changes."""
from pathlib import Path
import argparse
from allotment_project import (HERE,FIELD,TRIAL as BASE,WORK as GARDENS,LEVEL,MAP,DRESSING,
    digest,read,independent,copy_files,check_files,verify as source_verify)
from field_kit import stable_hash

WORK=FIELD/"Trailers"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
FOLDER="Content/Environment/Dressing/Meshes"
DEST="Content/Bench/Field/Trailers"
NAMES=tuple("SM_prop_trailer_"+str(i) for i in range(2))
FILES=tuple(FOLDER+"/"+n+".uasset" for n in NAMES)
PLOTS=("trailer_e2","farm_trailer")


def placement(game,plan):
    spots={}
    for f in game["features"]:
        if f.get("asset")!="trailer":
            continue
        ident=f["id"]
        x,y=f["polygon"][0]
        a,b=f["polygon"][2]
        h=stable_hash(ident,plan["seed"])
        if (ident in spots or f["type"]!="vehicle" or f["polygon"]!=[[x,y],[a,y],[a,b],[x,b]]
            or a-x<b-y):
            raise ValueError("Unexpected site "+ident)
        spots[ident]=dict(x=(x+a)/2,y=(y+b)/2,length=a-x,width=b-y,angle=180*(h%2),name=NAMES[h%2],hash=h)
    if set(spots)!=set(PLOTS):
        raise ValueError("Trailer inventory changed")
    for i,k in enumerate(PLOTS):
        s=spots[k]
        if (s["name"]!=NAMES[i] or s["length"]!=4+i*2 or s["width"]!=2 or
            (s["x"],s["y"])!=((554,497),(227,387))[i]):
            raise ValueError("Check slot or ground "+k)
    return spots


def verify(create=False,importing=False,full=False):
    source_verify()
    placement(read(BASE/MAP),read(BASE/DRESSING))
    if create:
        if (BASE/FILES[1]).exists():
            raise ValueError("Farm slot already exists")
        copy_files(BASE,WORK,{FILES[0]})
    additions={FILES[1]} if (TRIAL/FILES[1]).exists() else set()
    check_files(BASE,WORK,{FILES[0]},DEST,full,additions)
    if (any(digest(BASE/p)!=digest(TRIAL/p) for p in (LEVEL,MAP,DRESSING))
        or sorted(p.stem for p in (TRIAL/FOLDER).glob("SM_prop_trailer_*.uasset"))!=list(NAMES)[:1+len(additions)]):
        raise ValueError("Level, map or variant order changed")
    if create or importing:
        return
    data=read(WORK/"packages.json")
    if (set(data["models"])!=set(NAMES) or not additions or digest(BASE/FILES[0])==digest(TRIAL/FILES[0])
        or set(data["files"])!=set(FILES)|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}):
        raise ValueError("Incomplete trailer trial")
    for k,v in data["sources"].items():
        if digest(Path(k))!=v:
            raise ValueError("Stale trailer source "+k)
    for k,v in data["files"].items():
        if digest(independent(TRIAL/k,TRIAL))!=v:
            raise ValueError("Modified trailer package "+k)
    print("PASS two isolated trailer slots")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("copy","importing","full"):
        p.add_argument("--"+name,action="store_true")
    a=p.parse_args()
    verify(a.copy,a.importing,a.full)
