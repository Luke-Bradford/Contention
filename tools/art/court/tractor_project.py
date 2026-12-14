"""Independent tractor comparison on the level with both civilian trailers installed."""
import argparse
from pathlib import Path
from trailer_project import (HERE,FIELD,TRIAL as BASE,MAP,LEVEL,DRESSING,FOLDER,FILES,
                             read,digest,independent,copy_files,check_files,stable_hash,verify as prior)

WORK=FIELD/"Tractor"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
NAME="SM_prop_tractor_0"
ASSET=FOLDER+"/"+NAME+".uasset"
DEST="Content/Bench/Field/Tractor"


def site(game,plan):
    f,=[item for item in game["features"] if item.get("asset")=="tractor"]
    lot,=[p for p in game["terrain"] if p.get("id")=="farmyard"]
    if (f["id"]!="farm_tractor" or f["type"]!="vehicle" or
        f["polygon"]!=[[216,386],[220,386],[220,390],[216,390]]
        or lot["class"]!="urban" or lot["polygon"]!=[[166,350],[246,350],[246,420],[166,420]]):
        raise ValueError("Recheck the tractor yard")
    key=stable_hash(f["id"],plan["seed"])
    if key%4!=3:
        raise ValueError("Camera set assumes tractor facing south")
    return dict(id=f["id"],hash=key,centre=[218,388],angle=(key%4)*90,lift_m=.10,sink_m=.04)


def verify(create=False,importing=False,full=False):
    prior()
    plan=site(read(BASE/MAP),read(BASE/DRESSING))
    if create:
        copy_files(BASE,WORK,{ASSET})
    check_files(BASE,WORK,{ASSET},DEST,full)
    if (any(digest(BASE/p)!=digest(TRIAL/p) for p in (MAP,LEVEL,DRESSING,*FILES))
        or list((TRIAL/FOLDER).glob("SM_prop_tractor_*.uasset"))!=[TRIAL/ASSET]):
        raise ValueError("Check matching scenario, props or tractor slot")
    if importing or create:
        return
    data=read(WORK/"packages.json")
    if (data["site"]!=plan or digest(TRIAL/ASSET)==digest(BASE/ASSET)
        or set(data["files"])!={ASSET}|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}):
        raise ValueError("Missing tractor model")
    for p,v in data["sources"].items():
        if digest(Path(p))!=v:
            raise ValueError("Regenerate "+p)
    for p,v in data["files"].items():
        if digest(independent(TRIAL/p,TRIAL))!=v:
            raise ValueError("Stale package "+p)
    print("PASS isolated tractor trial")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for flag in ("copy","importing","full"):
        parser.add_argument("--"+flag,action="store_true")
    opts=parser.parse_args()
    verify(opts.copy,opts.importing,opts.full)
