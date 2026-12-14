"""Timber elevation in metres. One 2 m strip is stretched along a Battle segment."""
from dataclasses import dataclass
from math import cos,pi,sin
from random import Random

@dataclass(frozen=True)
class Style:
    name:str
    count:int
    width:float
    top:float
    bow:float
    tilt:float
    paint:tuple
    chipped:float

STYLES=(
    Style("Bottle green",12,.106,1.126,.053,.013,(.036,.099,.084),.28),
    Style("Chestnut",13,.094,1.127,.016,.018,(.102,.048,.021),.45),
    Style("Limewash",14,.083,1.081,-.091,.008,(.408,.389,.30),.32),
    Style("Split oak",11,.134,1.138,.022,.024,(.174,.141,.096),.64),
)
HALF=.056
RAILS=(.302,.866)


def select(key,seed):
    # ContentionDressing::StableHash uses seed bytes before UTF-16 code units.
    h=2166136261
    for b in seed.to_bytes(4,"little")+key.encode("utf-16le"):
        h=((h^b)*16777619)&0xffffffff
    return h%len(STYLES)


@dataclass(frozen=True)
class Part:
    kind:str
    poly:tuple
    y:float
    depth:float
    radius:float
    centre:float
    seed:float


def crown(style,w,z,skew,seed):
    if style==0:
        return [(cos(a)*w,z-w+.94*w*sin(a)+skew*cos(a)) for a in [pi*i/8 for i in range(9)]]
    if style==1:
        return [(w,z-.031),(.46*w,z+skew),(-.44*w,z-skew),(-w,z-.025)]
    if style==2:
        return [(w,z-.078),(.08*w,z),(-.08*w,z),(-w,z-.078)]
    # Most rough-sawn boards are sound. A few have lost one corner or split.
    if seed<.56:
        return [(w,z+skew),(-w,z-skew)]
    if seed<.75:
        return [(w,z+skew),(-.57*w,z-skew),(-w,z-skew-.022-seed*.034)]
    x=(seed*12.67%1-.5)*w
    return [(w,z+skew),(x+.14*w,z-.007),(x,z-.044),(x-.09*w,z-.008),(-w,z-skew)]


def panel(style,far=False):
    f=STYLES[style]
    r=Random(210+style)
    # Each end is half of a capped joint. The high point lands on the seam.
    for s in (-1,1):
        def profile(points):
            return tuple((s*(1-u),z) for u,z in (points if s<0 else reversed(points)))
        yield Part("post",profile([(0,-.093),(HALF,-.093),(HALF,1.176),(0,1.202)]),0,.108,.003,s,.387)
        yield Part("cap",profile([(0,1.185),(.061,1.157),(.061,1.182),(0,1.212)]),0,.123,.0015,s,.386)
    for i,z in enumerate(RAILS):
        b=.048 if i==0 else .038
        edge=[(-.997,z-b),(.997,z-b),(.997,z+b),(-.997,z+b)]
        yield Part("rail",tuple(edge),-.0175,.045,.003,0,r.random())
    for j in range(f.count):
        x=(j-(f.count-1)/2)*1.862/f.count+r.uniform(-.002,.002)
        lean=r.uniform(-f.tilt,f.tilt)
        seed=r.uniform(.04,.986)
        h=f.top+f.bow*(x*x-.37)+r.uniform(-.014,.014)
        w=f.width*r.uniform(.476,.526)
        bottom=r.uniform(.083,.122)
        tilt=r.uniform(-.007,.007)
        end=crown(style,w,h,r.uniform(-.014,.014),seed)
        poly=[(-w,bottom-tilt),(w,bottom+tilt),(w,.943),*end,(-w,.943)]
        def at(z):
            return x+lean*(z-.51)
        y=r.uniform(.015,.0175)
        yield Part("pale",tuple((at(z)+u,z) for u,z in poly),y,.029,.0028,x,seed)
        if not far:
            for i,z in enumerate(RAILS):
                dx=(1 if i else -1)*.009
                poly=tuple((at(z)+dx+.007*cos(a*pi/4),z+.007*sin(a*pi/4)) for a in range(8))
                yield Part("nail",poly,y+.0147,.005,.0008,x,seed)
