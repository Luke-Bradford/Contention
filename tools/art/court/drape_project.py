"""Private rebuild of the two character meshes and four inherited cloth materials."""
from pathlib import Path
import argparse
from glove_project import (HERE,WORK as SOURCE,BUILD as PREVIOUS,PACK,LEVEL,MESH,MODES,TEAMS,UNIFORMS,
                          verify as verify_glove,digest,read,independent,check_files,copy_files)
WORK=SOURCE.parent/"Drape"
BUILD=WORK/"Build"
PARENTS={team:("Content/Bench/Field/Sleeve/M_Cloth_"+team+".uasset",
              "Content/Bench/Field/March/M_March_"+team+".uasset") for team in TEAMS}
FILES=set(MESH.values())|{f for pair in PARENTS.values() for f in pair}


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    base=SOURCE/mode/"Trial"
    if create:
        verify_glove(mode)
        copy_files(base,home,FILES)
    check_files(base,home,FILES,"Content/Bench/Field/Drape",full)
    if (trial/"Content/Bench/Field/Drape").exists() or digest(trial/LEVEL)!=digest(base/LEVEL):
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
