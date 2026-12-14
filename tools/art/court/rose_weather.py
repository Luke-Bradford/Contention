"""Generate continuous facade material channels in metres, independent of hidden rooms."""
import json
from pathlib import Path
import numpy as np
from rose_project import SURVEY,BUILD,digest,read
from wall_weather import bake,coords,smooth,field,SCALE
from variation import seed
from car_plot_check import delta


def repairs(coat,doc):
    """Both planted upper sills were re-bedded. Keep rain on the newer patch."""
    w=doc["walls"][2]
    x,z=coords(w,SCALE)
    i=w["index"]
    area=coat[:508*SCALE,i*340*SCALE:(i+1)*340*SCALE]
    changed=0
    for o in w["windows"]:
        if o["x"]<7 or o["sill"]<3:
            continue
        edge=field(x,z,.088,.072,seed(doc["address"],"rebed/"+str(o["x"])))
        height=o["sill"]-z
        half=o["width"]*.5+.18
        wear=np.maximum(np.abs(x-o["x"])-half,np.abs(height-.143)-.266)
        blend=smooth((.083*edge-wear)/.092)
        area[:,:,1:]=np.rint(area[:,:,1:]*(1-.958*blend[:,:,None])).astype(np.uint8)
        area[:,:,0]=np.rint(area[:,:,0]*(1-.57*blend)+.57*blend*129).astype(np.uint8)
        changed+=1
    if changed!=2:
        raise ValueError("Check upper window boxes against the plot survey")


def main():
    source=SURVEY/"walls.json"
    doc=read(source)
    report=read(SURVEY/"seams.json")
    if digest(source)!=report["survey"] or len(report["windows"])!=13:
        raise ValueError("Review surveyed openings")
    rain,coat=bake(doc,"Granary",address=doc["address"])
    repairs(coat,doc)
    for row in report["windows"]:
        step=delta(rain,doc["walls"][row["wall"]],row["x"],row["heights"])
        if step!=row["Granary"] or step>.10:
            raise ValueError(row)
    BUILD.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(BUILD/"channels.npz",Rain=rain,Coat=coat)
    info=dict(fields=digest(BUILD/"channels.npz"),walls=digest(source),seams=digest(SURVEY/"seams.json"),
              generator=digest(Path(__file__)),address=doc["address"])
    (BUILD/"charts.json").write_text(json.dumps(info,indent=1))
    print("PASS drainage for eight charts and all upper sills")


if __name__=="__main__":
    main()
