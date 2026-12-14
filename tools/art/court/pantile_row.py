"""Produce the same intact structure three times with separate course and weather choices."""
from pathlib import Path
import json
from pantile_project import BUILD,WORK,read,digest
from pantile_kit import NORTH,SOUTH,pieces,lining,ridge,cover,repair_centre
from pantile_export import Surface,replace,bake

ROW=WORK/"Row"
LOTS=(0,6,2)
CENTRES=(-17.,0.,17.)
CAMERAS={"Row":((61.,17.,57.),(0.,0.,5.),67.),
         "Pair":((18.,34.,24.),(2.,9.7,7.),37.)}


def ventilators(lot):
    # Farm, two galvanised cowls, one older timber stack.
    return {0:(),6:(-6.34,6.34),2:(-2.11,)}[lot]


def examples():
    ROW.mkdir(exist_ok=True,parents=True)
    source=BUILD/"Laid0.glb"
    mesh=source.read_bytes()
    files=[Path(__file__),source,BUILD/"report.json",BUILD/"ClayWear.png"]
    selection=[]
    for lot,y in zip(LOTS,CENTRES):
        if lot:
            surf=Surface()
            for side in (NORTH,SOUTH):
                lining(surf,side,"Laid",0)
            for p in pieces(lot):
                cover(surf,p,0,"Laid")
            ridge(surf,0)
            blob,meta=replace(mesh,surf.arrays())
            if meta!=read(BUILD/"report.json")["states"]["Laid"]["levels"][0]:
                raise ValueError("Unrelated geometry change")
            dest=ROW/f"Lot{lot}.glb"
            dest.write_bytes(blob)
            files.extend([dest,bake(lot)])
        selection.append(dict(lot=lot,y=y,vents=ventilators(lot),
                              repairs=[repair_centre(side,lot) for side in (NORTH,SOUTH)]))
    (ROW/"lots.json").write_text(json.dumps(dict(rows=selection,cameras=CAMERAS,
        files={str(p.resolve()):digest(p) for p in files}),indent=1))
    print("Checked three finishes on one barn")


if __name__=="__main__":
    examples()
