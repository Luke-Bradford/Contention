"""Bake the seven separate drainage charts. Unused atlas tiles stay clear."""
import json
import numpy as np
from PIL import Image
from shop_plan import Shop,WALLS,KEY
from shop_project import BUILD,digest
from wall_weather import panel


def bake(plan):
    result={k:np.zeros((2048,4096,3),np.uint8) for k in ("Rain","Coat")}
    for i,w in enumerate(WALLS):
        layers=panel(plan.chart(w),"Granary",address="greybox_01/"+KEY,scale=2)
        x,y=i%4*1024,i//4*1024
        for tex,layer in zip(result.values(),layers):
            a,b,_=layer.shape
            tex[y:y+a,x:x+b]=layer
    return result


if __name__=="__main__":
    files={}
    plan=Shop()
    for name,layer in bake(plan).items():
        path=BUILD/(KEY+"_"+name+".png")
        Image.fromarray(layer).save(path,compress_level=2)
        files[path.name]=digest(path)
    (BUILD/"shop_weather.json").write_text(json.dumps(dict(plan=plan.describe(),masks=files),indent=1))
    print("Baked shop walls",list(files))
