"""Matched parked transports. Only the cab, fleet material and wheel bakes can differ."""
import argparse,json,shutil
from pathlib import Path
from nose_project import (WORK as FRONT, BUILD as SOURCE, HERE, CAB, LEVEL, verify as previous,
                          read,digest,independent,copy_files,check_files)
import nose_identical
import rim_runtime

MODES=("Control","Tyre","Identical","Stock")
WORK=FRONT.parent/"Rim"
BUILD=WORK/"Build"
PAINT="Content/Bench/Field/Fleet/M_Convoy.uasset"
OUT="Content/Bench/Field/Rim"
MAPS={OUT+"/T_Rim_"+k+".uasset" for k in ("Normal","Finish")}
CHANGED={CAB,PAINT}


def base(mode):
    return FRONT/{"Identical":"Identical","Stock":"Control"}.get(mode,"Trim")/"Trial"


def verify(mode,create=False,editing=False,stage=False,full=False,pin=False):
    if mode not in MODES or stage and mode!="Identical":
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    source=base(mode)
    if create:
        if mode=="Identical":nose_identical.verify()
        else:previous("Control" if mode=="Stock" else "Trim")
        copy_files(source,home,CHANGED)
    runtime=rim_runtime.validate(home,pin)
    if not runtime and not create:raise ValueError("Pin the same runtime for each copy")
    check_files(source,home,CHANGED|runtime,OUT,full)
    source_files=read(home/"copy.json")
    if digest(trial/LEVEL)!=source_files[LEVEL][0]:
        raise ValueError("Changed parking")
    report=home/"model.json"
    changed=CHANGED|{p.relative_to(trial).as_posix() for p in (trial/OUT).rglob("*") if p.is_file()}
    if report.is_file():
        info=read(report)
        if info["mode"]!=mode:raise ValueError(mode)
        if not (editing or stage or pin):
            for p,sha in info["inputs"].items():
                if digest(Path(p))!=sha:raise ValueError("Stale "+p)
            if info["state"]!="saved":raise ValueError("Incomplete "+mode)
            if any((mode in ("Control","Stock"))!=(info["files"][p]==source_files[p][0]) for p in CHANGED):
                raise ValueError("Check cab and wheel material")
            if changed!=(CHANGED if mode in ("Control","Stock") else CHANGED|MAPS):
                raise ValueError("Check bakes")
        files=info["files"]
    elif create or editing or stage or pin:
        files={k:source_files[k][0] for k in CHANGED}
    else:
        raise ValueError("Expected fit record")
    if set(files)!=changed or any(digest(independent(trial/p,trial))!=v for p,v in files.items()):
        raise ValueError("Unexpected changes")
    if mode!="Identical" or create or pin:return
    verify("Tyre")
    revised=WORK/"Tyre"
    data=read(revised/"model.json")
    if set(data["files"])!=CHANGED|MAPS:raise ValueError("Rebuild the new wheel")
    read_other=read(revised/'copy.json')
    if set(read_other)!=set(source_files):raise ValueError('Different trial files')
    for p,(sha,_,_) in source_files.items():
        if p!=LEVEL and read_other[p][0]!=sha:
            raise ValueError("Mismatch "+p)
    expected=dict(mode=mode,state="saved",model=data["model"],files=data["files"],
                  inputs={str(p):digest(p) for p in (revised/"model.json",trial/LEVEL,source.parent/"model.json")})
    if stage:
        for p,sha in data["files"].items():
            dest=independent(trial/p,trial)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists() or digest(dest)!=sha:shutil.copyfile(revised/"Trial"/p,dest)
            if digest(dest)!=sha:raise ValueError(p)
        independent(report,home).write_text(json.dumps(expected,indent=1))
    elif info!=expected:raise ValueError("Restage matching tyre")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for opt in ("create","editing","stage","full","pin"):p.add_argument("--"+opt,action="store_true")
    verify(**vars(p.parse_args()))
