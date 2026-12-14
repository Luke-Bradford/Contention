"""Private copies of the varied and plain groups for a comparison of leg and foot fit."""
from pathlib import Path
import argparse
import canvas_project
from carry_project import (HERE,WORK as SOURCE,BUILD as PREVIOUS,UNIFORMS,TEAMS,LEVEL,MODES,MESH,FILES,
                           PARENTS,read,digest,independent,copy_files,check_files,verify as original)
WORK=SOURCE.parent/"Stride"
BUILD=WORK/"Build"


def parent(mode):
    return (canvas_project.WORK if mode=="Individual" else SOURCE)/mode


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    base=parent(mode)/"Trial"
    if create:
        (canvas_project.verify if mode=="Individual" else original)(mode)
        copy_files(base,home,FILES)
    check_files(base,home,FILES,"Content/Bench/Field/Stride",full)
    if (trial/"Content/Bench/Field/Stride").exists() or digest(trial/LEVEL)!=digest(base/LEVEL):
        raise ValueError("Check level and materials")
    record=home/"fit.json"
    if record.is_file():
        data=read(record)
        if data["mode"]!=mode:
            raise ValueError(mode)
        expected=data["files"]
        if not editing:
            for p,sha in data["inputs"].items():
                if digest(Path(p))!=sha:
                    raise ValueError("Reimport "+p)
            if data["state"]!="saved" or any(expected[k]==digest(base/k) for k in FILES):
                raise ValueError("Incomplete import")
    elif editing or create:
        expected={k:digest(base/k) for k in FILES}
    else:
        raise ValueError("No import")
    if set(expected)!=FILES or any(digest(independent(trial/k,trial))!=expected[k] for k in FILES):
        raise ValueError("Inspect changed body")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for arg in ("create","editing","full"):
        p.add_argument("--"+arg,action="store_true")
    verify(**vars(p.parse_args()))
