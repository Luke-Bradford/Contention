"""Procedural pine spray material. Needle coverage, light and tissue on four separate branches."""
from math import sin,cos
from random import Random
import json
import numpy as np
from PIL import Image,ImageDraw
from grove_project import BUILD,digest


def needles(index,res=1024):
    if index not in range(4):
        raise ValueError(index)
    rng=Random(12845+8131*index)
    r=rng.uniform
    # Keep a neutral light value outside the twig for lower resolution mips.
    image=Image.new("RGB",(res,res),(0,112,191))
    draw=ImageDraw.Draw(image)

    def to(p):
        return (round(p[0]*res),round(p[1]*res))

    def step(p,h,d):
        return p[0]+d*sin(h),p[1]-d*cos(h)

    def stem(a,b,width,light):
        draw.line([to(a),to(b)],(255,round(light),0),max(1,round(width*res)))

    def needle(p,h,lg,light):
        k=r(-.26,.24)
        a=step(p,h-.07,.37*lg)
        b=step(a,h+k,.63*lg)
        t=r(.00069,.00189)
        color=(255,round(min(254,light*r(.76,1.25))),rng.randint(213,255))
        draw.polygon([to(p),to(step(a,h+1.571,t)),to(b),to(step(a,h-1.571,t))],color)

    def shoot(p,h,length,warm):
        end=step(p,h,length)
        if min(end[0],end[1],1-end[0],1-end[1])<.073:
            return
        stem(p,end,.0062,142)
        for i in range(28):
            t=(i+r(-.28,.28))/28
            a=step(p,h,length*(.08+.92*t))
            side=(-1)**i
            axis=h+side*r(.42,1.89)*(1-.41*t)
            lg=r(.016,.051)*(.81+.34*sin(t*3.14))
            light=r(105,167)*(.78+.42*t)*warm
            needle(a,axis,lg,light)
            needle(a,axis+side*r(.1,.32),lg*r(.76,1.07),light*.91)
        bud=step(end,h,.009)
        stem(end,bud,.0032,191)

    def branch(p,h,length,density):
        # A fork fans out into short stems. Needles cluster toward last year's tips.
        for i in range(density):
            h+=r(-.216,.16)
            b=step(p,h,length/density)
            if min(*b,1-b[0],1-b[1])<.104:
                break
            stem(p,b,.0105*(1-.64*i/density),r(83,135))
            p=b
            if i>=1:
                side=(-1)**i
                axis=h+side*r(.52,1.31)
                c=step(p,axis,r(.022,.069))
                stem(p,c,.0059,94)
                for turn in (-.51,.44):
                    shoot(c,axis+turn+r(-.18,.18),r(.052,.144),r(.81,1.16))
                if rng.random()<.52:
                    shoot(p,h-side*r(.18,.91),r(.075,.146),.93)
        for turn in (-.53,.03,.621):
            shoot(p,h+turn,r(.065,.145),1.13)

    p=(.5,.987)
    n=(9,8,9,7)[index]
    for i in range(n):
        h=sin(i*.53+index)*.134
        b=step(p,h,.769/n)
        stem(p,b,.014-.009*i/n,94+i*5)
        p=b
        if i:
            sign=(-1)**(i+index)
            axis=sign*r(.72,1.49)
            branch(p,axis,r(.23,.361)*(1-.55*(i/n)**2),rng.randint(5,8))
    branch(p,.013,.107,5)
    return np.array(image)


def main():
    charts=[needles(i) for i in range(4)]
    data=np.concatenate([np.concatenate(charts[i:i+2],axis=1) for i in (0,2)])
    coverage=[round(float(np.mean(chart[:,:,0]>0)),4) for chart in charts]
    if any(np.any(a[[0,-1],:,0]) or np.any(a[:,[0,-1],0]) for a in charts):
        raise ValueError("Spray crosses atlas edge")
    path=BUILD/"WinterPine.png"
    Image.fromarray(data).save(path)
    record=dict(name=path.name,sha=digest(path),coverage=coverage)
    (BUILD/"pine_masks.json").write_text(json.dumps(record,indent=1))
    print("Needle mask coverage",coverage)


if __name__=="__main__":
    main()
