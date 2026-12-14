"""Hand-set village walks and winter borders in local metres east and north of each gate."""
from math import cos,sin,pi,ceil,hypot
from random import Random
from variation import seed
from home_mesh import Mesh,add,sub,mul,cross,unit
from sill_form import face

TURN=2*pi
BARK=(.099,.069,.038)
IRON=(.115,.121,.108)
STONE=(.316,.287,.249)
OCHRE=(.264,.127,.067)


def tile(m,r,quad,z,col,slot="Mineral",gap=.006,chip=.025):
    """Cut each corner separately with a worn upper arris and a dark bed joint."""
    mid=mul(tuple(map(sum,zip(*quad))),.25)
    border=[]
    for i,p in enumerate(quad):
        a=unit(sub(quad[i-1],p))
        b=unit(sub(quad[(i+1)%4],p))
        q=add(p,mul(add(a,b),gap))
        border.extend([add(q,mul(a,r.uniform(.24,1.15)*chip)),add(q,mul(b,r.uniform(.29,1.26)*chip))])
    if cross(sub((*border[1],0),(*border[0],0)),sub((*mid,0),(*border[1],0)))[2]<0:
        border.reverse()
    rise=r.uniform(-.009,.009)
    rings=[]
    for shrink,h in ((0,z-.10),(0,z-.009),(.006,z)):
        strip=[]
        for p in border:
            a=add(p,mul(unit(sub(mid,p)),shrink))
            strip.append((*a,h+rise*(a[0]-mid[0])))
        rings.append(strip)
    face(m,rings[-1],slot,col)
    for k in range(2):
        for i in range(8):
            a,b=rings[k:k+2]
            j=(i+1)%8
            face(m,(a[i],a[j],b[j],b[i]),slot,mul(col,.51 if k==0 else r.uniform(.71,1.07)))


def edge(m,r,a,b,width,z,col,material="Mineral"):
    n=mul(unit((a[1]-b[1],b[0]-a[0])),width*.5)
    tile(m,r,[sub(a,n),sub(b,n),add(b,n),add(a,n)],z,col,material,.004,.012)


def bezier(knots,t):
    pts=knots
    while len(pts)>1:
        pts=[add(mul(a,1-t),mul(b,t)) for a,b in zip(pts,pts[1:])]
    return pts[0]


def route(rec):
    end=sub(rec["toe"],rec["gate"])
    normal=rec["normal"]
    turn=abs(normal[1])>.05
    start=(-4.93,0.)
    path=[start,(-.51,-.17 if turn else 0.),add(end,mul(normal,2.34)),end]
    def at(t,s=0):
        centre=bezier(path,t)
        dx,dy=sub(bezier(path,t+.0001),bezier(path,t-.0001))
        return add(centre,mul(unit((-dy,dx)),s))
    return at,turn


def paving(m,rec,r):
    m.section("walk")
    at,turn=route(rec)
    half=rec["step_width"]*.5
    length=sum(hypot(*sub(at(t/80),at((t+1)/80))) for t in range(80))
    def width(t):
        return half+.022+(.148 if turn else .092)*sin(t*pi)+.13*(1-t)**5
    rows=round(length/(.171 if turn else .637))
    for k in range(rows):
        start,end=k/rows,(k+1)/rows
        def quad(a,b):
            return [at(t,s*width(t)) for t,s in ((start,a),(end,a),(end,b),(start,b))]
        # Broken bond setts on the corner. Each flag by the car takes half the width.
        n=5 if turn else 2
        spans=[-1]+[-1+2*(j+(.48 if k%2 and turn else 0.))/n for j in range(0 if k%2 and turn else 1,n)]+[1]
        face(m,[(*p,.009) for p in quad(-1,1)],"Soil",(.37,.315,.245))
        for a,b in zip(spans,spans[1:]):
            if turn:
                c=r.choice(((.32,.21,.157),(.261,.168,.124),(.236,.179,.141),(.271,.166,.106),(.222,.188,.159)))
            else:
                c=r.choice((STONE,(.246,.243,.235),(.333,.323,.294)))
            tile(m,r,quad(a,b),r.uniform(.023,.033),mul(c,r.uniform(.71,1.04)),
                 "Clay" if turn else "Mineral",.005,.013 if turn else .059)
    for s in (-1,1):
        n=round(length/(.415 if turn else .252))
        for j in range(n):
            a,b=[at(t,s*(width(t)+.06)) for t in (j/n,(j+1)/n)]
            edge(m,r,a,b,.108,r.uniform(.024,.047),mul(STONE if turn else OCHRE,r.uniform(.59,1.09)),
                 "Mineral" if turn else "Clay")
    # Tuck a stone riser under the front edge of the existing tread.
    a,b=at(1,-half+.018),at(1,half-.018)
    d=mul(rec["normal"],-.36)
    m.prism([(*p,-.018) for p in (a,b,add(b,d),add(a,d))],(0,0,.101),"Mineral",(.202,.183,.161))
    return at,turn


