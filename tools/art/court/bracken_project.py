"""Separate Battle copy for the two woodland assets and ground response."""
import argparse,json
from pathlib import Path
import crossing_project as road
from crossing_project import HERE,read,digest,independent,check_files,copy_files,MATERIAL

ROOT=road.ROOT.parent/"Bracken"
SOURCE=road.TRIAL
WORK=ROOT/"Wood"
TRIAL=WORK/"Trial"
BUILD=ROOT/"Build"
FOLDER="Content/Environment/Dressing/Meshes"
MODELS=("SM_bracken_0","SM_bracken_1")
MODELPATHS={FOLDER+"/"+n+".uasset" for n in MODELS}
DEST="Content/Bench/Field/Bracken"
EXTRA={DEST+"/"+n+".uasset" for n in ("M_Fronds","T_Fronds")}
REPORT=WORK/"bindings.json"


def verify(create=False,initial=False,full=False):
    road.verify()
    changed=MODELPATHS|{MATERIAL}
    if create:copy_files(SOURCE,WORK,changed)
    check_files(SOURCE,WORK,changed,DEST,full)
    assets={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    if create or initial:
        if assets or REPORT.exists() or any(digest(TRIAL/p)!=digest(SOURCE/p) for p in changed):
            raise ValueError("Expected untouched copy")
        if initial:inputs()
        return
    record=read(REPORT)
    if assets!=EXTRA or record["inputs"]!=inputs():raise ValueError("Stale bracken")
    if record["files"]!={p:digest(independent(TRIAL/p,TRIAL)) for p in changed|EXTRA}:
        raise ValueError("Package change")
    if any(digest(TRIAL/p)==digest(SOURCE/p) for p in changed):raise ValueError("No change")
    for name in MODELS:
        mesh=record["new"][name]
        if (mesh["triangles"]!=read(BUILD/(name+".json"))["triangles"] or mesh["nanite"]
            or mesh["materials"]!=["/Game/"+DEST[8:]+"/M_Fronds.M_Fronds"]):
            raise ValueError("Bad binding "+name)


def inputs():
    data=read(BUILD/"plants.json")
    if any(digest(BUILD/key)!=sha for key,sha in data["files"].items()):raise ValueError("Rebuild FBX")
    for key,sha in data["source"].items():
        if digest(HERE/key)!=sha:raise ValueError("Regenerate "+key)
    return {str(p):digest(p) for p in (HERE/"bracken_project.py",HERE/"bracken_import.py",HERE/"dry_grass.ush",
            BUILD/"plants.json",road.REPORT,SOURCE/MATERIAL,SOURCE/road.MAP,*(SOURCE/k for k in sorted(MODELPATHS)))}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("create","initial","full"):p.add_argument("--"+key,action="store_true")
    verify(**vars(p.parse_args()))
