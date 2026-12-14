"""Independent copies of the staged levels. Allow only two character packages to change."""
from pathlib import Path
import argparse
from march_project import (HERE,WORK as SOURCE,BUILD as PACK,LEVEL,MESH,MODES,TEAMS,
                           verify as verify_march,digest,read,independent,check_files,copy_files)
from sleeve_project import WORK as UNIFORMS

WORK=SOURCE.parent/"Seam"
BUILD=WORK/"Build"
FILES=set(MESH.values())


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    base=SOURCE/mode/"Trial"
    if create:
        verify_march(mode)
        copy_files(base,home,FILES)
    check_files(base,home,FILES,"Content/Bench/Field/Seam",full)
    if (trial/"Content/Bench/Field/Seam").exists() or digest(trial/LEVEL)!=digest(base/LEVEL):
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
