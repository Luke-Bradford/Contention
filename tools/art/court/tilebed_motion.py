"""Compare projected clay in matched Battle captures, including fractional camera displacements."""
from math import sin,cos,tan,radians
import numpy as np
from pantile_kit import CREST,C,S
from pantile_check import pixels,project
from tilebed_project import HERE,WORK,read

VIEWS=read(HERE/"tilebed_views.json")
POSES=tuple(VIEWS)


def shot(state,k):
    return WORK/state/f"{state}_{POSES.index(k)+1:02}_{k}.png"


def camera(state,k):
    return read(WORK/state/(k+".json"))


def bounds(cam):
    # Inner north slope. Omit eaves, verges and ridge, whose individual clay stays in 3D.
    return np.array([project(cam,(221+x,370+s*C,.1+CREST-s*S))
                     for x,s in [(-12,.62),(12,.62),(12,7.48),(-12,7.48)]])


def samples(cam):
    p=bounds(cam)
    x0,y0=np.floor(p.min(axis=0)).astype(int)
    x1,y1=np.ceil(p.max(axis=0)).astype(int)
    if x0<0 or y0<0 or x1>1920 or y1>1080:
        raise ValueError("North slope outside shot")
    x,y=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1))
    edges=np.roll(p,-1,axis=0)-p
    signs=[(x+.5-a)*d-(y+.5-b)*c for (a,b),(c,d) in zip(p,edges)]
    use=np.logical_or(np.max(signs,axis=0)<0,np.min(signs,axis=0)>0)
    if use.sum()<10000:
        raise ValueError("Too little roof")
    return y[use],x[use]


def project_grid(cam):
    """A common grid of physical positions for comparisons after subpixel camera moves."""
    yaw,pitch=[radians(cam[k+"_deg"]) for k in ("yaw","pitch")]
    f=np.array([cos(yaw)*cos(pitch),sin(yaw)*cos(pitch),sin(pitch)])
    r=np.array([-sin(yaw),cos(yaw),0.])
    up=np.cross(f,r)
    x,s=np.meshgrid(np.linspace(-12.,12.,351),np.linspace(.62,7.48,106))
    point=np.stack((221+x,-370-s*C,.1+CREST-s*S),axis=2)
    ray=point-np.asarray(cam["eye_world_cm"])*.01
    scale=960./tan(.5*radians(cam["fov_h_deg"]))/(ray@f)
    return np.stack((959.5+scale*(ray@r),539.5-scale*(ray@up)),axis=2)


def sample(im,cam):
    grid=project_grid(cam)
    j,i=(grid[:,:,k] for k in (0,1))
    y,x=i.astype(int),j.astype(int)
    if x.min()<0 or y.min()<0 or x.max()+1>=im.shape[1] or y.max()+1>=im.shape[0]:
        raise ValueError("Motion samples off screen")
    a,b=(i-y)[:,:,None],(j-x)[:,:,None]
    return ((1-b)*((1-a)*im[y,x]+a*im[y+1,x])+b*((1-a)*im[y,x+1]+a*im[y+1,x+1]))


def delta(a,b):
    change=np.max(np.abs(a.astype(np.float32)-b),axis=-1)
    return dict(samples=change.size,mean=float(change.mean()),p95=float(np.percentile(change,95)),
                over22=int((change>22).sum()))


def summary(state):
    report={}
    for height in (40,90,150):
        view="game"+str(height)
        cam=camera(state,view)
        coords=samples(cam)
        frame=pixels(shot(state,view))
        a=frame[coords]
        b=pixels(shot(state,view+"Return"))[coords]
        report[view]=dict(delta(a,b),rgb=a.mean(axis=0).tolist(),contrast=float(a.mean(axis=1).std()))
        if height==150:
            ref=sample(frame,cam)
            for suffix in ("Drift","Step"):
                key=view+suffix
                report[key]=delta(ref,sample(pixels(shot(state,key)),camera(state,key)))
    return report


if __name__=="__main__":
    import sys
    for test in sys.argv[1:]:
        print(test,summary(test))
