"""A four-plane pitched roof and narrower, skewed gable on the original wall lines."""
from math import sin,cos,dist,pi
from home_mesh import add,sub,mul,unit
from linden_house import masonry,IRON,OXIDE,STONE,ZINC,WALNUT

CLAY=(.307,.109,.054)
LEAD=(.189,.187,.159)


def at(a,b,t):
    return add(a,mul(sub(b,a),t))


def lift(p,z):
    return (p[0],p[1],p[2]+z)


def field(m,wing):
    # Work in affine coordinates so the mitres meet on the two non-square plans.
    k=5 if wing else 0
    a=m.rows[k]
    first=a["origin"]
    u=sub(m.rows[k+1]["origin"],first)
    v=sub(m.rows[k+(3 if wing else 4)]["origin"],first)
    w,h=dist(u,(0.,0.)),dist(v,(0.,0.))
    step=.326/h
    run=.313/w
    def point(x,y,z):
        return (*add(first,add(mul(u,x),mul(v,y))),z)
    ridge=5.883 if wing else 8.882
    toe=(3 if wing else 6)-.123-5.756*step
    start=0 if wing else -run
    corners=[point(x,y,toe) for x,y in ((start,-step),(1+run,-step),(1+run,1+step),(start,1+step))]
    r=(0 if wing else h/(2*w))
    p=point(r,.5,ridge)
    q=point(1+run if wing else 1-r,.5,ridge)
    return corners,p,q


def panel(m,a,b,c,d,index):
    # Bottom edge runs counter-clockwise. On a triangular hip the top is a point.
    label="tiling/"+str(index)
    m.begin(None,label)
    triangle=c==d
    m.prism([lift(p,-.126) for p in ((a,b,c) if triangle else (a,b,d,c))],(0,0,.119),"Oak",WALNUT)
    m.beam(lift(a,-.092),lift(b,-.092),.059,.193,"Oak",(.174,.104,.066))
    courses=round(dist(at(a,b,.5),at(c,d,.5))/.32)
    for j in range(courses):
        low=j/courses
        high=(j+1)/courses
        left=at(a,c,low)
        right=at(b,d,low)
        other=at(a,c,high)
        far=at(b,d,high)
        if j==0:
            for r in range(round(dist(a,b)/.687)):
                f=(r+.5)/round(dist(a,b)/.687)
                m.beam(lift(at(left,right,f),-.154),lift(at(other,far,f),-.154),.076,.119,"Oak",WALNUT)
        count=max(1,round(dist(left,right)/.222))
        rng=m.roll(f"{label}/{j}")
        for k in range(count):
            bias=rng.uniform(-.003,.003)
            exposure=rng.uniform(.779,1.077)
            drying=.96+.05*cos(j*.687+k*.419)+.038*sin(j*.212-k*.357)
            exposure*=drying*(.627 if j==0 else .802 if j==1 else .915)
            if index>3:
                exposure*=.779+.134*cos(.491*k+.195*j)
            if rng.random()<.0084:
                bias+=.024
                exposure*=.676
            soot=max(0,1-abs((k+.5)/count-.54)*9.712) if index==2 else 0.
            exposure*=1-.311*soot
            # Different replacement runs along the extension, with an irregular boundary.
            fresh=index==4 and (k-count*.709)**2+(j-4.114)**2<rng.uniform(1.512,7.44)
            tone=mul((.423,.177,.086) if fresh else CLAY,exposure)
            base=len(m.points)
            for f,z in ((0,.012),(.184,.033),(.374,.009),(.734,0),(1.,.013)):
                x=(k+f)/count
                start=at(left,right,x)
                tip=at(other,far,x)
                edge=at(start,tip,-.107)
                m.points.extend([lift(edge,z+.033+bias),lift(edge,z-.003+bias)])
                if not (triangle and j==courses-1):
                    m.points.append(lift(tip,z+.021+bias))
            if triangle and j==courses-1:
                pt=len(m.points)
                m.points.append(lift(c,.028))
                for f in range(4):
                    v=base+2*f
                    m.face([v,v+2,pt],"Clay",tone)
                    m.face([v+1,v+3,v+2,v],"Clay",tone)
            else:
                for f in range(4):
                    v=base+3*f
                    m.face([v,v+3,v+5,v+2],"Clay",tone)
                    m.face([v+1,v+4,v+3,v],"Clay",tone)


def cap(m,a,b,radius):
    n=round(dist(a,b)/.307)
    rng=m.roll(f"caps/{a[0]:.3f}/{b[1]:.3f}")
    for j in range(n):
        m.tube(lift(at(a,b,j/n),.034),lift(at(a,b,(j+1.046)/n),.034),
               radius,"Clay",mul(CLAY,rng.uniform(.632,1.03)),10)


