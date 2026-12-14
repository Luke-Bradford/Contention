"""Bake independent limewash, repairs and runoff on existing surveyed wall charts."""
from pathlib import Path
from random import Random
import json
import numpy as np
from PIL import Image
from variation import seed
from wall_weather import coords,field,sat,smooth,SCALE
from patina_project import HERE,BUILD,PLANS,MODES,read,digest,independent

# Linear reflectance values for the upper render, lower coat, older plaster and opening surround.
PALETTE={
    "Oxide":((.688,.429,.302),(.36,.157,.098),(.575,.484,.348),(.844,.759,.578)),
    "Straw":((.79,.612,.367),(.514,.318,.17),(.626,.558,.437),(.83,.809,.71)),
    "Linen":((.737,.68,.584),(.356,.382,.324),(.591,.344,.217),(.84,.792,.66)),
    "Sage":((.439,.544,.454),(.189,.28,.241),(.606,.437,.316),(.857,.795,.637))
}
COLOURS=("Wash","Lower","Prior","Border")


def identity(address):
    if not isinstance(address,str) or not address or "\0" in address:raise ValueError("Expected a wall identity")
    def roll(k):return seed(address,"lime/"+k)/2**32
    name=tuple(PALETTE)[int(roll("pigment")*len(PALETTE))]
    params={}
    for label,tone in zip(COLOURS,PALETTE[name],strict=True):
        scale=.875+roll("fade/"+label)*.19
        params[label]=[round(c*scale,5) for c in tone]
    # Dado at splash height, or an entire storey repainted below the string course.
    height=2.955 if roll("height")>.61 else .725+.63*roll("height")
    return dict(key=address,paint=name,colours=params,age=round(.83+.51*roll("age"),5),
                height=round(height,4),wet=round(.78+.458*roll("water"),5))


