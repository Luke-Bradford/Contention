"""Bake the four elevations of every block into separate quadrants of a material atlas."""
import json
import numpy as np
from pathlib import Path
import masonry
from sky_project import BUILD,read,digest,HERE
from skyline import LOTS,PLINTH
from variation import seed

SPAN=42
MAPS=("Wear","Relief","Normal")


def field(rng,size,nx,ny):
    a=rng.random((ny+1,nx+1),dtype=np.float32)
    def axes(n):
        p=(np.arange(size,dtype=np.float32)+.5)*n/size
        t=p%1
        return p.astype(int),t*t*(3-2*t)
    i,u=axes(nx)
    j,v=axes(ny)
    band=a[:,i]*(1-u)+a[:,i+1]*u
    return band[j]*(1-v[:,None])+band[j+1]*v[:,None]


def rain(p,side,sites,size):
    x=(np.arange(size,dtype=np.float32)+.5)*SPAN/size-SPAN/2
    z=((np.arange(size,dtype=np.float32)+.5)*SPAN/size-.025*SPAN)[:,None]
    wet=np.broadcast_to(.69*np.exp(-((z-.32)/.708)**2),(size,size)).copy()
    for w in p.walls():
        if w.side!=side:
            continue
        ceiling=PLINTH+p.rise*w.stop
        band=(x>=w.a)&(x<=w.b)
        wet+=.48*np.exp(-((z-ceiling+.04)/.54)**2)*band
        if not side%2:
            for pos in (w.a+.163,w.b-.165):
                wet+=.34*np.exp(-((x-pos)/.274)**2)*(z<ceiling)
    for o in sites.values():
        if o["side"]!=side:
            continue
        a,b,h,_=o["rect"]
        left,right=np.searchsorted(x,[a-.5,b+.5])
        dz=h-z
        dx=x[left:right]
        edges=np.exp(-((dx-a+.055)/.105)**2)+np.exp(-((dx-b-.055)/.105)**2)
        wet[:,left:right]+=(.64*edges+.14*((dx>a)&(dx<b)))*np.exp(-np.maximum(dz,0)*1.58)*(dz>0)
    return wet


def chart(p,side,sites,tris,size):
    # masonry.project uses a 20 m view with a half-metre plinth margin.
    depth=masonry.project(tris*(20/SPAN),size)
    ao,curve=masonry.relief(depth)
    rng=np.random.default_rng(seed(p.address,"exposure/"+str(side)))
    def n(x,y):
        return field(rng,size,x,y)
    grime=.48*n(18,14)+.31*n(46,36)+.21*n(181,148)
    vertical=.39*n(132,11)+.39*n(436,25)+.22*n(976,129)
    grit=.43*n(73,64)+.37*n(297,221)+.2*n(921,958)
    wet=rain(p,side,sites,size)
    saturate=lambda t:t.clip(0,1)
    dirt=saturate(.147+(.69*grime+.47*vertical-.572)+(.79*vertical+.27*grit)*wet*p.age+
                  .68*(1-ao)+.28*saturate(.5-curve))
    breakage=.49*grit+.32*grime+.19*n(19,15)+.21*dirt+.036*vertical+.115*(p.age-1)
    patch=saturate((breakage-.745)*25)
    brick=saturate((breakage-.81)*34)*(.88 if p.brick else .22)
    height=.003*grit-.012*patch-.011*brick
    dy,dx=np.gradient(height,SPAN/size)
    pack=lambda *args:np.stack(args,axis=2)
    normal=pack(-dx,dy,np.ones_like(dx))
    normal=.5+.5*normal/np.linalg.norm(normal,axis=2,keepdims=True)
    if (depth>-3).mean()<.035:
        raise ValueError("Projection too small "+str((p.name,side)))
    return pack(dirt,patch,brick),pack(ao,curve,saturate((grime-.237)*1.91)),normal


def bake(size=1024):
    doc=read(BUILD/"plots.json")
    inputs=doc["inputs"]
    for path,sha in inputs.items():
        if digest(Path(path))!=sha:
            raise ValueError("Re-export "+path)
    stats={}
    for p in LOTS:
        name="SM_Yard"+p.name
        row=doc["assets"][name]
        maps=[np.empty((2*size,2*size,3),np.float32) for _ in MAPS]
        stats[name]=[]
        with np.load(BUILD/(name+".npz")) as f:
            for side in range(4):
                layers=chart(p,side,row["sites"],f[str(side)],size)
                i,j=side//2*size,side%2*size
                for layer,out in zip(layers,maps):
                    out[i:i+size,j:j+size]=layer
                stats[name].append([float(x.mean()) for x in np.moveaxis(layers[0],2,0)])
        for k,a in zip(MAPS,maps):
            dest=BUILD/("T_Yard"+p.name+k+".tga")
            masonry.write(dest,a)
            inputs[str(dest)]=digest(dest)
        print("Baked",name,flush=True)
    for f in (BUILD/"plots.json",HERE/"sky_bake.py",HERE/"masonry.py",HERE/"wear.py"):
        inputs[str(f)]=digest(f)
    (BUILD/"bake.json").write_text(json.dumps(dict(inputs=inputs,stats=stats),indent=1))


if __name__=="__main__":
    bake()