def mound(m,r,x,y,rx,ry,angle):
    """Uneven earth mounds feather below the lawn at the edge."""
    def point(t,u):
        a,b=t*rx*cos(u),t*ry*sin(u)
        return (x+a*cos(angle)-b*sin(angle), y+a*sin(angle)+b*cos(angle))
    count=40
    weights=[1.+.049*sin(i*TURN/count*5)+r.uniform(-.046,.046) for i in range(count)]
    rings=[]
    for t,z in ((.25,.083),(.61,.078),(.89,.038),(1.08,-.02)):
        ring=[(*point(t*w,i*TURN/count),z+r.uniform(-.014,.013)) for i,w in enumerate(weights)]
        for j in range(count):
            k=(j+1)%count
            c=mul((.83,.696,.523),r.uniform(.65,1.13))
            if not rings:
                face(m,[(x,y,.087),ring[j],ring[k]],"Soil",c)
            else:
                p=rings[-1]
                face(m,[p[j],ring[j],ring[k],p[k]],"Soil",c)
        rings.append(ring)
    return point


def branch(m,a,b,radius,col=BARK):
    m.tube(a,b,radius,"SillTint",col,5)


def sprig(m,r,start,axis,length,width,c):
    """One folded leaf with a raised midrib and a slightly twisted tip."""
    side=mul(unit(cross(axis,(0,0,1))),width)
    tip=add(start,mul(axis,length))
    tip=add(tip,(0,0,-length*r.uniform(.03,.26)))
    centre=add(add(start,mul(axis,.48*length)),(0,0,width*.27))
    for s in (-1,1):
        point=add(centre,mul(side,s))
        point=add(point,(0,0,-width*r.uniform(.12,.53)))
        col=mul(c,1.08 if s>0 else .79)
        face(m,(start,point,centre),"SillTint",mul(col,.86))
        face(m,(centre,point,tip),"SillTint",col)


def bush(m,r,x,y,size,kind):
    # Crowns are built from crossing woody stems and sprays of opposite leaves.
    base=(x,y,.044)
    palette=[(.081,.093,.033),(.036,.059,.024),(.086,.089,.049)] if kind=="privet" else [
             (.155,.077,.032),(.077,.078,.022),(.148,.121,.046),(.19,.102,.058)]
    for j in range(13):
        a=j*2.4+r.uniform(-.07,.07)
        radius=size*(.13+.26*(j/12))
        height=size*(.91-.36*(j/12)**2)*r.uniform(.81,1.09)
        centre=add(base,(cos(a)*radius,sin(a)*radius,height*.61))
        branch(m,base,centre,.009*size)
        for k in range(7):
            theta=k*2.4+a
            d=r.uniform(.038,.218)*size
            tip=add(centre,(d*cos(theta),d*sin(theta),r.uniform(.26,.54)*height))
            branch(m,centre,tip,.003*size)
            tone=mul(r.choice(palette),r.uniform(.68,1.37))
            for t in range(7):
                root=add(centre,mul(sub(tip,centre),.2+.13*t))
                az=t*2.4+theta
                leaf=unit((cos(az),sin(az),r.uniform(-.13,.99)))
                sprig(m,r,root,leaf,r.uniform(.079,.143)*size,.033*size,mul(tone,.53+.098*t))


def blades(m,r,x,y,size,hue):
    for _ in range(23):
        a=r.random()*TURN
        w=r.uniform(.0019,.0051)*size
        h=r.uniform(.085,.282)*size
        reach=r.uniform(.03,.197)*size
        foot=(x+r.uniform(-.045,.045),y+r.uniform(-.039,.039),.0)
        across=(-sin(a)*w,cos(a)*w,0)
        mid=add(foot,(cos(a)*reach*.31,sin(a)*reach*.31,h*.92))
        tip=add(foot,(cos(a)*reach,sin(a)*reach,h*(1.09-.43*reach/size/.197)))
        col=mul(hue,r.uniform(.63,1.54))
        face(m,[sub(foot,across),add(foot,across),add(mid,across),sub(mid,across)],"SillTint",mul(col,.57))
        face(m,[sub(mid,across),add(mid,across),tip],"SillTint",col)


