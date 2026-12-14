"""Use the current two private infantry outfits and luggage on the appearance build."""
import argparse,json,shutil
from pathlib import Path
from wash_project import WORK as WASH,HERE,read,digest,independent,verify as wall
from verge_project import copy_files,check_files
import cuff_project as body

SOURCE=WASH/"Full/Trial"
WORK=WASH.parent/"Wardrobe"
TRIAL=WORK/"Trial"
DRESSED=body.WORK/"Individual/Trial"
MARCH="Content/Bench/Field/March/"
DEST="Content/Units/Kits"
PACKS=("adc_bedroll","adc_drybag","edp_wrap","edp_pannier")
KITS={DEST+"/SM_"+name+".uasset":MARCH+"SM_"+name+".uasset" for name in PACKS}
TRANSFER=body.FILES|{MARCH+"M_Travel.uasset"}
CHANGE=TRANSFER|set(KITS)
RUNS=("Uniform","Personal","Repeat")


def inputs():
    return {str(p):digest(p) for p in (HERE/"wardrobe_import.py",HERE/"wardrobe_project.py",
            DRESSED.parent/"fit.json",WASH/"Full/runtime.json",WASH/"Full/bindings.json")}


def verify(create=False,initial=False,full=False):
    if create:
        wall("Full")
        body.verify("Individual")
        copy_files(SOURCE,WORK,TRANSFER)
        for key in TRANSFER:
            shutil.copyfile(independent(DRESSED/key,DRESSED),independent(TRIAL/key,TRIAL))
    check_files(SOURCE,WORK,TRANSFER,DEST,full)
    present={k.relative_to(TRIAL).as_posix() for k in (TRIAL/DEST).rglob("*") if k.is_file()}
    early=initial or create
    if present!=(set() if early else set(KITS)):raise ValueError("Unexpected kit assets")
    # Both roles must use the exact tested skeleton and the four original pack models.
    for k in (*KITS.values(),*(k[:-7]+"_Skeleton.uasset" for k in body.MESH.values())):
        if digest(DRESSED/k)!=digest(TRIAL/k):raise ValueError(k)
    for k in TRANSFER:
        if (early or k not in body.MESH.values()) and digest(independent(TRIAL/k,TRIAL))!=digest(DRESSED/k):
            raise ValueError(k)
    if early:return
    doc=read(WORK/"bindings.json")
    if doc["inputs"]!=inputs() or doc["files"]!={k:digest(independent(TRIAL/k,TRIAL)) for k in CHANGE}:
        raise ValueError("Inspect the two private outfits")
    if any(digest(TRIAL/k)==digest(DRESSED/k) for k in body.MESH.values()):
        raise ValueError("Expected personal clothing")
    if set(doc["kits"])!=set(KITS):raise ValueError("Kit manifest")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("create","initial","full"):p.add_argument("--"+k,action="store_true")
    verify(**vars(p.parse_args()))
