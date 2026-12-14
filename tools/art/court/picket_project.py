"""Paired Battle projects for the grocer's street, with only garden fences varied."""
import argparse
from motor_project import COPY as SOURCE,HERE,FIELD,CORE,read,digest,independent,verify as verify_motor
from verge_project import copy_files,check_files

WORK=FIELD/"Picket"
BUILD=WORK/"Build"
MODES=("Control","Timber")
TRIAL=WORK/"Timber/Trial"
DEST="Content/Bench/Field/Picket"
MESH="Content/Environment/Dressing/Meshes/"
NAMES=tuple("SM_prop_fence_garden_"+str(i) for i in range(4))
FILES=tuple(MESH+n+".uasset" for n in NAMES)


def verify(mode,create=False,full=False,importing=False):
    base=WORK/mode
    trial=base/"Trial"
    if create and not (base/"copy.json").exists():
        verify_motor(mode="Motor")
        copy_files(SOURCE,base,{FILES[0]})
    altered=mode=="Timber"
    extra={k for k in FILES[1:] if (trial/k).exists()}
    check_files(SOURCE,base,{FILES[0]} if altered else set(),
                DEST if altered else "Content/Unused/Picket",full,extra if altered else ())
    if altered and not importing:
        report=read(base/"packages.json")
        if set(report["files"])!=set(FILES)|{DEST+"/M_Oak.uasset"}:
            raise ValueError("Wrong package set")
        for k,sha in report["files"].items():
            if digest(independent(trial/k,trial))!=sha:
                raise ValueError("Wrong fence "+k)
    print("Verified",mode)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=(*MODES,"Both"))
    p.add_argument("--copy",action="store_true")
    p.add_argument("--full",action="store_true")
    p.add_argument("--importing",action="store_true")
    a=p.parse_args()
    for m in (MODES if a.mode=="Both" else [a.mode]):
        verify(m,a.copy,a.full,a.importing or a.copy)
