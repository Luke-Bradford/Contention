"""Pin a matching development editor in the private trial before the first import."""
from pathlib import Path
import sys,subprocess,json,shutil
from fall_project import HERE,WORK,TRIAL,BASE,FIELD,independent,read,digest,verify
from verge_project import PIN,MODULES,ROOT

REVIEWED="4ccb959495ff60119dc5a1f8b0e38ceaeea470f6"


def reuse(engine):
    source=FIELD/"Fall/Fitted"
    previous=read(source/"runtime.json")
    if (previous["commit"]!=REVIEWED or previous["build"]!=read(Path(engine)/"Engine"/PIN[3])["BuildId"]
        or set(previous["signatures"])!=set(PIN)
        or previous["signatures"][PIN[0]]!="dffaca4bf85f828c32822a3f062373e680c1ea9ebf005c381e79f4ba53189975"):
        raise ValueError("Recheck the retained editor build")
    if (FIELD.parent/"Editor.lock").exists() or (WORK/"base.json").exists():
        raise ValueError("Use an idle, fresh project")
    verify(importing=True)
    for k,want in previous["signatures"].items():
        dest=independent(TRIAL/k,TRIAL)
        src=independent(source/"Trial"/k,source/"Trial")
        if digest(src)!=want:
            raise ValueError(k)
        shutil.copyfile(src,dest)
        if digest(dest)!=want:
            raise ValueError(k)
    previous["source"]=str(source/"Trial")
    independent(WORK/"runtime.json",WORK).write_text(json.dumps(previous,indent=1))
    print("Pinned retained editor",previous["build"])


def pin(path,engine):
    if path=="--retained":
        return reuse(engine)
    source=Path(path).resolve()
    if source.parent!=ROOT/".claude/worktrees":
        raise ValueError("Expected existing build worktree")
    if (FIELD.parent/"Editor.lock").exists() or (WORK/"base.json").exists():
        raise ValueError("Use an idle, fresh project")
    def git(*args):
        return subprocess.check_output(["git","-C",str(source),*args],text=True).strip()
    if git("rev-parse","HEAD")!=REVIEWED or git("status","--porcelain","--untracked-files=no"):
        raise ValueError("Review game build")
    before=read(FIELD/"Bloom/runtime.json")["commit"]
    scope=("Config","simcore","data/maps/greybox_01","tools/unreal/ContentionCapture.ps1",
           "Source/Contention/Private/*Building*","Source/Contention/Private/*MapView*",
           "Source/Contention/Private/*Camera*","Contention.uproject")
    if git("diff","--name-only",before,REVIEWED,"--",*scope):
        raise ValueError("Check building rendering and cameras")
    build=read(source/PIN[3])
    if (build["Modules"]!={"Contention":MODULES[0],"ContentionEditor":MODULES[1]}
        or build["BuildId"]!=read(Path(engine)/"Engine"/PIN[3])["BuildId"]
        or build["BuildId"]!=read(source/PIN[2])["Version"]["BuildId"]):
        raise ValueError("Recheck editor")
    verify(importing=True)
    signatures={k:digest(source/k) for k in PIN}
    for k in PIN:
        dest=independent(TRIAL/k,TRIAL)
        shutil.copyfile(source/k,dest)
        if digest(dest)!=signatures[k]:
            raise ValueError("Concurrent rebuild")
    independent(WORK/"runtime.json",WORK).write_text(json.dumps(dict(source=str(source),
        commit=REVIEWED,build=build["BuildId"],signatures=signatures),indent=1))
    print("Pinned development editor",build["BuildId"])


if __name__=="__main__":
    pin(*sys.argv[1:])