def umbels(m,r,x,y,size):
    """Winter stems, branching seed heads and broken straw."""
    for j in range(11):
        a=r.uniform(0,TURN)
        h=r.uniform(.31,.73)*size
        foot=(x+r.uniform(-.117,.117),y+r.uniform(-.088,.088),.056)
        tip=add(foot,(.191*size*cos(a),.191*size*sin(a),h))
        colour=r.choice(((.147,.093,.049),(.238,.156,.079),(.22,.104,.051)))
        branch(m,foot,tip,.00323,colour)
        if j<3:
            continue
        for i in range(11):
            az=i*2.4
            off=(.067*size*r.uniform(.45,1.21))*(i/11)**.5
            p=add(tip,(off*cos(az),off*sin(az),(.059-.027*i/11)*size))
            c=mul(colour,r.uniform(.631,1.61))
            for v in range(4):
                theta=v*1.57+a
                end=add(p,(.022*cos(theta),.022*sin(theta),r.uniform(.007,.031)))
                edge=add(end,(-sin(theta)*.021,cos(theta)*.021,.003))
                face(m,(tip,end,edge),"SillTint",c)


def border(m,rec,key,shape,plants,edge_kind=None):
    m.section(key)
    r=Random(seed(rec["address"],key))
    x,y,rx,ry,a=shape
    point=mound(m,r,*shape)
    if edge_kind:
        count=round(2*pi*((rx+ry)/2)/.299)
        for j in range(count):
            p,q=[point(.952,t*TURN/count) for t in (j,j+1)]
            if edge_kind=="old" and r.random()<.13:
                continue
            edge(m,r,p,q,r.uniform(.081,.108),r.uniform(.058,.122),
                 mul(OCHRE if edge_kind=="old" else STONE,r.uniform(.57,1.24)),
                 "Clay" if edge_kind=="old" else "Mineral")
    for j in range(round(17*rx*ry)):
        u=r.uniform(0,TURN)
        px,py=point(r.uniform(.26,1.19),u)
        blades(m,r,px,py,r.uniform(.66,1.43),r.choice(((.095,.113,.052),(.202,.153,.062),(.155,.147,.102))))
    for j in range(round(50*rx*ry)):
        t=r.random()**.5
        p=(*point(t,r.uniform(0,TURN)),.098-.083*t**2+r.uniform(0,.024))
        a=r.uniform(0,TURN)
        sprig(m,r,p,(cos(a),sin(a),.09),r.uniform(.033,.111),.023,
              r.choice(((.201,.101,.032),(.08,.036,.014),(.231,.146,.074))))
    for off,side,size,kind in plants:
        px=x+off*cos(shape[4])-side*sin(shape[4])
        py=y+off*sin(shape[4])+side*cos(shape[4])
        if kind=="seed":
            umbels(m,r,px,py,size)
        elif kind=="tuft":
            blades(m,r,px,py,size,(.261,.185,.085))
        else:
            bush(m,r,px,py,size,kind)


def margins(m,r,at,low,high,amount):
    """Faint ground wear under stones. The dirt sinks into the grass at a ragged edge."""
    previous=None
    for k in range(amount+1):
        t=low+(high-low)*k/amount
        l,h=at(t,-.01),at(t,.01)
        centre=at(t,0.)
        side=unit(sub(h,l))
        w1,w2=at(t,-1.),at(t,1.)
        # Sink both ends of the strip below the ground to avoid a square cutoff.
        taper=max(0,1-min(k,amount-k)/4)
        ring=[]
        for sign,outer in ((-1,w1),(1,w2)):
            a=r.uniform(-.107,.162)+.11*sin(.63*k+sign)
            a=max(a,-.17*hypot(*sub(outer,centre)))
            b=add(outer,mul(side,a*sign))
            ring.append([(*add(b,mul(side,.18*sign)),-.012),(*b,.004-taper*.016),
                         (*add(centre,mul(sub(outer,centre),.729)),.007-taper*.018)])
        band=ring[0]+ring[1][::-1]
        if previous:
            for j in range(len(band)-1):
                c=mul((.933,.856,.693),r.uniform(.795,1.192))
                face(m,[previous[j],band[j],band[j+1],previous[j+1]],"Soil",c)
        previous=band
        if 4<=k<amount-4:
            for i in range(7):
                p=add(r.choice((w1,w2)),mul(side,r.uniform(-.279,.183)))
                a=r.uniform(0,TURN)
                height=r.uniform(.004,.013)
                colour=r.choice(((.224,.176,.132),(.129,.106,.074),(.08,.062,.034)))
                sprig(m,r,(*p,height),(cos(a),sin(a),.106),r.uniform(.023,.075),r.uniform(.009,.022),colour)


