"""Inspect the actual house by the parked saloon without replacing the shop survey."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
SITE="village_house_4"
OUT=HERE.parents[2]/"Saved/Court/Field/Picket/Neighbour"


def main():
    import village_source as source
    import render_survey
    # render_survey's default centroid is for a different plot. Scope both
    # overrides to this Blender job, keeping all existing signed builds intact.
    previous=(source.ID,render_survey.CENTRE)
    try:
        source.ID=SITE
        survey=source.Survey(source.get(source.DATA/"map.json","features"),
                             source.get(source.DATA/"dressing.json","buildings"))
        render_survey.CENTRE=tuple(survey.origin)
        doc=render_survey.survey()
    finally:
        source.ID,render_survey.CENTRE=previous
    doc["address"]="greybox_01/"+SITE
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"walls.json").write_text(json.dumps(doc,indent=1))
    print("PASS",doc["address"],doc["centroid"],len(doc["walls"]),"walls")


if __name__=="__main__":
    main()
