"""Original botanical coverage data and wear below measured furniture for two private plots."""
import json
from math import sin,cos,pi
from random import Random

import numpy as np
from PIL import Image,ImageDraw
from home_plan import Plan,KEYS,CHART
from home_mesh import Mesh
from home_roofs import roof,shell,barn_yard
from verge_project import BUILD,digest

# SW corner and side length in map metres. One texture sample per grass vertex.
X,Y,WIDTH=429,475,160
SIZE=2048


class Contacts(Mesh):
    def __init__(self,plan):
        super().__init__(plan)
        self.feet={}

    def face(self,ids,mat,tint):
        for k in ids:
            x,y,z=self.points[k]
            if z<=.35 and self.tag.split("/")[1] in (
                    "seat","porch","drain","fuel","trestle","gate-stop","door","big_door"):
                self.feet.setdefault(self.tag,[]).append((x+self.plan.centre[0],y+self.plan.centre[1]))
        super().face(ids,mat,tint)


def contacts():
    boxes={}
    for key in KEYS:
        m=Contacts(Plan(key))
        for side in CHART:
            shell(m,side)
        if m.plan.barn:
            barn_yard(m)
        roof(m)
        for name,pts in m.feet.items():
            boxes[key+"/"+name]=[np.min(pts,axis=0).tolist(),np.max(pts,axis=0).tolist()]
    return boxes


def trampling(boxes):
    # Shorten blades beneath feet, then blend through a broken perimeter into undisturbed grass.
    axis=(np.arange(SIZE,dtype=np.float32)+.5)*WIDTH/SIZE
    x,y=axis[None,:]+X,axis[:,None]+Y
    wear=np.zeros((SIZE,SIZE),np.float32)
    def add(x0,y0,x1,y1,edge,strength=1.):
        d=np.hypot(np.maximum(np.maximum(x0-x,x-x1),0),np.maximum(np.maximum(y0-y,y-y1),0))
        np.maximum(wear,np.clip(1-(d-.145)/edge,0,1)*strength,out=wear)
    for key,((x0,y0),(x1,y1)) in boxes.items():
        add(x0,y0,x1,y1,.28)
        if key.endswith("seat"):
            add(x0,y1,x1,y1+.47,.48,.77)
        if key.endswith("porch"):
            add(x1,y0+.5,x1+1.4,y1-.44,.71,.65)
        if "/big_door/" in key:
            add(x0-2.4,y0+.19,x0,y1-.19,.85,.84)
    jitter=np.sin(x*5+y*3)*np.cos(y*14-x*2)*.132+np.sin(x*28-y*13)*.073
    return np.rint(255*np.clip(wear+wear*(1-wear)*jitter*4,0,1)).astype(np.uint8)


def spray(kind,n=1024):
    # R = projected coverage, G = folded leaf light, B = fraction of leaf tissue.
    # Four patterns. Late ivy, curling autumn oak, holly and naked thorn.
    rng=Random(83662+kind)
    r=rng.uniform
    mask=Image.new("RGB",(n,n),(0,85,0))
    draw=ImageDraw.Draw(mask)
    def at(a,t,h):
        return a[0]+t*sin(h),a[1]-t*cos(h)
    def face(poly,col):
        draw.polygon([(round(x*n),round(y*n)) for x,y in poly],fill=col)
    def line(a,b,w,col):
        draw.line([(round(x*n),round(y*n)) for x,y in (a,b)],fill=col,width=max(1,round(n*w)))
    def leaf(a,h):
        size=r(.019,.061)*(1.03,.94,1.11,.57)[kind]
        wide=size*r(.18,.46)
        k=r(-.29,.29)
        light=r(91,205)
        end=at(a,size,h+k)
        shade=r(.61,.93)
        for sign in (-1,1):
            edge=[a]
            for t in (.15,.27,.41,.54,.69,.79,.89):
                scallop=1 if kind==0 else (1.18 if len(edge)%2 else .72)
                edge.append(at(at(a,t*size,h+k*t),sign*wide*sin(pi*t)**.68*scallop,h+pi/2))
            edge.append(end)
            face(edge,(255,round(light*(shade if sign<0 else 1.1)),255))
        if size>.044:
            line(a,at(a,size*.76,h+k),.0013,(255,round(light*1.18),230))
    def twig(a,ang,length,width,depth):
        points=[a]
        steps=9 if depth else 5
        for i in range(steps):
            ang+=r(-.22,.22)
            b=at(a,length/steps,ang)
            if min(b[0],b[1],1-b[0],1-b[1])<.095:
                break
            line(a,b,width*(1-i/(steps+1)),(255,rng.randint(72,159),0))
            points.append(b)
            a=b
        for i,p in enumerate(points[1:],1):
            side=(-1)**i
            if depth and (depth==2 or rng.random()<.72):
                twig(p,ang+side*r(.35,1.21),length*r(.23,.49),width*.54,depth-1)
            if depth==0 and rng.random()<(.32,.21,.51,.029)[kind]:
                leaf(p,ang+side*r(.39,1.46))
        if depth==0 and kind!=3 and rng.random()<.72:
            leaf(a,ang)
    for i,h in enumerate((-.48,.43,-.19,.14)):
        # Each spray grows from a common stem at the bottom centre of its card.
        root=(.5,.984)
        start=at(root,.15,h*.39)
        line(root,start,.012,(255,114,0))
        twig(start,h+r(-.15,.15),(.44,.53,.69,.714)[i],.009,2)
    return np.asarray(mask)


def main():
    boxes=contacts()
    wear=trampling(boxes)
    cuts=[spray(i) for i in range(4)]
    atlas=np.concatenate([np.concatenate(cuts[i:i+2],axis=1) for i in (0,2)])
    layers={"WinterSprays":atlas,"Footfall":np.repeat(wear[:,:,None],3,axis=2)}
    hashes={}
    for name,data in layers.items():
        path=BUILD/(name+".png")
        Image.fromarray(data).save(path)
        hashes[path.name]=digest(path)
    coverage=[round(float(np.mean(a[:,:,0]>0)),4) for a in cuts]
    meta=dict(files=hashes,origin=[X,Y],width=WIDTH,boxes=boxes,coverage=coverage)
    (BUILD/"verge_masks.json").write_text(json.dumps(meta,indent=1))
    print("Leaf and twig coverage",coverage,"contacts",len(boxes),"full wear",int((wear==255).sum()))


if __name__=="__main__":
    main()
