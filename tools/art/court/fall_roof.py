"""Corrugated fibre cement, timber frame and sections of displaced roofing, in metres."""
from math import sin,pi,ceil
from home_mesh import mul
from rose_roof import level,RANGES,gutters,stack,skylight
from rose_house import ZINC,STEEL,WALNUT
from fall_sheets import battens
from fall_rooms import partition,radiator

CEMENT=(.281,.282,.266)
BEAM=(.164,.098,.056)


def corrugation(m,sign,sections,tint):
    """Close a folded strip only at its two ends. Adjacent ribs share a crease."""
    if len(sections)<2:
        return
    def face(ids):
        m.face(ids if sign>0 else ids[::-1],"Mineral",tint)
    for row,(a,b) in enumerate(sections):
        i=len(m.points)
        m.points.extend((a,b,(*b[:2],b[2]-.021),(*a[:2],a[2]-.021)))
        if row==0:
            face((i,i+1,i+2,i+3))
        else:
            for j in range(4):
                k=(j+1)%4
                face((i-4+j,i+j,i+k,i-4+k))
    face((i+3,i+2,i+1,i))


def edge(stage,sign,q):
    if stage<=1:
        return -.325
    if stage==2:
        return -.325 if sign<0 else min(4.64,-.39+q*1.32)
    if stage==3:
        return 7.81+q*(.51 if sign>0 else -.477)
    return 13.


def roofing(m,i,sign):
    a,b,y,half,_,_=RANGES[i]
    run=half+.329
    stage=0 if i else m.stage
    m.begin(None,f"cover/{i}/{sign}")
    slope=2.812/half
    count=round((b-a)/1.117)
    step=(b-a)/count
    rows=4 if i==0 else 3
    sheets=0.
    def point(x,q,h=0.):
        return x,y+sign*q,level(i,x,q)+h
    # The sheets are individual closed, lapped solids. A broken lip changes
    # over several corrugations and sags outside the last sound batten.
    for row in range(rows):
        q0=row*run/rows
        q1=(row+1)*run/rows+.038
        for j in range(count):
            r=m.stream(f"sheet/{i}/{sign}/{row}/{j}")
            left=a+j*step
            hue=mul(CEMENT,r.uniform(.838,1.074))
            repaired=sign>0 and j==count-4 and row==2
            if repaired:
                hue=mul(CEMENT,1.317)
            n=24
            start=edge(stage,sign,(q0+q1)*.5)
            if stage==1 and sign>0 and row>=2:
                start=1.715 if row==3 else .982
            sections=[]
            for k in range(n+1):
                x=left+step*k/n
                t0,t1=q0,q1
                broken=x<start
                if broken:
                    # Follow the torn diagonal with shorter surviving pieces.
                    if start-x>.62:
                        continue
                    span=max(.093,.73-(start-x)+.083*sin(27*x)+r.uniform(-.047,.05))
                    if sign<0:
                        t0=q1-span
                    else:
                        t1=q0+span
                bend=0. if not broken else .11+max(0.,start-x)*.438
                def p(idx,q):
                    u=left+step*idx/n
                    fold=.027*sin(idx*pi*.5)
                    fraction=(q-q0)/(q1-q0)
                    # Upper courses lap over the lower by a few centimetres.
                    return point(u,q,.049+fold+.023*fraction-bend*(fraction if sign>0 else 1.-fraction))
                if sections:
                    previous=abs(sections[-1][0][1]-sections[-1][1][1])
                    sheets+=step/n*(t1-t0+previous)*.5*(1+slope*slope)**.5
                sections.append((p(k,t0),p(k,t1)))
            corrugation(m,sign,sections,hue)
    # Paired rafters with rough ends; keep one exposed past the last sheet.
    m.begin(None,f"rafters/{i}/{sign}")
    r=m.stream(f"rafter/{i}/{sign}")
    for k in range(count*2+1):
        x=a+step*k*.5
        if x<edge(stage,sign,0.)-.41:
            continue
        extent=run-.06
        if stage>=2 and sign>0 and x<edge(stage,sign,run):
            extent=min(extent,max(.284,(x+.39)/1.32+r.uniform(.24,1.15) if stage==2 else
                                        (x-7.81)/.51+r.uniform(.44,1.36)))
        drop=r.uniform(.131,.55) if extent<run-.1 else .0
        m.beam(point(x,.0,-.178),point(x,extent,-.178-drop),.158,.091,"Oak",mul(BEAM,r.uniform(.64,1.1)),axis=(1,0,0))
        if drop:
            m.beam(point(x,extent-.071,-.109-drop),point(x+.033,extent+.184,-.167-drop),.044,.073,"Oak",BEAM)
    m.begin(None,f"battens/{i}/{sign}")
    for k in range(rows*2+1):
        q=run*k/(rows*2)
        x0=max(a,edge(stage,sign,q)-r.uniform(.144,.62))
        if stage==1 and sign>0 and q>3.1:
            x0=r.uniform(.371,1.347)
        battens(m,i,sign,q,x0,b,point)
    if stage<=1 or (stage==2 and sign<0):
        gutters(m,i,sign)
    else:
        m.begin(None,"drain")
        start=edge(stage,sign,run)
        m.tube(point(start,run+.1,.027),point(b,run+.1,.027),.074,"Zinc",ZINC,10)
        m.tube(point(start,run+.1,.027),point(start-.625,run+.167,-.89),.069,"Zinc",STEEL,10)
    m.begin(None,f"verge/{i}/{sign}")
    ends=[b]
    if not i and stage<=2 and (sign<0 or stage==0):
        ends.append(a)
    for x in ends:
        for dz,h,w,mat,col in ((-.043,.246,.047,"Oak",WALNUT),(.075,.05,.109,"Zinc",ZINC)):
            m.beam(point(x,0,dz),point(x,run,dz),h,w,mat,col,axis=(1,0,0))
    return sheets