def paved_edges(m,rec,at,corner):
    r=Random(seed(rec["address"],"porch-gravel"))
    def surround(t,s):
        width=1.215 if not corner else 1.353
        p=at(t,s*width)
        if corner and s<0:
            # Between the road and the angled stoop, carry the old track into a gravel apron.
            p=add(p,(0,s*.977*min(1.,max(0.,t*1.592))))
        return p
    margins(m,r,surround,-.077,1.03,93)


def bench(m,r):
    # Faded painted slats, raised heads on the bolts, paired iron legs on stone pads.
    m.section("seat")
    x,y=6.72,5.63
    green=(.093,.147,.113)
    for s in (-1,1):
        xx=x+s*.618
        for k in (-1,1):
            edge(m,r,(xx-.161,y+k*.198),(xx+.161,y+k*.198),.237,.055,STONE)
            m.beam((xx,y+.136*k,.407),(xx,y+.206*k,.051),.048,.045,"Zinc",IRON)
        m.beam((xx,y-.208,.39),(xx,y+.23,.39),.055,.045,"Zinc",IRON)
        m.beam((xx,y-.132,.357),(xx,y-.259,.919),.049,.047,"Zinc",IRON)
        m.beam((xx,y+.188,.404),(xx,y+.166,.642),.033,.036,"Zinc",IRON)
        m.box((xx,y,.64),(.061,.397,.036),"Oak",(.286,.184,.088))
    for j in range(5):
        yy=y-.131+j*.081
        m.box((x,yy,.431), (1.741,.068,.037),"Enamel",mul(green,r.uniform(.72,1.28)))
        for _ in range(11):
            px=x+r.uniform(-.73,.73)
            m.box((px,yy+.032,.449), (r.uniform(.021,.193),.004,.0025),"Oak",(.251,.175,.086))
        for s in (-1,1):
            branch(m,(x+s*.619,yy,.447),(x+s*.619,yy,.454),.008,IRON)
    for j in range(4):
        yy=y-.159-j*.022
        h=.532+j*.101
        m.box((x,yy,h),(1.725,.031,.081),"Enamel",mul(green,r.uniform(.69,1.38)))
        for _ in range(17):
            px=x+r.uniform(-.744,.744)
            start=(px,yy+.016,h+r.choice((-1,1))*.039)
            m.beam(start,add(start,(r.uniform(.018,.108),0,r.uniform(-.004,.003))),
                   .003,r.uniform(.002,.005),"Oak",(.316,.207,.097))
        for s in (-1,1):
            branch(m,(x+s*.62,yy+.014,h),(x+s*.62,yy+.021,h),.008,IRON)


def flagstones(m,r,path,count,width):
    m.section("footpath")
    def centreline(t,s):
        dx,dy=sub(bezier(path,t+.001),bezier(path,t-.001))
        return add(bezier(path,t),mul(unit((-dy,dx)),s*width*.598))
    margins(m,r,centreline,-.01,1.015,4*count)
    for j in range(count):
        t=(j+.5)/count
        x,y=bezier(path,t)
        dx,dy=sub(bezier(path,t+.001),bezier(path,t-.001))
        w=mul(unit((-dy,dx)),width*r.uniform(.377,.51))
        off=r.uniform(-.179,.177)
        centre=add((x,y),mul(w,off))
        span=hypot(*sub(bezier(path,(j+1)/count),bezier(path,j/count)))
        if j>count*.55 and r.random()<.22:
            continue
        ux=mul(unit((dx,dy)),min(.371,span*r.uniform(.319,.439)))
        quad=[add(add(centre,mul(w,s*r.uniform(.76,1.128))),mul(ux,v*r.uniform(.78,1.09)))
              for s,v in [(-1,-1),(-1,1),(1,1),(1,-1)]]
        tile(m,r,quad,r.uniform(.012,.023),mul((.263,.244,.219),r.uniform(.54,.99)),"Mineral",.006,.074)


def clipped():
    return [(-1.64+i*.629,.116*sin(i*2.53),s,"privet") for i,s in enumerate((.714,.909,.96,.861,1.019,.757))]


