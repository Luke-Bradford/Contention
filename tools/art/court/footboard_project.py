"""A matched cab in the three shop layouts and the two private crew projects."""
from pathlib import Path
import argparse,json,shutil
import wash_runtime
import driver_project as seat
import enamel_project as enamel
from enamel_project import HERE,PAINT,read,digest,independent,copy_files,check_files
from fleet_livery import roster

WORK=seat.WORK.parent/"Footboard"
BUILD=WORK/"Build"
PLAN=BUILD/"boards.json"
PARKED=("Tyre","Identical","Ochre")
BASES={"Plain":"Current","Shop":"Tyre"}
MODES=(*seat.CREW,*PARKED,*BASES)
CAB=enamel.rim.CAB
ASSET=seat.ASSET
MAP=seat.LEVEL
MATS={f"Content/Bench/Field/Fleet/MI_Transport_{i}.uasset" for i in roster()}


def parent(mode):
    if mode not in MODES:raise ValueError(mode)
    mode=BASES.get(mode,mode)
    return (enamel.WORK if mode in PARKED else seat.WORK)/mode


def signatures():
    return {str(p):digest(p) for p in (PLAN,HERE/"footboard_import.py",HERE/"footboard_metal.ush",
        HERE/"footboard_door.ush",HERE/"enamel.ush",HERE/"rim.ush",HERE/"footboard_project.py")}


def changes(mode):
    if mode in BASES:return set()
    return {CAB if mode in PARKED else ASSET,PAINT}


def verify(mode,create=False,initial=False,full=False,install=False,restore=False):
    home=WORK/mode
    trial=home/"Trial"
    src=parent(mode)/"Trial"
    keys=changes(mode)
    if create:
        prior=BASES.get(mode,mode)
        if prior in PARKED:enamel.stage(prior)
        else:seat.inspect(prior)
        copy_files(src,home,keys)
    report=independent(home/"model.json",home)
    if create or initial:wash_runtime.install(home,full)
    if read(home/"runtime.json")!=wash_runtime.receipt(read(home/"copy.json"),full):
        raise ValueError("Check 862 runtime")
    check_files(src,home,keys,"Content/Bench/Field/Footboard",full)
    if (trial/"Content/Bench/Field/Footboard").exists():raise ValueError("Unexpected additions")
    before=read(home/"copy.json")
    for k in {MAP,seat.TRIM,enamel.MAP,*MATS}:
        if digest(independent(trial/k,trial))!=before[k][0]:raise ValueError(k)
    if mode in BASES:
        control=dict(mode=mode,source=digest(parent(mode)/"model.json"),runtime=digest(home/"runtime.json"))
        if create:report.write_text(json.dumps(control,indent=1))
        if read(report)!=control:raise ValueError("Check control")
        return
    if restore:
        recorded=read(report)
        if (recorded["mode"]!=mode or recorded["files"]!={k:digest(independent(trial/k,trial)) for k in keys}
            or any(digest(src/k)!=before[k][0] for k in keys)):
            raise ValueError("Inspect changed cab before restoring")
        for k in keys:shutil.copyfile(src/k,independent(trial/k,trial))
        report.rename(home/("review-rejected-"+digest(report)[:12]+".json"))
        initial=True
    if install:
        if mode not in PARKED[1:] or report.exists():raise ValueError("Install a verified parked cab once")
        verify("Tyre")
        donor=WORK/"Tyre"
        data=read(donor/"model.json")
        for k in keys:
            original=before[k][0]
            dst=independent(trial/k,trial)
            if original!=data["before"][k] or digest(dst) not in (original,data["files"][k]):
                raise ValueError("Inputs differ "+k)
            shutil.copyfile(donor/"Trial"/k,dst)
        data.update(mode=mode,source=digest(parent(mode)/"model.json"))
        report.write_text(json.dumps(data,indent=1))
    current={k:digest(independent(trial/k,trial)) for k in keys}
    if create or initial:
        if report.exists() or any(current[k]!=before[k][0] for k in keys):
            raise ValueError("Expected a clean project")
        return
    data=read(report)
    if (data["mode"]!=mode or data["files"]!=current or data["inputs"]!=signatures()
        or data["source"]!=digest(parent(mode)/"model.json")
        or any(current[k]==before[k][0] or data["before"][k]!=before[k][0] for k in keys)):
        raise ValueError("Check project record")
    for p,sha in read(PLAN)["files"].items():
        if digest(Path(p))!=sha:raise ValueError(p)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=MODES)
    for flag in ("create","initial","full","install","restore"):parser.add_argument("--"+flag,action="store_true")
    verify(**vars(parser.parse_args()))
