"""Bake exterior weather fields from the actual wall planes, without interior UV occlusion."""
import json
from pathlib import Path
from random import Random
import time

import numpy as np
from PIL import Image

from field_snapshot import FIELD,digest
from variation import seed

BUILD=FIELD/"Build"
PROFILES={
    "Loft":dict(age=.62,wet=.69,chips=.53,band=.113),
    "Granary":dict(age=1.14,wet=1.13,chips=1.08,band=0.),
}
# Both alternatives are for the same existing address. A real map can supply other
# persistent addresses without changing the underlying drainage or camera.
ADDRESS="greybox_01/village_house_1"
CHANNELS=("Rain","Coat")
SCALE=2


def sat(x):
    return np.clip(x,0,1)


def smooth(x):
    t=sat(x)
    return t*t*(3-2*t)


def field(x,z,dx,dz,identity):
    """Smooth scalar noise at a specified physical size. Input arrays are row and column."""
    def axis(coords,period):
        v=coords/period
        i=np.floor(v).astype(np.int32)
        return i-i.min(),smooth(v-i.astype(np.float32))
    i,u=axis(x,dx)
    j,v=axis(z,dz)
    rng=np.random.default_rng(identity)
    grid=rng.uniform(-1,1,size=(int(j.max())+2,int(i.max())+2)).astype(np.float32)
    low=(1-u)*grid[j,i]+u*grid[j,i+1]
    hi=(1-u)*grid[j+1,i]+u*grid[j+1,i+1]
    return (1-v)*low+v*hi


def coords(w,scale):
    # Charts occupy only the first two rows of the 6 x 4 Run 20 atlas.
    # Retain all eight guard texels on each side for filtering.
    x=((np.arange(340*scale,dtype=np.float32)[None,:]+.5)/scale-8)/324*w["span"]
    z=(1-((np.arange(508*scale,dtype=np.float32)[:,None]+.5)/scale-8)/492)*w["height"]
    return x,z


