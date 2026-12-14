"""Freeze the appearance branch for the independent, matched Battle trials."""
import hashlib,json,shutil,subprocess
from pathlib import Path
from verge_project import PIN,MODULES
from patina_project import WORK as PATINA,HERE,read,digest,independent

WORK=PATINA.parent/"Wash"
ENGINE="110a73b3-f9be-42d1-a936-91870069b9e6"
COMMIT="b012d28643259811aaeeaf19d824d72cbfb01d91"
MANIFEST="781ff181e736debb2be6bc7275d57aa77aa21942b6f1ae6a27ff901bf6d414d1"


def archive(source):
    """Retain a built checkout before the engine lane retires it. Never build in their tree."""
    root=HERE.parents[2]
    source=Path(source).resolve()
    if source!=root and source.parent!=root/".claude/worktrees":raise ValueError(source)
    if subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"]).decode().strip()!=COMMIT:
        raise ValueError("Use the matching appearance checkout")
    dest=WORK/"Runtime862"
    info=WORK/"runtime862.json"
    if dest.exists() or info.exists():raise ValueError("Existing archive")
    keys=[*PIN,"Contention.uproject","tools/unreal/ContentionCapture.ps1","Config/DefaultEngine.ini",
          "Source/Contention/Public/ContentionAppearance.h"]
    keys.extend("Source/Contention/Private/Contention"+name+".cpp" for name in
                ("Appearance","AppearanceTests","MapView","MapViewProps","BattleView"))
    keys.extend(p.relative_to(source).as_posix() for p in (source/"data").rglob("*") if p.is_file())
    files={k:digest(independent(source/k,source)) for k in keys}
    if hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()!=MANIFEST:
        raise ValueError("This build needs its own reference")
    dest.mkdir(parents=True)
    for k,sha in files.items():
        path=independent(dest/k,dest)
        path.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source/k,path)
        if digest(path)!=sha:raise ValueError(k)
    independent(info,WORK).write_text(json.dumps(dict(commit=COMMIT,build=ENGINE,files=files,hash=MANIFEST),indent=1))


def receipt(index,full=False):
    src=WORK/"Runtime862"
    row=read(WORK/"runtime862.json")
    files=row["files"]
    if (row["commit"]!=COMMIT or row["build"]!=ENGINE or
        hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()!=MANIFEST):
        raise ValueError("Unexpected source revision")
    data={k:v for k,v in files.items() if k.startswith("data/") and not k.startswith("data/maps/proof_court/")}
    if data!={k:v[0] for k,v in index.items() if k.startswith("data/")}:
        raise ValueError("Different scenario data")
    # Keep the private project's existing renderer settings on every side.
    for k in ("Contention.uproject","tools/unreal/ContentionCapture.ps1"):
        if index[k][0]!=files[k]:raise ValueError(k)
    for k in (files if full else PIN):
        if digest(independent(src/k,src))!=files[k]:raise ValueError(k)
    modules=read(src/PIN[3])
    if modules["BuildId"]!=ENGINE or modules["Modules"]!={"Contention":MODULES[0],"ContentionEditor":MODULES[1]}:
        raise ValueError("Unexpected editor modules")
    return dict(source=str(src),build=ENGINE,commit=COMMIT,signatures={k:files[k] for k in PIN})


def install(home,full=False):
    trial=home/"Trial"
    index=read(home/"copy.json")
    rec=receipt(index,full)
    path=independent(home/"runtime.json",home)
    if path.exists():
        if read(path)!=rec:raise ValueError("Check retained build")
        return
    for key in PIN:
        if digest(independent(trial/key,trial))!=index[key][0]:raise ValueError(key)
    for key,sha in rec["signatures"].items():
        dest=independent(trial/key,trial)
        shutil.copyfile(WORK/"Runtime862"/key,dest)
        if digest(dest)!=sha:raise ValueError(key)
    path.write_text(json.dumps(rec,indent=1))