def panel(w,record,scale=SCALE):
    x,z=coords(w,scale)
    tag=record["key"]+"/plane/"+str(w["index"])
    age=record["age"]
    def pattern(key,dx,dz):return field(x,z,dx,dz,seed(tag,key))
    grit=pattern("grit",.028,.021)
    flakes=pattern("edge",.091,.057)
    chalk=pattern("salts",.17,.15)
    patch=pattern("plaster",.43,.37)
    bloom=pattern("age",1.73,1.29)
    vertical=pattern("track",.054,.76)
    dots=pattern("spatter",.013,.015)
    rough=.37*grit+.22*dots+.34*flakes+.29*chalk+.24*patch
    edge=.018*grit+.021*flakes+.025*chalk+.018*patch
    height=record["height"]
    head=z-height+.008*rough+.018*bloom
    band=smooth(.5-head/.023)
    # Lost sections of the narrow painted border run along the same level around corners.
    line=smooth((.024-np.abs(head-.076))/.012)
    band=np.maximum(band,line*sat(.73+.46*rough))
    grade=np.maximum(.0,z)
    tide=.67+.19*patch+.19*bloom+.172*rough+.13*w["normal"][1]
    damp=smooth((tide+.48-z)/.715)
    tide_edge=smooth((.185-np.abs(tide-z))/.164)
    grain=sat(.52+.28*vertical+.32*grit+.32*rough)
    # All unexposed masks are evaluated in facade metres, including pitched gables.
    xx,zz=np.transpose(w["top"])
    eave=np.interp(x,xx,zz).astype(np.float32)
    below=np.maximum(.0,eave-z)
    dirt=.105+.053*patch+.063*bloom+.096*rough+.04*vertical
    dirt+=.27*damp+.23*np.exp(-below/.43)*(.6+grain)
    dirt+=.17*np.exp(-np.minimum(np.abs(x),np.abs(w["span"]-x))/.135)
    algae=damp*sat(.18+.39*chalk+.44*rough+.29*patch+.25*w["normal"][1])
    erosion=.24*rough+.12*bloom+.124*patch+.04*vertical+.17*tide_edge+.21*damp
    exposure=.035+.11*np.exp(-np.abs(head)/.143)
    loss=erosion+exposure
    refit=np.zeros_like(loss)
    fissures=np.zeros_like(loss)
    # Different materials meet beside the joinery. Fine runs start at actual left and right drip edges.
    def running(tip,lip,reach,width):
        drop=np.maximum(lip-z,0.)
        path=(x-tip+.52*edge+.008*vertical)/(width+.025*drop)
        return np.exp(-path**2-drop/reach)*smooth((lip+.022-z)/.06)*(.44+.85*grain)
    for pipe in w["pipes"]:
        r=Random(seed(tag,f"pipe/{pipe:.4f}"))
        toe=sat(1.08-np.hypot((x-pipe)/.91,grade/1.164)+rough*.39)
        dirt+=.43*toe+.35*running(pipe+r.uniform(-.13,.13),float(np.interp(pipe,xx,zz)),4.4,.125)
        algae+=.97*toe
        loss+=toe*.34
    for o in sorted(w["windows"],key=lambda item:(item["x"],item["sill"])):
        centre,half,sill,top=o["x"],o["width"]*.5,o["sill"],o["head"]
        key=f'{o["kind"]}/{centre:.4f}/{sill:.4f}'
        distance=np.abs(x-centre)-half
        side=np.maximum(distance,np.maximum(z-top,sill-z))
        dirt+=.196*np.exp(-np.abs(side)/.132)*(.47+grain)
        loss+=.105*np.exp(-np.abs(side-.118)/.17)
        for sign in (-1,1):
            tip=centre+sign*(half+.066)
            rng=Random(seed(tag,key+f"/{sign}"))
            if o["kind"]=="door":
                dirt+=.28*np.exp(-np.abs(x-tip)/.227-grade/.925)
                loss+=.162*np.exp(-np.abs(x-tip)/.22-grade/1.44)
            else:
                reach=rng.uniform(.38,1.26)
                dirt+=rng.uniform(.28,.624)*running(tip,sill,reach,rng.uniform(.043,.078))
                dirt+=.27*running(tip-sign*.092,sill,reach*.62,.023)
                loss+=.135*running(tip,sill,.42,.116)
            # Hairlines follow the lintel corner. Stop them before the next opening.
            if rng.random()<.31:
                t=z-top-.072
                slope=rng.uniform(.185,.812)
                path=x-tip-sign*(slope*t+.074*np.sin(t*7)+.036*np.cos(t*17))+.88*edge
                crack=smooth((.024-np.abs(path))/.022)*smooth(t/.079)*smooth((rng.uniform(.29,.93)-t)/.36)
                fissures=np.maximum(fissures,crack*.704)
        # Old lime patches have a squared trowelled outline and rough, receding corners.
        r=Random(seed(tag,key+"/repairs"))
        if r.random()<.29 or o["kind"]=="door":
            u=centre+r.choice((-1.,1.))*half
            v=sill if o["kind"]!="door" else r.uniform(.49,1.37)
            width=r.uniform(.197,.694)
            depth=r.uniform(.15,.43)
            rect=np.maximum(np.abs(x-u)-width,np.abs(z-v+.091)-depth)
            refit=np.maximum(refit,smooth((edge*1.7-rect)/.034))
    # Leave intact fields between old lime flaking off the face and smoother recent plaster.
    chips=smooth((loss*age-.416)/.163)
    old=sat(.051+.07*patch+.038*bloom+.198*rough+chips*.92)
    old=old*(1-refit)+refit*sat(.674+.163*grit+.081*patch)
    silt=sat(record["wet"]*dirt+fissures)
    salts=tide_edge*sat(.52+.77*rough+.16*chalk)
    moss=sat(.5+.484*algae-.412*salts)
    # RGB carries weather. A controls the lower course and interrupted border.
    channels=np.stack((silt,old,moss,band),axis=-1)
    return np.rint(sat(channels)*255).astype(np.uint8)


def bake(doc,key):
    record=identity(key)
    atlas=np.zeros((1024*SCALE,2048*SCALE,4),np.uint8)
    atlas[:,:,2]=128
    used=set()
    for wall in doc["walls"]:
        i=wall["index"]
        if i in used or not 0<=i<12:raise ValueError("Check chart overlap")
        used.add(i)
        u,v=i%6*340*SCALE,i//6*508*SCALE
        pixels=panel(wall,record)
        h,w=pixels.shape[:2]
        atlas[v:v+h,u:u+w]=pixels
    return atlas,record


def main():
    for mode in MODES[1:]:
        root=independent(BUILD/mode,BUILD.parent)
        root.mkdir(exist_ok=True,parents=True)
        files=[Path(__file__),HERE/"variation.py",HERE/"wall_weather.py"]
        rows={}
        for name,p in PLANS.items():
            doc=read(p)
            key=doc["address"]
            if key!="greybox_01/"+name:raise ValueError(key)
            pixels,option=bake(doc,key+("/second" if mode=="Other" else ""))
            out=root/("T_"+name+".tga")
            Image.fromarray(pixels).save(out)
            with Image.open(out) as im:np.testing.assert_array_equal(pixels,np.array(im))
            files.extend([p,out])
            rows[name]=option
            print(mode,name,option["paint"],option["height"],option["age"],flush=True)
        (root/"bake.json").write_text(json.dumps(dict(rows=rows,files={str(p):digest(p) for p in files}),indent=1))


if __name__=="__main__":main()