def panel(w,key,address=ADDRESS,scale=SCALE):
    profile=PROFILES[key]
    age,wet=profile["age"],profile["wet"]
    name=f"{address}/{key}/{w['index']}"
    x,z=coords(w,scale)
    def n(tag,dx,dz):
        return field(x,z,dx,dz,seed(name,tag))
    grain=n("grit",.026,.019)
    chalk=n("lime",.069,.05)
    pores=n("flaking",.133,.116)
    spots=n("blotches",.39,.29)
    tone=n("plaster",1.41,1.18)
    bleed=n("paths",.072,.88)
    fine=n("thin",.027,.34)
    chip=.26*grain+.32*chalk+.47*pores+.56*spots
    jagged=chip+.22*tone
    strand=sat(.51+.25*bleed+.21*fine+.15*grain)
    # Height above the soil in metres. The plinth starts collecting mud before the wall does.
    shade=.5+.5*w["normal"][1]
    grade=np.maximum(z,0.)
    tide=.24+.12*shade+.09*tone+.14*jagged
    damp=smooth((tide+.42-z)/.47)
    spray=np.exp(-grade/.19)*sat(.82+.35*grain+.32*pores)
    water=wet*((.48+.21*shade)*damp+.55*spray)
    algae=wet*(.17+.65*shade)*damp*sat(.55+chip)
    salt=wet*smooth(1-np.abs(z-tide-.19)/.17)*sat(.31-.58*chip)
    old=age*(.12+.068*spots+.085*tone+.052*pores+.036*grain)
    binder=.18+.17*spots+.12*pores+.21*tone+.056*chalk
    loss=-np.ones_like(jagged)
    trim=np.zeros_like(jagged)
    # The actual pitched profile also covers the gable ends. Roof lips shadow a narrow
    # band, with isolated leaking joints instead of continuous stripes to the ground.
    xx,zz=zip(*w["top"])
    top=np.interp(x,xx,zz).astype(np.float32)
    below=np.maximum(0,top-z)
    water+=age*np.exp(-below/.23)*sat(.32+.15*spots+.16*strand)
    outer=np.minimum(x,w["span"]-x)
    water+=age*.14*np.exp(-np.abs(outer)/.13)*(.65+.33*strand)
    if profile["band"]:
        trim=np.maximum(trim,smooth((.21-outer)/.025))
        trim=np.maximum(trim,smooth((.196-below)/.026))
        trim=np.maximum(trim,smooth((.043-np.abs(below-.261))/.018))
    def drip(anchor,level,reach,width,strength):
        # Only in a neighbourhood of the outlet. Small deviations follow the render,
        # but distance from the starting point increases monotonically down the wall.
        section=slice(*np.searchsorted(x.ravel(),[anchor-5*width-.09,anchor+5*width+.09]))
        d=np.maximum(level-z,0)
        sway=(.014*pores[:,section]+.024*spots[:,section])*sat(d/.5)
        dx=x[:,section]-anchor+sway
        radius=width*(.62+.55*sat(d/.8))+.01
        tail=np.exp(-d/reach)*smooth((level-z+.027)/.058)
        water[:,section]+=strength*tail*np.exp(-(dx/radius)**2)*(.42+.87*strand[:,section])
    rng=Random(seed(name,"eaves"))
    for _ in range(round(w["span"]*.42)):
        s=rng.uniform(.14,w["span"]-.14)
        drip(s,np.interp(s,xx,zz)-.036,rng.uniform(.19,.84),rng.uniform(.026,.095),age*rng.uniform(.12,.36))
    for s in w["pipes"]:
        side=1 if rng.random()<.5 else -1
        h=np.interp(s,xx,zz)
        drip(s+.063*side,h-.13,.97,.13,wet*.55)
        drip(s-.041*side,h*.73,1.2,.046,wet*.52)
        # Leaks pool underneath the pipe foot and diffuse laterally through masonry.
        patch=np.exp(-((x-s)/.56)**2-(grade/.98)**2)
        water+=wet*patch*(.22+.88*sat(.55+.42*jagged))
        algae+=wet*patch*sat(.55+.53*chip)
        loss=np.maximum(loss,.79-np.abs((x-s)/.91)**1.3-np.abs((z-.37)/.68)**1.4)
    for o in w["windows"]:
        centre=o["x"]
        half=o["width"]*.5
        sill=o["sill"]
        # Each outlet keeps its own random stream when another opening changes.
        rng=Random(seed(name,f"opening/{centre:.4f}/{sill:.4f}"))
        delta=np.abs(x-centre)-half
        edge=np.maximum(delta,np.maximum(z-o["head"],sill-z))
        if profile["band"]:
            trim=np.maximum(trim,smooth((profile["band"]-edge)/.021))
        water+=.092*age*np.exp(-np.maximum(edge,0)/.077)*sat(.63+.45*strand)
        if o["kind"]=="door":
            water+=wet*.39*np.exp(-np.abs(delta)/.18-grade/.64)
            continue
        # Short, irregular traces at the drip ends, with a much weaker sill underside.
        water+=age*.18*sat(.46+.76*strand)*np.exp(-np.abs(sill-.047-z)/.065)*smooth((.129-delta)/.074)
        for sign in (-1,1):
            tip=centre+sign*(half+.057)
            drip(tip,sill-.026,rng.uniform(.24,.74),rng.uniform(.037,.097),rng.uniform(.34,.7)*wet)
            if rng.random()<.62:
                drip(tip-sign*.074,sill-.08,rng.uniform(.32,.76),.017,wet*.22)
            if rng.random()<(.39 if key=="Granary" else .17):
                loss=np.maximum(loss,.52-((x-tip)/.215)**2-((z-sill+.13)/.255)**2)
    # The older house has breaks around the foot of the wall and local repair seams.
    # Sharp grain and worn borders allow bare scratch coat to surround core brick.
    rng=Random(seed(name,"foundation"))
    for _ in range(round(w["span"]*(.35 if key=="Granary" else .17))):
        s=rng.uniform(.2,w["span"]-.2)
        height=rng.uniform(.29,.93)
        rx,rz=rng.uniform(.39,.97),rng.uniform(.18,.56)
        patch=rng.uniform(.46,.90)-np.abs((x-s)/rx)**1.6-np.abs((z-height)/rz)**1.36
        loss=np.maximum(loss,patch)
    loss=np.maximum(loss,.16-(z-.35-jagged*.085)**2/.027)
    loss=(loss+.84*chip+.15*grain+.17*water)*profile["chips"]
    flakes=smooth((loss-.39)/.42)
    exposed=smooth((loss-.86)/.24)
    # Repair bays stop at trowelled edges around a cluster of failed plaster.
    rng=Random(seed(name,"repair"))
    for _ in range(1 if w["span"]<10 else 2):
        s=rng.uniform(.5,w["span"]-.5)
        panel_edge=np.maximum(np.abs(x-s)-rng.uniform(.47,1.28),np.abs(z-rng.uniform(.75,1.48))-.62)
        repaired=smooth((.037-.112*chip-panel_edge)/.082)
        binder+=repaired*rng.uniform(.14,.34)
        flakes*=1-.65*repaired
        exposed*=1-.88*repaired
    rain=np.stack((1-np.exp(-np.maximum(0,water+old)),algae,trim),axis=-1)
    coat=np.stack((binder+salt,flakes,exposed),axis=-1)
    return tuple(np.rint(sat(f)*255).astype(np.uint8) for f in (rain,coat))


def bake(doc,key,address=ADDRESS):
    arrays=[np.zeros((1024*SCALE,2048*SCALE,3),np.uint8) for _ in CHANNELS]
    seen=set()
    for w in doc["walls"]:
        i=w["index"]
        if i in seen or not 0<=i<12:
            raise ValueError("Overlapping or invalid chart")
        seen.add(i)
        y,x=(i//6)*508,(i%6)*340
        expected=np.array([[x+8,y+8],[x+332,y+500]])/2048
        np.testing.assert_allclose(w["uv"],expected,atol=1e-6)
        for a,layer in zip(arrays,panel(w,key,address)):
            a[y*SCALE:(y+508)*SCALE,x*SCALE:(x+340)*SCALE]=layer
    return arrays


def main():
    src=BUILD/"walls.json"
    survey=json.loads(src.read_bytes())
    report=dict(survey=digest(src),address=ADDRESS,source=survey["source"],masks={})
    for key in PROFILES:
        t=time.time()
        layers=bake(survey,key)
        for channel,a in zip(CHANNELS,layers):
            path=BUILD/(channel+key+".png")
            Image.fromarray(a).save(path,compress_level=2)
            report["masks"][path.name]=digest(path)
        print(key,"baked in",round(time.time()-t,2),"s",flush=True)
    (BUILD/"weather.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":
    main()
