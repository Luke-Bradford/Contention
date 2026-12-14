"""Original fieldstone courses and a lime coping for the four existing farm walls."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from farmwall_project import HERE,BASE,BUILD,MAP,DRESSING,survey,digest

# Each of the four runs gets 84 m along X or Y. Both halves are sampled
# from one continuous field, with a metre of common texture at the join.
WIDTH=4096
HEIGHT=256
PITCH=2.68
BORDER=.52
TOP=1.36


def clamp(x):
    return np.clip(x,0.,1.)


def ramp(x,a,b):
    t=clamp((x-a)/(b-a))
    return t*t*(3.-2.*t)


def noise(x,y,dx,dy,seed):
    x=(x+44)/dx
    y=(y+2)/dy
    i,j=np.floor(x).astype(int),np.floor(y).astype(int)
    a,b=ramp(x-i,0,1),ramp(y-j,0,1)
    values=np.random.default_rng(seed).uniform(-1,1,(int(6/dy)+3,int(89/dx)+3)).astype(np.float32)
    return ((values[j,i]*(1-a)+values[j,i+1]*a)*(1-b)
            +(values[j+1,i]*(1-a)+values[j+1,i+1]*a)*b)


def blocks(side,x,z):
    """Warped, unequal lifts. Irregular split stones sit on smaller levelling stones."""
    def n(dx,dz,key):
        return noise(x,z,dx,dz,key+83*side)
    shear=n(.39,.23,3)
    long=n(1.42,.53,7)
    scale=n(.107,.08,13)
    chip=n(.031,.028,11)
    grit=n(.012,.015,17)
    u=x+.037*shear+.015*scale+.009*chip+.005*grit
    v=z+.044*long+.027*shear+.013*scale+.0065*chip+.0034*grit
    courses=np.array([-.59,-.251,.051,.348,.526,.741,.973,1.168,1.431,1.78,2.22])
    row=np.clip(np.searchsorted(courses,v)-1,0,len(courses)-2)
    dy=np.minimum(v-courses[row],courses[row+1]-v)
    centre=np.zeros_like(v)
    width=np.zeros_like(v)
    blend=np.zeros_like(v)
    age=np.zeros_like(v)
    for j in range(len(courses)-1):
        sel=row==j
        rng=np.random.default_rng(190749+257*side+j)
        spans=rng.triangular(.185,.381,.888,540)
        edge=-44.+np.cumsum(spans)
        index=np.searchsorted(edge,u[sel])
        a,b=edge[index-1],edge[index]
        centre[sel]=u[sel]-(a+b)/2
        width[sel]=(b-a)/2
        blend[sel]=rng.random(540)[index]
        age[sel]=rng.random(540)[index]
    dx=width-abs(centre)
    # Break the rectangular corners. Some larger stones have a shallow second course.
    joint=np.minimum(dx,dy)
    chamfer=np.maximum(0,(.059-.042*age)-np.abs(dx-dy))
    joint-=chamfer*.41
    split=(width>.301)&(age>.712)
    fissure=abs(v-(courses[row]+courses[row+1])*.5+.064*centre+.02*shear)
    joint=np.where(split,np.minimum(joint,fissure),joint)
    seat=ramp(joint,.003,.034+.012*age)
    face=ramp(joint,-.001,.016)
    stone=(.57+.38*age+.089*scale+.109*shear+.052*grit+.047*chip)
    # Recesses, tilted faces, mineral differences and weather underneath the coping.
    height=.016*seat+.009*age*face+.004*shear+.0014*chip+.00084*grit
    tone=.148+.702*stone*face+.082*seat
    warm=.15+.65*blend+.131*chip+.128*long
    patch=n(3.57,.87,28)
    streak=n(.161,1.51,36)
    moisture=clamp(.30+.37*patch+.20*scale+.224*streak+.066*grit+.169*chip+.092*long+
                   .35*ramp(z,.57,-.03)+.14*(1.-seat)+.18*ramp(z,1.,1.17))
    growth=ramp(moisture,.62,1.)
    tone*=.69+.31*ramp(z,-.15,.35)
    tone*=1-.186*ramp(z,1.05,1.185)
    # Cap chart occupies the bottom of the band, with a separate grain and runoff.
    cap=z<-.34
    w=-z-.81
    spacing=x+.031*scale+.015*chip
    break_line=np.abs(np.mod(spacing+.22*long,.897)-.449)
    flaw=1-ramp(break_line,.008,.037)
    cap_tone=.691+.145*patch+.082*shear+.068*chip+.05*grit-.192*flaw-.128*ramp(abs(w),.25,.371)
    cap_wear=ramp(.24+.461*patch+.275*chip+.12*grit+.277*scale+.148*long,.48,.88)
    tone=np.where(cap,cap_tone,tone)
    warm=np.where(cap,.37+.12*long+.081*scale,warm)
    growth=np.where(cap,cap_wear,growth)
    height=np.where(cap,.0018*scale+.00165*chip+.00082*grit-.0065*flaw,height)
    return clamp(np.stack((tone,warm,growth),axis=2)),height


def uv(x,y,z,cap=False):
    """Mirror the material's world-to-wall projection in simulation metres."""
    dx,dy=x-207,y-386
    e=abs(dx)-40
    n=abs(dy)-35
    horizontal=abs(n)<=abs(e)
    along=dx if horizontal else dy
    dist=n if horizontal else e
    side=(int(dy>0) if horizontal else 2+int(dx>0))
    index=2*side+int(along>=0)
    u=(along+(0 if along>=0 else 41.))+BORDER
    top=1.30 if horizontal else 1.304
    sample=-.81+dist*(1+.18*clamp((top-z)/.07)) if cap else z
    return u/(41+2*BORDER),(index+(TOP-sample)/PITCH)/8


def field(side,half):
    w=41.+2*BORDER
    x=w*(np.arange(WIDTH,dtype=np.float32)[None,:]+.5)/WIDTH-BORDER-41*(1-half)
    z=TOP-PITCH*(np.arange(HEIGHT,dtype=np.float32)[:,None]+.5)/HEIGHT
    values,h=blocks(side,x,z)
    gy,gx=np.gradient(h,PITCH/HEIGHT,w/WIDTH)
    normals=np.stack((-.746*gx,-.746*gy,np.ones_like(h)),axis=2)
    normals/=np.linalg.norm(normals,axis=2,keepdims=True)
    return np.rint(values*255).astype(np.uint8),np.rint(127.5*(1+normals)).astype(np.uint8)


def build():
    line=survey()
    BUILD.mkdir(exist_ok=True,parents=True)
    maps=[np.empty((HEIGHT*8,WIDTH,3),np.uint8) for i in range(2)]
    for i in range(8):
        for dest,src in zip(maps,field(i//2,i%2)):
            dest[i*HEIGHT:(i+1)*HEIGHT]=src
    source=[Path(__file__),HERE/"farmwall_project.py",BASE/MAP,BASE/DRESSING,BASE/"data/features.csv"]
    for data,tag in zip(maps,("Stone","Relief")):
        path=BUILD/(tag+".png")
        Image.fromarray(data).save(path,compress_level=3)
        source.append(path)
    record=dict(line=line,extent=[WIDTH,HEIGHT*8],sources={str(p.resolve()):digest(p) for p in source})
    (BUILD/"wall.json").write_text(json.dumps(record,indent=1))
    print("Verified four wall runs",line)


if __name__=="__main__":
    build()
