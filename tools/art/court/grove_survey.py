"""Measure the original UE pivots, canopy bounds and triangle counts in isolation."""
import json
from pathlib import Path
import sys
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import asset_import as api
from grove_project import COPY,WORK,MODELS,FOLDER,digest,independent


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=COPY:
        raise RuntimeError("Use only the independent grove copy")
    index=json.loads((WORK/"copy.json").read_bytes())
    output={}
    for key in MODELS:
        path=FOLDER+"/"+key+".uasset"
        if digest(independent(COPY/path,COPY))!=index[path][0]:
            raise ValueError("Expected the original mesh "+key)
        asset=ue.load_asset("/Game/"+FOLDER.removeprefix("Content/")+"/"+key)
        output[key]=dict(api.describe(asset),sha=index[path][0])
    independent(WORK/"stock.json",WORK).write_text(json.dumps(output,indent=1))
    ue.log("Measured pine models")


main()
