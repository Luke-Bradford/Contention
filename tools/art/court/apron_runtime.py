"""Only update the two farmyard copies. Keep all earlier reviews reproducible."""
from pathlib import Path
import sys,json,subprocess,shutil
from apron_project import BASE,WORK,CONTROL,TRIAL,KEYS,DEST,independent,read,digest,verify
from verge_project import PIN,MODULES,ROOT,check_files

REVIEWED="c6ada1b4fe46586164bbcfb60c5aafe9d726e782"

def pin(source,engine):
    source=Path(source).resolve()
    if source!=ROOT and source.parent!=ROOT/".claude/worktrees":
        raise ValueError("Expected an existing game build")
    if (WORK.parent.parent/"Editor.lock").exists():
        raise ValueError("Editor in use")
    def git(*args):
        return subprocess.check_output(["git","-C",str(source),*args],text=True).strip()
    edits=git("diff","--name-only","HEAD").splitlines()
    if git("rev-parse","HEAD")!=REVIEWED or any("/ContentionVfx" not in p for p in edits):
        raise ValueError("Review the editor build")
    verify(create=True)
    scope=("Config","simcore","data/maps/greybox_01","tools/unreal/ContentionCapture.ps1",
           "Source/Contention/Private/*Building*","Source/Contention/Private/*MapView*",
           "Source/Contention/Private/*Camera*","Contention.uproject")
    if git("diff","--name-only","4ccb9594",REVIEWED,"--",*scope):
        raise ValueError("Review the camera and terrain code")
    build=read(source/PIN[3])
    if (build["Modules"]!={"Contention":MODULES[0],"ContentionEditor":MODULES[1]}
        or build["BuildId"]!=read(Path(engine)/"Engine"/PIN[3])["BuildId"]
        or build["BuildId"]!=read(source/PIN[2])["Version"]["BuildId"]):
        raise ValueError("Select a matching development editor")
    hashes={k:digest(source/k) for k in PIN}
    for base in (CONTROL,WORK):
        check_files(BASE,base,KEYS if base==WORK else set(),DEST,False)
    pin=dict(source=str(source),commit=git("rev-parse","HEAD"),reviewed=REVIEWED,
             build=build["BuildId"],signatures=hashes,local_edits_at_copy=edits)
    for base in (CONTROL,WORK):
        for name in PIN:
            file=independent(base/"Trial"/name,base/"Trial")
            shutil.copyfile(source/name,file)
            if digest(file)!=hashes[name]:
                raise ValueError("Concurrent rebuild")
        independent(base/"runtime.json",base).write_text(json.dumps(pin,indent=1))
    verify(importing=True)
    print("Pinned",pin["build"],"for both sides")


if __name__=="__main__":
    pin(*sys.argv[1:])
