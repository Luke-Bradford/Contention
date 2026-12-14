"""Test one garment material in private copies of the validated #862 wardrobe."""
import argparse,json
from pathlib import Path
from wardrobe_project import TRIAL as SOURCE,WORK as ORIGINAL,HERE,digest,read,independent,verify as original
from verge_project import copy_files,check_files

WORK=ORIGINAL.parent/"Twill"
DEST="Content/Bench/Field/Twill"
MESH={i:f"Content/Units/Soldiers/SK_Soldier_edp_{i}.uasset" for i in (1,2,3)}
MODES=("Trace","Reference","Fabric")
PARENT="Content/Units/Materials/M_SoldierKit.uasset"
CLOTH="Content/Units/Materials/MI_SoldierKit_edp.uasset"
ATLAS="Content/Units/Textures/T_SoldierKit_edp_BaseColor.uasset"
PICK=WORK/"selection.json"


def roles(mode):
    if mode=="Trace":return tuple(MESH)
    if mode=="Reference":return ()
    if mode!="Fabric":raise ValueError(mode)
    row=read(PICK)
    if row["role"] not in MESH or any(digest(Path(k))!=v for k,v in row["files"].items()):
        raise ValueError("Recheck the diagnostic capture")
    return (row["role"],)


def shader(mode):
    if mode=="Trace":return HERE/"twill_probe.ush"
    if mode=="Fabric":return HERE/"twill.ush"
    raise ValueError(mode)


def inputs(mode):
    paths=[ORIGINAL/"bindings.json",ORIGINAL/"review.json"]
    if mode!="Reference":paths.extend([HERE/"twill_import.py",shader(mode)])
    if mode=="Fabric":paths.append(PICK)
    return {str(p):digest(p) for p in paths}


def variants(idx):
    return (f"{DEST}/M_Drill_{idx}.uasset",f"{DEST}/MI_Drill_{idx}.uasset")


def verify(mode,create=False,initial=False,full=False):
    if mode not in MODES:raise ValueError(mode)
    root=WORK/mode
    trial=root/"Trial"
    if create:
        original()
        copy_files(SOURCE,root,set(MESH.values()))
    ids=() if create or initial else roles(mode)
    bodies={MESH[i] for i in ids}
    check_files(SOURCE,root,bodies,DEST,full)
    prior=read(root/"copy.json")
    for k in (CLOTH,PARENT,ATLAS,*read(ORIGINAL/"bindings.json")["files"]):
        if digest(independent(trial/k,trial))!=prior[k][0]:raise ValueError(k)
    extra={p.relative_to(trial).as_posix() for p in (trial/DEST).rglob("*") if p.is_file()}
    if extra!={k for i in ids for k in variants(i)}:raise ValueError(("Unexpected materials",extra))
    path=independent(root/"bindings.json",root)
    if create or initial:
        if path.exists():raise ValueError("Use a fresh copy")
        if mode=="Reference":path.write_text(json.dumps(dict(inputs=inputs(mode),mode=mode,files={},roles=[]),indent=1))
        return
    row=read(path)
    files={k:digest(independent(trial/k,trial)) for k in (bodies|extra)}
    if (row["inputs"]!=inputs(mode) or row["mode"]!=mode or row["files"]!=files or row["roles"]!=list(ids)
        or any(files[k]==prior[k][0] for k in bodies)):
        raise ValueError("Recheck material links")
    for i in ids:
        pair=row["models"][str(i)]
        if (pair["old"]["Kit"]!="/Game/"+CLOTH[8:-7]+".MI_SoldierKit_edp" or
            pair["new"]["Kit"]!="/Game/"+variants(i)[1][8:-7]+f".MI_Drill_{i}" or
            pair["new"]["Face"]!=pair["old"]["Face"] or pair["lods"]!=3):
            raise ValueError(("Check model",i))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for opt in ("create","initial","full"):p.add_argument("--"+opt,action="store_true")
    verify(**vars(p.parse_args()))
