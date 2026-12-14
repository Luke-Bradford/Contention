"""Give each surveyed frontage its own maintenance and drainage pattern."""
from pathlib import Path
import json

import numpy as np

from eaves_check import cottage,DROP
from rose_row import SURVEY,plot
from street_lots import OUT as STREET,HERE,row,read,digest
from variation import seed

OUT=STREET/"Limewash"
WALLS=SURVEY/"walls.json"
CHANNELS=("Rain","Coat")
CUT=3.135  # Same uninterrupted band removed by eaves.low_mesh.


def sources():
    return {p.name:digest(p) for p in (STREET/"Plots.blend",STREET/"plots.json",WALLS,
            *(HERE/(n+".py") for n in ("wall_weather","street_weather","variation","eaves","bank_plots")))}


def maintenance(address):
    # Independent of house colour, chimney, sill furniture and any other addresses.
    return {key:round(low+(high-low)*seed(address,"wall/"+key)/2**32,5)
            for key,low,high in (("exposure",.84,1.47),("loss",.86,1.28),("runoff",.81,1.55))}


def reduced(wall):
    # Upper rooms and the rear wing have gone. Keep the loft and the outlets.
    if wall["index"]>=4:raise ValueError("Wing absent")
    windows=[]
    for o in wall["windows"]:
        if o["head"]<=CUT:
            windows.append(o)
        elif o["sill"]>=CUT+DROP:
            windows.append(dict(o,sill=o["sill"]-DROP,head=o["head"]-DROP))
        elif not (CUT<=o["sill"] and o["head"]<=CUT+DROP):
            raise ValueError("Opening crosses the cut")
    return dict(wall,windows=windows,top=[[x,h-DROP] for x,h in wall["top"]])


def reproject(chart,wall):
    # The cottage preserves the original UVs on either side of the removed storey.
    # Repeat the same narrow band through the UV gap to protect minification.
    z=wall["height"]*(1-(np.arange(508)+.5-8)/492)
    shift=np.clip(z-CUT,0,DROP)*492/wall["height"]
    sample=np.minimum(np.arange(508)+shift,507)
    i=sample.astype(int)
    t=(sample-i)[:,None,None]
    return np.rint((1-t)*chart[i]+t*chart[np.minimum(i+1,507)]).astype(np.uint8)


def draw(wall,address,short):
    from wall_weather import panel
    rain,coat=panel(reduced(wall) if short else wall,"Granary",address,scale=1)
    m=maintenance(address)
    wet=rain[:,:,:2].astype(np.float32)
    wet[:,:,0]=255*(1-(1-wet[:,:,0]/255)**m["exposure"])
    wet[:,:,1]*=m["runoff"]
    rain[:,:,:2]=np.rint(wet.clip(0,255)).astype(np.uint8)
    # Leave repaired binder intact. Alter the transition from old coat to masonry.
    loss=coat[:,:,1:].astype(np.float32)/255
    coat[:,:,1:]=np.rint(255*loss**(1/m["loss"])).astype(np.uint8)
    if short:return reproject(rain,wall),reproject(coat,wall)
    return rain,coat


def bake(survey,address,short):
    charts={name:np.zeros((1024,2048,3),np.uint8) for name in CHANNELS}
    used=set()
    for wall in survey["walls"]:
        i=wall["index"]
        if i in used or not 0<=i<8:raise ValueError("House chart mismatch")
        used.add(i)
        if short and i>=4:continue
        y,x=508*(i//6),340*(i%6)
        np.testing.assert_allclose(wall["uv"],np.array([[x+8,y+8],[x+332,y+500]])/2048,atol=1e-6)
        for name,layer in zip(CHANNELS,draw(wall,address,short),strict=True):
            charts[name][y:y+508,x:x+340]=layer
    if used!=set(range(8)):raise ValueError("Missing walls")
    return charts


def record(lot):
    return dict(address=lot.house.address,source=plot(lot.weather).name,short=cottage(lot.no),
                paint=lot.house.name,maintenance=maintenance(lot.house.address))


def validate(meta):
    if meta["inputs"]!=sources():raise ValueError("Check source")
    rows=meta["houses"]
    if set(rows)!={str(p.no) for p in row()}:raise ValueError("Street changed")
    for lot in row():
        data=rows[str(lot.no)]
        if data["settings"]!=record(lot) or data["file"]!=digest(OUT/f"{lot.no}.npz"):
            raise ValueError("Rebake "+lot.house.address)
    for key in CHANNELS:
        if len({d[key] for d in rows.values()})!=len(rows):raise ValueError("Repeated "+key)


def build():
    import hashlib
    OUT.mkdir(exist_ok=True)
    survey=read(WALLS)
    result=dict(inputs=sources(),houses={})
    for lot in row():
        settings=record(lot)
        maps=bake(survey,settings["address"],settings["short"])
        path=OUT/f"{lot.no}.npz"
        np.savez_compressed(path,**maps)
        # Check the same front wall in isolation. Different wings do not count as variety.
        stamps={k:hashlib.sha256(a[:508,1020:1360].tobytes()).hexdigest() for k,a in maps.items()}
        result["houses"][str(lot.no)]=dict(settings=settings,file=digest(path),**stamps)
        print(lot.no,lot.house.name,settings["maintenance"],flush=True)
    validate(result)
    (OUT/"fields.json").write_text(json.dumps(result,indent=1))


if __name__=="__main__":build()
