"""Keep the fitted house test separate from the shared build and the original material study."""
from pathlib import Path
import argparse
from rose_project import FIELD,HERE,read,digest,independent
from reveal_project import WORK as SURFACES,HOUSES,HIP,GABLE
from sill_trial import CHECK,check as plants
from verge_project import copy_files,check_files,PIN

BASE=CHECK/"Trial"
WORK=FIELD/"Bloom"
BUILD=WORK/"Build"
TRIAL=WORK/"Trial"
REFERENCE=WORK/"Original"
CONTROL=REFERENCE/"Trial"
DEST="Content/Bench/Field/Bloom"
TINT="/Game/Bench/Field/Sills/Distance/M_Court_SillTint.M_Court_SillTint"


def bindings(path,new):
    old=read(SURFACES/"packages.json")["bindings"][path]
    for key in ("min_cm","max_cm","asset","nanite"):
        if new[key]!=old[key]:
            raise ValueError("Check "+key+" on "+path)
    if (new["slots"]!=old["slots"]+["SillTint"] or new["materials"]!=old["materials"]+[TINT]
        or not new["triangles"]>0):
        raise ValueError("Incorrect finish on "+path)


def verify(create=False,full=False,importing=False):
    if create or full:
        plants()
    if create and not (WORK/"copy.json").exists():
        copy_files(BASE,WORK,set(HOUSES))
    if create and not (REFERENCE/"copy.json").exists():
        copy_files(BASE,REFERENCE,set(HOUSES))
    check_files(BASE,WORK,set() if create else set(HOUSES),DEST,full)
    check_files(BASE,REFERENCE,set(),DEST,full)
    if any(digest(CONTROL/p)!=digest(TRIAL/p) for p in PIN):
        raise ValueError("Use the same runtime on both sides")
    for p in HOUSES:
        if digest(BASE/p)!=read(SURFACES/"packages.json")["files"][p]:
            raise ValueError("Check original package "+p)
    if create or importing:
        return
    info=read(WORK/"packages.json")
    for k,v in info["sources"].items():
        if digest(Path(k))!=v:
            raise ValueError("Rebuild for "+k)
    for p,source in HOUSES.items():
        original=read(source/"packages.json")
        bindings(p,info["bindings"][p])
        if (info["walls_cm"][p]!=original["walls_cm"] or info["windows"][p]!=original["windows"] or
            digest(independent(TRIAL/p,TRIAL))!=info["files"][p] or info["files"][p]==digest(BASE/p)):
            raise ValueError("Recheck footprint or window identity "+p)
    print("PASS two fitted houses with original opening IDs and wall sockets")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("copy","full","importing"):
        p.add_argument("--"+key,action="store_true")
    a=p.parse_args()
    verify(a.copy,a.full,a.importing)