def roof(m):
    m.cover=[]
    if m.stage==4:
        return
    for i in range(2):
        a,b,y,half,_,_=RANGES[i]
        m.cover.extend(roofing(m,i,s) for s in (-1,1))
        m.begin(None,f"ridge/{i}")
        start=a if i or m.stage<3 else 7.73
        n=ceil((b-start)/.897)
        for j in range(n):
            x=start+j*(b-start)/n
            last=x+(b-start)/n+.022
            m.tube((x,y,level(i,x,0)+.047),(last,y,level(i,last,0)+.047),.114,
                   "Mineral",mul(CEMENT,.92+.066*sin(j*3.947)),12)
        stack(m,i)
    if m.stage<2:
        skylight(m,3.233,2.294)
    if m.stage<3:
        skylight(m,7.447,2.277)


def floors(m):
    m.begin(None,"inside")
    dark=(.202,.164,.133)
    for x,y,l,w in ((6,4,11.73,7.76),(16,5,7.89,5.82)):
        m.box((x,y,.056),(l,w,.207),"Mineral",dark)
    # Inner spine and two cross walls divide the opened volume into rooms.
    # Each wall segment bears on the floor, even after the roof has gone.
    for j,(a,b) in enumerate(((.29,3.22),(4.24,8.15),(9.07,11.84))):
        top=(5.979 if m.stage<3 else (2.74,4.211,5.81)[j] if m.stage==3 else (1.21,1.86,3.06)[j])
        partition(m,a,b,3.944,top,False)
    for x in (3.08,8.73):
        for s in (-1,1):
            y=3.99+s*1.843
            top=5.86
            if x<4 and m.stage>=2:
                top=3.116 if s>0 or m.stage>2 else 5.86
            if m.stage==4:
                top=.676 if x<4 else 1.414
            partition(m,y-1.8335,y+1.8335,x,top,True)
    radiator(m)
    if m.stage==4:
        return
    m.begin(None,"floor")
    r=m.stream("floor")
    for j in range(24):
        x=.25+j*.5
        limit=7.813
        if m.stage==3 and x<8.38:
            limit=max(.544,1.42+.711*x+r.uniform(-.482,.688))
        if m.stage==3 and x<1.78:
            continue
        drop=r.uniform(.061,.712) if limit<7.7 else 0.
        m.beam((x,.196,2.862),(x,limit,2.862-drop),.129,.211,"Oak",BEAM)
    for j in range(42):
        y=.288+j*.18
        x=.24
        if m.stage==3:
            x=max(2.15,(y-1.122)/.711+r.uniform(-.524,.91))
        m.box(((x+11.79)/2,y,2.984),(11.79-x,.177,.061),"Oak",mul(BEAM,r.uniform(.72,1.22)))
    if m.stage>=2:
        # A section of roof structure caught on the floor of the upper room.
        m.begin(None,"fallen frame")
        for j in range(5):
            x=(.71 if m.stage==2 else 5.59)+j*.515
            edge_y=6.93-j*.088 if m.stage==2 else 4.124+j*.247
            foot=3.054
            head=5.19 if m.stage==2 else 4.11
            m.beam((x,edge_y,foot),(x+.18,4.017,head),.152,.136,"Oak",mul(BEAM,.676))
        for j in range(4):
            d=.051+j*.218
            a=.71 if m.stage==2 else 5.59
            y0,y1=(6.93,6.58) if m.stage==2 else (4.124,5.112)
            def crosspiece(f):
                y=y0*(1-f)+y1*f
                return (a+2.06*f+.18*d,y*(1-d)+4.017*d,foot+(head-foot)*d+.062)
            m.beam(crosspiece((-.132,.37,-.07,.155)[j]),crosspiece((1.04,1.13,.72,1.11)[j]),
                   .081,.066,"Oak",BEAM)
