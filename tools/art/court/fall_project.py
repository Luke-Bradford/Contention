"""Private Battle proof of five matched states for the house beside the parked car."""
import argparse
from pathlib import Path
from frontage_project import FIELD,HERE,TRIAL as BASE,GABLE,PLANTS,independent,read,digest,verify as frontage
from verge_project import copy_files,check_files
from rose_project import SITE,NAME

WORK=FIELD/"Fall/Mortar"
BUILD=WORK/"Build"
TRIAL=WORK/"Trial"
DEST="Content/Bench/Field/Fall"
MAP="data/maps/greybox_01/map.json"
SITES=tuple(NAME+(f"_s{i}" if i else "") for i in range(5))
PACKAGES=tuple(str(Path(GABLE).with_name(k+".uasset")).replace(chr(92),"/") for k in SITES)


def location():
    buildings=[k for k in read(BASE/MAP)["features"] if k["type"]=="building"]
    idx,=[i for i,k in enumerate(buildings) if k["id"]==SITE]
    if idx!=7 or buildings[idx]["construction"]!=dict(walls="brick_380",skin="lime_render",
        roof="fibre_cement_on_timber",floors="timber_joists",openings=["pvc_casement","timber_door"]):
        raise ValueError("Check building record")
    return buildings[idx]


def verify(create=False,importing=False,control=False,full=False):
    frontage()
    location()
    if create:
        copy_files(BASE,WORK,{GABLE})
    extras={p for p in PACKAGES[1:] if (TRIAL/p).is_file()}
    check_files(BASE,WORK,{GABLE},DEST,full,extras)
    if any((TRIAL/DEST).rglob("*.uasset")):
        raise ValueError("Unexpected local materials")
    if importing or create:
        return
    if extras!=(set() if control else set(PACKAGES[1:])):
        raise ValueError("Check damage-state packages")
    record=read(WORK/("base.json" if control else "packages.json"))
    if set(record["files"])!={GABLE,*extras}:
        raise ValueError("Check imported states")
    for key,sha in record["files"].items():
        if digest(independent(TRIAL/key,TRIAL))!=sha:
            raise ValueError(key)
    for k,v in record["inputs"].items():
        if digest(Path(k))!=v:
            raise ValueError(k)
    print("PASS private damage trial",len(extras))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("copy","importing","control","full"):
        p.add_argument("--"+arg,action="store_true")
    a=p.parse_args()
    verify(a.copy,a.importing,a.control,a.full)
