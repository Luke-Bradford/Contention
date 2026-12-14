"""Match two independent projects to the reviewed editor build after #798."""
from pathlib import Path
import sys,json,subprocess,shutil
from bloom_project import BASE,WORK,REFERENCE,TRIAL,HOUSES,DEST,independent,read,digest
from verge_project import PIN,MODULES,ROOT,check_files

REVIEWED="6db0a0b9d33288b46838986122795a6502ff7994"


def pin(source,engine):
    source=Path(source).resolve()
    if source!=ROOT and source.parent!=ROOT/".claude/worktrees":
        raise ValueError("Expected an existing game build")
    if (WORK.parent.parent/"Editor.lock").exists():
        raise ValueError("Editor in use")
    def git(*args):
        return subprocess.check_output(["git","-C",str(source),*args],text=True).strip()
    # The only renderer delta in the reviewed commit is WITH_EDITOR guards
    # on labels and WITH_EDITORONLY_DATA on the transient mask's mip flag.
    scope=("Source","Config","simcore","data/maps/greybox_01","tools/unreal","Contention.uproject")
    if git("diff","--name-only",REVIEWED,"--",*scope):
        raise ValueError("Inspect presentation changes before pinning another runtime")
    build=read(source/PIN[3])
    if (build["Modules"]!={"Contention":MODULES[0],"ContentionEditor":MODULES[1]}
        or build["BuildId"]!=read(Path(engine)/"Engine"/PIN[3])["BuildId"]
        or build["BuildId"]!=read(source/PIN[2])["Version"]["BuildId"]):
        raise ValueError("Select a matching development editor")
    hashes={k:digest(source/k) for k in PIN}
    for base in (REFERENCE,WORK):
        check_files(BASE,base,set(HOUSES) if base==WORK else set(),DEST,False)
    pin=dict(source=str(source),commit=git("rev-parse","HEAD"),reviewed=REVIEWED,
             build=build["BuildId"],signatures=hashes)
    for base in (REFERENCE,WORK):
        for name in PIN:
            file=independent(base/"Trial"/name,base/"Trial")
            shutil.copyfile(source/name,file)
            if digest(file)!=hashes[name]:
                raise ValueError("Concurrent rebuild")
        independent(base/"runtime.json",base).write_text(json.dumps(pin,indent=1))
    # Reimport from the intact baseline to keep old sockets and slots out of the FBX import.
    for key in HOUSES:
        shutil.copyfile(independent(BASE/key,BASE),independent(TRIAL/key,TRIAL))
    print("Pinned",pin["build"],"for both sides")


if __name__=="__main__":
    pin(*sys.argv[1:])
