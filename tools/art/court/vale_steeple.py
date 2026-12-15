"""Architectural details for the west tower and the south porch. Coordinates in map metres."""
from math import cos,sin,pi,tau
from vale_plan import height

STONE=(.44,.389,.298)
CAP=(.59,.541,.428)
GRIT=(.24,.218,.178)
COPPER=(.051,.103,.103)
PATINA=(.089,.163,.151)
LEAD=(.039,.055,.056)
GOLD=(.718,.417,.122)
OAK=(.091,.041,.018)
INK=(.016,.018,.016)

def steeple(m,world):
    church=next(f for f in world['features'] if f['id']=='church')
    x=min(a for a,b in church['polygon'])+3
    y=(max(b for a,b in church['polygon'])+min(b for a,b in church['polygon']))/2
    z=min(height(*p) for p in church['polygon'])-.10
    def box(dx,dy,h,w,d,t,c):m.box(x+dx,y+dy,z+h,w,d,t,c)
    def rim(h,w,t,col):box(0,0,h,w,w,t,col)
    for h,w,t,c in [(.57,6.35,1.0,GRIT),(1.12,6.42,.13,STONE),(10.6,6.22,.31,STONE),
                      (10.87,6.42,.19,CAP),(14.06,6.34,.21,CAP),(17.55,6.38,.28,STONE),
                      (17.78,6.66,.18,CAP),(17.95,6.98,.19,LEAD)]:rim(h,w,t,c)
    for dx in (-2.78,2.78):
        for dy in (-2.78,2.78):
            for bottom,top,w in [(0,1.03,.93),(1.03,10.63,.71),(10.64,17.54,.566)]:
                box(dx,dy,(bottom+top)/2,w,w,top-bottom,STONE)
            for h in (1.14,10.83,14.19,17.51):box(dx,dy,h,.904,.904,.213,CAP)
    # The stepped square eaves cover the original pitched cap. Its peak is
    # inside the eight-sided lantern and the bottom of the sheet-metal spire.
    def layer(h,r,n=8):
        return [(x+r*cos((i+.5)*tau/n),y+r*sin((i+.5)*tau/n),z+h) for i in range(n)]
    def course(levels,n=8,ribs=False):
        rings=[layer(h,r,n) for h,r,c in levels]
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            for k in range(n):
                m.face([a[k-1],a[k],b[k],b[k-1]],levels[i][2])
                if ribs:m.rod(a[k],b[k],.033,LEAD,sides=5)
    course([(17.96,5.13,LEAD),(18.14,5.14,PATINA),(18.49,4.48,COPPER),
            (19.27,3.94,COPPER),(21.79,2.64,LEAD),(22.07,2.72,COPPER)],4,True)
    course([(21.36,2.836,PATINA),(22.15,2.58,LEAD),(22.39,2.62,PATINA),
            (22.58,2.36,INK),(24.73,2.22,LEAD),(24.74,2.56,COPPER),(25.00,2.63,LEAD),
            (25.15,2.72,PATINA),(25.56,2.062,COPPER),(26.12,1.52,COPPER),
            (27.16,1.012,COPPER),(30.95,.121,PATINA)],8,True)
    for a,b in zip(layer(22.47,2.37),layer(24.79,2.241)):m.rod(a,b,.129,PATINA,sides=8)
    for j in range(7):
        h=22.77+j*.269
        rimpts=layer(h,2.369-.126*(h-22.50)/2.3)
        for k in range(8):m.rod(rimpts[k-1],rimpts[k],.052,COPPER)
    m.rod((x,y,z+30.72),(x,y,z+33.54),.102,LEAD,sides=8)
    m.rod((x,y,z+30.91),(x,y,z+31.38),.273,GOLD,sides=10)
    box(0,0,32.65,1.735,.141,.175,LEAD)
    for i,j in [(0,-1),(-1,0),(0,1)]:
        def pos(u,h,dep=3.15):return (x+i*dep-j*u,y+j*dep+i*u,z+h)
        def disc(r,offset,c):
            m.rod(pos(0,12.42,offset),pos(0,12.42,offset+.069),r,c,sides=40)
        disc(1.398,3.003,CAP)
        disc(1.239,3.076,LEAD)
        disc(1.132,3.152,GOLD)
        disc(1.045,3.229,INK)
        for k in range(12):
            a=tau*k/12
            m.rod(pos(.789*sin(a),12.42+.789*cos(a),3.317),pos(.974*sin(a),12.42+.974*cos(a),3.317),.049,CAP)
        for u,v in [(-.58,.352),(.72,.41)]:
            m.rod(pos(0,12.42,3.35),pos(u,12.42+v,3.35),.065,GOLD)
    # South porch on the existing door. The slender west portal remains clear.
    for dx in (3.35,8.30,15.64,20.65):
        for side in (-1,1):
            for h,w,d,t,c in [(1.02,1.12,1.21,2.10,GRIT),(2.15,1.18,1.237,.22,CAP),
                              (4.5,.84,.93,4.61,STONE),(6.86,.93,1.09,.16,CAP),(7.44,.689,.74,1.08,STONE)]:
                box(dx,side*5.23,h,w,d,t,c)
    def porch(dx,dy,rot):
        def p(u,d,h):return (x+dx-d if rot else x+dx+u,y+dy+u if rot else y+dy-d,z+h)
        def block(u,d,h,w,l,t,col):m.box(*p(u,d,h),*((l,w) if rot else (w,l)),t,col)
        for k in range(3):block(0,1.125,.07+.132*k,4.86-k*.38,3.85-k*.399,.146,GRIT)
        block(0,1.17,2.18,3.92,2.52,3.48,STONE)
        block(0,2.47,1.621,2.142,.194,2.53,INK)
        m.rod(p(0,2.418,2.837),p(0,2.599,2.837),1.071,INK,sides=26)
        for k in range(-6,7):
            u=k*.143
            top=2.765+(.919**2-u*u)**.5
            block(u,2.611,(top+.411)/2,.134,.083,top-.411,OAK)
        for s in (-1,1):
            for k in range(7):block(s*1.212,2.498,.581+.348*k,.331,.424,.336,CAP)
            for h in (1.14,2.37):block(.52*s,2.664,h,.718,.05,.076,INK)
            m.face([p(0,2.49,5.75),p(s*2.09,2.49,3.83),p(0,2.49,3.83)],STONE)
            m.prism([p(0,-.17,5.82),p(s*2.44,-.17,3.68),p(s*2.44,2.91,3.68),p(0,2.91,5.82)],(0,0,.168),COPPER)
            m.rod(p(0,2.92,5.91),p(s*2.49,2.92,3.74),.112,PATINA)
        for k in range(13):
            m.rod(p(1.216*cos(pi*k/13),2.546,2.834+1.216*sin(pi*k/13)),
                  p(1.216*cos(pi*(k+.986)/13),2.546,2.834+1.216*sin(pi*(k+.986)/13)),.163,CAP,sides=8)
        block(0,2.56,4.731,.106,.113,.918,GRIT)
        block(0,2.56,4.89,.591,.114,.112,GRIT)
    porch(12,-5,False)
    porch(-3,0,True)
    for dx in (3,21):
        box(dx,0,14.77,.098,.091,1.92,LEAD)
        box(dx,0,15.13,.103,1.019,.097,LEAD)
