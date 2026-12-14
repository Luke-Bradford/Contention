"""Winter savoys. Spiralled outer leaves, curled hearts, cut stems and fallen leaves."""
from math import sin,cos,pi
from random import Random
from home_mesh import add,mul
from variation import seed
from sill_form import face

TAU=2*pi
LEAF="SillTint"


def blade(m,r,p,a,w,length,c,curve):
    # Lobes cup around the heart rather than converging on an apex. Use
    # continuous normals and a real UV chart from stalk to tip.
    ca,sa=cos(a),sin(a)
    twist=r.uniform(-.46,.46)
    previous=[]
    steps=7 if curve==FAN else 6
    spans=4
    tint=r.uniform(.81,1.24)
    for i in range(steps+1):
        t=i/steps
        if curve==FAN:
            forward=length*t
            rise=length*(.29*sin(t*2.76)+.033*t)
        else:
            bend=t*(2.78 if curve==CUP else 3.24)
            forward=length*((.56 if curve==CUP else .385)*sin(bend)+.046)
            rise=length*(.5-.483*cos(bend))
        strip=[]
        for j in range(spans+1):
            v=j*2/spans-1
            u=w*v*(.51+.57*sin(t*2.56))
            roll=(.83*t+.24)*v*v*w
            if curve==FAN:
                along=forward-.066*roll
                dz=rise+.58*roll+twist*t*u-.078*t*t
            else:
                along=forward-.59*roll*sin(bend)
                dz=rise+.41*roll*cos(bend)+.36*twist*t*u
            dz+=r.uniform(-.004,.004)*abs(v)
            shift=u+twist*t*t*w
            k=len(m.points)
            m.points.append(add(p,(ca*along-sa*shift,sa*along+ca*shift,dz)))
            m.charts[k]=(.012+.976*j/spans,.014+.972*t)
            m.paint[k]=(*mul(c,tint*(.36+.68*t+.12*abs(v))),1.)
            strip.append(k)
            if i and j:
                m.face((previous[j-1],strip[j-1],k,previous[j]),"Savoy",1.)
        previous=strip


FAN,CUP,CORE=range(3)


def brassica(m,r,p,cut=False):
    a=r.random()*TAU
    s=r.uniform(.73,1.15)
    if cut:
        s*=.73
    c=r.choice(((.072,.093,.045),(.057,.08,.063),(.091,.10,.051),(.058,.087,.062)))
    mid=add(p,(.009*cos(a),.009*sin(a),.07*s))
    m.tube(add(p,(0,0,-.071)),mid,.027*s,LEAF,(.151,.168,.066),6)
    for i in range(r.randint(2,4) if cut else 8):
        col=mul(c,r.uniform(.77,1.2))
        if i<2 and r.random()<.6:
            col=r.choice(((.151,.127,.047),(.117,.098,.037),(.084,.053,.021)))
        blade(m,r,add(p,(0,0,.019*s+i*.0048)),a+i*2.4,.117*s,s*r.uniform(.217,.342),col,FAN)
    if cut:
        return
    for j in range(7):
        blade(m,r,add(mid,(0,0,-.036*s)),a+j*2.4,.126*s,r.uniform(.212,.279)*s,
              mul(c,r.uniform(1.05,1.56)),CUP)
    heart=mul(r.choice(((.147,.19,.085),(.143,.172,.091),(.172,.216,.114))),r.uniform(.81,1.21))
    for j in range(5):
        blade(m,r,mid,a+.87+j*2.4,.113*s,.21*s,mul(heart,.77+.087*j),CORE)


def plants(m,rec,height):
    # Keep the woodpile and fruit trees clear and break at the cross paths.
    placed=[]
    for i in range(8):
        for j in range(22):
            r=Random(seed(rec["address"],f"row/{i}/{j}"))
            x=567.11+i*.86+.044*sin(j*.83+i)+r.uniform(-.043,.043)
            y=490.56+j*.667+.09*(i%2)+r.uniform(-.065,.065)
            if (j in (10,11) or abs(y-497.5)<.644 or (x<568.4 and 499.6<y<502.4)
                or (x-572.5)**2+(y-495.5)**2<.92**2):
                continue
            if r.random()<.09:
                continue
            z=height(x,y)
            cut=i==6 and j<10 or i<2 and j>13 or r.random()<.104
            placed.append((x,y,z,cut))
            m.section("harvested" if cut else "savoy")
            brassica(m,r,(x,y,z),cut)
    return placed


def litter(m,key,x,y,z,n,colour):
    r=Random(seed(key,"leaf"))
    for i in range(n):
        a=r.random()*TAU
        length=r.uniform(.037,.104)
        width=length*r.uniform(.21,.46)
        s,t=cos(a),sin(a)
        def v(u,v,h):
            return (x+u*length*s-v*width*t,y+u*length*t+v*width*s,z+h*length)
        stem=v(-.64,0,-.042)
        tip=v(.61,.07,.13)
        centre=v(-.1,0,.14)
        shade=mul(colour,r.uniform(.69,1.27))
        for sign in (-1,1):
            edge=v(.04,sign,r.uniform(.03,.23))
            face(m,(stem,centre,edge),LEAF,shade)
            face(m,(centre,tip,edge),LEAF,mul(shade,1.22))
