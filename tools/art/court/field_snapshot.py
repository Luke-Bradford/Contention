"""Make one independent, disposable Battle project beneath Saved for visual trials."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[3]
FIELD=ROOT/"Saved/Court/Field"
TRIAL=FIELD/"Trial"
HOUSE="Content/Environment/Buildings/Meshes/SM_village_house_1.uasset"
CORE=("Contention.uproject","tools/unreal/ContentionCapture.ps1","Content/Maps/Battle.umap",
      "Binaries/Win64/UnrealEditor-Contention.dll","data/maps/greybox_01/map.json",
      "data/maps/greybox_01/dressing.json","data/maps/greybox_01/scenario_slice.json","Config/DefaultGame.ini")
SUBTREES=("Config","data","Binaries/Win64","Content/Environment","Content/Units","Content/Lighting",
          "Content/Characters","Content/Vfx","Content/Weapons","Content/Bench/Court/Proof")


def files():
    yield from (ROOT/n for n in CORE[:3])
    for subtree in SUBTREES:
        for f in sorted((ROOT/subtree).rglob("*")):
            if f.is_file() and f.suffix.lower() not in (".pdb",".pyc"):
                yield f
    yield from sorted((ROOT/"Content/Bench/Court/Brodek").glob("M*.uasset"))


def digest(path):
    with path.open("rb") as src:
        result=sha256()
        for chunk in iter(lambda:src.read(1024*1024),b""):
            result.update(chunk)
        return result.hexdigest()


def independent(path,root=TRIAL):
    # No game package can be written through a link or a shared inode.
    if root.resolve()!=root or path.resolve()!=path or not path.is_relative_to(root):
        raise RuntimeError(f"Not an isolated path: {path}")
    if path.exists() and path.stat().st_nlink>1:
        raise RuntimeError(f"Shared file: {path}")
    return path


def snapshot():
    if (FIELD/"snapshot.json").exists():
        verify()
        return
    independent(TRIAL)
    records={}
    for source in files():
        if source.resolve()!=source:
            raise RuntimeError(f"Unexpected link {source}")
        relative=source.relative_to(ROOT).as_posix()
        target=independent(TRIAL/relative)
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            if digest(source)!=digest(target):
                raise ValueError(f"Different partial snapshot {relative}")
        else:
            with source.open("rb") as src,target.open("xb") as dst:
                shutil.copyfileobj(src,dst,1024*1024)
        records[relative]=[source.stat().st_size,source.stat().st_mtime_ns]
    signatures={k:digest(ROOT/k) for k in (*CORE,HOUSE)}
    if not all(digest(TRIAL/k)==v for k,v in signatures.items()):
        raise ValueError("Source changed while copying")
    doc=dict(files=records,signatures=signatures)
    (FIELD/"snapshot.json").write_text(json.dumps(doc,indent=1))
    print(len(records),"separate files,",sum(n for n,_ in records.values())//1048576,"MiB")
    verify()


def runtime(source):
    """Pin an already-built game and editor module pair after a shared UE rebuild."""
    verify()
    folder="Binaries/Win64/"
    source=Path(source).resolve()
    if source!=ROOT and source.parent!=ROOT/".claude/worktrees":
        raise ValueError("Expected an existing Contention checkout")
    for rel in (*CORE[:2],*CORE[4:7],"Config/DefaultEngine.ini",
                "Source/Contention/Private/ContentionMapViewProps.cpp"):
        if digest(source/rel)!=digest(ROOT/rel):
            raise ValueError("Recheck the capture contract "+rel)
    manifest="UnrealEditor.modules"
    build=json.loads((source/folder/manifest).read_bytes())
    if build["Modules"]!={"Contention":"UnrealEditor-Contention.dll",
                           "ContentionEditor":"UnrealEditor-ContentionEditor.dll"}:
        raise ValueError(build)
    paths=[folder+n for n in (*build["Modules"].values(),"ContentionEditor.target",manifest)]
    paths.append("Config/DefaultGame.ini")
    signature={p:digest(source/p) for p in paths}
    for p in paths:
        shutil.copyfile(source/p,independent(TRIAL/p))
        if digest(TRIAL/p)!=signature[p]:
            raise ValueError("Build changed during copy")
    (FIELD/"runtime.json").write_text(json.dumps(dict(source=str(source),build=build["BuildId"],
            signatures=signature),indent=1))
    verify()


def verify():
    doc=json.loads((FIELD/"snapshot.json").read_bytes())
    pin=FIELD/"runtime.json"
    binary=json.loads(pin.read_bytes())["signatures"] if pin.exists() else {}
    for key,expected in binary.items():
        if digest(independent(TRIAL/key))!=expected:
            raise ValueError("Trial binary drift "+key)
    for key in (*CORE,HOUSE):
        private=independent(TRIAL/key)
        if digest(ROOT/key)!=doc["signatures"][key]:
            raise ValueError("Source drift "+key)
        if key!=HOUSE and key not in binary and digest(private)!=doc["signatures"][key]:
            raise ValueError("Project mismatch "+key)
    for key,(size,stamp) in doc["files"].items():
        source=ROOT/key
        target=independent(TRIAL/key)
        if source.stat().st_size!=size or source.stat().st_mtime_ns!=stamp:
            raise ValueError("Source changed "+key)
        if key!=HOUSE and key not in binary and target.stat().st_size!=size:
            raise ValueError("Trial file drift "+key)
    print("PASS independent snapshot, game and source unchanged",doc["signatures"][HOUSE][:16])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--runtime",type=Path)
    args=parser.parse_args()
    if args.runtime:
        lock=FIELD.parent/"Editor.lock"
        lock.mkdir()
        try:
            runtime(args.runtime)
        finally:
            lock.rmdir()
    elif args.verify:
        verify()
    else:
        snapshot()
