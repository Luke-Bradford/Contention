"""Two aging tiled roofs, gutters, roof lights and a lean-to timber porch."""
from math import cos,sin,pi,hypot
from home_mesh import add,mul
from rose_house import SAGE,STONE,CLAY,STEEL,ZINC,IVORY,WALNUT,WINE,masonry

# Start, end, ridge line, to eave, survey height, sag at the centre.
RANGES=((- .325,12.31,4.,4.,9.,.046),(11.974,20.304,5.,3.,6.,.029))


def level(i,x,q):
    start,end,_,span,peak,bow=RANGES[i]
    return peak-.107-abs(q)*2.812/span-bow*sin(pi*(x-start)/(end-start))


def tiles(m,i,sign):
    start,end,y,half,_,_=RANGES[i]
    run=half+.329
    n=round((end-start)/.216)
    rows=round(hypot(run,run*2.812/half)/.323)
    pitch=(end-start)/n
    label=f"roof/{i}/{sign}/clay"
    m.begin(None,label)
    repair=(9.658,1.177) if i==0 else (14.71,2.25)
    for row in range(rows):
        rng=m.roll(label+"/"+str(row))
        near=run*(1-row/rows)+.051
        far=run*(1-(row+1)/rows)
        for k in range(n):
            l=start+pitch*k
            t=(l+pitch*.5)
            slipped=rng.random()<.012
            replaced=sign>0 and hypot(t-repair[0],(near+far)*.5-repair[1])<rng.uniform(.571,.858)
            toe=near+rng.uniform(-.007,.008)+.029*slipped+.006*sin(k*.644+row*.277)
            offset=rng.uniform(-.003,.003)+.014*slipped
            colour=(.454,.177,.073) if replaced else ((.195,.087,.058) if i else CLAY)
            factor=rng.uniform(.812,1.133)
            # Soot plume, sheltered first row, lichen on the wing and some mismatched stock.
            if sign>0:
                vein=abs(t-(9.842 if not i else 17.42))+.109*sin(2.16*toe)
                factor*=1-.497*max(0,1-vein/.89)*min(1,max(0,toe-.64))
            factor*=.778 if row==0 else 1
            if i and sign>0:
                factor*=.853+.141*cos(.913*t+toe)*sin(3.248*toe)
            if rng.random()<.018:
                factor*=rng.uniform(.471,1.392)
            base=len(m.points)
            for q,d in ((toe,.034),(far,.009),(toe,-.002)):
                for f,z in ((0,.016),(.19,.038),(.353,.011),(.711,0),(1,.017)):
                    x=l+pitch*f
                    m.points.append((x,y+sign*q,level(i,x,q)+d+z+offset))
            for a in range(4):
                for band in ((a,a+1,a+6,a+5),(a+10,a+11,a+1,a)):
                    m.face([base+t for t in (band if sign<0 else band[::-1])],"Clay",mul(colour,factor))


def stack(m,i):
    x,y=(9.842,4.81) if not i else (17.42,5.783)
    z=9.396 if not i else 6.562
    m.begin(None,f"roof/{i}/stack")
    m.box((x,y,z-.874),(.672,.476,1.661),"Brick",(.797,.613,.529))
    for h,b in ((z-.162,.754),(z-.074,.82)):
        m.box((x,y,h),(b,b-.184,.098),"Mineral",STONE)
    for dx in (-.168,.168) if i==0 else (0,):
        for a,b,r,col in ((-.037,.291,.105,CLAY),(.243,.312,.127,WINE),(.312,.314,.087,(.016,.013,.012))):
            m.tube((x+dx,y,z+a),(x+dx,y,z+b),r,"Clay",col,16)
    ridge=RANGES[i][2]
    m.prism([(x+u,y+v,level(i,x+u,y+v-ridge)+.078)
             for u,v in ((-.479,-.41),(.479,-.41),(.479,.449),(-.479,.449))],
            (0,0,.033),"Zinc",ZINC)
    for s in (-1,1):
        m.beam((x+.358*s,y-.309,level(i,x,y-.309-ridge)+.161),
               (x+.358*s,y+.299,level(i,x,y+.299-ridge)+.161),.267,.051,"Zinc",ZINC,axis=(1,0,0))
        h=level(i,x,y+.25*s-ridge)+.178
        m.box((x,y+.252*s,h),(.772,.054,.216),"Zinc",(.276,.257,.226))


def skylight(m,x,q):
    i=0
    m.begin(None,"roof/0/light")
    def at(a,b,h):
        return (x+a,4+q+b,level(i,x+a,q+b)+h)
    for w,r,h,col in ((.545,.52,.082,ZINC),(.427,.412,.126,STEEL),(.366,.348,.156,(.048,.077,.084))):
        m.prism([at(a*w,b*r,h) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],(0,0,.036),"Zinc",col)
    for s in (-1,1):
        m.beam(at(.392*s,-.393,.19),at(.392*s,.393,.19),.056,.058,"Zinc",ZINC,axis=(1,0,0))
        m.beam(at(-.419,.385*s,.19),at(.419,.385*s,.19),.074,.059,"Zinc",ZINC)
    m.beam(at(-.381,0,.192),at(.381,0,.192),.043,.055,"Zinc",ZINC)


