"""Bake two authored road stretches in metres. Every scatter stream belongs to its location."""
from pathlib import Path
import hashlib,json,math
from random import Random
import numpy as np
from PIL import Image,ImageDraw
from variation import seed

ROOT=Path(__file__).resolve().parents[3]/"Saved/Court/Field/Crossing"
BITMAP=ROOT/"T_Crossing.tga"
# South, north. One atlas per pair of 12 x 48 m sites.
CENTRES=(60,875)
PATCHES={
    60:[(-1.22,-8.85,2.54,4.85,-.05),(.32,-3.65,1.07,2.66,.11),
        (1.6,-.47,2.05,1.48,-.055),(-2.14,5.4,1.22,9.5,.025),(1.27,13.1,2.77,3.3,.02)],
    875:[(1.72,-12.4,1.17,3.5,.05),(-1.48,-6.8,.84,2.3,-.13),(-.81,1.9,.65,6.3,.07),
         (.57,7.33,3.1,.67,-.033),(1.84,10.58,.86,1.57,.17),(-1.84,16.1,2,1.86,-.09)]
}


def clamp(x):
    return np.clip(x,0.,1.)


def cracks(key,w,h):
    # Displaced midpoints and occasional forks keep long fractures continuous.
    rng=Random(seed(key,"fissures"))
    canvas=Image.new("L",(w,h))
    draw=ImageDraw.Draw(canvas)
    def strand(start,end,scale,ink,width):
        pts=[start,end]
        for step in range(7):
            refined=[start]
            for a,b in zip(pts,pts[1:]):
                refined.append(tuple((i+j)*.5+scale*rng.uniform(-1,1) for i,j in zip(a,b)))
                refined.append(b)
            pts=refined
            scale*=.545
        draw.line([(round((x+6)*w/12),round((y+24)*h/48)) for x,y in pts],fill=ink,width=width,joint="curve")
        return pts
    for i in range(28):
        y=rng.uniform(-21,21)
        x=rng.choice((-1,1))*rng.uniform(.45,3.05)
        end=(x+rng.uniform(-1.1,1.1),y+rng.uniform(.7,5.3)) if i%4 else (-x,y+rng.uniform(-.55,.55))
        width=round(max(1,w*rng.uniform(.012,.047)/12))
        pts=strand((x,y),end,.24,rng.randint(148,245),width)
        for k in range(rng.randint(1,6)):
            a,b=rng.choice(pts)
            strand((a,b),(a+rng.uniform(-.8,.8),b+rng.uniform(-.8,.8)),.11,129,1)
    return np.asarray(canvas,dtype=np.float32)/255.


def panel(site,w=1024):
    h=w*4
    key=f"greybox_01/main_road/{site}"
    def noise(label,a,b=None):
        rng=np.random.default_rng(seed(key,label))
        grain=rng.random((round(48/(b or a))+1,round(12/a)+1),dtype=np.float32)
        return np.asarray(Image.fromarray(grain).resize((w,h),Image.Resampling.BICUBIC))-.5
    x=(np.arange(w,dtype=np.float32)[None,:]+.5)*12/w-6
    y=(np.arange(h,dtype=np.float32)[:,None]+.5)*48/h-24
    fine=noise("chips",.018)
    wear=noise("erosion",.091)
    haze=noise("binder",.53)
    age=noise("milling",1.97,5.74)
    warp=noise("edge break",.24,.64)
    wet=noise("drying",.64,2.15)
    variation=.31*warp+.17*wear+.12*fine+.31*haze+.39*age
    edge=np.abs(x)-3.04+variation*(1.3 if site==875 else .76)
    grit=clamp(.42+edge*2.5+fine*.67)
    # The two wheel paths in each direction drift gently along the length of the road.
    offset=.043*np.sin(y*1.06)+.099*np.sin(y*.49+site)
    groove=np.abs(np.abs(np.abs(x+offset)-1.44)-.78)
    polish=clamp(1.06-groove*2.16+.31*wet+.16*wear)
    light=.063+.015*haze+.014*age+.017*fine-.017*polish
    rough=.76-.118*polish+.085*haze
    scar=cracks(key,w,h)
    light*=1.-.81*scar
    rough-=.19*scar
    laid=np.zeros_like(grit)
    for i,(u,v,s,t,skew) in enumerate(PATCHES[site]):
        # Local evaluation avoids drawing and sampling a full atlas for each patch.
        span=slice(max(0,int((v+23-t*.5)*h/48)),min(h,int((v+25+t*.5)*h/48)))
        dx=abs(x-u+(y[span]-v)*skew)-s/2
        dy=abs(y[span]-v-(x-u)*skew)-t/2
        dist=np.maximum(np.maximum(dx,dy),(dx+dy+min(.26,.24*min(s,t)))*.707)
        dist+=.13*warp[span]+.067*wear[span]+.022*fine[span]+.1*age[span]
        seal=clamp(1.-np.abs(dist)*18.)
        fill=clamp(.5-dist*36)
        laid[span]=np.maximum(laid[span],fill)
        dark=(.026+.006*(i%3))*(1.+.29*haze[span]+.36*fine[span])
        light[span]=(light[span]*(1.-fill)+dark*fill)*(1.-seal*.58)
        rough[span]=np.clip(rough[span]-.025*fill-.065*seal,.59,.94)
    # Old centre paint wears through first where a patch crosses the joint.
    dash=clamp((1.37-abs((y+site+3.61)%8.62-4.31)+.27*wear)*23)
    paint=clamp((.054-abs(x+.017*wear+.023*fine))*54)*dash
    paint*=clamp(.42+1.4*fine+1.72*wear+.93*haze)*(1.-laid)*(1.-scar)
    light+=.219*paint
    # Exposed pale stone, then earth along a disintegrating edge.
    soil=clamp(.42+1.5*(edge-.32)+.51*wear)
    light=light*(1.-grit)+grit*(.112+.071*wear+.15*fine+.051*haze)
    rough=rough*(1.-grit)+grit*.89
    damp=clamp((.26-abs(edge+.32))*2.1+wet*1.1-.25+.13*wear)
    light*=1.-.38*damp
    rough-=.39*damp
    alpha=clamp((.98-edge+.28*wear+.22*fine)*2.08)*clamp((23.-abs(y))*.18)
    return np.rint(255*clamp(np.stack((np.sqrt(np.maximum(.006,light)/.4),rough,grit*.6+soil*.4,alpha),axis=2))).astype("uint8")


def main():
    pixels=np.concatenate([panel(y) for y in CENTRES],axis=1)
    if pixels.shape!=(4096,2048,4):raise ValueError("Atlas layout")
    ROOT.mkdir(exist_ok=True,parents=True)
    Image.fromarray(pixels).save(BITMAP)
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    entry=dict(bake=sha(Path(__file__)),mask=sha(BITMAP),seed=sha(Path(__file__).with_name("variation.py")))
    (ROOT/"road.json").write_text(json.dumps(entry,indent=1))
    print(BITMAP,entry["mask"])


if __name__=="__main__":main()
