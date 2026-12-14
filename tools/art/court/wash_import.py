"""Reimport exactly the six lower-resolution masks, preserving all other asset packages."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from wash_project import (WORK,BUILD,MASKS,MODES,source,read,digest,independent,contract)
import import_court as c

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in MODES or TRIAL!=WORK/MODE/"Trial":raise ValueError("Private resolution test only")


def main():
    report=independent(TRIAL.parent/"bindings.json",TRIAL.parent)
    root=BUILD/MODE
    doc=read(root/"masks.json")
    if set(doc["masks"])!=set(MASKS) or doc["mode"]!=MODE:raise ValueError("Wrong bake")
    for p,sha in doc["files"].items():
        if digest(Path(p))!=sha:raise ValueError(p)
    for p in MASKS:
        if digest(independent(TRIAL/p,TRIAL))!=digest(source(MODE)/p):raise ValueError(p)
    size=MODES[MODE][1]
    assets={}
    for p in MASKS:
        c.ROOT="/Game/"+p[8:].rsplit("/",1)[0]
        name=Path(p).stem
        entry=doc["masks"][p]
        file=root/(name+".tga")
        if str(file)!=entry["file"] or entry["size"]!=[4096//size,2048//size]:raise ValueError(file)
        tex=c.ingest(file,name)
        if tex.get_path_name()!=c.ROOT+"/"+name+"."+name:raise ValueError("Wrong output "+p)
        c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
                   address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
        if [tex.blueprint_get_size_x(),tex.blueprint_get_size_y()]!=entry["size"]:raise ValueError("Texture size")
        assets[p]=tex
    row=dict(mode=MODE,inputs=contract(MODE),files={},size=[4096//size,2048//size])
    for p,tex in assets.items():
        if not c.LIB.save_loaded_asset(tex,False):raise ValueError(p)
        row["files"][p]=digest(TRIAL/p)
        if row["files"][p]==digest(source(MODE)/p):raise ValueError("Unchanged "+p)
    report.write_text(json.dumps(row,indent=1))
    u.log("Verified six smaller wall masks")


main()
