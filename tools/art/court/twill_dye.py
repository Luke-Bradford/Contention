"""An isolated second study of role 1. Only the pack material parent may change."""
import argparse,json
from pathlib import Path
import twill_project as trial
from twill_project import WORK,HERE,PICK,read,independent,digest,variants,check_files,copy_files

MODE="Dyed"
ROOT=WORK/MODE
SOURCE=WORK/"Fabric/Trial"
TRIAL=ROOT/"Trial"
PARENT=variants(1)[0]
PALETTE=SOURCE/"data/factions.json"
SHADER=HERE/"twill_cloth.ush"
BAG=HERE/"twill.ush"


def inputs():
    return {str(p):digest(p) for p in (HERE/"twill_dye.py",HERE/"twill_finish.py",PICK,SHADER,BAG,
            PALETTE,SOURCE.parent/"bindings.json")}


def linear(c):
    s=c/255.
    return s/12.92 if s<=.04045 else ((s+.055)/1.055)**2.4


def code():
    faction,=[q["art"] for q in read(PALETTE)["factions"] if q["id"]=="edp"]
    if faction["pattern"]!="digital" or len(faction["palette"])!=4:raise ValueError("Check EDP design")
    inks=[]
    for i,c in enumerate(faction["palette"]):
        rgb=",".join(f"{linear(v):.6f}" for v in bytes.fromhex(c[1:]))
        inks.append(f"float3 Ink{i}=float3({rgb});")
    bag=BAG.read_text(encoding="utf8")
    gate="if (Layout.x<=.6875 || Layout.x>=.75 || Layout.y<.25 || Layout.y>=.5)"
    if bag.count(gate+" return Cloth.rgb;")!=1 or bag.count("float fibre=")!=1:raise ValueError("Check UV gate")
    bag=bag.replace(gate+" return Cloth.rgb;","")
    other="\n".join([gate+" {",*inks,SHADER.read_text(encoding="utf8"),"}"])
    return bag.replace("float fibre=",other+"\nfloat fibre=")


def verify(create=False,initial=False,full=False):
    if create:
        trial.verify("Fabric")
        copy_files(SOURCE,ROOT,{PARENT})
    check_files(SOURCE,ROOT,{PARENT},"Content/Bench/Field/Dyed",full)
    if (TRIAL/"Content/Bench/Field/Dyed").exists():raise ValueError("Unexpected materials")
    if trial.roles("Fabric")!=(1,):raise ValueError("Recheck survey")
    for k in [*trial.MESH.values(),variants(1)[1],trial.ATLAS,trial.CLOTH,trial.PARENT]:
        if digest(SOURCE/k)!=digest(TRIAL/k):raise ValueError(k)
    current=digest(independent(TRIAL/PARENT,TRIAL))
    if create or initial:
        if current!=digest(SOURCE/PARENT):raise ValueError("Expected original parent")
        return
    if (current==digest(SOURCE/PARENT) or read(ROOT/"bindings.json")!=
        dict(inputs=inputs(),mode=MODE,files={PARENT:current})):raise ValueError("Review field print")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for opt in ("create","initial","full"):parser.add_argument("--"+opt,action="store_true")
    verify(**vars(parser.parse_args()))
