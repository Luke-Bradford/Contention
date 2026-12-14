"""Reuse the finished trim, replacing only parked vehicle choices in the test map."""
import json,shutil,argparse
from nose_project import (BASE,WORK,FLEET,LEVEL,OUT,CAB,read,digest,independent,copy_files,
                          check_files,verify as check_model,original)

MODE="Identical"
HOME=WORK/MODE
TRIAL=HOME/"Trial"
TRIM=WORK/"Trim"
SCENE=FLEET/"Control"
SURFACE=OUT+"/M_Front.uasset"


def verify(create=False,stage=False,full=False):
    if create:
        original("Control")
        original("Individual")
        copy_files(BASE,HOME,{CAB,LEVEL})
    check_files(BASE,HOME,{CAB,LEVEL},OUT,full)
    report=HOME/"model.json"
    if report.exists():
        prior=read(report)
        if prior["mode"]!=MODE:
            raise ValueError("Wrong map")
        old=prior["files"]
    elif stage or create:
        old={k:digest(BASE/k) for k in (CAB,LEVEL)}
    else:
        raise ValueError("Stage the identical cabs")
    modified={CAB,LEVEL}|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/OUT).rglob("*") if p.is_file()}
    if set(old)!=modified or any(digest(independent(TRIAL/k,TRIAL))!=v for k,v in old.items()):
        raise ValueError("Check private level and cab")
    if create and not stage:return
    check_model("Trim")
    data=read(TRIM/"model.json")
    source={k:TRIM/"Trial"/k for k in data["files"]}
    if set(source)!={CAB,SURFACE}:
        raise ValueError("Unexpected cab packages")
    source[LEVEL]=SCENE/"Trial"/LEVEL
    if digest(source[LEVEL])!=read(SCENE/"fit.json")["files"][LEVEL]:
        raise ValueError("Unexpected parking")
    expected=dict(mode=MODE,state="saved",model=data["model"],
                  files={k:digest(v) for k,v in source.items()},
                  inputs={str(p):digest(p) for p in (SCENE/"fit.json",TRIM/"model.json")})
    if stage:
        for k,p in source.items():
            dest=independent(TRIAL/k,TRIAL)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists() or digest(dest)!=expected["files"][k]:
                shutil.copyfile(p,dest)
            if digest(dest)!=expected["files"][k]:
                raise ValueError(k)
        independent(report,HOME).write_text(json.dumps(expected,indent=1))
    elif prior!=expected:
        raise ValueError("Capture current model")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for option in ("create","stage","full"):
        p.add_argument("--"+option,action="store_true")
    verify(**vars(p.parse_args()))
