"""Refresh just the wear mask in the existing private Battle copy."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from crossing_project import ROOT,DEST,TRIAL,MATERIAL,MASK,BAKE,WORK,REPORT,inputs,independent,digest,read
import import_court as c


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private terrain only")
    row=read(independent(REPORT,WORK))
    now=inputs()
    for key in (MASK,MATERIAL):
        if digest(independent(TRIAL/key,TRIAL))!=row["files"][key]:raise ValueError(key)
    road=str(ROOT/"road.json")
    if row["inputs"]==now or {**row["inputs"],road:now[road]}!=now:raise ValueError("Mask change only")
    c.ROOT="/Game/"+DEST[8:]
    tex=c.ingest(BAKE,Path(MASK).stem)
    if tex.get_path_name().split(".")[0]!="/Game/"+MASK[8:-7]:raise ValueError("Unexpected texture")
    c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
               address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    dims=[tex.blueprint_get_size_x(),tex.blueprint_get_size_y()]
    if dims!=row["dimensions"] or not c.LIB.save_loaded_asset(tex,False):raise ValueError("Mask")
    if digest(TRIAL/MASK)==row["files"][MASK] or digest(TRIAL/MATERIAL)!=row["files"][MATERIAL]:
        raise ValueError("Expected only a new texture")
    row.update(inputs=now,refresh=digest(Path(__file__)))
    row["files"][MASK]=digest(TRIAL/MASK)
    independent(REPORT,WORK).write_text(json.dumps(row,indent=1))
    u.log("Verified the refreshed road mask")


main()
