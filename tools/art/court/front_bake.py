"""Project the new sills and roofs into the same wall shader used on the tram street."""
import json
import numpy as np
from pathlib import Path
import masonry
from fronts import PLOTS,seed
from front_project import BUILD,read,digest,SCRIPTS

MAPS=("Wear","Relief","Normal")


def exposure(plot,sites,size):
    x=(np.arange(size,dtype=np.float32)[None,:]+.5)*(24/size)-12
    z=(np.arange(size,dtype=np.float32)[:,None]+.5)*(24/size)-.6
    drains=sum(np.exp(-((x-u)/.213)**2) for u in plot.drains)
    area=.73*np.exp(-((z-.29)/.66)**2)+.29*np.exp(-((z-plot.floors[-1]+.17)/.26)**2)
    stain=area+.48*drains*(z<plot.floors[-1])
    for s in sites.values():
        u,v,h=s["centre"]
        if s["face"] not in ("Panel","Print","Books") or v>.75:
            continue
        dist=h-z
        edge=abs(x-u)-s["width"]*.5
        sides=np.exp(-((edge-.04)/.069)**2)
        trace=.17*(edge<.041)+.69*sides
        stain+=trace*np.exp(-np.maximum(0,dist)*2.48)*(dist>0)
    return stain


def chart(p,row,tris,size):
    # Preserve the 24 m chart, including the chimney crown and below-grade ledge.
    depth=masonry.project(tris*(20/24),size)
    assert (depth>-2.9).mean()>.15
    ao,curve=masonry.relief(depth)
    wet=exposure(p,row["sites"],size)
    rng=np.random.default_rng(seed(str(p.id),"front age"))
    def noise(nx,ny):
        a=rng.random((ny+1,nx+1),dtype=np.float32)
        def grid(n):
            q=(np.arange(size,dtype=np.float32)+.5)*n/size
            f=q%1
            return q.astype(int),f*f*(3-2*f)
        i,s=grid(nx)
        j,t=grid(ny)
        band=a[:,i]*(1-s)+a[:,i+1]*s
        return band[j]*(1-t[:,None])+band[j+1]*t[:,None]
    cloud=.49*noise(9,9)+.28*noise(24,29)+.23*noise(72,75)
    vertical=.43*noise(114,10)+.37*noise(371,28)+.2*noise(740,96)
    chips=.51*noise(58,72)+.3*noise(219,217)+.19*noise(807,781)
    sat=lambda v:v.clip(0,1)
    stain=p.age*wet+.51*(1-ao)+.22*sat(.48-curve)
    dirt=sat((.138+stain)*(.94*vertical+.52*cloud+.24*chips)+(vertical-.46)*.322+(cloud-.494)*.64)
    loss=.40*chips+.18*cloud+.18*vertical+.19*dirt+.14*noise(21,23)+.18*(p.age-1)
    render=sat((loss-.661)*36)
    brick=sat((loss-.743)*42)
    hz=-.0086*render-.013*brick+.002*chips
    dy,dx=np.gradient(hz,24/size)
    stack=lambda *channels:np.stack(channels,axis=2)
    normal=stack(-dx,dy,np.ones_like(dx))
    normal=.5+.5*normal/np.linalg.norm(normal,axis=2,keepdims=True)
    return stack(dirt,render,brick),stack(ao,curve,sat((cloud-.21)*1.71)),normal


def bake(size=1024):
    record=read(BUILD/"fronts.json")
    inputs=record["inputs"]
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Re-export "+file)
    atlas=[np.zeros((2*size,2*size,3),np.float32) for _ in MAPS]
    atlas[2][:]=(.5,.5,1.)
    stats={}
    for name,row in record["assets"].items():
        p=PLOTS[row["plot"]["id"]]
        maps=chart(p,row,np.load(BUILD/(name+".npy")),size)
        i=row["cell"]
        t,u=i//2*size,i%2*size
        for a,b in zip(atlas,maps):
            a[t:t+size,u:u+size]=b
        stats[name]=[float(channel.mean()) for channel in np.moveaxis(maps[0],2,0)]
    files=[BUILD/"fronts.json",SCRIPTS/"front_bake.py",SCRIPTS/"masonry.py",SCRIPTS/"wear.py"]
    for key,a in zip(MAPS,atlas):
        dest=BUILD/("T_Front"+key+".tga")
        masonry.write(dest,a)
        files.append(dest)
    inputs.update({str(p):digest(p) for p in files})
    (BUILD/"bake.json").write_text(json.dumps(dict(inputs=inputs,stats=stats),indent=1))
    print(stats)


if __name__=="__main__":
    bake()
