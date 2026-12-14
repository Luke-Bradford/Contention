"""Exterior weather fields, using the survey of each small building."""
import json
import numpy as np
from PIL import Image
from field_snapshot import digest
from wall_weather import BUILD,panel
from home_plan import Plan,CHART,KEYS


def bake(key):
    p=Plan(key)
    result={name:np.zeros((2048,2048,3),np.uint8) for name in ("Rain","Coat")}
    for i,side in enumerate(CHART):
        layers=panel(p.chart(side),"Granary",address="greybox_01/"+key,scale=2)
        x,y=i%2*1024,i//2*1024
        for tex,layer in zip(result.values(),layers):
            a,b,_=layer.shape
            tex[y:y+a,x:x+b]=layer
    return result


def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    records={}
    for key in KEYS:
        files={}
        for channel,arr in bake(key).items():
            f=BUILD/(key+"_"+channel+".png")
            Image.fromarray(arr).save(f,compress_level=2)
            files[f.name]=digest(f)
        records[key]=dict(plan=Plan(key).describe(),masks=files)
        print("Baked exterior",key)
    (BUILD/"small_weather.json").write_text(json.dumps(records,indent=1))


if __name__=="__main__":
    main()
