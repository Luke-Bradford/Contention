"""Bake panel contact, scuffed edges and road dirt onto two sides and the top of the cab."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from enamel_project import BUILD,WORK,digest,read,independent,HERE

W,H=4096,1364
# UVs in the shader refer to the same pixel edges. Projection leaves room for mips.
U=684
V=608
TOP=498
ROWS=(0,1364,2728)


def project(points,index):
    x,y,z=np.moveaxis(points,-1,0)
    u=x*U+W/2
    if index==2:return np.stack((u,H/2-y*TOP,z),axis=-1)
    return np.stack((u,(2.5-z)*V,(-1 if index==0 else 1)*y),axis=-1)


def raster(tris,width=W,height=H):
    """Orthographic nearest depth at pixel centres. Two-sided to retain folded metal."""
    canvas=np.zeros((height,width),np.float32)
    lo=np.maximum(0,np.ceil(tris[:,:,:2].min(1)-.5)).astype(int)
    hi=np.minimum([width,height],np.floor(tris[:,:,:2].max(1)-.5)+1).astype(int)
    for i in np.flatnonzero(((hi>lo).all(axis=1))&(tris[:,:,2].max(1)>0)):
        x0,y0=lo[i]
        x1,y1=hi[i]
        a,b,c=tris[i]
        bx,by,bz=b-a
        cx,cy,cz=c-a
        det=bx*cy-by*cx
        if abs(det)<1e-6:continue
        dx=np.arange(x0,x1,dtype=np.float32)+.5-a[0]
        dy=(np.arange(y0,y1,dtype=np.float32)+.5-a[1])[:,None]
        s=(dx*cy-dy*cx)/det
        t=(dy*bx-dx*by)/det
        z=a[2]+s*bz+t*cz
        inside=(s>=-.00001)&(t>=-.00001)&(s+t<=1.00001)
        dst=canvas[y0:y1,x0:x1]
        np.maximum(dst,z,out=dst,where=inside)
    return canvas


def contact(depth):
    """Depth comparisons on both sides of a ridge cancel on flat sloping paint."""
    inset=np.zeros_like(depth)
    edge=np.zeros_like(depth)
    for r,weight in ((2,.43),(5,.29),(12,.18),(26,.10)):
        padded=np.pad(depth,r,mode="edge")
        for dx,dy in ((r,0),(0,r)):
            h,w=depth.shape
            def neighbour(s):
                x,y=r+s*dx,r+s*dy
                return padded[y:y+h,x:x+w]
            eps=.0014+r*.00135
            a=np.clip((neighbour(1)-depth)/eps,-1,1)
            b=np.clip((neighbour(-1)-depth)/eps,-1,1)
            d=(a+b)*weight
            inset+=np.maximum(0,d)
            if r<12:edge+=np.maximum(0,-d)
    return np.minimum(inset,1),np.minimum(edge,1)


def byte(f):
    return np.rint(np.clip(f,0,1)*255).astype(np.uint8)


def blur(array,radius):
    image=Image.fromarray(byte(array)).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(image,np.float32)/255


def noise(rng,w,h=None):
    values=rng.random((max(2,round(H/(h or w))),max(2,round(W/w))),dtype=np.float32)
    return np.asarray(Image.fromarray(values).resize((W,H),Image.Resampling.BICUBIC))


def strokes(rng,index):
    """Small scrapes on the paint and slung mud beneath the door handles."""
    marks=Image.new("L",(W,H))
    spray=Image.new("L",(W,H))
    scratch,soil=ImageDraw.Draw(marks),ImageDraw.Draw(spray)
    for _ in range(114):
        x,y=rng.uniform(180,W-180),rng.uniform(107,H-228)
        slope=rng.normal(.07,.13)
        length=rng.lognormal(3.65,.79)
        for _ in range(int(rng.integers(1,5))):
            y+=rng.uniform(-6,6)
            u=x+rng.uniform(-18,18)
            v=y
            for _ in range(int(rng.integers(2,8))):
                step=length*.215*rng.random()
                y1=v+slope*step+rng.normal(0,.63)
                scratch.line((u,v,u+step,y1),int(rng.integers(66,249)),1+int(rng.random()<.11))
                u+=step+rng.uniform(0,3)
                v=y1
    if index!=2:
        for axle in (-1.53,1.69):
            # A few large irregular spatters seed clusters of smaller flecks.
            for _ in range(680):
                arm=rng.uniform(.35,2.4)
                x=axle-arm*rng.uniform(.26,1.18)
                z=.72+arm*rng.uniform(.13,.61)-arm*arm*.09+rng.normal(0,.14)
                if z>1.68 or x<-2.86:continue
                u,v=W/2+x*U,(2.5-z)*V
                size=min(rng.lognormal(.86,.84),13)
                for i in range(12):
                    dx,dy=rng.normal(0,4.6*size,2) if i else (0,0)
                    px,py=u+dx,v+dy+dx*.21
                    r=size*rng.uniform(.045,.49) if i else size
                    soil.ellipse((px-r,py-.78*r,px+r,py+.73*r),int(rng.integers(91,255)))
    return (np.asarray(m,np.float32)/255 for m in (marks,spray))

def strip(tris,index):
    rng=np.random.default_rng(319028+index*171)
    depth=raster(project(tris,index))
    recess,lip=contact(depth)
    flake,drops=strokes(rng,index)
    x=(np.arange(W,dtype=np.float32)-W/2+.5)/U
    z=2.5-(np.arange(H,dtype=np.float32)+.5)[:,None]/V
    coarse=noise(rng,126)-.5
    patches=noise(rng,29)-.5
    pebble=noise(rng,5)-.5
    sand=noise(rng,1)-.5
    flow=noise(rng,2.3,89)-.5
    grime=.59*recess+.51*blur(recess,7)+.63*blur(recess,22)
    spills=np.zeros_like(lip)
    if index!=2:
        # Carry a little of each lip's grime down the panel. No light direction baked in.
        for i in range(1,H):
            spills[i]=np.maximum(recess[i],spills[i-1]*(.988+.011*flow[i]))
    trails=(.29*noise(rng,8,174)+.43*flow+.29*pebble)
    grime+=.87*blur(spills,2.3)*trails+.27*trails+.12*coarse+.14*patches+.11*pebble+.10*sand
    rubbed=np.zeros_like(lip)
    if index!=2:
        for handle in (-2.158,-.688):
            rubbed+=np.exp(-((x-handle)/.105)**2-((z-1.54)/.062)**2)
        grime+=.26*rubbed
    damage=lip+.26*blur(lip,2)+.42*rubbed
    chips=damage*np.clip(.62+patches*.81+pebble*1.18+sand*.82,0,1.65)
    chips+=flake*(.53+.76*pebble+.52*sand)
    if index==2:
        dirt=.11+.11*coarse+.18*patches+.12*pebble+.15*sand
    else:
        arch=np.minimum(abs(x+1.53),abs(x-1.69))
        crown=np.exp(-((np.sqrt(arch**2+(z-.523)**2)-.61)/.12)**2)
        high=z-.16*crown-.24*coarse-.16*patches-.078*pebble
        base=np.clip((1.45-high)*1.04,0,1)
        dirt=base*(.78+.59*coarse+.49*patches+.39*pebble+.37*sand+.24*flow)
        dirt+=drops*(.81+.49*pebble)+.32*blur(drops,2.)
    return np.stack([byte(.23+.75*grime),byte(chips),byte(dirt)],axis=-1)


def main():
    files=read(BUILD/"faces.json")
    if any(digest(Path(k))!=v for k,v in files.items()):raise ValueError("Extract faces first")
    faces=np.load(BUILD/"faces.npy",allow_pickle=False)
    faces=faces[faces[:,:,2].mean(1)<2.41]
    atlas=Image.new("RGB",(W,W))
    for i,y in enumerate(ROWS):
        a=strip(faces,i)
        atlas.paste(Image.fromarray(a),(0,y))
        print(i,a.mean((0,1)),flush=True)
    dest=independent(BUILD/"T_Enamel.tga",WORK)
    atlas.save(dest)
    (BUILD/"layers.json").write_text(json.dumps(dict(files=files,source=digest(HERE/"enamel_mask.py"),
                                                     output=digest(dest)),indent=1))


if __name__=="__main__":main()
