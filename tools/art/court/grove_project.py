"""Independent test of the shared pine family on top of the measured grass trial."""
import argparse
from field_snapshot import FIELD,digest,independent
import verge_project as parent

WORK=FIELD/"Grove"
COPY=WORK/"Trial"
BUILD=parent.BUILD
FOLDER=parent.FOLDER
MODELS=tuple(f"SM_tree_pine_{i}" for i in range(3))
SPECIAL={FOLDER+"/"+key+".uasset" for key in MODELS}
DEST="Content/Bench/Field/Grove"


def verify(full=False,create=False,source=None):
    parent.check_project()
    if create and not (WORK/"copy.json").exists():
        from verge_check import bindings
        bindings()
        parent.copy_files(parent.COPY,WORK,SPECIAL)
        independent(WORK/"runtime.json",WORK).write_bytes(parent.RUNTIME.read_bytes())
    if source:
        parent.check_files(parent.COPY,WORK,SPECIAL,DEST,False)
        parent.apply_build(source,WORK,parent.RUNTIME)
    parent.check_files(parent.COPY,WORK,SPECIAL,DEST,full)


def stage(restore=False):
    """Prevent UE Interchange reimport from retaining the old three-section layout."""
    import json
    index=json.loads((WORK/"copy.json").read_bytes())
    if not (FIELD.parent/"Editor.lock").is_dir():
        raise ValueError("Requires the art editor reservation")
    for key in sorted(SPECIAL):
        path=independent(COPY/key,COPY)
        held=independent(WORK/"Stock"/path.name,WORK)
        sha=index[key][0]
        if held.exists() and digest(held)!=sha:
            raise RuntimeError("Unknown stock package "+held.name)
        if restore:
            if held.exists() and not path.exists():
                held.rename(path)
        elif not held.exists():
            if digest(path)!=sha:
                raise RuntimeError("Original package required "+key)
            held.parent.mkdir(exist_ok=True)
            path.rename(held)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--copy",action="store_true")
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--runtime")
    parser.add_argument("--stage",choices=["hold","recover"])
    args=parser.parse_args()
    if args.stage:
        stage(args.stage=="recover")
    else:
        verify(args.full,args.copy,args.runtime)
