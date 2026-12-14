"""Guard two private Battle vehicle packages and the unchanged shed reference."""
import argparse
import json
from field_snapshot import FIELD,independent,digest
import shed_project as previous
import verge_project as project

WORK=FIELD/"Saloon"
COPY=WORK/"Trial"
BUILD=previous.BUILD
STATES=("parked","husk")
DEST="Content/Bench/Field/Saloon"


def asset(state):
    if state not in STATES:
        raise ValueError(state)
    name="saloon_"+state
    return f"Content/Environment/Street/Assets/{name}/{name}/StaticMeshes/SM_{name}.uasset"


ASSETS=tuple(asset(k) for k in STATES)


def verify(create=False,full=False,source=None):
    previous.verify()
    if create and not (WORK/"copy.json").exists():
        from shed_check import bindings
        bindings()
        project.copy_files(previous.COPY,WORK,set(ASSETS))
        independent(WORK/"runtime.json",WORK).write_bytes((previous.WORK/"runtime.json").read_bytes())
    def check():
        project.check_files(previous.COPY,WORK,set(ASSETS),DEST,full)
    check()
    if source:
        prior=previous.WORK/"runtime.json"
        pin=json.loads(prior.read_bytes())
        revision=None
        if (pin["source"]==str(project.ROOT/".claude/worktrees/unreal-140") and
            pin["signatures"][project.PIN[0]]=="14c67fbaca678c40c1838e7172cc6173e066c5bc431ce8b780b964ffdff6ff7b"):
            revision="a823c00c695b2fd5ed501268173b13de2f8da168"
        project.apply_build(source,WORK,prior,revision)
        check()


def stage(mode):
    stage_packages(mode,FIELD,WORK,ASSETS)


def stage_packages(mode,field,work,assets):
    """Keep the originals outside Content during import. Restore signed work after comparisons."""
    if mode not in ("hold","recover","control") or work.parent!=field:
        raise ValueError("Private field trials only")
    trial=work/"Trial"
    if not (field.parent/"Editor.lock").is_dir():
        raise RuntimeError("Reserve the editor first")
    original=json.loads((work/"copy.json").read_bytes())
    stock={name:original[name][0] for name in assets}
    signed=work/"sources.json"
    signatures=json.loads(signed.read_bytes()) if signed.is_file() else {}
    changes=[]
    for key in assets:
        p=independent(trial/key,trial)
        held=independent(work/"Held"/p.name,work)
        backup=independent(work/"Stock"/p.name,work)
        def matches(path,expected):
            return path.is_file() and digest(path)==expected
        if backup.exists() and not matches(backup,stock[key]):
            raise ValueError("Unrecognised stock "+key)
        if held.exists() and (mode!="recover" or not matches(held,signatures.get(str(p)))):
            raise ValueError("Inspect held package "+key)
        if mode=="control":
            if backup.exists() and matches(p,signatures.get(str(p))):
                changes.extend([(p,held),(backup,p)])
            elif not matches(p,stock[key]):
                raise ValueError("Unknown package "+key)
        elif mode=="hold":
            if not backup.exists() and matches(p,stock[key]):
                changes.append((p,backup))
            elif not backup.exists() or not matches(p,signatures.get(str(p))):
                raise ValueError("Inspect package before reimport "+key)
        elif mode=="recover":
            if held.exists():
                if p.exists():
                    if not matches(p,stock[key]) or backup.exists():
                        raise ValueError("Unexpected control "+key)
                    changes.append((p,backup))
                changes.append((held,p))
            elif not p.exists() and backup.exists():
                changes.append((backup,p))
    for src,dest in changes:
        if dest.exists():
            raise ValueError("Occupied "+str(dest))
        dest.parent.mkdir(exist_ok=True)
        src.rename(dest)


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
