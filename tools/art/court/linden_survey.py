"""Read the rotated house by the barn. Rebuild the shipped source only for comparison."""
from pathlib import Path
import sys
import json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from field_snapshot import FIELD
from home_plan import DATA,feature

SITE="village_house_5"
WORK=FIELD/"Linden"
SURVEY=WORK/"Survey"
BUILD=WORK/"Build"
STUDIO=WORK/"Studio"
NAME="SM_"+SITE


def survey():
    import village_source as source
    from model import atlas
    before=source.ID
    try:
        source.ID=SITE
        house,_,record=source.load()
    finally:
        source.ID=before
    doc=dict(address="greybox_01/"+SITE,source=record["source_sha256"],centroid=list(house.ranges[0].survey.origin),
             entries=record["entrances"],walls=[])
    for unit in house.ranges:
        for w in unit.walls:
            stations=sorted(set(source.kit.profile_cuts(unit,w)))
            row=dict(index=w.index,origin=list(w.a),axis=list(w.along),normal=list(w.outward),
                     span=w.length,part=unit.index,height=w.height,pipes=w.outlets,
                     top=[[s,unit.roof_profile(w.a+w.along*s)] for s in stations],
                     uv=[atlas(w.index,0,0),atlas(w.index,1,1)],windows=[
                         dict(kind=o.kind,x=o.mid,width=o.width,sill=o.bottom,head=o.top) for o in w.openings])
            doc["walls"].append(row)
    SURVEY.mkdir(exist_ok=True,parents=True)
    (SURVEY/"walls.json").write_text(json.dumps(doc,indent=1))
    print("PASS source match",doc["centroid"],len(doc["walls"]))


if __name__=="__main__":
    survey()
