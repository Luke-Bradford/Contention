"""Containers and dormant plants for the house beside the parked car. Dimensions in metres."""
from math import cos,sin,pi
from random import Random
from home_mesh import Mesh,add,sub,mul,cross,unit
from variation import seed

PLACES={39:"ivy",40:"grass",50:"cut",51:"empty"}
IRON=(.093,.081,.073)
DIRT=(.04,.023,.013)


def face(m,pts,mat,col):
    i=len(m.points)
    m.points.extend(pts)
    m.face(range(i,i+len(pts)),mat,col)


def pot(m,rng,x,h,d,style="clay"):
    # Flared terracotta with a raised rim, a rolled edge and a mineral band.
    tint=mul((.451,.157,.079),rng.uniform(.59,1.14))
    shape=[(.57,0),(.595,.055),(.615,.085),(.602,.135),(.846,.731),(.863,.755),
           (.949,.775),(.951,.928),(.971,.946),(.969,.982),(.928,1.),(.844,.992),(.799,.893)]
    if style=="glazed":
        tint=(.073,.17,.15)
        shape=[(.621,0),(.637,.082),(.708,.104),(.914,.373),(.996,.736),(.94,.916),
               (.981,.95),(.942,1.),(.858,.979),(.864,.891)]
    elif style=="tin":
        tint=(.46,.43,.372)
        shape=[(.824,0),(.941,.023),(.945,.074),(.892,.094)]
        for row in range(1,8):
            z=.122+row*.093
            shape.extend([(.906,z-.017),(.943,z),(.898,z+.024)])
        shape.extend([(.89,.918),(.944,.936),(.958,.989),(.878,1),(.856,.96),(.846,.891)])
    mat={"glazed":"Glaze","tin":"Metal","clay":"Pottery"}[style]
    def pos(r,z,a):
        return x+r*d*cos(a),.065+r*d*sin(a),.034+h*z
    for (a,b),(c,e) in zip(shape,shape[1:]):
        factor=.61 if b<.135 else 1.14 if b>.927 else .92
        for k in range(24):
            l,r=2*pi*k/24,2*pi*(k+1)/24
            face(m,[pos(a,b,l),pos(a,b,r),pos(c,e,r),pos(c,e,l)],mat,mul(tint,factor))
    m.tube(pos(0,.827,0),pos(0,.898,0),d*(.812 if style=="clay" else .873),"Soil",DIRT,24)
    soil=Random(seed("pebbles",str(x)))
    for k in range(39):
        s=soil.uniform(.001,.007)
        p=pos(.73*soil.random()**.5,.894,soil.random()*2*pi)
        m.tube(p,add(p,(0,0,s*.73)),s,"Soil",mul(DIRT,soil.uniform(.6,3.9)),4)
    return pos(0,.898,0)


def reed(m,rng,a,angle,length,reach,w,col):
    # Leaves curve over under their own weight, with a small twist from base to tip.
    old=None
    turn=rng.uniform(-.548,.41)
    for i in range(8):
        t=i/7
        phi=angle+turn*t
        r=reach*(.27*t+.73*t*t)
        z=length*t-reach*.862*t*t*t
        v=add(a,(cos(phi)*r,sin(phi)*r,z))
        extent=w*(1.-t**1.7+.029)
        side=mul((-sin(phi),cos(phi),-.176*t),extent)
        pair=sub(v,side),add(v,side)
        if old:
            face(m,[old[0],pair[0],pair[1],old[1]],"Foliage",mul(col,.46+.55*t))
        old=pair


def tuft(m,rng,pos,size):
    for j in range(90):
        az=rng.uniform(-.585,pi+.515)
        h=rng.uniform(.104,.243)*size
        d=rng.uniform(.035,.277)*size
        col=rng.choice(((.162,.137,.048),(.338,.215,.079),(.134,.123,.056),(.222,.168,.092)))
        start=add(pos,(rng.uniform(-.033,.033),rng.uniform(-.024,.027),-.008))
        reed(m,rng,start,az,h,d,rng.uniform(.0011,.0037)*size,col)
    for j in range(8):
        a=rng.uniform(.07,pi-.07)
        b=add(pos,mul((.094*cos(a),.063*sin(a),rng.uniform(.18,.33)),size))
        m.tube(pos,b,.00132,"Foliage",(.157,.096,.034),5)
        m.tube(b,add(b,(.022*cos(a),.022*sin(a),.038)),.00092,"Foliage",(.24,.153,.048),3)
        for k in range(9):
            phi=2.4*k
            t=add(b,(.0024*k*cos(a),.0024*k*sin(a),.0042*k))
            tip=add(t,(.0061*cos(phi),.0061*sin(phi),.014))
            m.tube(t,tip,.0015,"Foliage",(.24,.152,.092),3)


