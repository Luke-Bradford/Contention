"""A copy of the signed daylight Battle project, varying just one light vehicle body."""
import argparse,json,shutil,subprocess
from pathlib import Path
from day_project import COPY as SOURCE, HERE, FIELD, CORE, digest, read, independent, check
from verge_project import copy_files,check_files,apply_build

WORK=FIELD/"Motor"
COPY=WORK/"Trial"
BUILD=WORK/"Build"
NAME="SM_adc_ltv_Hull"
ASSET="Content/Units/Vehicles/"+NAME+".uasset"
DEST="Content/Bench/Field/Motor"
FBX=Path("D:/Contention/work/634/army")


def pin(source):
    verify()
    if (FIELD.parent/"Editor.lock").exists():
        raise ValueError("Editor reserved")
    prior=read(SOURCE.parent/"sources.json")["runtime"]
    path=independent(WORK/"prior.json",WORK)
    path.write_text(json.dumps(prior))
    apply_build(source,WORK,path,prior["commit"])
    runtime=WORK/"runtime.json"
    data=read(runtime)
    data["commit"]=subprocess.check_output(["git","-C",source,"rev-parse","HEAD"],text=True).strip()
    data["changes"]=subprocess.check_output(["git","-C",source,"status","--short","--","Config","Source"],text=True)
    runtime.write_text(json.dumps(data,indent=1))


def verify(create=False,full=False,mode=None):
    if create and not (WORK/"copy.json").exists():
        check()
        copy_files(SOURCE,WORK,{ASSET})
    check_files(SOURCE,WORK,{ASSET},DEST,full)
    original=read(WORK/"copy.json")[ASSET][0]
    actual=digest(independent(COPY/ASSET,COPY))
    if actual!=original and actual!=read(WORK/"body.json")["body"]:
        raise ValueError("Unrecognised vehicle package")
    if mode=="Motor" and actual==original or mode=="Control" and actual!=original:
        raise ValueError("Wrong body")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--copy",action="store_true")
    p.add_argument("--full",action="store_true")
    p.add_argument("--mode",choices=("Control","Motor"))
    p.add_argument("--runtime")
    p.add_argument("--restore",action="store_true")
    a=p.parse_args()
    if a.runtime:
        pin(a.runtime)
    if a.restore:
        verify()
        if digest(SOURCE/ASSET)!=read(WORK/"copy.json")[ASSET][0]:
            raise ValueError("Wrong original")
        shutil.copyfile(SOURCE/ASSET,independent(COPY/ASSET,COPY))
    verify(a.copy,a.full,a.mode)
