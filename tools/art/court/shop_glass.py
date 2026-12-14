"""One authored light state at the centre pane of the northern display."""
from math import pi,cos,sin
from shop_plan import ShopMesh
from home_mesh import mul
from shop_project import LIGHT
from shop_front import crate

OPENING=3
DISPLAY=10.85
X=.158
U=(DISPLAY-(4.6/3-.035)/2,DISPLAY+(4.6/3-.035)/2)
Z=(.54+.072+.0155,3.08-.49-.0155)


def component(points):
    """A whole detached object from the source, in south-west corner coordinates."""
    if all(abs(x-X)<.001 and U[0]-.001<u<U[1]+.001 and Z[0]-.001<z<Z[1]+.001
           for x,u,z in points):
        return "pane"
    if all(.302<x<.75 and 10.721<u<11.34 and .631<z<1.012 for x,u,z in points):
        return "crate"
    return None


def perimeter(rng):
    # The glazing bars still hold several triangular tongues and curled corners.
    corners=[(U[0],Z[0]),(U[1],Z[0]),(U[1],Z[1]),(U[0],Z[1])]
    origin=(10.948,1.48)
    for k,(a,b) in enumerate(zip(corners,corners[1:]+corners[:1])):
        count=(11,15,12,13)[k]
        for j in range(count):
            f=(j+rng.uniform(-.32,.32))/count if j else 0
            t=rng.uniform(.067,.211)
            if j==0 or j%5==2:
                t+=rng.uniform(.148,.357)
            outer=tuple(p+(q-p)*f for p,q in zip(a,b))
            tip=tuple(p+(q-p)*t for p,q in zip(outer,origin))
            yield outer,tip


def pane(m):
    m.begin("W","fracture")
    points=list(perimeter(m.roll("north display")))
    rng=m.roll("silver edges")
    def p(v,d=0):
        return m.p(*v,-X+d)
    tint=(.108,.16,.171)
    for i,((a,b),(c,d)) in enumerate(zip(points,points[1:]+points[:1])):
        k=len(m.points)
        m.points.extend((p(a),p(b),p(d),p(c)))
        m.window=OPENING
        m.face((k,k+1,k+2),"Glass",tint)
        m.face((k,k+2,k+3),"Glass",tint)
        m.window=0
        # Catch the daylight along the cut edges and short branching fissures.
        tone=mul((.481,.718,.744),rng.uniform(.23,1.06))
        m.stripe(b,d,-X,rng.uniform(.003,.007),.006,"Paint",tone)
        if i%3==1:
            elbow=tuple(s+(t-s)*.731 for s,t in zip(d,a))
            m.stripe(d,elbow,-X+.003,.003,.004,"Paint",tone)
            m.stripe(elbow,a,-X+.003,.002,.003,"Metal",tone)


def spill(m):
    m.begin("W","spill")
    rng=m.roll("sill")
    # The loose case tips back on one edge behind the broken sheet.
    start=len(m.points)
    crate(m,.508,10.723,.646,"tilt",False)
    for i in range(start,len(m.points)):
        x,y,z=m.points[i]
        a=.81
        m.points[i]=(.621+(x-.707)*cos(a)+(z-.646)*sin(a),y,
                     .646-(x-.707)*sin(a)+(z-.646)*cos(a))
    occupied=[]
    for i in range(13):
        for _ in range(90):
            x=rng.uniform(-1.336,-.188)
            y=rng.uniform(9.866,11.475)
            if all((x-a)**2+(y-b)**2>.0144 for a,b in occupied):
                break
        else:
            raise ValueError("No room for fruit")
        occupied.append((x,y))
        z=.048-.012*int(-x/.574)
        radius=rng.uniform(.039,.055)
        k=len(m.points)
        for h,rad in ((0.,.34),(.62,.944),(1.26,.88),(1.78,.36)):
            for j in range(8):
                a=j*pi/4
                m.points.append((x+radius*rad*cos(a),y+radius*rad*sin(a),z+radius*h))
        colour=rng.choice(((.457,.123,.047),(.591,.228,.039),(.387,.39,.056)))
        for v in (k,k+8,k+16):
            for j in range(8):
                a=(j+1)%8
                m.face((v+j,v+a,v+a+8,v+j+8),"Paint",colour)
        m.face(tuple(range(k+24,k+32)),"Paint",colour)
        if i%2:
            m.tube((x,y,z+radius*1.718),(x+.009,y,z+radius*2.038),.004,"Wood",(.136,.118,.058),5)
    for i in range(107):
        size=rng.uniform(.018,.087)
        x=rng.uniform(-1.24,-.279) if i<86 else rng.uniform(-.156,.054)
        y=rng.uniform(9.991,11.457)
        z=.051-.012*int(-x/.574) if i<86 else .568
        if min((x-a)**2+(y-b)**2 for a,b in occupied)<(size+.027)**2:
            continue
        angle=rng.uniform(0,2*pi)
        m.prism([(x+size*v*cos(angle+a),y+size*v*sin(angle+a),z)
                 for a,v in ((0,1),(2.421,.586),(3.397,.776))],
                (0,0,rng.uniform(.004,.009)),"Metal",mul((.518,.752,.767),rng.uniform(.51,1.223)))


def additions():
    m=ShopMesh()
    pane(m)
    spill(m)
    return m
