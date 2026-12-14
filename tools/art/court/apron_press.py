"""Bake the wheel paths and surface normals as material data, with no change to sim heights."""
from pathlib import Path
from math import hypot,floor,ceil
import json
import numpy as np
from PIL import Image
from apron_project import BUILD,HERE,digest
from apron_survey import survey,MANIFEST
from apron_routes import paths,curve

M=4096
STEP=80/M
LEFT,TOP=166.,424.
MASKS=("FarmMix","FarmNormal")
# (x, y, east extent, north extent) shallow impressions at the ends of work paths.
HOLLOWS=((241.2,407.43,1.83,.51),(233.16,403.42,.99,.71),(236.98,395.94,.51,1.71),
         (220.72,382.05,.33,1.21),(222.96,385.56,.47,.91),(218.7,392.41,.65,1.21),
         (216.01,394.63,1.32,.58),(230.46,386.11,.96,.41),(237.41,378.09,.79,1.51),
         (212.8,377.6,1.36,.56),(230.02,376.9,1.53,.41),(203.09,374.79,.82,1.21),
         (214.28,386.45,.58,.98),(228.01,389.55,1.22,.42),(196.48,375.33,.95,.55),
         (193.43,400.08,.47,1.07),(173.71,381.8,.53,.8),(231.26,368.55,.51,.84))


def clamp(x):
    return np.clip(x,0,1)


def ramp(x):
    u=clamp(x)
    return u*u*(3-2*u)


def field(x,y,size,n):
    # Shared lattice for all blocks, including their one-sample derivative margins.
    x=(x-LEFT+3)/size
    y=(TOP-y+3)/size
    u,v=x.astype(np.int32),y.astype(np.int32)
    w,h=ramp(x-u.astype(np.float32)),ramp(y-v.astype(np.float32))
    rng=np.random.default_rng(n)
    a=rng.uniform(-1,1,(ceil(87/size)+2,)*2).astype(np.float32)
    return (1-h)*(a[v,u]*(1-w)+a[v,u+1]*w)+h*(a[v+1,u]*(1-w)+a[v+1,u+1]*w)


def rect(x,y,a,b,c,d):
    return np.maximum(np.maximum(a-x,x-c),np.maximum(b-y,y-d))


def line_map(xx,yy,line,radius):
    # Recover both distance across the wheel track and the travelled arc length.
    width,height=xx.size,yy.size
    sq=np.full((height,width),1000,np.float32)
    along=np.zeros_like(sq)
    side=np.zeros_like(sq)
    length=0
    for (a,b),(c,d) in zip(line,line[1:]):
        dx,dy=c-a,d-b
        m=hypot(dx,dy)
        left=max(0,floor((min(a,c)-radius-xx[0,0])/STEP))
        right=min(width,ceil((max(a,c)+radius-xx[0,0])/STEP))
        top=max(0,floor((yy[0,0]-max(b,d)-radius)/STEP))
        bottom=min(height,ceil((yy[0,0]-min(b,d)+radius)/STEP))
        if left<right and top<bottom:
            u,v=xx[:,left:right]-a,yy[top:bottom]-b
            t=np.clip((u*dx+v*dy)/m,0,m)
            dist=(u-dx*t/m)**2+(v-dy*t/m)**2
            region=np.s_[top:bottom,left:right]
            take=dist<sq[region]
            np.copyto(sq[region],dist,where=take)
            np.copyto(along[region],length+t,where=take)
            np.copyto(side[region],np.sign(dx*v-dy*u),where=take)
        length+=m
    return np.sqrt(sq),along,side,length


