"""Private ground look at two named sections of the Battle road."""
import argparse,json
from pathlib import Path
import satchel_project as kits
from satchel_project import HERE,read,digest,independent,check_files,copy_files

ROOT=kits.WORK.parent/"Crossing"
WORK=ROOT/"Tar"
TRIAL=WORK/"Trial"
SOURCE=kits.TRIAL
DEST="Content/Bench/Field/Crossing"
MATERIAL="Content/Environment/Ground/M_Terrain.uasset"
GRAIN="Content/Environment/Ground/T_Asphalt031_Color.uasset"
MASK=DEST+"/T_Crossing.uasset"
BAKE=ROOT/"T_Crossing.tga"
REPORT=WORK/"bindings.json"
MAP="data/maps/greybox_01/map.json"


def inputs():
    bake=read(ROOT/"road.json")
    if bake!={"bake":digest(HERE/"crossing_bake.py"),"mask":digest(BAKE),"seed":digest(HERE/"variation.py")}:
        raise ValueError("Rebuild crossing mask")
    m=read(SOURCE/MAP)
    road,=[r for r in m["terrain"] if r["id"]=="main_road"]
    if (m["id"]!="greybox_01" or road["line"]!=[[500,0],[510,300],[512,512],[514,724],[524,1023]]
        or road["half_width_cells"]!=1):raise ValueError("Check road alignment")
    return {str(p):digest(p) for p in (HERE/"crossing_project.py",HERE/"crossing_import.py",HERE/"crossing.ush",
            ROOT/"road.json",SOURCE/MAP,SOURCE/MATERIAL,SOURCE/GRAIN,kits.REPORT)}


def verify(create=False,initial=False,full=False):
    if create:kits.verify()
    if create:copy_files(SOURCE,WORK,{MATERIAL})
    check_files(SOURCE,WORK,{MATERIAL},DEST,full)
    for key in (GRAIN,MAP,kits.PARENT,kits.CLOTH2,kits.BODY,"Binaries/Win64/UnrealEditor-Contention.dll"):
        if digest(TRIAL/key)!=digest(SOURCE/key):raise ValueError(key)
    extra={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    material=digest(independent(TRIAL/MATERIAL,TRIAL))
    if create or initial:
        if extra or REPORT.exists() or material!=digest(SOURCE/MATERIAL):raise ValueError("Clean copy required")
        if initial:inputs()
        return
    if extra!={MASK} or material==digest(SOURCE/MATERIAL):raise ValueError("Check ground assets")
    row=read(REPORT)
    if (row["inputs"]!=inputs() or row["files"]!={k:digest(independent(TRIAL/k,TRIAL)) for k in (MASK,MATERIAL)}
        or row["dimensions"]!=[2048,4096] or row["normal"][0]!=row["normal"][1]):
        raise ValueError("Recheck ground graph")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("create","initial","full"):p.add_argument("--"+k,action="store_true")
    verify(**vars(p.parse_args()))
