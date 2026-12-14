"""Felt laps, repairs, stairs and ventilation above the flats, a hipped mill roof."""
import math


def aerial(m,x,y,z,h):
    m.rod("Iron",(x,y,z),(x,y,z+h),.036,7)
    for i in (-1,1):
        m.rod("Iron",(x+i*.88,y+.34,z),(x,y,z+h*.56),.014,5)
    for i in range(5):
        h1=z+h-.05-i*.288
        w=.91-i*.11
        m.rod("Iron",(x-w,y+.062,h1),(x+w,y+.062,h1),.023,6)


def vent(m,x,y,z,height):
    b=m.box
    b("Iron",x-.61,y-.48,z,x+.61,y+.48,z+.122)
    b("Limestone",x-.49,y-.351,z+.11,x+.49,y+.351,z+height)
    b("Iron",x-.426,y-.297,z+height,x+.426,y+.297,z+height+.25)
    for s in (-1,1):
        for t in (-1,1):
            u,v=x+s*.451,y+t*.308
            b("Dust",u-.042,v-.043,z+height,u+.042,v+.043,z+height+.266)
    b("Base",x-.582,y-.402,z+height+.231,x+.582,y+.402,z+height+.357,.017)


def deck(m,p,i,a,b,z,part):
    rng=p.roll("roof/"+str(i))
    d=p.depth/2
    box=m.box
    box("Dust",a,-d,z-.183,b,d,z+.038)
    w=b-a
    # Overlapping felt seams and occasional replacement pieces.
    for j in range(1,int(w)):
        x=a+j
        box("Iron",x-.04,-d+.14,z+.036,x+.017,d-.14,z+.048)
    for j in range(rng.randint(3,8)):
        x=a+rng.randint(1,int(w)-2)
        y=rng.uniform(-d+.41,d-3.37)
        box(rng.choice(("Iron","Pitch","Base")),x-.074,y,z+.037,x+1.037,y+rng.uniform(.71,3.17),z+.052+j*.002)
    tallest=part.floors==max(t.floors for t in p.wings)
    x=a+.43*w if p.name=="Crown" else a+.57*w
    y=rng.choice((-1,1))*.96
    width=min(.273*w,3.23 if tallest else 1.67)
    h=z+(3.69 if p.name=="Crown" else 2.73 if tallest else 1.66)
    box("Base",x-width-.16,y-1.703,z+.031,x+width+.16,y+1.703,z+.34)
    # Raised access and lift rooms. Louvres sit below the folded flashing.
    box("Fireclay" if p.name=="Crown" else "Limestone",x-width,y-1.58,z+.33,x+width,y+1.58,h,.032)
    for s in (-1,1):
        face=y+s*1.594
        box("Iron",x-width+.37,face-.019,h-.956,x+width-.37,face+.019,h-.327)
        for k in range(4):
            t=h-.922+k*.144
            box("Dust",x-width+.38,face-.054,t,x+width-.38,face+.054,t+.049)
    box("Lip",x-width-.12,y-1.69,h-.057,x+width+.12,y+1.69,h+.097,.022)
    box("Iron",x-width-.089,y-1.654,h+.09,x+width+.089,y+1.654,h+.152)
    if tallest:
        box("Petrol",x-width-.059,y-.557,z+.337,x-width+.05,y+.557,z+2.315)
        if p.name!="Canal":
            aerial(m,x+width-.728,y-.682,h+.14,rng.uniform(2.31,4.44))
        if p.name=="Crown":
            vent(m,x-.91,y+.71,h+.141,1.17)
    for sign in (-1,1):
        count=max(2,int(w/5))
        for j in range(count):
            u=a+(j+.5)*w/count
            v=(d-1.713)*sign+rng.uniform(-.23,.21)
            if sign<0 and rng.random()<.34:
                for k in range(2):
                    height=rng.uniform(.41,1.247)
                    m.rod("Lip",(u+k*.57,v,z+.025),(u+k*.57,v,z+height),.133,10)
                    m.rod("Iron",(u+k*.57,v,z+height),(u+k*.57,v,z+height+.056),.19,10)
                continue
            vent(m,u,v,z+.03,rng.uniform(.482,1.05))
    if i:
        box("Limestone",a+.032,-d+.02,z+.02,a+.207,d-.02,z+.471)
        box("Lip",a-.004,-d+.02,z+.455,a+.245,d-.02,z+.541)


def chimney(m,x,y,z,r):
    b=m.box
    b("Iron",x-.612,y-.471,z-.421,x+.612,y+.471,z+.32)
    h=z+r.uniform(1.41,2.15)
    b("Fireclay",x-.513,y-.368,z+.29,x+.513,y+.368,h)
    b("Limestone",x-.59,y-.409,h-.087,x+.59,y+.409,h+.088,.017)
    for sign in (-1,1):
        u=x+sign*.248
        m.rod("Oxide",(u,y,h+.069),(u,y,h+.388),.137,9)
        m.rod("Iron",(u,y,h+.383),(u,y,h+.411),.113,9)


def pitch(m,p,a,b,z):
    box=m.box
    x1=a-.298
    x2=b+.298
    d=p.depth/2+.32
    h=z+3.61
    r=p.roll("roof/stack")
    box("Base",x1,-d,z-.13,x2,d,z+.036)
    ridge=4.42
    q=[(x1,-d,z+.176),(x2,-d,z+.176),(x2,d,z+.176),(x1,d,z+.176)]
    l=(x1+ridge,0,h)
    t=(x2-ridge,0,h)
    for points in [[q[0],q[1],t,l],[q[2],q[3],l,t],[q[1],q[2],t],[q[3],q[0],l]]:
        m.solid("Tile",points,.162)
    for k in range(4):
        m.rod("Oxide",q[k],l if k in (0,3) else t,.084,8)
    m.rod("Oxide",l,t,.113,9)
    for j,x in enumerate((-10.16,-5.63,-.84,4.23,9.52)):
        v=r.choice((-1,1))*r.uniform(.66,1.29)
        chimney(m,x,v,h-max(abs(v)/d,max(0,abs(x)-x2+ridge)/ridge)*(h-z-.176),r)
    for s in (-1,1):
        m.rod("Lip",(x1,s*d,z+.086),(x2,s*d,z+.086),.095,8)
        for x in (-6.73,-2.526,2.266,6.495):
            u=s*(d-1.8)
            box("Iron",x-.851,u-1,z+.44,x+.851,u+1,z+2.133)
            v=u+s*1.01
            box("DirtyWhite",x-.718,v-.04,z+.921,x+.718,v+.04,z+2.046)
            for hand in (-1,1):
                t=x+hand*.336
                box("Glint",t-.279,v-.056,z+1.017,t+.279,v+.056,z+1.96)
            box("Seam",x-.926,u-1.183,z+2.11,x+.926,u+1.183,z+2.185)
