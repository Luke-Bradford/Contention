"""Validate the local finishes study before updating the single village review."""
from math import radians,sin,cos
import numpy as np
from PIL import Image

from street_weather import OUT,STREET,HERE,validate,read,digest,row,cottage,CHANNELS
from street_fittings import settings
from street_lots import lots
from bank_check import CAMERAS
from street_check import inspect

ENTRIES=("35","37","31","39")
CARD="Same porch"
RECORD=OUT/"review.json"


def bindings():
    return {str(p.no):dict(mesh="Low cottage" if cottage(p.no) else "Bank_Shell",fit=settings(p),
        tiles=6,links={"Lime":["Coat","Coat","Rain"],"Mineral":["Rain"],"Enamel":["Rain"]},
        images={k:f"Address {p.no} {k}" for k in CHANNELS}) for p in row()}


def mount(key,meta):
    lot,=[p for p in lots() if str(p.number)==key]
    angle=radians(lot.angle)
    for tag,expected in (("eye",(-3.56,1.93,1.395)),("target",(0,1.91,1.108))):
        x,y,z=meta[tag]
        x-=lot.door[0]
        y-=lot.door[1]
        np.testing.assert_allclose([x*cos(angle)+y*sin(angle),-x*sin(angle)+y*cos(angle),z],
                                   expected,rtol=0,atol=.00001)
    if meta["lens"]!=33.:raise ValueError("Lens")


def verify(valid):
    plots=read(STREET/"plots.json")
    inspect(plots)
    if plots["scene"]!=digest(STREET/"Plots.blend"):raise ValueError("Street changed")
    validate(read(OUT/"fields.json"))
    fields=digest(OUT/"fields.json")
    script=digest(HERE/"street_lime.py")
    fittings=digest(HERE/"street_fittings.py")
    pairs={}
    count={}
    plaster={}
    checks={}
    expected=bindings()
    for key in [*ENTRIES,*CAMERAS.values()]:
        close=key in ENTRIES
        a=OUT/(key+".png")
        b=OUT/(key+"_shared.png") if close else STREET/(key+".png")
        pair=[]
        for path in (a,b):
            meta=path.with_suffix(".json")
            rec=read(meta)
            if path.parent==OUT:
                if (rec["fields"]!=fields or rec["script"]!=script or rec["fittings"]!=fittings
                    or rec["links"]!=(expected if path==a else {})):
                    raise ValueError("Check bindings "+path.name)
            elif rec["checks"]!=digest(STREET/"plots.json"):
                raise ValueError("Check layout")
            valid(path,(1920,1080))
            if rec["frame"]!=digest(path) or rec["samples"]!=12 or rec["seed"]!=465:
                raise ValueError("Check frame "+path.name)
            if close:mount(key,rec)
            checks[path.name]=[digest(meta),rec["frame"]]
            pair.append(rec)
        left,right=pair
        if any(left[k]!=right[k] for k in ("eye","target","lens")):raise ValueError("Unmatched camera")
        with Image.open(a) as u, Image.open(b) as v:
            delta=np.abs(np.asarray(u.convert("RGB"),dtype=np.int16)-np.asarray(v.convert("RGB"),dtype=np.int16))
            peak=delta.max(axis=-1)
            count[key]=int(np.sum(peak>18))
            if close:
                # Bare plaster between the sill and the closest possible letterbox.
                # Large colour changes from the optional fitting must not mask identical walls.
                sample=peak[176:573,576:940]
                plaster[key]=int(np.sum(sample>12))
                if plaster[key]<.01*sample.size:raise ValueError("Check wall grain "+key)
            if count[key]<(8000 if close else 10):raise ValueError(("No visible change",key,count[key]))
        pairs[key]=(a,b)
    return pairs,dict(checks=checks,pixels=count,plaster=plaster)


def place(rows,porch):
    prior=[r for r in rows if r["name"]!=CARD]
    first,=[r for r in prior if r["name"]=="Nine houses"]
    same,=[r for r in prior if r["name"]=="One house, three plots"]
    prior.remove(same)
    pos=prior.index(first)+1
    prior[pos:pos]=[porch,same]
    rows[:]=prior


def install(doc,image):
    from gallery import valid
    pairs,info=verify(valid)
    if read(RECORD)!=info:raise ValueError("Street captures changed")
    rows=doc["review"]["village"]
    lead,=[r for r in rows if r["name"]=="Nine houses"]
    lead.update(views={k:image(pairs[CAMERAS[k]][0]) for k in ("All nine","Along the street","At the gate")},
                note="Nine addresses share two building shells. Look at the rooflines, paint and paths. Same porch shows four entrances up close.")
    porch=dict(name=CARD,sheet="All four",source="Blender · shared porch",primary="By address",baseline="Repeated",
            views={"No. "+n:image(pairs[n][0]) for n in ENTRIES},
            installed={"No. "+n:image(pairs[n][1]) for n in ENTRIES},
            note="Switch between Repeated and By address. Look under the sills and beside the doors. Nos. 31 and 35 share a paint family. No. 37 has no letterbox. Select a house for a closer look.")
    place(rows,porch)


if __name__=="__main__":
    import json
    from gallery import valid,SITE,refresh_review
    _,info=verify(valid)
    print(info["pixels"])
    RECORD.write_text(json.dumps(info,indent=1))
    refresh_review(SITE,install)
