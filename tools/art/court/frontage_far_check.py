"""Keep the garden distance run on the same Battle map, runtime, cameras and materials."""
from pathlib import Path
import argparse
from frontage_project import TRIAL as BASE,WORK as ORIGINAL,HERE,NAMES,DEST,LEVEL,read,digest,independent,verify as near
from verge_project import check_files,copy_files

WORK=ORIGINAL/"Distance"
TRIAL=WORK/"Trial"
LOW=WORK/"Build"
SPECIAL={DEST+"/"+name+".uasset" for name in NAMES}


def check(importing=False,full=False,create=False):
    near()
    if create:
        copy_files(BASE,WORK,SPECIAL)
    check_files(BASE,WORK,SPECIAL,"Content/Bench/Field/Unused",full)
    if digest(TRIAL/LEVEL)!=digest(BASE/LEVEL):
        raise ValueError("Different level")
    if importing or create:
        return
    result=read(WORK/"packages.json")
    for path,sha in result["sources"].items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    if set(result["files"])!=SPECIAL:
        raise ValueError("Check packages")
    for k,v in result["files"].items():
        if digest(independent(TRIAL/k,TRIAL))!=v or digest(BASE/k)==v:
            raise ValueError(k)
    for name in NAMES:
        orig=read(ORIGINAL/"packages.json")["gardens"][name]
        new=result["gardens"][name]
        if (new["hulls"] or orig["pivot"]!=new["pivot"] or orig["address"]!=new["address"]
            or new["mesh"]["triangles"]>=.2*orig["mesh"]["triangles"]
            or any(new["mesh"][k]!=orig["mesh"][k] for k in ("asset","slots","materials","nanite"))):
            raise ValueError("Check distance result "+name)
    print("PASS same level, two lighter meshes, no collision hulls")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("importing","full","copy"):
        p.add_argument("--"+key,action="store_true")
    args=p.parse_args()
    check(args.importing,args.full,args.copy)