def gutters(m,i,sign):
    start,end,y,half,_,_=RANGES[i]
    run=half+.329
    idx=4*i+(2 if sign>0 else 0)
    w=m.rows[idx]
    m.begin(idx,"gutter")
    x=m.p(w["pipes"][0],0,0)[0]
    def g(a):
        return level(i,a,run)-.056+.014*abs(a-x)/(end-start)
    count=round((end-start)/.748)
    for j in range(count):
        u=start+(end-start)*j/count
        v=start+(end-start)*(j+1)/count
        for a in (u,):
            m.box((a,y+sign*(run+.065),g(a)-.014),(.042,.196,.023),"Zinc",STEEL)
        m.tube((u,y+sign*(run+.099),g(u)),(v,y+sign*(run+.099),g(v)),.074,"Zinc",ZINC,12)
        m.tube((u,y+sign*(run+.167),g(u)+.037),(v,y+sign*(run+.167),g(v)+.037),.012,"Zinc",STEEL)
    h=g(x)
    route=[m.p(w["pipes"][0],z,d) for z,d in ((h,.428),(h-.137,.428),(h-.437,.131),
                                                        (.55,.131),(.375,.286),(.309,.463))]
    for a,b in zip(route,route[1:]):
        m.tube(a,b,.062,"Zinc",(.267,.271,.243),12)
    for a in route[1:-1]:
        m.tube(add(a,(0,0,-.022)),add(a,(0,0,.026)),.07,"Zinc",STEEL,12)
    for z in (.797,h-.597,1.712) if i else (.77,2.715,4.007,h-.626):
        cut=m.p(w["pipes"][0],z,.13)
        m.tube(cut,add(cut,(0,0,.026)),.07,"Zinc",ZINC,12)
        m.board(w["pipes"][0],z+.013,.071,.074,.041,.154,"Zinc",STEEL)


def covering(m,i):
    start,end,y,half,peak,_=RANGES[i]
    run=half+.329
    count=round((end-start)/.634)
    for sign in (-1,1):
        m.begin(None,f"roof/{i}/{sign}/bed")
        for j in range(count):
            l=start+(end-start)*j/count
            r=start+(end-start)*(j+1)/count
            m.prism([(a,y+q*sign,level(i,a,q)-.147) for a,q in ((l,0),(r,0),(r,run),(l,run))],
                    (0,0,.14),"Oak",(.131,.082,.048))
            p=l+.14
            m.beam((p,y+sign*(half-.236),level(i,p,half-.236)-.173),
                   (p,y+sign*(run-.047),level(i,p,run-.047)-.173),.083,.132,"Oak",WALNUT,axis=(1,0,0))
            m.beam((l,y+sign*run,level(i,l,run)-.079),(r,y+sign*run,level(i,r,run)-.079),
                   .061,.207,"Oak",(.23,.11,.045))
        for x in (start,end) if not i else (end,):
            for dz,h,w,mat,col in ((-.024,.211,.055,"Oak",WALNUT),(.107,.048,.101,"Zinc",ZINC)):
                m.beam((x,y,level(i,x,0)+dz),(x,y+sign*run,level(i,x,run)+dz),h,w,mat,col,axis=(1,0,0))
        tiles(m,i,sign)
        gutters(m,i,sign)
    m.begin(None,f"roof/{i}/caps")
    n=round((end-start)/.309)
    rng=m.roll(m.tag)
    for k in range(n):
        x=start+k*(end-start)/n
        b=x+(end-start)/n+.014
        m.tube((x,y,level(i,x,0)+.008),(b,y,level(i,b,0)+.008),.099,"Clay",mul(CLAY,rng.uniform(.635,.948)),14)
    stack(m,i)


def porch(m):
    m.begin(3,"porch")
    x=5.
    for s in (-1,1):
        u=x+s*.687
        m.board(u,2.68,.496,.102,.135,1.034,"Enamel",SAGE)
        m.board(u,2.268,.081,.126,.906,.162,"Enamel",SAGE)
        m.beam(m.p(u,1.879,.101),m.p(u,2.649,.843),.105,.113,"Oak",WALNUT,axis=(0,1,0))
        m.board(u,2.603,.956,.141,.096,.137,"Enamel",IVORY)
        for h in (1.934,2.467):
            m.tube(m.p(u,h,.143),m.p(u,h,.19),.017,"Zinc",STEEL)
    # Standing-seam awning with sloping zinc cheeks and a folded drip lip.
    for j in range(6):
        l=x-1.026+j*.342
        m.prism([m.p(a,3.018-d*.265,d) for a,d in ((l,-.033),(l+.342,-.033),(l+.342,1.128),(l,1.128))],
                (0,0,.038),"Zinc",mul(ZINC,.72+.097*sin(j)))
        m.beam(m.p(l,3.062,0),m.p(l,2.769,1.129),.018,.052,"Zinc",STEEL,axis=(0,1,0))
    m.board(x,2.704,1.121,2.095,.082,.051,"Zinc",(.201,.193,.172))
    m.board(x,2.663,1.015,2.019,.117,.071,"Oak",WALNUT)
    # Red enamel mailbox with lid and inset name card. Wall-mounted lamp at head height.
    m.board(x-1.124,1.406,.093,.349,.397,.187,"Zinc",WINE)
    m.board(x-1.124,1.604,.115,.39,.068,.236,"Zinc",(.307,.039,.022))
    m.board(x-1.124,1.538,.188,.272,.034,.016,"Zinc",(.024,.016,.012))
    m.board(x-1.124,1.457,.194,.172,.063,.009,"Enamel",IVORY)
    m.board(x,2.497,.094,.076,.092,.188,"Zinc",STEEL)
    for a,b,r,mat,col in ((2.472,2.546,.146,"Zinc",STEEL),(2.343,2.481,.081,"Enamel",IVORY),
                          (2.327,2.351,.095,"Zinc",STEEL)):
        m.tube(m.p(x,a,.165),m.p(x,b,.165),r,mat,col,12)


def assemble(doc):
    m=masonry(doc)
    for i in range(2):
        covering(m,i)
    skylight(m,3.233,2.294)
    skylight(m,7.447,2.277)
    porch(m)
    return m
