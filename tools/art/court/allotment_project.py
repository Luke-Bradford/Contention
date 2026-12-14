"""Immutable copy of the latest private damage study, with editable level and yard assets."""
from pathlib import Path
import argparse
from fall_project import HERE,FIELD,TRIAL as BASE,WORK as PRIOR,MAP,PACKAGES,independent,read,digest,verify as base_verify
from frontage_project import LEVEL
from verge_project import copy_files,check_files

WORK=FIELD/"Allotment"
TRIAL=WORK/"Trial"
DEST="Content/Bench/Field/Allotment"
BUILD=WORK/"Build"
DRESSING="data/maps/greybox_01/dressing.json"
NAMES=("SM_Court_DugPlot","SM_Court_WinterGreens")
REFERENCES=FIELD/"Frontage/packages.json"


def verify(create=False,importing=False,full=False):
    base_verify()
    if create:
        copy_files(BASE,WORK,{LEVEL})
    check_files(BASE,WORK,{LEVEL},DEST,full)
    if any(digest(BASE/p)!=digest(TRIAL/p) for p in (*PACKAGES,MAP,DRESSING)):
        raise ValueError("Building or layout changed")
    if create or importing:
        return
    result=read(WORK/"packages.json")
    if set(result["gardens"])!=set(NAMES) or digest(BASE/LEVEL)==digest(TRIAL/LEVEL):
        raise ValueError("Missing garden actors")
    for file,want in result["sources"].items():
        if digest(Path(file))!=want:
            raise ValueError("Rebuild "+file)
    packages={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}|{LEVEL}
    if packages!=set(result["files"]) or any(digest(independent(TRIAL/k,TRIAL))!=v for k,v in result["files"].items()):
        raise ValueError("Modified yard packages")
    print("PASS paired rear plots")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("copy","importing","full"):
        parser.add_argument("--"+name,action="store_true")
    args=parser.parse_args()
    verify(args.copy,args.importing,args.full)
