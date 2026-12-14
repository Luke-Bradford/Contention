"""Two field kits share a parent and a rig-specific pocket offset. The Battle copy is private."""
import argparse, json
from pathlib import Path
import twill_dye as base
from twill_project import HERE,MESH,independent,read,digest,check_files,copy_files,variants,CLOTH,ATLAS

WORK=base.ROOT.parent.parent/"Satchel"
ROOT=WORK/"Mend"
TRIAL=ROOT/"Trial"
DEST="Content/Bench/Field/Satchel"
CLOTH2=DEST+"/MI_Wax_edp_2.uasset"
PARENT=base.PARENT
BODY=MESH[2]
SURVEY=WORK/"survey.json"
CANVAS=HERE/"satchel.ush"
SUIT=HERE/"satchel_cloth.ush"
REPORT=ROOT/"bindings.json"


def survey():
    changes=[]
    a=read(base.ROOT.parent/"survey.json")
    b=read(SURVEY)
    if len(a)!=3 or len(b)!=3:raise ValueError("Missing level")
    for i,(prior,next_) in enumerate(zip(a,b,strict=True)):
        for row,role in ((prior,1),(next_,2)):
            path=Path(row["file"])
            suffix=f"_lod{i}" if i else ""
            if path.name!=f"soldier_edp_{role}{suffix}.fbx" or digest(path)!=row["digest"]:raise ValueError(path)
            if len(row["groups"])!=(3 if i<2 else 2):raise ValueError("Recheck bag pieces")
            for piece in row["groups"]:
                (l,r),(bottom,top)=piece["uv"]
                if not (.6875<l<r<.75 and .5<bottom<top<.75):raise ValueError(piece)
        for old,new in zip(prior["groups"],next_["groups"],strict=True):
            changes.extend(round(t-s,3) for s,t in zip(old["cm"][2],new["cm"][2],strict=True))
    if max(changes)-min(changes)>.03:raise ValueError(("Offsets",changes))
    return round(sum(changes)/len(changes),3)


def code():
    source=base.code()
    old=base.SHADER.read_text(encoding="utf8")
    if source.count(old)!=1 or source.count("float fibre=")!=1:raise ValueError("Review original graph")
    # Keep the four original inks. Increase the area of darker islands and leave the identification bands alone.
    cloth=old.replace("float field=.63*islands","float field=-.066+.63*islands")
    cloth=cloth.replace("fade*.12*wash","fade*.064*wash")
    cloth=cloth.replace("return lerp(fabric,Cloth.rgb,tape);",SUIT.read_text(encoding="utf8"))
    prefix=source.split("float fibre=")[0].replace(old,cloth)
    return prefix+CANVAS.read_text(encoding="utf8")


def inputs():
    return {str(p):digest(p) for p in (HERE/"satchel_project.py",HERE/"satchel_import.py",
             HERE/"satchel_survey.py",HERE/"twill_survey.py",SURVEY,base.ROOT.parent/"survey.json",
             base.ROOT/"bindings.json",CANVAS,SUIT,base.SHADER,base.BAG,base.PALETTE)}


def verify(create=False,initial=False,full=False):
    if create or full:base.verify(full=full)
    if create:copy_files(base.TRIAL,ROOT,{PARENT,BODY})
    check_files(base.TRIAL,ROOT,{PARENT,BODY},DEST,full)
    for name in (CLOTH,ATLAS,MESH[1],MESH[3],variants(1)[1]):
        if digest(TRIAL/name)!=digest(base.TRIAL/name):raise ValueError(name)
    changed={k for k in (BODY,PARENT) if digest(TRIAL/k)!=digest(base.TRIAL/k)}
    additions={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    if create or initial:
        if changed or additions or REPORT.exists():raise ValueError("Require clean copy")
        return
    if changed!={BODY,PARENT} or additions!={CLOTH2}:raise ValueError("Inspect modified packages")
    report=read(REPORT)
    hashes={k:digest(independent(TRIAL/k,TRIAL)) for k in changed|additions}
    if (report["inputs"]!=inputs() or report["files"]!=hashes or report["rise"]!=survey()
        or report["lods"]!=3 or report["role"]!=2 or report["face"][0]!=report["face"][1]):
        raise ValueError("Recheck imported cloth and body")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for flag in ("create","initial","full"):p.add_argument("--"+flag,action="store_true")
    verify(**vars(p.parse_args()))