def leaf(m,rng,base,heading,length):
    # Five lobes about a cupped midrib, the tip folds over a little.
    d=unit(heading)
    right=unit(cross(d,(0,1,.29)))
    n=cross(d,right)
    col=mul(rng.choice(((.043,.069,.023),(.071,.109,.042),(.121,.127,.048),
                        (.123,.076,.032),(.06,.081,.039))),rng.uniform(.78,1.23))
    mid=add(base,mul(d,length*.285))
    spread=rng.uniform(.566,1.04)
    twist=rng.uniform(-.34,.34)
    lean=rng.uniform(-.126,.126)
    edge=[]
    lobes=((0,0),(-.215,-.068),(-.37,-.011),(-.513,.026),(-.404,.184),(-.328,.219),
           (-.404,.391),(-.523,.538),(-.31,.494),(-.205,.511),(-.15,.73),(-.053,.864),
           (0,1),(.07,.838),(.175,.644),(.203,.486),(.342,.484),(.5,.507),(.382,.353),
           (.336,.211),(.424,.14),(.467,.047),(.246,.008),(.142,-.066))
    for x,y in lobes:
        if x:
            x=x*spread+rng.uniform(-.041,.041)
            y+=rng.uniform(-.038,.047)
        bend=.318*abs(x)-.208*y*y+twist*x*y+rng.uniform(-.014,.014)
        x+=y*y*lean
        edge.append(add(base,mul(add(add(mul(right,x),mul(d,y)),mul(n,bend)),length)))
    for i,a in enumerate(edge):
        face(m,(mid,a,edge[(i+1)%len(edge)]),"Blade",mul(col,rng.uniform(.957,1.034)))
    for i in (3,7,12,17,21):
        a=add(mid,mul(n,.00014))
        p=add(a,mul(sub(edge[i],mid),.827))
        side=mul(unit(cross(sub(p,a),n)),length*.013)
        face(m,(sub(a,side),p,add(a,side)),"Foliage",mul(col,1.91))


def ivy(m,rng):
    for j in range(18):
        x=rng.uniform(-.342,.338)
        drift=rng.uniform(-.17,.184)
        length=rng.uniform(.118,.496) if j<11 else rng.uniform(.04,.16)
        height=rng.uniform(.061,.134)
        count=int(6+length*16)
        last=(x,.106,.197)
        for k in range(count):
            t=(k+1)/count
            z=.206+height*sin(min(1,t*1.14)*pi)-length*t*t
            y=.108+.161*min(1,t*3.1)+rng.uniform(-.016,.016)
            b=(x+drift*t+.019*sin(9*t+j),y,z)
            m.tube(last,b,.0027*(1-.58*t),"Foliage",(.091,.084,.039),5)
            last=b
            s=1 if (k+j)%2 else -1
            a=add(b,(.022*s,.014,rng.uniform(-.012,.016)))
            m.tube(b,a,.0016,"Foliage",(.127,.112,.039),4)
            leaf(m,rng,a,(s*rng.uniform(.26,1.),rng.uniform(.044,.891),.67-1.68*t+rng.uniform(-.57,.29)),
                 rng.uniform(.037,.078)*(1-.26*t))


def wood(m,rng):
    # Brackets turn behind the drip. Return the lower arms to the wall.
    for x in (-.287,.287):
        m.box((x,.118,.047),(.026,.026,.253),"Metal",IRON)
        m.box((x,.101,-.097),(.028,.186,.024),"Metal",IRON)
        m.beam((x,.18,-.097),(x,.234,.043),.019,.019,"Metal",IRON)
        m.box((x,.18,-.028),(.026,.019,.139),"Metal",IRON)
        m.tube((x,.018,-.179),(x,.034,-.179),.011,"Metal",IRON)
        m.box((x,.014,-.137),(.034,.03,.161),"Metal",IRON)
    for side in (-1,1):
        for row in range(2):
            c=mul((.381,.269,.148),rng.uniform(.74,1.16))
            m.box((0,.124+side*.092,.101+.081*row),(.813,.017,.079),"Timber",c)
        m.box((.395*side,.124,.139),(.018,.174,.158),"Timber",(.308,.221,.104))
        m.box((.288*side,.228,.134),(.025,.01,.171),"Metal",IRON)
        for h in (.091,.192):
            m.tube((.288*side,.224,h),(.288*side,.237,h),.0041,"Metal",(.262,.162,.091))
    m.box((0,.122,.192),(.774,.165,.026),"Soil",DIRT)


def build(site,code):
    m=Mesh(None)
    rng=Random(seed(site,"winter-box/"+str(code)))
    design=PLACES[code]
    m.section(design)
    if design=="empty":
        return m
    if design=="ivy":
        wood(m,rng)
        ivy(m,rng)
    elif design=="grass":
        for x,h,r in ((-.217,.139,.088),(.141,.197,.116)):
            tuft(m,rng,pot(m,rng,x,h,r),h*5.37)
    else:
        for x,h,r,style in ((-.233,.095,.065,"clay"),(-.065,.167,.068,"tin"),(.199,.177,.102,"glazed")):
            a=pot(m,rng,x,h,r,style)
            if style=="tin":
                for _ in range(32):
                    reed(m,rng,a,rng.uniform(-.32,pi+.26),rng.uniform(.034,.123),rng.uniform(.013,.079),
                         .0028,(.114,.131,.037))
            if x>0:
                for j in range(18):
                    v=add(a,(rng.uniform(-.057,.057),rng.uniform(-.047,.04),rng.uniform(.059,.164)))
                    m.tube(a,v,.0035,"Timber",(.173,.115,.068),5)
                    for s in (-1,1):
                        leaf(m,rng,v,(s*.61,.56,rng.uniform(-.44,.72)),rng.uniform(.021,.051))
    return m
