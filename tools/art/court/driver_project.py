"""Two occupied cabs and one empty control in private copies of the painted starting transport."""
from pathlib import Path
import json,shutil,argparse
import enamel_project as paint
from drive_project import ASSET,LEVEL,HERE,WORK as DRIVE,BUILD as BODY,read,digest,independent
from verge_project import copy_files,check_files

WORK=DRIVE.parent/"Driver"
BUILD=WORK/"Build"
SOURCE=paint.WORK/"Current/Trial"
TRIM="Content/Bench/Field/Nose/M_Front.uasset"
FILES={ASSET,TRIM}
CREW={"Current":"11","Other":"75"}
MODES=("Empty",*CREW)
PLAN=BUILD/"driver.json"


def signatures():
    return {str(p):digest(p) for p in [HERE/"driver_import.py",HERE/"driver.ush",PLAN]}


def inspect(mode,create=False,full=False,initial=False,restore=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    report=independent(home/"model.json",home)
    if create:
        paint.stage("Current")
        copy_files(SOURCE,home,FILES)
    check_files(SOURCE,home,FILES,"Content/Bench/Field/Driver",full)
    if (trial/"Content/Bench/Field/Driver").exists():raise ValueError("Unexpected packages")
    if digest(trial/LEVEL)!=digest(SOURCE/LEVEL):raise ValueError("Changed level")
    ref=read(home/"copy.json")
    before={p:ref[p][0] for p in FILES}
    if before[ASSET]!=read(DRIVE/"Current/model.json")["after"]:raise ValueError("Check original cab")
    actual={p:digest(independent(trial/p,trial)) for p in FILES}
    if restore:
        if mode not in CREW or read(report)["files"]!=actual:raise ValueError("Check prior result")
        for p in FILES:
            if digest(SOURCE/p)!=before[p]:raise ValueError(p)
            shutil.copyfile(SOURCE/p,independent(trial/p,trial))
        actual={p:digest(trial/p) for p in FILES}
        initial=True
    if mode=="Empty":
        baseline=dict(files=before,mode=mode,drawn=read(DRIVE/"Current/model.json")["drawn"])
        if create:report.write_text(json.dumps(baseline,indent=1))
        if actual!=before or read(report)!=baseline:raise ValueError("Changed control")
    elif create or initial:
        if actual!=before:raise ValueError("Expected original vehicle")
    else:
        record=read(report)
        if (record["mode"]!=mode or record["crew"]!=CREW[mode] or record["files"]!=actual or record["inputs"]!=signatures()
            or any(actual[p]==before[p] for p in FILES)):
            raise ValueError("Recheck fit")
        for path,sha in read(PLAN)["files"].items():
            if digest(Path(path))!=sha:raise ValueError(path)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=MODES)
    for key in ("create","full","initial","restore"):parser.add_argument("--"+key,action="store_true")
    inspect(**vars(parser.parse_args()))
