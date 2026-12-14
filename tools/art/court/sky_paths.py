"""Entrance routes in tram world metres. Junctions are shared by adjoining paths."""
from random import Random
from math import ceil,hypot
from variation import seed


# Work around the garage at (-31,29), the garden wall at y=30 and three rows of trees.
PATHS=(
    ((-80.92,24.96),(-80.92,34.71),(-80.92,47.29),(-79.07,47.29)),
    ((-80.92,34.71),(-79.11,34.71)),
    ((-62.62,37.86),(-60.88,37.86),(-60.88,24.96)),
    ((-35.75,36.98),(-35.75,35.04),(-19.375,35.04)),
    ((-19.375,36.98),(-19.375,35.04),(-19.375,24.96)),
    ((-32.45,53.1),(-32.45,54.61),(-16.125,54.61),(-5.45,54.61)),
    ((-16.125,53.1),(-16.125,54.61)),
    ((-7,70.45),(-7,69.2),(-5.45,65.24),(-5.45,54.61),(-5.45,48.67),(-5.45,24.96)),
    ((11.31,46.46),(11.31,48.67),(-5.45,48.67)),
    ((7.94,31.61),(7.94,31.21),(7.94,24.96)),
    ((21.44,31.41),(21.44,31.21),(7.94,31.21)),
    ((39.48,50.2),(37.91,50.2),(37.91,37.65),(37.91,31.62),(46.25,31.62)),
    ((39.48,37.65),(37.91,37.65)),
    ((46.25,31.62),(46.25,24.96)),
)
BENCHES=((-30.08,36.57),(-24.31,36.57),(2.42,32.22),
         (-10.71,56.087),(35.8,33.62),(-11.37,69.82))
REFUSE=((-17.63,27.51,3),(12.15,26.11,2),(30.42,26.98,3),(-43.69,26.43,2))


def walk(m,a,b,i):
    ax,ay=a
    dx,dy=b[0]-ax,b[1]-ay
    length=hypot(dx,dy)
    u,v=dx/length,dy/length
    r=Random(seed("tram/paths",str(a)+str(b)))
    def pos(d,w,h):
        return (ax+d*u-w*v,ay+d*v+w*u,h)
    width=.675 if 31.21 in a or 31.21 in b else .755
    extra=min(.53,length*.2)
    sections=max(1,ceil(length/1.78))
    z=-.104+i*.0014
    for j in range(sections):
        start=j*length/sections-(extra if j==0 else 0)
        end=(j+1)*length/sections+(extra if j==sections-1 else 0)
        h=z+r.uniform(-.002,.002)
        mat=r.choice(("Concrete","Base","Paving","Paving","Paving")) if r.random()<.37 else "Slab"
        m.solid(mat,[pos(start+.01,-width,h),pos(end-.01,-width,h),pos(end-.01,width,h),
                     pos(start+.01,width,h)],.09)
        # Worn shoulders extend into the grass in irregular strips.
        for side in (-1,1):
            pieces=4
            w0=width+r.uniform(.08,.32)
            for k in range(pieces):
                x=start+(end-start)*k/pieces
                y=start+(end-start)*(k+1)/pieces
                w1=width+r.uniform(.04,.43)
                pts=[pos(x,side*(width-.083),h-.018),pos(y,side*(width-.083),h-.018),
                     pos(y,side*w1,h-.058),pos(x,side*w0,h-.058)]
                m.solid("Earth" if k%3 else "Gravel",pts if side==1 else pts[::-1],.057)
                w0=w1


def bench(m,x,y):
    b=m.box
    for s in (-1,1):
        u=x+s*.797
        b("Base",u-.11,y-.362,-.2,u+.11,y+.356,.243)
        b("Iron",u-.054,y+.218,.212,u+.054,y+.282,.796)
    for i in range(4):
        v=y-.293+i*.135
        b("OldWood",x-1.09,v,.237,x+1.09,v+.113,.29)
    for i in range(2):
        z=.48+i*.174
        b("Bark",x-1.09,y+.162,z,x+1.09,y+.225,z+.143)
    b("Gravel",x-1.167,y-.736,-.18,x+1.167,y+.488,-.128)


def bins(m,x,y,n):
    b=m.box
    b("Base",x-.914,y-1,-.22,x+n*1.345-.43,y+.866,-.082)
    for i in range(n):
        u=x+i*1.345
        mat="Petrol" if i%2==0 else "Dust"
        for s in (-1,1):
            b("Iron",u+s*.421-.047,y-.342,-.085,u+s*.421+.047,y+.341,.126)
        b(mat,u-.536,y-.414,.116,u+.536,y+.414,.947)
        b("Iron",u-.567,y-.437,.927,u+.567,y+.437,1.005)
        b(mat,u-.507,y-.38,1.002,u+.507,y+.38,1.098)
        b("Iron",u-.207,y-.462,.833,u+.207,y-.429,.887)
        b("Linen",u+.143,y-.422,.49,u+.351,y-.408,.7)


def build(m):
    m.group="Court paving"
    for i,chain in enumerate(PATHS):
        for a,b in zip(chain,chain[1:]):
            walk(m,a,b,i)
    m.group="Steps and seats"
    for args in BENCHES:
        bench(m,*args)
    for args in REFUSE:
        bins(m,*args)
    m.group="Drains"
    for i in (-34,-11,8,33):
        x=i+.273
        m.rod("Iron",(x,25.72,-.17),(x,25.72,-.099),.364,12)
        m.rod("Dust",(x,25.72,-.1),(x,25.72,-.086),.316,12)
        for j in range(5):
            m.box("Iron",x-.185,25.512+j*.087,-.09,x+.185,25.569+j*.087,-.078)