def garden(rec):
    m=Mesh(None)
    def rng(name):
        return Random(seed(rec["address"],"yard/"+name))
    def bed(k,area,items,edging=None):
        border(m,rec,k,area,items,edging)
    at,corner=paving(m,rec,rng("walk"))
    paved_edges(m,rec,at,corner)
    if not corner:
        # The pink house fronts a narrow walled strip, with a sheltered seat around the bend.
        bed("gate",(.967,5.98,2.587,.737,1.555),clipped())
        bed("south gate",(1.087,-5.828,2.012,.841,1.448),
            [(-1,.063,.887,"privet"),(-.241,-.125,.991,"privet"),(.502,.066,.766,"privet"),(1.022,0,1.139,"seed")])
        bed("porch",(2.235,-2.006,.904,.422,1.667),
            [(-.495,0,.679,"rust"),(.046,.015,.755,"seed"),(.397,-.131,.572,"seed")],"old")
        bed("under sill",(2.197,3.69,1.087,.571,1.591),
            [(-.704,0,.93,"seed"),(-.263,-.06,1.17,"seed"),(.266,.039,.81,"rust"),(.713,-.071,.769,"tuft")],"old")
        bed("hedge end",(3.553,5.859,1.135,.516,.102),
            [(-.516,.031,.806,"privet"),(.127,.086,.739,"privet"),(.634,.012,.824,"seed")])
        bed("shade",(11.421,5.824,2.746,.609,.01),
            [(-2.14,0,1.039,"rust"),(-1.4,.043,.83,"seed"),(-.872,-.115,.98,"privet"),
             (-.204,0,.72,"seed"),(.081,.049,.875,"seed"),(.978,-.049,.88,"privet"),(1.72,0,.704,"rust")])
        bench(m,rng("seat"))
        flagstones(m,rng("side"),[(1.45,1.13),(1.12,6.94),(3.51,6.64),(7.724,6.522)],16,.782)
        bed("island",(10.33,10.17,2.58,1.146,-.314),
            [(-1.81,0,1.35,"rust"),(-1.1,.21,1.54,"privet"),(-.692,-.35,1.27,"privet"),(.048,.2,.98,"seed"),
             (.58,.162,1.23,"seed"),(.819,-.45,1.27,"seed"),(1.618,-.141,.902,"rust")])
    else:
        bed("under sedum",(5.158,4.018,2.68,.85,1.149),
            [(-1.852,0,.79,"seed"),(-1.446,.205,1.07,"seed"),(-.831,-.173,.959,"rust"),
             (-.008,.118,1.071,"seed"),(.491,.113,.97,"seed"),(1.152,.083,1.149,"seed"),(1.948,-.17,1.01,"rust")],"stone")
        bed("north",(1.548,6.64,2.713,1.084,1.196),
            [(-2.,0,1.11,"tuft"),(-1.666,-.192,.927,"seed"),(-1.,-.376,1.14,"rust"),
             (-.531,.482,.881,"seed"),(-.219,0,1.363,"rust"),(.557,.104,1.204,"rust"),(1.365,.107,1.35,"seed")])
        bed("south",(3.897,-3.832,2.986,1.038,-.418),
            [(-2.379,0,.703,"seed"),(-1.849,-.057,1.06,"seed"),(-1.398,.308,1.14,"rust"),
             (-.632,.034,1.272,"rust"),(.097,-.231,1.492,"rust"),(.485,.379,.92,"seed"),
             (1.171,.15,1.141,"seed"),(1.538,.006,.87,"seed"),(2.007,.18,.918,"tuft")],"stone")
        bed("east",(10.826,-3.804,3.562,.79,-.407),
            [(-3,.012,.84,"rust"),(-2.3,.1,1.029,"seed"),(-1.741,-.121,.978,"rust"),(-.553,0,.881,"rust"),
             (.083,.21,.712,"seed"),(.676,-.163,1.035,"seed"),(1.27,0,.972,"rust"),(2.14,-.046,.864,"seed")])
        bed("corner",(7.666,8.327,1.813,.864,.143),
            [(-1.101,0,.997,"seed"),(-.28,.088,1.137,"rust"),(.517,-.119,1.28,"rust"),(1.143,.146,.843,"seed")])
        flagstones(m,rng("barn"),[(2.299,1.786),(4.95,13.669),(9.575,10.959),(25.873,12.794)],42,.693)
    # Small loose tufts follow the joints. Keep both entrance centres bare.
    m.section("joints")
    r=rng("joints")
    for _ in range(65):
        t=r.uniform(.04,.98)
        p=at(t,r.choice((-1,1))*(.5*rec["step_width"]+r.uniform(.281,.657)))
        blades(m,r,*p,r.uniform(.221,.618),r.choice(((.124,.12,.048),(.138,.147,.076),(.226,.183,.074))))
    return m
