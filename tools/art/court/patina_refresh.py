"""Set new masks only on the second address pair. Keep all source files intact."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from patina_project import WORK,BUILD,UNDER,SOURCE,read,digest,independent,renewal
import import_court as c

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if TRIAL!=WORK/"Other/Trial":raise ValueError("Private second finish only")


def main():
    report=independent(TRIAL.parent/"bindings.json",TRIAL.parent)
    row=read(report)
    root=BUILD/"Other"
    for p,sha in read(root/"undercoat.json").items():
        if digest(Path(p))!=sha:raise ValueError(p)
    if "renewal" in row or row["mode"]!="Other":raise ValueError("Expected first coating")
    for p in UNDER:
        if digest(independent(TRIAL/p,TRIAL))!=digest(SOURCE/p):raise ValueError(p)
    assets={}
    for p,(site,label) in UNDER.items():
        c.ROOT="/Game/"+p[8:].rsplit("/",1)[0]
        name=Path(p).stem
        tex=c.ingest(root/(site+"_"+label+".tga"),name)
        if tex.get_path_name()!=c.ROOT+"/"+name+"."+name:raise ValueError("Wrong output "+p)
        c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
                   address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
        if tex.blueprint_get_size_x()!=4096 or tex.blueprint_get_size_y()!=2048:raise ValueError("Texture size")
        assets[p]=tex
    for p,tex in assets.items():
        if not c.LIB.save_loaded_asset(tex,False):raise ValueError("Check "+p)
        row["files"][p]=digest(TRIAL/p)
        if row["files"][p]==digest(SOURCE/p):raise ValueError("Unchanged "+p)
    row["renewal"]=renewal()
    report.write_text(json.dumps(row,indent=1))
    u.log("Verified alternate plaster and runoff")


main()
