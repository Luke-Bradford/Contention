"""Bake the modelled relief into front charts for the Unreal materials.

The projection is local X/Z. A larger depth is closer to the street. Mesh triangles
come from the evaluated Blender surfaces before mirroring and pivot translation.
"""
import json
from pathlib import Path

import numpy as np

import lane
import variation
import wear
import works

OUT=Path(__file__).resolve().parents[3]/"Saved/Court/Works"


def project(tris,size):
    """Orthographic z buffer. Keep the outermost layer at each covered sample."""
    depth=np.full((size,size),-4,dtype=np.float32)
    xy=(tris[:,:,(0,2)]+np.array([10,.5],dtype=np.float32))*(size/20)-.5
    lo=np.maximum(0,np.ceil(xy.min(axis=1)).astype(int))
    hi=np.minimum(size-1,np.floor(xy.max(axis=1)).astype(int))
    for i in np.flatnonzero((hi>=lo).all(axis=1)):
        (x0,y0),(x1,y1)=lo[i],hi[i]
        (a,b),(c,d),(e,f)=xy[i]
        det=(d-f)*(a-e)+(e-c)*(b-f)
        if abs(det)<1.e-7:
            continue
        x=np.arange(x0,x1+1,dtype=np.float32)[None,:]-e
        y=np.arange(y0,y1+1,dtype=np.float32)[:,None]-f
        u=((d-f)*x+(e-c)*y)/det
        v=((f-b)*x+(a-e)*y)/det
        w=1-u-v
        inside=(u>=-1.e-5)&(v>=-1.e-5)&(w>=-1.e-5)
        h=-(u*tris[i,0,1]+v*tris[i,1,1]+w*tris[i,2,1])
        tile=depth[y0:y1+1,x0:x1+1]
        np.maximum(tile,h,out=tile,where=inside)
    return depth


def relief(depth):
    """Projected occlusion approximation and signed relief at two scales."""
    size=len(depth)
    occ=np.zeros_like(depth)
    curvature=np.zeros_like(depth)
    for distance in (.047,.23):
        k=max(1,round(size*distance/20))
        for axis in (0,1):
            for step in (-k,k):
                sample=np.roll(depth,step,axis)
                delta=(sample-depth)/distance
                occ+=np.clip(delta,0,1)*.125
                curvature+=np.clip(delta,-1,1)*.125
    ao=np.clip(1-.89*occ,.18,1)
    curve=np.clip(.5-curvature,0,1)
    return ao,curve


def signals(size,rng,depth=None,amount=1):
    x=(np.arange(size,dtype=np.float32)[None,:]+.5)*(20/size)-10
    z=(np.arange(size,dtype=np.float32)[:,None]+.5)*(20/size)-.5
    def field(nx,ny):
        grid=rng.random((ny+1,nx+1),dtype=np.float32)
        def gridpos(n):
            a=np.arange(size)*n/size
            f=a%1
            return a.astype(int),np.float32(f*f*(3-2*f))
        i,u=gridpos(nx)
        j,v=gridpos(ny)
        row=grid[:,i]*(1-u)+grid[:,i+1]*u
        return row[j]*(1-v[:,None])+row[j+1]*v[:,None]
    def bell(val):
        return np.exp(-val*val)
    def sat(t):
        return t.clip(0,1)
    cloud=field(14,11)*.43+field(37,34)*.32+field(101,107)*.25
    grit=field(367,374)*.58+field(842,869)*.42
    run=field(361,19)*.56+field(820,39)*.44
    foot=bell((z-.37)*1.16)
    stain=.75*foot+.25*bell((z-13.32)*2)
    if depth is not None:
        ao,curve=relief(depth)
        drain=bell((abs(x)-8.38)/.34)+bell((x-2.735)/.31)
        sill=(1.396-z)%3.22
        drip=np.zeros_like(x)
        for centre,width in lane.BAYS:
            drip+=bell((abs(x-centre)-width*.5)/.117)+.43*bell((x-centre)/(.55*width))
        stain=stain+.77*drain+.733*drip*np.exp(-sill*1.82)*(z<11.14)
        stain+=.97*(1-ao)+sat(.5-curve)*.54
    else:
        ao,curve=np.ones((size,size),np.float32),np.full((size,size),.5,np.float32)
    dirt=sat((.097+amount*stain)*(.72*run+.55*cloud+.44*grit)+(run-.44)*.295+(cloud-.5)*.63)
    # Patches develop around persistent moisture. Fine grain breaks their edges.
    patch=field(17,12)*.59+field(56,41)*.41
    erosion=.46*patch+.21*cloud+.156*grit+.12*run+.195*dirt+.04*sat(curve-.5)
    erosion+=np.clip((amount-1.10)*.67,-.08,.06)
    flake=sat((erosion-.68)*39)
    brick=sat((erosion-.751)*49)
    # Exposed render and undercoat lose separate thicknesses. Generate a
    # tangent-space DirectX normal for that relief on top of the scan.
    surface=-.009*flake-.012*brick+.0017*grit
    dz,dx=np.gradient(surface,20/size)
    normal=np.stack((-dx,dz,np.ones_like(dx)),axis=2)
    normal/=np.sqrt(np.sum(normal*normal,axis=2,keepdims=True))
    colours=np.stack((dirt,flake,brick),axis=2)
    detail=np.stack((ao,curve,sat((cloud-.212)*1.73)),axis=2)
    return colours,detail,.5+.5*normal


def write(path,array):
    # TGA from wear.field uses a bottom-left file origin and top-down input.
    wear.field(path,*np.moveaxis(array[::-1],2,0))


def generate(folder=OUT,size=1024):
    specs=json.loads((folder/"works.json").read_text())["assets"]
    atlas=[np.empty((2*size,2*size,3),np.float32) for i in range(3)]
    for i,(n,*_) in enumerate(works.HOMES):
        name=f"SM_Works{n}"
        special=specs[name]["appearance"]
        sources=[np.load(folder/(name+".npy"))]
        if n==30:
            sources.extend(np.load(folder/f"SM_Flat30_{j}_Whole.npy") for j in works.SITES)
        depth=project(np.concatenate(sources),size)
        assert np.count_nonzero(depth>-2)>.50*size*size
        rng=np.random.default_rng(variation.seed(special["key"],"surface"))
        maps=signals(size,rng,depth,special["wear"])
        print(n,round(float(maps[0][:,:,0].mean()),3),flush=True)
        x,y=i%2*size,i//2*size
        for image,plane in zip(atlas,maps):
            image[y:y+size,x:x+size]=plane
    for name,image in zip(("Wear","Relief","Normal"),atlas):
        write(folder/("T_Works"+name+".tga"),image)
    generic=signals(size,np.random.default_rng(775))
    write(folder/"T_WorksOther.tga",generic[0])
    rng=np.random.default_rng(911)
    y=32*(1-(np.arange(1024,dtype=np.float32)[:,None]+.5)/1024)-16
    verge=np.exp(-((np.abs(y+7.536)-3.923)/.49)**2)
    path=np.exp(-((np.abs(y+7.536)-2.03)/.71)**2)
    variation_field=wear.noise(rng,31,21)*.48+wear.noise(rng,53,42)*.31+wear.noise(rng,253,114)*.21
    wet=(variation_field+.16*verge+.064*path-.594)*7
    wear.field(folder/"T_WorksWet.tga",wet,.49*path+.63*verge,variation_field)


if __name__=="__main__":
    generate()