def gutter(m,a,b,i):
    m.begin(i,"drain")
    n=m.rows[i]["normal"]
    out=(*n,0)
    start=add(lift(a,-.056),mul(out,.088))
    end=add(lift(b,-.056),mul(out,.088))
    m.tube(start,end,.072,"Zinc",ZINC,12)
    for edge in (.075,-.059):
        m.tube(lift(add(start,mul(out,edge)),.043),lift(add(end,mul(out,edge)),.043),.012,"Zinc",LEAD)
    count=max(1,round(dist(a,b)/.866))
    for j in range(count):
        p=at(start,end,(j+.43)/count)
        m.beam(lift(add(p,mul(out,-.114)),-.057),lift(add(p,mul(out,.082)),-.057),.038,.038,"Zinc",IRON)
    for u in m.rows[i]["pipes"]:
        h=start[2]
        pipe=m.p(u,h,.135)
        axis=unit(sub(end,start))
        t=sum(x*y for x,y in zip(sub(pipe,start),axis))/dist(start,end)
        pos=at(start,end,t)
        points=[pos,lift(pos,-.145),lift(pipe,-.471),m.p(u,.523,.135),m.p(u,.331,.299),m.p(u,.283,.451)]
        for p,q in zip(points,points[1:]):
            m.tube(p,q,.058,"Zinc",LEAD,12)
        for z in (.697,1.953,h-.749) if h<4 else (.775,2.711,4.114,h-.741):
            m.tube(m.p(u,z-.021,.135),m.p(u,z+.021,.135),.071,"Zinc",ZINC,12)
            m.board(u,z,.064,.054,.042,.131,"Zinc",IRON)


def chimney(m,p,q,side,index):
    m.begin(None,"masonry/"+str(index))
    a=at(p,q,.476 if not index else .679)
    edge=at(*side,.508 if not index else .679)
    axis=unit(sub(q,p))
    normal=(-axis[1],axis[0],0.)
    a=at(a,edge,.145 if not index else .193)
    def point(x,y,z):
        return lift(add(add(a,mul(axis,x)),mul(normal,y)),z)
    def layer(w,d,z,h,mat,col):
        m.prism([point(w*x,d*y,z) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))],(0,0,h),mat,col)
    layer(.374,.256,-.679,1.771,"Brick",(.675,.521,.429))
    layer(.406,.284,.901,.067,"Mineral",STONE)
    layer(.449,.329,1.063,.099,"Mineral",STONE)
    # Counterflashing follows the pitch, the brick core continues into the attic.
    pitch=(p[2]-edge[2])/abs(sum(t*u for t,u in zip(normal,sub(p,edge))))
    m.prism([point(x,y,.121-pitch*y) for x,y in ((-.48,-.332),(.48,-.332),(.48,.391),(-.48,.391))],
            (0,0,.032),"Zinc",LEAD)
    layer(.40,.276,-.074,.496,"Zinc",LEAD)
    for x in (-.187,.187) if not index else (0.,):
        for z,h,r,c in ((1.161,.311,.123,OXIDE),(1.427,.076,.141,CLAY),(1.501,.006,.096,(.018,.012,.009))):
            m.tube(point(x,0,z),point(x,0,z+h),r,"Clay",c,16)


def assemble(doc):
    m=masonry(doc)
    for wing in (False,True):
        (a,b,c,d),p,q=field(m,wing)
        panel(m,a,b,p,q,4 if wing else 0)
        panel(m,c,d,q,p,5 if wing else 2)
        gutter(m,a,b,5 if wing else 0)
        gutter(m,c,d,7 if wing else 3)
        if not wing:
            panel(m,b,c,q,q,1)
            panel(m,d,a,p,p,3)
            gutter(m,b,c,2)
            gutter(m,d,a,4)
            m.begin(None,"hip")
            for x,y in ((a,p),(d,p),(b,q),(c,q)):
                cap(m,x,y,.089)
        else:
            m.begin(None,"barge")
            for x in (b,c):
                m.beam(lift(x,-.032),lift(q,-.032),.089,.221,"Oak",WALNUT,axis=unit(sub(q,p)))
                m.beam(lift(x,.082),lift(q,.082),.148,.047,"Zinc",LEAD,axis=unit(sub(q,p)))
        m.begin(None,"ridge")
        cap(m,p,q,.109)
        chimney(m,p,q,(d,c),int(wing))
    return m
