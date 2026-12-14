"""Hold geometry and shaders fixed and change only the six surveyed mask packages."""
import argparse,json
from wash_runtime import receipt,install
from pathlib import Path
import patina_project as base
from patina_project import HERE,HOUSES,UNDER,read,digest,independent
from verge_project import copy_files,check_files

WORK=base.WORK.parent/"Wash"
BUILD=WORK/"Build"
MASKS={**UNDER,**{base.OUT+"/T_"+site+".uasset":(site,"Patina") for site in HOUSES}}
CONTROLS={"Current":"Full","Other":"FullOther"}
MODES={"Full":("Current",1),"FullOther":("Other",1),"Half":("Current",2),"Quarter":("Current",4),"HalfOther":("Other",2),"QuarterOther":("Other",4)}


def source(mode):
    return base.WORK/MODES[mode][0]/"Trial"


def contract(mode):
    paths=[WORK/mode/"runtime.json",source(mode).parent/"bindings.json"]
    if MODES[mode][1]!=1:paths.extend([BUILD/mode/"masks.json",HERE/"wash_import.py"])
    return {str(p):digest(p) for p in paths}


def verify(mode,create=False,initial=False,full=False,pin=False):
    home=WORK/mode
    trial=home/"Trial"
    src=source(mode)
    if create:
        base.verify(MODES[mode][0])
        copy_files(src,home,set(MASKS))
    if pin:install(home,True)
    excluded="Content/Bench/Field/Wash"
    if (trial/excluded).exists():raise ValueError("No extra assets")
    check_files(src,home,set(MASKS),excluded,full)
    reference=read(home/"copy.json")
    # If a material or mesh changes the test cannot isolate texture resolution.
    parent=read(src.parent/"bindings.json")
    for key,sha in {**parent["models"],**parent["files"]}.items():
        if reference[key][0]!=sha:raise ValueError(key)
    actual={k:digest(independent(trial/k,trial)) for k in MASKS}
    if pin or not create:
        if read(home/"runtime.json")!=receipt(reference,full):raise ValueError("Build")
    if MODES[mode][1]==1:
        if any(actual[k]!=reference[k][0] for k in MASKS):raise ValueError("Control changed")
        if create and not pin:return
        path=independent(home/"bindings.json",home)
        record=dict(files=actual,inputs=contract(mode),mode=mode,size=[4096,2048])
        if pin and not path.exists():path.write_text(json.dumps(record,indent=1))
        if read(path)!=record:raise ValueError("Control receipt")
        return
    if initial or create or pin:
        if any(actual[k]!=reference[k][0] for k in MASKS):raise ValueError("Expected original textures")
        return
    doc=read(home/"bindings.json")
    if (doc["files"]!=actual or doc["inputs"]!=contract(mode) or doc["mode"]!=mode or
        any(actual[k]==reference[k][0] for k in MASKS)):
        raise ValueError("Recheck texture sources")
    for path,sha in read(BUILD/mode/"masks.json")["files"].items():
        if digest(Path(path))!=sha:raise ValueError(path)
    print("Verified six masks and",len(reference)-6,"other files including the retained build")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for k in ("create","initial","full","pin"):p.add_argument("--"+k,action="store_true")
    verify(**vars(p.parse_args()))
