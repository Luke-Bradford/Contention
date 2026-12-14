"""A private build with the Rose game as the unchanged control. No links to shared packages."""
from pathlib import Path
import json,argparse
from rose_project import TRIAL as BASE,WORK as PRIOR,verify as previous,read,digest,independent
from linden_survey import WORK,SITE,BUILD,NAME,HERE
from verge_project import copy_files,check_files,PIN

DEST="Content/Bench/Field/Linden"
TRIAL=WORK/"Trial"
MESH="Content/Environment/Buildings/Meshes/"+NAME+".uasset"


def verify(create=False,full=False,importing=False):
    previous(full=False)
    if create and not (WORK/"copy.json").exists():
        copy_files(BASE,WORK,{MESH})
    check_files(BASE,WORK,set() if create else {MESH},DEST,full)
    if any(digest(TRIAL/q)!=digest(BASE/q) for q in PIN):
        raise ValueError("Use the same game modules")
    if not importing and not create:
        record=read(WORK/"packages.json")
        expected={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}|{MESH}
        if set(record["files"])!=expected or digest(BASE/MESH)==digest(TRIAL/MESH):
            raise ValueError("Check the independent corner house")
        for f,sha in record["files"].items():
            if digest(independent(TRIAL/f,TRIAL))!=sha:
                raise ValueError("Recheck imported asset "+f)
        for f,sha in record["sources"].items():
            if digest(Path(f))!=sha:
                raise ValueError("Changed input "+f)
    print("PASS independent Linden copy")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("copy","importing","full"):
        parser.add_argument("--"+name,action="store_true")
    args=parser.parse_args()
    verify(args.copy,args.full,args.importing)
