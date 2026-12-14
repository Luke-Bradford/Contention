"""Four hand-shaped, procedurally branched dry fronds. Red is coverage."""
from math import sin,cos,pi
from random import Random
import numpy as np
from PIL import Image,ImageDraw
from variation import seed

def frond(index,size=512):
    rng=Random(seed("copse/frond/"+str(index),"pinnae"))
    r=rng.uniform
    # Work in units of the long axis. The surface is roughly half as wide.
    w=size*3
    img=Image.new("RGB",(w,w),(0,122,65))
    pen=ImageDraw.Draw(img)
    def xy(p):
        return (round((.5+p[0]*1.96)*w),round((.985-p[1]*.965)*w))
    def colour(level,fibre):
        return (255,max(1,min(255,int(level))),fibre)
    def rib(a,b,rad,light,fibre):
        pen.line((xy(a),xy(b)),fill=colour(light,fibre),width=max(2,round(w*rad)),joint="curve")
    def tip(a,angle,length,width,light,dry):
        dx,dy=cos(angle),sin(angle)
        bend=r(-.24,.24)
        def along(t,s):
            k=length*bend*t*t+s*width
            return (a[0]+dx*length*t-dy*k,a[1]+dy*length*t+dx*k)
        # Creased, bluntly toothed leaflets. Near-black places are gaps.
        for sign in (-1,1):
            edge=[along(0,0),along(.16,.76*sign),along(.38,sign),along(.45,.68*sign),
                  along(.6,.87*sign),along(.76,.46*sign),along(.82,.53*sign),
                  along(1,0),along(.6,0),along(.25,0)]
            pen.polygon([xy(p) for p in edge],colour(light*(1+.19*sign),dry))
        rib(a,along(.71,0),.001,light*1.16,158)
    # The central spine must remain within the mesh fold.
    def centre(t):return (.0028*sin(t*19+index)*min(1,t*5),t)
    count=(13,11,15,12)[index]
    for side in (-1,1):
        for j in range(count):
            t=.175+.72*(j+r(-.13,.13)+.21*side)/count
            length=(.198-.142*max(0,(t-.31)/.61)**.82)*r(.83,1.06)
            if rng.random() < (.035,.12,.06,.19)[index]:length*=.31
            reach=length*side
            lift=(.038+.075*t)*r(.72,1.2)
            droop=r(-.042,.018)
            x0,y0=centre(t)
            def line(f):return (x0+reach*f,y0+lift*f+droop*f*f)
            n=max(4,round(length*73))
            phase=r(.25,.62)
            tone=r(105,161)
            for d in (-1,1):
                for i in range(n):
                    f=(i+(phase if d>0 else .22))/n
                    if rng.random() < (.059,.14,.086,.22)[index]:continue
                    a=line(f)
                    along=1-f**1.6
                    angle=r(.66,1.21)*d*along**.32+(.23+.51*t)
                    span=(.010+.038*along)*r(.66,1.18)*min(1,.39+length*4.8)
                    if side<0:angle=pi-angle
                    tip(a,angle,span,r(.0032,.0069)*(.69+.31*along),
                        tone*r(.72,1.26),rng.randint(12,125))
            for i in range(7):
                rib(line(i/7),line((i+1)/7),.005-.00043*i,171-i*4,210)
            tip(line(.87),(.54 if side>0 else pi-.54),.031,.0067,149,112)
    for j in range(7):
        t=.875+j*.016
        for side in (-1,1):
            tip(centre(t),pi/2+side*(.81-.086*j),.048-.004*j,.005,161,143)
    for i in range(44):
        rib(centre(i/44),centre((i+1)/44),.016-i*.00027,138+i,230)
    # Supersampling retains the finer leaf splits at the mip transition.
    a=np.array(img.resize((size,size),Image.Resampling.LANCZOS))
    flecks=np.random.default_rng(seed(str(index),"fleck")).normal(0,10,(size,size))
    a[:,:,1]=np.clip(a[:,:,1]+flecks,0,255)
    return a


def atlas(size=512):
    return np.concatenate([np.concatenate([frond(j,size),frond(j+1,size)],axis=1)
                           for j in (0,2)],axis=0)


if __name__=="__main__":
    from bracken_project import BUILD
    BUILD.mkdir(parents=True,exist_ok=True)
    a=atlas()
    Image.fromarray(a).save(BUILD/"Fronds.png")
    print(a.shape,round(float((a[:,:,0]>76).mean()),3))
