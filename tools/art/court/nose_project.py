"""Two private, isolated copies of the three parked ADC vehicles."""
from pathlib import Path
import argparse
from fleet_project import WORK as FLEET, DEST, LEVEL, HERE, read, digest, independent, copy_files, check_files, verify as original

WORK=FLEET.parent/"Nose"
BASE=FLEET/"Individual"/"Trial"
SOURCE=FLEET/"Build"
BUILD=WORK/"Build"
CAB=DEST+"/SM_FleetCab.uasset"
MODES=("Control","Trim")
OUT="Content/Bench/Field/Nose"


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    if create:
        original("Individual")
        copy_files(BASE,home,{CAB})
    check_files(BASE,home,{CAB},OUT,full)
    source=read(BASE.parent/"fit.json")["files"]
    for k,v in source.items():
        if k!=CAB and digest(independent(trial/k,trial))!=v:
            raise ValueError("Changed placement or finish "+k)
    modified={CAB}|{p.relative_to(trial).as_posix() for p in (trial/OUT).rglob("*") if p.is_file()}
    report=home/"model.json"
    if report.is_file():
        info=read(report)
        expected=info["files"]
        if mode!=info["mode"]:
            raise ValueError(mode)
        if not editing:
            for p,sha in info["inputs"].items():
                if digest(Path(p))!=sha:
                    raise ValueError("Changed "+p)
            if info["state"]!="saved" or (mode=="Control")!=(expected[CAB]==source[CAB]):
                raise ValueError("Check imported cab")
    elif editing or create:
        expected={CAB:source[CAB]}
    else:
        raise ValueError("No model report")
    if set(expected)!=modified or any(digest(independent(trial/k,trial))!=v for k,v in expected.items()):
        raise ValueError("Unknown cab state")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for option in ("create","editing","full"):
        p.add_argument("--"+option,action="store_true")
    verify(**vars(p.parse_args()))
