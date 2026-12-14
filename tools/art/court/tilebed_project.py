"""Private Battle copy for the identical roof with most long tile courses baked."""
from pathlib import Path
import argparse,json,shutil
from pantile_project import (HERE,WORK as REFERENCE,TRIAL as BASE,FIELD,LEVEL,MAP,BARN,TIMBER,SPARE,
                             read,digest,independent,copy_files,check_files,checked as source)

WORK=FIELD/"Tilebed"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
DEPOT=WORK/"Meshes"
DEST="Content/Bench/Field/Tilebed"
STATES=("Laid","Slip","Tear","Both")
MESH="SM_farm_barn"


def previous():
    full=source()
    if digest(BASE/BARN)!=full["states"]["Laid"]["sha"]:
        raise ValueError("Restore intact Pantile reference before this study")
    return full


def signatures():
    path=WORK/"packages.json"
    return read(path) if path.is_file() else {}


def layout(full=False):
    previous()
    check_files(BASE,WORK,{BARN},DEST,full)
    for key in (MAP,LEVEL,SPARE,TIMBER):
        if digest(BASE/key)!=digest(TRIAL/key):
            raise ValueError("Check farm "+key)
    return independent(TRIAL/BARN,TRIAL)


def checked(full=False):
    slot=layout(full)
    record=signatures()
    if record.get("reference")!=digest(REFERENCE/"packages.json") or set(record["states"])!=set(STATES):
        raise ValueError("Rebuild the course comparison")
    for p,h in record["sources"].items():
        if digest(Path(p))!=h:
            raise ValueError("Recheck input "+p)
    for p,h in record["files"].items():
        if digest(independent(TRIAL/p,TRIAL))!=h:
            raise ValueError("Check material "+p)
    for name,r in record["states"].items():
        if digest(independent(DEPOT/(name+".uasset"),DEPOT))!=r["sha"]:
            raise ValueError("Check "+name)
    if digest(slot) not in {digest(BASE/BARN)}|{q["sha"] for q in record["states"].values()}:
        raise ValueError("Unrecognised test mesh")
    return record


def select(key):
    d=checked()
    slot=independent(TRIAL/BARN,TRIAL)
    src=independent(DEPOT/(key+".uasset"),DEPOT)
    if digest(slot)!=d["states"][key]["sha"]:
        shutil.copyfile(src,slot)
    if digest(slot)!=d["states"][key]["sha"]:
        raise ValueError("Failed to bind "+key)
    print("PASS selected",key)


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--copy",action="store_true")
    a.add_argument("--select",choices=STATES)
    a.add_argument("--importing",action="store_true")
    a.add_argument("--full",action="store_true")
    a.add_argument("--reference",action="store_true")
    opt=a.parse_args()
    if opt.reference:
        previous()
    elif opt.copy:
        previous()
        copy_files(BASE,WORK,{BARN})
        layout()
    elif opt.importing:
        # Restore before starting Unreal, which can preload mesh dependencies.
        slot=layout()
        original=independent(BASE/BARN,BASE)
        if digest(slot)!=digest(original):
            if digest(slot) not in {v["sha"] for v in signatures().get("states",{}).values()}:
                raise ValueError("Review edits to the trial barn")
            shutil.copyfile(original,slot)
            if digest(original)!=digest(slot):
                raise ValueError("Check trial baseline")
    elif opt.select:
        select(opt.select)
    else:
        checked(opt.full)
