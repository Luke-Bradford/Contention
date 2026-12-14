"""Measure the same six posed people at game height. Counts include temporal noise."""
from pathlib import Path
import json
import numpy as np
from PIL import Image
from cuff_check import WORK,SOURCE,VIEWS,RECIPE,read,digest,staged
from gallery import valid

# Fixed 1920 x 1080 views. Each box includes boots, heads and the intervening ground.
REGIONS={40:(848,456,1076,600),90:(894,492,1026,582)}
TRIALS={"fit":(SOURCE,"Individual"),"kit":(WORK,"Control")}


def count(a,b,box):
    x,y,u,v=box
    if a.shape!=b.shape or a.ndim!=3 or a.shape[2]!=3 or not (0<=x<u<=a.shape[1] and 0<=y<v<=a.shape[0]):
        raise ValueError("Check shot or region")
    change=np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)[y:v,x:u]
    return dict(pixels=int(change.size),above10=int((change>10).sum()),
                above20=int((change>20).sum()),mean=float(np.mean(change)))


def measure():
    results={}
    files=[Path(__file__).resolve(),RECIPE]
    for root,mode in [(WORK,"Individual"),*TRIALS.values()]:
        staged.capture(mode,root,"fit.json",RECIPE)
        files.append(root/mode/"fit.json")
    for height,rect in REGIONS.items():
        for light in ("","Sun"):
            k=f"game{height}"+light
            def shot(root,mode):
                folder=root/"Shots"/mode
                path=folder/f"{mode}_{list(VIEWS).index(k)+1:02}_{k}.png"
                pose=folder/(k+".json")
                if not path.stat().st_mtime_ns>=pose.stat().st_mtime_ns>=(root/mode/"fit.json").stat().st_mtime_ns:
                    raise ValueError("Stale "+str(path))
                files.extend([pose,path])
                valid(path,(1920,1080))
                with Image.open(path) as img:
                    return read(pose),np.array(img.convert("RGB"))
            meta,base=shot(WORK,"Individual")
            results[k]={"box":rect}
            for key,(root,mode) in TRIALS.items():
                old,image=shot(root,mode)
                staged.camera(k,meta,old,VIEWS)
                x,y,u,v=rect
                comparison=count(base,image,rect)
                # Equal-size flanking boxes give a rough estimate of the background change.
                width=u-x
                comparison["flanks20"]=[count(base,image,(x+d,y,u+d,v))["above20"] for d in (-width,width)]
                results[k][key]=comparison
                print(k,key,comparison)
    results["inputs"]={str(p):digest(p) for p in files}
    (WORK/"distance.json").write_text(json.dumps(results,indent=1))


if __name__=="__main__":
    measure()
