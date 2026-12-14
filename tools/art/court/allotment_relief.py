"""Procedural high resolution leaf surface and its game material maps, baked in Blender."""
import numpy as np


def relief(n):
    # Data in UV space, root at the bottom of the PNG, tip at the top.
    t,x=np.mgrid[0:n,0:n].astype(np.float64)
    t=(t+.5)/n
    x=(x+.5)*2/n-1
    wave=np.sin
    def noise(k,a,b):
        return np.sin(k*x+a*t+.74*wave(b*t+2*x))
    margin=.065+.93*(1-(2*t-1)**2)**.61*(.76+.42*t)
    margin+=.033*noise(21,51,41)+.022*noise(8,137,21)+.012*noise(53,304,38)
    x+=.024*wave(t*11)+.01*noise(3,21,23)
    u=abs(x)
    # Midrib and the asymmetrical branching veins. Cells between the veins pucker.
    weight=np.maximum(.01,.054-.043*t)
    mid=np.exp(-(x/weight)**2)
    row=7.28*(t-.254*u-.119*u*u)+.24*np.sign(x)+.071*noise(10,25,8)
    scale=(1-.58*np.clip(u,0,1))
    large=np.exp(-(wave(row*np.pi)/(.13*scale))**2)
    trace=15*u+row+wave(row*7)*.166+.37*noise(6,33,22)
    small=np.exp(-(wave(np.pi*trace)/.21)**2)
    line=large*.50+mid*.96+small*.154
    cells=wave(np.pi*row)**2*wave(np.pi*trace)**2
    folds=noise(65,135,73)*noise(108,71,53)
    age=.62*noise(31,32,23)+.39*noise(17,82,34)+.28*folds
    height=.59*mid+.224*large+.074*small+.171*cells+.062*folds+.083*age
    dt,du=np.gradient(height*n/512)
    dx=-du*1.76
    dy=dt*1.18
    normal=np.stack([dx,dy,np.ones_like(dx)],axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    occlusion=np.clip(.83+.12*height-.19*large-.055*cells+.072*age,.51,1.)
    colour=np.clip((.466+.056*age+.07*height+.11*t+.373*line),.1,.99)
    # Sparse chewing near the outside edge. Do not expose the root.
    bites=((u>.47)&(age>1.02)&(t>.23))
    silhouette=((u<margin)&~bites).astype(float)
    return {"Veins":np.stack([colour,silhouette,occlusion],axis=2),
            "Curl":normal*.5+.5}


def bake(directory):
    import bpy
    result=[]
    for name,rgb in relief(512).items():
        image=bpy.data.images.new("Savoy "+name,width=512,height=512,alpha=False,is_data=True)
        rgba=np.concatenate([rgb,np.ones((512,512,1))],axis=2)
        image.pixels.foreach_set(rgba.astype(np.float32).ravel())
        path=directory/(name+".png")
        image.filepath_raw=str(path)
        image.file_format="PNG"
        image.save()
        result.append(path)
    return result
