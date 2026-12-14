"""Keep the shop trial separate from the saloon trial and shared map."""
import argparse
import json
from field_snapshot import FIELD,independent,digest
import saloon_project as previous
import verge_project as project

WORK=FIELD/"Shop"
COPY=WORK/"Trial"
BUILD=previous.BUILD
DEST="Content/Bench/Field/Shop"
NAME="SM_village_shop"
ASSET="Content/Environment/Buildings/Meshes/"+NAME+".uasset"
LIGHT=NAME+"_s1"
DAMAGE=ASSET.replace(NAME,LIGHT)


def verify(create=False,full=False,source=None):
    previous.verify()
    pin=previous.WORK/"runtime.json"
    if create and not (WORK/"copy.json").exists():
        from saloon_check import bindings
        bindings()
        project.copy_files(previous.COPY,WORK,{ASSET})
        independent(WORK/"runtime.json",WORK).write_bytes(pin.read_bytes())
    additions=[]
    if (COPY/DAMAGE).exists():
        p=independent(COPY/DAMAGE,COPY)
        if digest(p)!=json.loads((WORK/"sources.json").read_bytes()).get(str(p)):
            raise ValueError("Unsigned shop light state")
        additions.append(DAMAGE)
    project.check_files(previous.COPY,WORK,{ASSET},DEST,full,additions)
    if source:
        project.apply_build(source,WORK,pin)
        project.check_files(previous.COPY,WORK,{ASSET},DEST,full,additions)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--copy",action="store_true")
    p.add_argument("--runtime")
    p.add_argument("--full",action="store_true")
    p.add_argument("--stage",choices=["hold","recover","control"])
    args=p.parse_args()
    if args.stage:
        previous.stage_packages(args.stage,FIELD,WORK,[ASSET])
    else:
        verify(args.copy,args.full,args.runtime)