def press(x,y,routes):
    small=field(x,y,.083,37)
    pebble=field(x,y,.17,19)
    edge=field(x,y,.42,257)
    patch=field(x,y,1.33,196)
    yard=field(x,y,4.53,132)
    broad=field(x,y,10.26,21)
    broken=small*.26+pebble*.32+edge*.56+patch*.73
    shape=broken.shape
    strip,rut,cut,print_dirt,feet=[np.zeros(shape,np.float32) for _ in range(5)]
    for road,line in routes:
        r=3.53 if road.gauge else 1.47
        u,v=zip(*line)
        if max(u)+r<x[0,0] or min(u)-r>x[0,-1] or max(v)+r<y[-1,0] or min(v)-r>y[0,0]:
            continue
        d,l,s,total=line_map(x,y,line,r)
        # Fade where wheel contact ends. Footpaths fill in all the way to thresholds.
        if road.gauge==0:
            np.maximum(feet,road.wear*ramp((road.width+.4+.32*broken-d)/.675),out=feet)
            continue
        fade=ramp((total+.27-l)/.82) if road.kind!="road" else 1.
        bed=ramp((road.gauge+1.65+.558*broken-d)/1.511)
        np.maximum(strip,bed*road.wear,out=strip)
        q=d-road.gauge+(.042*edge+.018*pebble+.009*small)*s
        w=road.width*(1+.167*broken)
        track=ramp((w+.12-abs(q))/.199)*fade
        base=ramp((w+.398+.093*broken-abs(q))/.505)*fade
        np.maximum(rut,road.wear*(.64*track+.36*base),out=rut)
        sharp=track*road.wear*clamp(.88+edge*.289+patch*.241+pebble*.277)
        if road.kind=="lug":
            # The large rear wheels leave opposing oblique blocks 19 times per turn.
            pitch=2*np.pi*.748/19
            gap=abs((total-l-abs(q)*.79+pitch/2)%pitch-pitch/2)
            tread=ramp((.064+.016*small-gap)/.041)
        elif road.kind=="rib":
            tread=ramp((.026-abs((q+.032)%.064-.032))/.018)
        elif road.kind=="towed":
            tread=ramp((.023-abs((q+.037)%.074-.037))/.018)
        else:
            tread=.194*clamp(.45+edge+small)
        lip=ramp((.114-abs(abs(q)-w-.091))/.117)*fade
        relief=sharp*(.013+.015*tread)+base*.006-.007*lip*(.736+.317*pebble)
        cut+=relief*road.wear
        np.maximum(print_dirt,sharp*(.71+.29*tread),out=print_dirt)
    edge_distance=np.minimum.reduce([rect(x,y,*a) for a in
        ((208,364,234,376),(178,362,190,370),(176,394,184,408),(184,400,192,408))])
    threshold=ramp((1.43+.51*broken-edge_distance)/1.27)
    drain=clamp(.23+yard*.22+broad*.23+patch*.097+broken*.07)
    pit=np.zeros(shape,np.float32)
    for a,b,w,h in HOLLOWS:
        if abs(x.mean()-a)<7.7 and abs(y.mean()-b)<7.7:
            basin=((x-a)/w)**2+((y-b)/h)**2
            np.maximum(pit,ramp((2.2-basin+.61*broken+.2*edge)/1.93),out=pit)
    puddles=ramp((pit+rut*.22+.081*broken-.56)/.291)
    use=clamp(.063+.565*strip+.268*feet+.28*threshold+.155*patch+.118*broken+.107*yard)
    # Dark worn lanes and broken gravel at the edges cross each other, never tile together.
    gravel=clamp(.178+.573*use+.143*feet+.301*yard-.209*broad+.288*broken-.536*rut-.329*pit)
    moisture=clamp(drain+.097*strip+.238*rut+.27*pit+.141*threshold+.09*broken)
    damp=.796*moisture*(1-puddles)+puddles
    contact=clamp(.18+.303*use+.303*print_dirt+.144*feet+.164*patch+.155*yard+.053*broken+.132*threshold)
    shape_h=(.0067*small+.0098*pebble+.012*edge+.019*patch)*(1-.57*rut)
    h=(shape_h-np.minimum(.053,cut)-.009*pit)*(1-.92*puddles)
    dy,dx=np.gradient(h,STEP)
    inv=1/np.sqrt(1+dx**2+dy**2)
    nrm=np.stack((.5-.5*dx*inv,.5-.5*dy*inv,.5+.5*inv),axis=-1)
    # Fade into the underlying terrain along the wall and at the planted plot.
    rim=np.minimum(np.minimum(x-168.,244.-x),np.minimum(y-352.,418.-y))
    rim=np.minimum(rim,np.maximum(x-202.,410.-y))
    coverage=ramp((rim+.51*broken)/1.81)
    return np.stack((gravel,damp,contact,coverage),axis=-1),nrm


def bake():
    data=survey()
    BUILD.mkdir(parents=True,exist_ok=True)
    routes=[(r,curve(r.line)) for r in paths(data)]
    normal=np.empty((M,M,3),np.uint8)
    mix=np.empty((M//2,M//2,4),np.uint8)
    for j in range(0,M,512):
        y=TOP-(np.arange(j-1,j+513,dtype=np.float32)[:,None]+.5)*STEP
        for i in range(0,M,512):
            x=LEFT+(np.arange(i-1,i+513,dtype=np.float32)[None,:]+.5)*STEP
            m,n=press(x,y,routes)
            normal[j:j+512,i:i+512]=np.rint(n[1:-1,1:-1]*255)
            block=m[1:-1,1:-1].reshape(256,2,256,2,4).mean(axis=(1,3))
            mix[j//2:j//2+256,i//2:i//2+256]=np.rint(block*255)
        print("Apron row",j,flush=True)
    inputs=[Path(__file__),MANIFEST,HERE/"apron_routes.py",HERE/"apron_survey.py",HERE/"allotment_survey.py",
            HERE/"tractor_kit.py",HERE/"trailer_kit.py"]
    for name,arr in zip(MASKS,(mix,normal)):
        path=BUILD/(name+".png")
        Image.fromarray(arr).save(path,compress_level=2)
        inputs.append(path)
    data.update(inputs={str(p.resolve()):digest(p) for p in inputs},
                damp=float((mix[:,:,1]>219).mean()),normal_size=M)
    (BUILD/"field.json").write_text(json.dumps(data,indent=1))
    print("PASS wear fields",data["damp"])


if __name__=="__main__":
    bake()
