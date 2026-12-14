"""Two independent private copies with identical paired character packages."""
import argparse
from pathlib import Path
from sleeve_project import (HERE,FIELD,WORK as SOURCE,BASE as CLEAN,LEVEL,MAP,MESH,TEAMS,
                             verify as sleeve,read,digest,independent,copy_files,check_files)

BASE=SOURCE/"Tailored"/"Trial"
WORK=FIELD/"March"
BUILD=WORK/"Build"
DEST="Content/Bench/Field/March"
MODES=("Control","Individual")


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    if create:
        sleeve("Tailored")
        copy_files(BASE,home,{LEVEL})
    check_files(BASE,home,{LEVEL},DEST,full)
    for k in [*MESH.values(),MAP]:
        if digest(trial/k)!=digest(BASE/k):
            raise ValueError(k)
    changed={LEVEL}|{p.relative_to(trial).as_posix() for p in (trial/DEST).rglob("*") if p.is_file()}
    if (home/"cast.json").exists():
        current=read(home/"cast.json")
        hashes=current["files"]
        if mode!=current["mode"]:
            raise ValueError(mode)
        if not editing:
            for path,sha in current["inputs"].items():
                if digest(Path(path))!=sha:
                    raise ValueError(path)
            if digest(trial/LEVEL) in (digest(CLEAN/LEVEL),digest(BASE/LEVEL)):
                raise ValueError("Check staged level")
    elif editing or create:
        hashes={LEVEL:digest(BASE/LEVEL)}
    else:
        raise ValueError("Missing cast")
    if set(hashes)!=changed or any(digest(independent(trial/k,trial))!=sha for k,sha in hashes.items()):
        raise ValueError("March project changed")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for option in ("create","editing","full"):
        p.add_argument("--"+option,action="store_true")
    verify(**vars(p.parse_args()))
