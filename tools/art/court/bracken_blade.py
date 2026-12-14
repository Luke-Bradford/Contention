"""Isolate the blade material from the soil response and frond geometry."""
import argparse,json
import bracken_project as woods
from bracken_project import ROOT,HERE,read,digest,independent,check_files,copy_files

SOURCE=woods.TRIAL
WORK=ROOT/"Edge"
TRIAL=WORK/"Trial"
BLADE="Content/Bench/Field/Verge/M_Blade.uasset"
REPORT=WORK/"bindings.json"


def inputs():
    return {str(p):digest(p) for p in (SOURCE/BLADE,woods.REPORT,HERE/"bracken_blade.py",HERE/"bracken_finish.py")}


def verify(create=False,initial=False,full=False):
    if create:
        woods.verify()
        copy_files(SOURCE,WORK,{BLADE})
    check_files(SOURCE,WORK,{BLADE},"Content/Bench/Field/Unused",full)
    if (TRIAL/"Content/Bench/Field/Unused").exists():raise ValueError("Unexpected assets")
    for k in (*woods.MODELPATHS,woods.MATERIAL,*woods.EXTRA,"Binaries/Win64/UnrealEditor-Contention.dll"):
        if digest(TRIAL/k)!=digest(SOURCE/k):raise ValueError(k)
    material=digest(independent(TRIAL/BLADE,TRIAL))
    if create or initial:
        if REPORT.exists() or material!=digest(SOURCE/BLADE):raise ValueError("Clean copy required")
        return
    row=read(REPORT)
    if row["inputs"]!=inputs() or material!=row["blade"] or material==digest(SOURCE/BLADE):
        raise ValueError("Blade mismatch")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("create","initial","full"):p.add_argument("--"+key,action="store_true")
    verify(**vars(p.parse_args()))
