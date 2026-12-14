"""Three parked transports on a copy of Battle, retaining the signed revised cab."""
from pathlib import Path
import argparse
from bend_project import (WORK as REFERENCE,HERE,LEVEL,read,digest,independent,copy_files,
                          check_files,verify as previous)
from march_project import CLEAN
from motor_project import ASSET,WORK as MOTOR

WORK=REFERENCE.parent/"Fleet"
BASE=REFERENCE/"Individual"/"Trial"
DEST="Content/Bench/Field/Fleet"
BUILD=WORK/"Build"
MODES=("Control","Individual")


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    if create:
        previous("Individual")
        copy_files(BASE,home,{LEVEL})
    check_files(BASE,home,{LEVEL},DEST,full)
    body=read(MOTOR/"body.json")
    for k,v in {ASSET:body["body"],**body["files"]}.items():
        if digest(trial/k)!=v:
            raise ValueError(k)
    if digest(CLEAN/LEVEL)!=read(REFERENCE.parent/"March/Individual/cast.json")["inputs"][str(CLEAN/LEVEL)]:
        raise ValueError("Source map")
    changed={LEVEL}|{p.relative_to(trial).as_posix() for p in (trial/DEST).rglob("*") if p.is_file()}
    if (home/"fit.json").exists():
        current=read(home/"fit.json")
        hashes=current["files"]
        if mode!=current["mode"]:
            raise ValueError(mode)
        if not editing:
            for path,sha in current["inputs"].items():
                if digest(Path(path))!=sha:
                    raise ValueError("Stale "+path)
            if current["status"]!="saved" or digest(trial/LEVEL) in (digest(CLEAN/LEVEL),digest(BASE/LEVEL)):
                raise ValueError("Check staged level")
    elif editing or create:
        hashes={LEVEL:digest(BASE/LEVEL)}
    else:
        raise ValueError("Missing transport readback")
    if set(hashes)!=changed or any(digest(independent(trial/k,trial))!=sha for k,sha in hashes.items()):
        raise ValueError("Fleet project changed")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for option in ("create","editing","full"):
        p.add_argument("--"+option,action="store_true")
    verify(**vars(p.parse_args()))
