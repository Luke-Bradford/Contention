"""The second address needs its own plaster losses and runoff beneath the new coat."""
import json
from pathlib import Path
from PIL import Image
import numpy as np
from patina_project import WORK,BUILD,HERE,PLANS,HOUSES,read,digest,independent
from wall_weather import bake


def undercoat(doc,identity):
    # Keep surveyed pipes, roof line, corners and reveals. The fixed hand-placed
    # chips under the landing belong to the first address alone.
    if identity==doc["address"]:raise ValueError("Keep the reference texture on its own house")
    return bake(doc,"Granary",address=identity)


def main():
    root=independent(BUILD/"Other",WORK)
    record=root/"bake.json"
    plan=read(record)
    files=[Path(__file__),HERE/"wall_weather.py",HERE/"variation.py",record]
    for name in HOUSES:
        doc=read(PLANS[name])
        fields=undercoat(doc,plan["rows"][name]["key"])
        files.append(PLANS[name])
        for label,src in zip(("Rain","Coat"),fields,strict=True):
            path=root/(name+"_"+label+".tga")
            if src.shape!=(2048,4096,3):raise ValueError("Check chart")
            Image.fromarray(src).save(path)
            with Image.open(path) as im:np.testing.assert_array_equal(src,np.asarray(im))
            files.append(path)
            print(name,label,path.stat().st_size,flush=True)
    (root/"undercoat.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))


if __name__=="__main__":main()
