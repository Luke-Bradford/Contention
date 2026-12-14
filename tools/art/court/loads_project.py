"""Independent copies of the Kit character, map and agreed runtime for the clothing checks."""
import argparse,json,shutil,subprocess
from pathlib import Path

from field_snapshot import CORE,ROOT,FIELD,digest,independent
from verge_project import copy_files,check_files,PIN
import kit_project as kit
from kit_project import ASSET,NAME,SOURCE

WORK=FIELD/"Loads"
COPY=WORK/"Trial"
BUILD=WORK/"Build"
DEST="Content/Bench/Field/Loads"
MAP=CORE[2]
LAUNCH=CORE[1]
PINNED=WORK/"Pinned"
MODIFIED={ASSET,MAP,LAUNCH}
SCRIPTS=Path(__file__).resolve().parent
MODES=("Plain","Roll","Cover")


def read(p):
    return json.loads(p.read_bytes())


def pin(source,refresh=False):
    src=source.resolve()
    if src!=ROOT and src.parent!=ROOT/".claude/worktrees":
        raise ValueError("Use a Contention engine checkout")
    runtime=WORK/"runtime.json"
    if runtime.exists() and not refresh:
        raise ValueError("Trial runtime already set")
    if refresh:
        check()
    version=read(src/PIN[3])
    pinned=PINNED/version["BuildId"]
    independent(pinned,WORK).mkdir(exist_ok=True,parents=True)
    for p in [*PIN,LAUNCH]:
        dest=independent(pinned/p,WORK)
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            with dest.open("xb") as out,(src/p).open("rb") as inp:
                shutil.copyfileobj(inp,out)
        if digest(dest)!=digest(src/p):
            raise ValueError(p)
    for p in [*CORE[4:7],CORE[7],"data/audio.json"]:
        if digest(src/p)!=digest(kit.COPY/p):
            raise ValueError("Compare changed map or config first "+p)
    # Keep the private project's original render settings on both passes.
    # The engine build disables Bridge and Fab, and moves two settings to
    # scalability. Check those exact differences against the reviewed commit.
    for p in [CORE[0],"Config/DefaultEngine.ini"]:
        ref=subprocess.check_output(["git","-C",str(ROOT),"show","8710387b:"+p])
        if ref.replace(b"\r\n",b"\n")!=(src/p).read_bytes().replace(b"\r\n",b"\n"):
            raise ValueError("Review new engine settings "+p)
    version=read(pinned/PIN[3])
    if version["Modules"]!={"Contention":PIN[0].split("/")[-1],"ContentionEditor":PIN[1].split("/")[-1]}:
        raise ValueError("Unexpected modules")
    commit=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
    state=subprocess.check_output(["git","-C",str(src),"status","--short","--","Source","Config"],text=True)
    result=dict(source=str(src),commit=commit,build=version["BuildId"],local_source_changes=state,
                signatures={k:digest(pinned/k) for k in PIN},launcher=digest(pinned/LAUNCH))
    if refresh:
        if (ROOT/"Saved/Court/Editor.lock").exists():
            raise ValueError("Editor reserved")
        for k in [*PIN,LAUNCH]:
            shutil.copyfile(pinned/k,independent(COPY/k,COPY))
    runtime.write_text(json.dumps(result,indent=1))


def check(create=False,full=False):
    runtime=read(WORK/"runtime.json")
    pinned=PINNED/runtime["build"]
    if create and not (WORK/"copy.json").exists():
        kit.verify()
        from kit_check import bindings
        bindings()
        copy_files(kit.COPY,WORK,MODIFIED)
        for k in [*PIN,LAUNCH]:
            if digest(pinned/k)!=runtime["signatures"].get(k,runtime["launcher"]):
                raise ValueError(k)
            shutil.copyfile(pinned/k,independent(COPY/k,COPY))
    check_files(kit.COPY,WORK,MODIFIED,DEST,full)
    if digest(COPY/LAUNCH)!=runtime["launcher"]:
        raise ValueError("Capture launcher changed")
    for p in [ASSET,MAP]:
        sha=digest(independent(COPY/p,COPY))
        if sha!=read(WORK/"copy.json")[p][0] and (
           not (WORK/"active.json").exists() or read(WORK/"active.json")["files"][p]!=sha):
            raise ValueError("Unrecorded change to "+p)
    print("PASS clothing trial on",runtime["commit"])


def stage(mode):
    # Only the two private packages may change between runs. Restart every
    # import from the signed kit before opening the editor to avoid drift.
    for p in (ASSET,MAP):
        if digest(kit.COPY/p)!=read(WORK/"copy.json")[p][0]:
            raise ValueError("Source changed "+p)
    for path,sha in read(BUILD/"verified.json").items():
        if digest(Path(path))!=sha:
            raise ValueError("Rebuild "+path)
    for p in (ASSET,MAP):
        shutil.copyfile(kit.COPY/p,independent(COPY/p,COPY))
    (WORK/mode).mkdir(exist_ok=True)
    (WORK/"stage.txt").write_text(mode)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--pin",type=Path)
    args.add_argument("--refresh",action="store_true")
    args.add_argument("--copy",action="store_true")
    args.add_argument("--full",action="store_true")
    args.add_argument("--stage",choices=MODES)
    a=args.parse_args()
    if a.pin:
        pin(a.pin,a.refresh)
    check(a.copy,a.full)
    if a.stage:
        stage(a.stage)
