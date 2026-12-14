"""Independent Battle copy. Only the two static mesh packages can change."""
from pathlib import Path
import argparse
from allotment_project import (HERE,WORK as SOURCE,TRIAL as BASE,BUILD as CLOSE,DEST,LEVEL,
                                NAMES,digest,read,independent,copy_files,check_files,verify as source_verify)

WORK=SOURCE/"Distance"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
MESHES={DEST+"/"+n+".uasset" for n in NAMES}


def verify(create=False,importing=False,full=False):
    source_verify()
    if create:
        copy_files(BASE,WORK,MESHES)
    check_files(BASE,WORK,MESHES,"Content/Bench/Field/Unused",full)
    if (TRIAL/"Content/Bench/Field/Unused").exists() or digest(BASE/LEVEL)!=digest(TRIAL/LEVEL):
        raise ValueError("Unexpected asset or level")
    if importing or create:
        return
    data=read(WORK/"packages.json")
    if set(data["files"])!=MESHES or set(data["gardens"])!=set(NAMES):
        raise ValueError("Expected two distance meshes")
    for k,v in data["sources"].items():
        if digest(Path(k))!=v:
            raise ValueError("Stale distance source "+k)
    for k,v in data["files"].items():
        if digest(independent(TRIAL/k,TRIAL))!=v or digest(BASE/k)==v:
            raise ValueError("Wrong distance mesh "+k)
    print("PASS isolated distance models")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("copy","importing","full"):
        p.add_argument("--"+name,action="store_true")
    a=p.parse_args()
    verify(a.copy,a.importing,a.full)
