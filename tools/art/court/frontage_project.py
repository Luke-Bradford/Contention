"""A copy of the paired window study with only the private Battle level and garden directory editable."""
from pathlib import Path
import argparse
from bloom_project import FIELD,HERE,TRIAL as BASE,WORK as PLANTS,GABLE,HIP,independent,read,digest,verify as plants
from verge_project import check_files,copy_files

WORK=FIELD/"Frontage"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
DEST="Content/Bench/Field/Frontage"
LEVEL="Content/Maps/Battle.umap"
NAMES=("SM_Court_PorchGarden","SM_Court_CornerGarden")


def verify(create=False,importing=False,full=False):
    plants()
    if create:
        copy_files(BASE,WORK,{LEVEL})
    check_files(BASE,WORK,{LEVEL},DEST,full)
    for path,sha in read(WORK/"survey.json")["inputs"].items():
        if digest(Path(path))!=sha:
            raise ValueError("Refresh measurements for "+path)
    if importing or create:
        return
    data=read(WORK/"packages.json")
    if set(data["gardens"])!=set(NAMES) or digest(BASE/LEVEL)==digest(TRIAL/LEVEL):
        raise ValueError("Check private level")
    for name,sha in data["sources"].items():
        if digest(Path(name))!=sha:
            raise ValueError("Refresh frontage for "+name)
    files={f.relative_to(TRIAL).as_posix() for f in (TRIAL/DEST).rglob("*") if f.is_file()}|{LEVEL}
    if files!=set(data["files"]) or any(digest(independent(TRIAL/p,TRIAL))!=data["files"][p] for p in files):
        raise ValueError("Changed garden packages")
    for house in (GABLE,HIP):
        if digest(BASE/house)!=digest(TRIAL/house):
            raise ValueError("House changed")
    print("PASS paired garden level")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for option in ("copy","full","importing"):
        p.add_argument("--"+option,action="store_true")
    options=p.parse_args()
    verify(options.copy,options.importing,options.full)
