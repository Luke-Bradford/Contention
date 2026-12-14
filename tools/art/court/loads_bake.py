"""Transfer dense cloth normals, local occlusion and curvature to the near mesh."""
from pathlib import Path
import json
import numpy as np
from PIL import Image
from loads_cloth import make,NAMES
from loads_project import BUILD,SCRIPTS,digest


def lattice(model):
    return np.asarray(model.points,dtype=np.float32)[model.surface]


def norm(p):
    return p/np.maximum(np.linalg.norm(p,axis=-1,keepdims=True),1.e-6)


def dot(a,b):
    return np.sum(a*b,axis=-1)


def shift(a,y,x):
    return np.roll(a[np.clip(np.arange(len(a))+y,0,len(a)-1)],-x,1)


def frame(p):
    u=norm(shift(p,0,1)-shift(p,0,-1))
    n=norm(np.cross(u,shift(p,1,0)-shift(p,-1,0)))
    return u,n


def grid(p,width,height):
    rows,sides=p.shape[:2]
    x=(np.arange(width)+.5)*sides/width
    y=(np.arange(height)+.5)*(rows-1)/height
    i,j=x.astype(int),y.astype(int)
    dx=(x-i).astype(np.float32)[None,:,None]
    dy=(y-j).astype(np.float32)[:,None,None]
    band=p[:,i]*(1-dx)+p[:,(i+1)%sides]*dx
    return band[j]*(1-dy)+band[j+1]*dy


def transfer(high,low,width=928,height=480):
    hi=lattice(high)
    lo=lattice(low)
    p=grid(hi,width,height)
    normal=norm(grid(frame(hi)[1],width,height))
    u,n=[norm(grid(a,width,height)) for a in frame(lo)]
    v=norm(np.cross(n,u))
    u=norm(np.cross(v,n))
    # Horizon test in eight directions in the dense mesh. Stop at the ends
    # of the shell and continue around the seam on both sides.
    ao=np.zeros((height,width),np.float32)
    edge=ao.copy()
    for dy,dx in [(0,1),(1,0),(-1,0),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)]:
        horizon=np.zeros_like(ao)
        for dist in (3,8,18,34):
            d=norm(shift(p,dy*dist,dx*dist)-p)
            h=dot(normal,d)
            horizon=np.maximum(horizon,h)
            if dist==8:
                edge-=h
        ao+=horizon*horizon
    buf=np.stack((.5+.5*dot(normal,u),.5-.5*dot(normal,v),1-ao*.19,.5+edge*.41),axis=-1)
    assert np.isfinite(buf).all()
    return np.clip(buf,0.,1.)


def bake():
    BUILD.mkdir(exist_ok=True,parents=True)
    files={str(SCRIPTS/name):digest(SCRIPTS/name) for name in (
        "loads_bake.py","loads_cloth.py","kit_cloth.py","pack_choices.py","variation.py")}
    info={}
    for key in NAMES:
        hi,lo=make(key,3),make(key,0)
        values=transfer(hi,lo)
        # Texture origin is top left. UV2 runs up the body in Blender.
        rgba=np.round(values[::-1]*255).astype(np.uint8)
        rgba=np.pad(rgba,((0,0),(64,32),(0,0)),mode="wrap")
        rgba=np.pad(rgba,((16,16),(0,0),(0,0)),mode="edge")
        out=BUILD/(key+".png")
        Image.fromarray(rgba).save(out)
        files[str(out)]=digest(out)
        grid_file=BUILD/(key+"_high.npy")
        np.save(grid_file,lattice(hi),allow_pickle=False)
        files[str(grid_file)]=digest(grid_file)
        info[key]=dict(source=len(hi.faces),target=2*len(lo.surface)*len(lo.surface[0]),
                       deviation=values.std(axis=(0,1)).tolist(),resolution=[1024,512])
        print(key,info[key])
    (BUILD/"bakes.json").write_text(json.dumps(dict(inputs=files,info=info),indent=1))


if __name__=="__main__":
    bake()
