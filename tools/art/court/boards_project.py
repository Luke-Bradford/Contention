"""One material instance on the intact barn. The ground comparison stays independent."""
from pathlib import Path
import argparse,json,shutil
from apron_project import (HERE,WORK as APRON,TRIAL as BASE,FIELD,LEVEL,MAP,BARN,SPARE,read,digest,
                           independent,copy_files,check_files,verify as prior)

WORK=FIELD/"Boards"
TRIAL=WORK/"Trial"
DEST="Content/Bench/Field/Boards"
SLOT="Content/Environment/Buildings/Materials/MI_B_farm_barn_TimberBoard.uasset"


def refresh():
    """Before the first timber edit, carry across only signed changes to the private yard."""
    if (WORK/"packages.json").exists():
        raise ValueError("Use a fresh trial after changing the board instance")
    prior()
    path=independent(WORK/"copy.json",WORK)
    record=read(path)
    packages=read(APRON/"packages.json")["files"]
    pending=[]
    for key,sha in packages.items():
        src=independent(BASE/key,BASE)
        dst=independent(TRIAL/key,TRIAL)
        if digest(src)!=sha or (dst.exists() and digest(dst) not in {sha,record.get(key,[None])[0]}):
            raise ValueError("Inspect "+key)
        if record.get(key,[None,None])[:2]!=[sha,src.stat().st_mtime_ns]:
            pending.append((src,dst,key,sha))
    for src,dst,key,sha in pending:
        if not dst.exists() or digest(dst)!=sha:
            shutil.copyfile(src,dst)
        if digest(dst)!=sha:
            raise ValueError("Concurrent change "+key)
        record[key]=[sha,src.stat().st_mtime_ns,dst.stat().st_mtime_ns]
    path.write_text(json.dumps(record,indent=1))
    verify(importing=True,full=True)


def verify(create=False,importing=False,full=False):
    if create:
        prior()
        copy_files(BASE,WORK,{SLOT})
    check_files(BASE,WORK,{SLOT},DEST,full)
    for key in (BARN,LEVEL,SPARE,MAP):
        if digest(BASE/key)!=digest(TRIAL/key):
            raise ValueError("Changed "+key)
    from barn_boards import inspect
    if not dict(inspect()):
        raise ValueError("Check UVs")
    if create or importing:
        return
    d=read(WORK/"packages.json")
    if (digest(BASE/SLOT)==digest(TRIAL/SLOT) or d["apron"]!=digest(APRON/"packages.json")
        or set(d["files"])!={SLOT}|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}):
        raise ValueError("Check timber variant")
    for p,sha in d["files"].items():
        if digest(independent(TRIAL/p,TRIAL))!=sha:
            raise ValueError("Reimport "+p)
    for p,sha in d["sources"].items():
        if digest(Path(p))!=sha:
            raise ValueError("Update "+p)
    print("PASS isolated barn finish")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for flag in ("copy","importing","full","refresh"):
        parser.add_argument("--"+flag,action="store_true")
    opts=parser.parse_args()
    if opts.refresh:
        refresh()
    else:
        verify(opts.copy,opts.importing,opts.full)
