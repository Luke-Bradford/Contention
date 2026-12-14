"""Brodek garden-shed family. Reuse the pine scene, protecting all original files."""
import argparse
import json
from field_snapshot import FIELD,independent,digest
import grove_project as previous
import verge_project as project

WORK=FIELD/"Sheds"
COPY=WORK/"Trial"
BUILD=previous.BUILD
FOLDER=previous.FOLDER
MODELS=tuple("SM_prop_garden_shed_"+str(i) for i in range(4))
ASSETS=tuple(FOLDER+"/"+k+".uasset" for k in MODELS)
DEST="Content/Bench/Field/Sheds"
FIRST=ASSETS[0]


def check(full=False):
    added={k for k in ASSETS[1:] if (COPY/k).is_file()}
    project.check_files(previous.COPY,WORK,{FIRST},DEST,full,added)


def verify(create=False,full=False,source=None):
    previous.verify()
    if create and not (WORK/"copy.json").exists():
        from grove_check import bindings
        bindings()
        project.copy_files(previous.COPY,WORK,{FIRST})
        independent(WORK/"runtime.json",WORK).write_bytes((previous.WORK/"runtime.json").read_bytes())
    if source:
        check()
        project.apply_build(source,WORK,previous.WORK/"runtime.json")
    check(full)


def stage(mode):
    # The original one-section mesh would otherwise keep obsolete import slots.
    if not (FIELD.parent/"Editor.lock").is_dir():
        raise RuntimeError("Reserve editor before changing private shed packages")
    index=json.loads((WORK/"copy.json").read_bytes())
    path=independent(COPY/FIRST,COPY)
    backup=independent(WORK/"Stock"/path.name,WORK)
    if backup.exists() and digest(backup)!=index[FIRST][0]:
        raise ValueError("Unexpected original backup")
    packages=[independent(COPY/n,COPY) for n in ASSETS]
    parked=[independent(WORK/"Held"/p.name,WORK) for p in packages]
    if any(p.exists() for p in parked):
        if mode!="recover":
            raise ValueError("Recover the previous control before continuing")
        signed=json.loads((WORK/"sources.json").read_bytes())
        for p,temp in zip(packages,parked):
            if temp.exists() and (signed.get(str(p))!=digest(temp) or (p!=path and p.exists())):
                raise ValueError("Inspect held package "+str(temp))
        if parked[0].exists() and path.exists():
            if backup.exists() or digest(path)!=index[FIRST][0]:
                raise ValueError("Unexpected stock after control")
            path.rename(backup)
        for p,temp in zip(packages,parked):
            if temp.exists():
                temp.rename(p)
    elif mode=="hold" and not backup.exists():
        if any((COPY/n).exists() for n in ASSETS[1:]) or digest(path)!=index[FIRST][0]:
            raise ValueError("Inspect original shed packages")
        backup.parent.mkdir(exist_ok=True)
        path.rename(backup)
    elif mode=="recover" and not path.exists():
        backup.rename(path)
    elif mode=="control" and backup.exists():
        # Repeat the baseline after repinning the runtime. Move only previously
        # signed private packages and preserve the original's timestamp.
        signed=json.loads((WORK/"sources.json").read_bytes())
        if any(signed.get(str(p))!=digest(p) for p in packages):
            raise ValueError("Unknown garden asset")
        parked[0].parent.mkdir(exist_ok=True)
        for p,temp in zip(packages,parked):
            p.rename(temp)
        backup.rename(path)
    elif mode=="control":
        if any((COPY/n).exists() for n in ASSETS[1:]) or digest(path)!=index[FIRST][0]:
            raise ValueError("Control requires original garden shed")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--copy",action="store_true")
    p.add_argument("--runtime")
    p.add_argument("--full",action="store_true")
    p.add_argument("--stage",choices=["hold","recover","control"])
    args=p.parse_args()
    if args.stage:
        stage(args.stage)
    else:
        verify(args.copy,args.full,args.runtime)
