"""Private rebuild of the two character meshes and four inherited cloth materials."""
from pathlib import Path
import argparse, hashlib, json, shutil
from verge_project import PIN
from cuff_project import (HERE,WORK as SOURCE,BUILD as PREVIOUS,PACK,LEVEL,MESH,MODES,TEAMS,UNIFORMS,
                          verify as verify_cuff,digest,read,independent,check_files,copy_files)
WORK=SOURCE.parent/"Carry"
BUILD=WORK/"Build"
PARENTS={team:("Content/Bench/Field/Sleeve/M_Cloth_"+team+".uasset",
              "Content/Bench/Field/March/M_March_"+team+".uasset") for team in TEAMS}
FILES=set(MESH.values())|{f for pair in PARENTS.values() for f in pair}


RUNS=(*MODES,"Reference")
DATA=("data/audio_sources.json","data/combat_rules.json","data/formations.csv",
      "data/schema/audio_sources.schema.json","data/schema/combat_rules.schema.json",
      "data/schema/formations.schema.json")
RUNTIME=WORK/"Runtime821"
COMMIT="f9b024b362a4d6fff0b2cb49329d9135cb941704"
SNAPSHOT="ad0956dfd4c41f4430c2dc051c644e4393638bc85fa4b2608db8d79ac7768593"


def runtime():
    hashes={k:digest(independent(RUNTIME/k,RUNTIME)) for k in (*PIN,*DATA)}
    if hashlib.sha256("".join(sorted(hashes.values())).encode()).hexdigest()!=SNAPSHOT:
        raise ValueError("Inspect retained sim-821 build")
    return dict(source=str(RUNTIME),commit=COMMIT,build=read(RUNTIME/PIN[3])["BuildId"],
                signatures={k:hashes[k] for k in PIN},data={k:hashes[k] for k in DATA})


def pin_build(home,base):
    trial=home/"Trial"
    record=home/"runtime.json"
    if record.exists() or (home/"fit.json").exists():
        raise ValueError("Use a fresh copy")
    check_files(base,home,FILES,"Content/Bench/Field/Carry",False)
    doc=runtime()
    for k in (*PIN,*DATA):
        shutil.copyfile(RUNTIME/k,independent(trial/k,trial))
    independent(record,home).write_text(json.dumps(doc,indent=1))
    if home.name=="Reference":
        ref=base.parent/"fit.json"
        orig=read(ref)
        fit=dict(mode="Reference",state="saved",actors=orig["actors"],models=orig["models"],
                 inputs={str(p):digest(p) for p in (ref,record)},files=orig["files"])
        independent(home/"fit.json",home).write_text(json.dumps(fit,indent=1))


def verify(mode,create=False,editing=False,full=False,pin=False):
    if mode not in RUNS:
        raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    original="Individual" if mode=="Reference" else mode
    base=SOURCE/original/"Trial"
    if create:
        verify_cuff(original)
        copy_files(base,home,FILES)
    if create or pin:
        pin_build(home,base)
    doc=runtime()
    if read(home/"runtime.json")!=doc or any(digest(independent(trial/k,trial))!=v for k,v in doc["data"].items()):
        raise ValueError("Changed runtime or data")
    check_files(base,home,FILES|set(DATA),"Content/Bench/Field/Carry",full)
    if (trial/"Content/Bench/Field/Carry").exists() or digest(trial/LEVEL)!=digest(base/LEVEL):
        raise ValueError("Check level and materials")
    record=home/"fit.json"
    if record.is_file():
        data=read(record)
        if data["mode"]!=mode:
            raise ValueError(mode)
        expected=data["files"]
        if not editing:
            for p,sha in data["inputs"].items():
                if digest(Path(p))!=sha:
                    raise ValueError("Reimport "+p)
            if data["state"]!="saved" or any((expected[k]==digest(base/k))!=(mode=="Reference") for k in FILES):
                raise ValueError("Incomplete import")
    elif editing or create or pin:
        expected={k:digest(base/k) for k in FILES}
    else:
        raise ValueError("No import")
    if set(expected)!=FILES or any(digest(independent(trial/k,trial))!=expected[k] for k in FILES):
        raise ValueError("Inspect changed body")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=RUNS)
    for arg in ("create","editing","full","pin"):
        p.add_argument("--"+arg,action="store_true")
    verify(**vars(p.parse_args()))
