"""Bake one weather field for each surveyed plane, including a re-rendered landing."""
import json
import numpy as np
from linden_survey import SURVEY,BUILD,HERE
from linden_house import plan,masonry
from wall_weather import bake,coords,field,smooth,SCALE
from field_snapshot import digest
from variation import seed


def paint(doc):
    rain,coat=bake(doc,"Granary",address=doc["address"])
    for w in doc["walls"]:
        i=w["index"]
        u,v=(i%6)*340*SCALE,(i//6)*508*SCALE
        c=coat[v:v+508*SCALE,u:u+340*SCALE]
        r=rain[v:v+508*SCALE,u:u+340*SCALE]
        x,z=coords(w,SCALE)
        def noise(tag,dx,dz):
            return field(x,z,dx,dz,seed(doc["address"],f"{tag}/{i}"))
        grain=noise("grain",.047,.034)
        chips=.16*noise("scabs",.19,.123)+.072*grain
        tide=.298+.15*noise("foot",.711,.103)+chips
        # Ground salts, local failures below the two ends of the landing,
        # and several poorly bonded patches where the wing meets the house.
        damage=tide-z
        if i==3:
            for a in (3.055,6.866):
                leak=np.exp(-((x-a)/.194)**2)*np.clip((3.232-z)*9,0,1)*np.clip(z-1.53,0,1)
                r[:,:,0]=np.clip(r[:,:,0]+leak*(116+54*grain),0,255)
                damage=np.maximum(damage,.224-np.hypot((x-a)*.862,(z-2.96)*.811)+chips)
        if i in (0,4,5,7):
            a,z0={0:(.418,1.458),4:(5.571,.853),5:(.72,1.171),7:(7.342,1.013)}[i]
            damage=np.maximum(damage,.239-np.hypot(x-a,(z-z0)*.694)+chips+.039*grain)
        c[:,:,1]=np.maximum(c[:,:,1],np.rint(smooth((damage+.026)/.074)*255)).astype(np.uint8)
        c[:,:,2]=np.maximum(c[:,:,2],np.rint(smooth((damage-.136)/.044)*162)).astype(np.uint8)
    return dict(Rain=rain,Coat=coat)


def main():
    BUILD.mkdir(exist_ok=True,parents=True)
    doc=plan(json.loads((SURVEY/"walls.json").read_bytes()))
    model=masonry(doc)
    (BUILD/"plan.json").write_text(json.dumps(doc,indent=1))
    np.savez_compressed(BUILD/"channels.npz",**paint(doc))
    signed=[SURVEY/"walls.json",BUILD/"plan.json",BUILD/"channels.npz"]
    signed+=[HERE/name for name in ("linden_weather.py","linden_house.py","linden_survey.py","wall_weather.py")]
    (BUILD/"bake.json").write_text(json.dumps({str(p):digest(p) for p in signed},indent=1))
    print("PASS nine rotated walls and",len(model.panes),"window IDs")


if __name__=="__main__":
    main()
