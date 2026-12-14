"""Hold both surveyed houses and all five authored states still in private Battle projects."""
from pathlib import Path
import argparse,json
from driver_project import SOURCE,HERE,read,digest,independent,paint
from fall_project import PACKAGES,WORK as FALL,PLANTS,GABLE,MAP
from frontage_project import HIP
from verge_project import copy_files,check_files
from rose_project import SURVEY
from linden_project import BUILD as LINDEN

WORK=FALL.parent.parent/"Patina"
BUILD=WORK/"Build"
OUT="Content/Bench/Field/Patina"
BASE="Content/Bench/Field/Reveal/"
LIME=BASE+"M_Court_Recess_Lime.uasset"
CORNER=BASE+"MI_Corner_Lime.uasset"
EDIT={LIME,CORNER}
HOUSES=("village_house_4","village_house_5")
PLANS={HOUSES[0]:SURVEY/"walls.json",HOUSES[1]:LINDEN/"plan.json"}
MODES=("Original","Current","Other")
UNDER={"Content/Bench/Field/"+prefix+label+".uasset":(site,label)
       for site,prefix in zip(HOUSES,("Rose/T_","Linden/T_Linden_"))
       for label in ("Coat","Rain")}


def renewal():
    return {str(p):digest(p) for p in (BUILD/"Other/undercoat.json",HERE/"patina_refresh.py")}
PATHS=tuple((*PACKAGES,HIP))


def signatures(mode):
    return {str(p):digest(p) for p in (HERE/"patina_import.py",HERE/"patina.ush",
                                       BUILD/mode/"bake.json",PLANTS/"packages.json",FALL/"packages.json")}


def verify(mode,create=False,initial=False,full=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    record=independent(home/"bindings.json",home)
    if create:
        paint.stage("Current")
        copy_files(SOURCE,home,EDIT)
    refreshed=(mode=="Other" and record.exists() and "renewal" in read(record))
    if refreshed:
        if read(record)["renewal"]!=renewal():raise ValueError("Stale undercoat")
        for name,sha in read(BUILD/"Other/undercoat.json").items():
            if digest(Path(name))!=sha:raise ValueError(name)
    changed=EDIT|set(UNDER) if refreshed else EDIT
    check_files(SOURCE,home,changed,OUT,full)
    plans=[p for p in read(trial/MAP)["features"] if p["type"]=="building"]
    for name,i,roof in zip(HOUSES,(7,9),("fibre_cement","pantile")):
        if plans[i]["id"]!=name or plans[i]["construction"]["roof"]!=roof+"_on_timber":
            raise ValueError(name)
    inputs={p:digest(trial/p) for p in PATHS}
    if any(inputs[p]!=sha for p,sha in read(FALL/"packages.json")["files"].items()):
        raise ValueError("Different damaged mesh")
    additions={p.relative_to(trial).as_posix() for p in (trial/OUT).rglob("*") if p.is_file()}
    actual={p:digest(independent(trial/p,trial)) for p in sorted(changed|additions)}
    before={p:digest(SOURCE/p) for p in changed}
    if mode=="Original" or initial or create:
        if actual!=before:raise ValueError("Expected clean copy")
        if mode=="Original":
            control=dict(mode=mode,files=actual,models=inputs)
            if create:record.write_text(json.dumps(control,indent=1))
            if read(record)!=control:raise ValueError("Check baseline")
    else:
        row=read(record)
        if additions!={OUT+"/T_"+name+".uasset" for name in HOUSES}:
            raise ValueError(additions)
        if (row["mode"]!=mode or row["models"]!=inputs or row["files"]!=actual or
            row["inputs"]!=signatures(mode) or any(actual[k]==before[k] for k in changed)):
            raise ValueError("Check updated surfaces")
        for k,sha in read(BUILD/mode/"bake.json")["files"].items():
            if digest(Path(k))!=sha:raise ValueError(k)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for arg in ("create","initial","full"):p.add_argument("--"+arg,action="store_true")
    verify(**vars(p.parse_args()))
