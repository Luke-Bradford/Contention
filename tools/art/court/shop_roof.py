"""Mineral felt, repairs, roof furniture and the later steel-roofed store."""
from math import pi,sin,cos
from shop_front import build_shell,canopy,lettering,goods,INK,MAROON,DULL,ZINC,SAGE,TEAL,CREAM,mul
from shop_plan import top


def felt(m):
    m.begin(None,"felt")
    # Rolls terminate at a raised perimeter flashing and meet staggered butt joints.
    rng=m.roll("felt")
    for i in range(10):
        x=.37+.926*i
        div=rng.uniform(3.,10.)
        for a,b in ((.35,div),(div,13.65)):
            colour=rng.choice(((.171,.167,.144),(.142,.142,.133),(.128,.131,.124)))
            m.box((x+.463,(a+b)/2,7.513),(.926,b-a,.056),"Felt",colour)
            m.box((x+.023,(a+b)/2,7.544),(.064,b-a,.016),"Felt",.077)
        m.box((x+.46,div,7.55),(.922,.052,.02),"Felt",.082)
    for x,y,w,d in ((2.471,8.084,1.472,2.796),(7.756,3.586,2.824,1.052),(6.39,3.168,.679,.894),
                    (2.756,6.479,.934,.703),(1.923,8.549,.525,.463)):
        m.box((x,y,7.569+.014*(x<2 or y<3.5)),(w,d,.022),"Felt",(.086,.089,.083))
    for w in "WNES":
        m.begin(w,"coping")
        lo,hi=(0,14) if w in "WE" else (.367,9.633)
        m.board((lo+hi)/2,7.652,-.393,hi-lo,.236,.058,"Felt",.133)
        n=12 if w in "WE" else 8
        run=(hi-lo)/n
        for i in range(n):
            u=lo+run*(i+.5)
            m.board(u,7.961,-.19,run-.009,.081,.493,"Cement",rng.uniform(.573,.761))
            m.board(u,7.917,.063,run-.006,.051,.024,"Metal",ZINC)


def stack(m,x,y,h):
    m.begin(None,"flue")
    m.box((x,y,7.694),(1.133,.844,.274),"Metal",DULL)
    m.box((x,y,7.592), (1.398,1.077,.085),"Felt",.068)
    m.box((x,y,7.615+h/2),(.952,.681,h),"Brick",(.74,.621,.51))
    m.box((x,y,7.633+h),(1.113,.794,.093),"Cement",.629)
    for s in (-1,1):
        a=x+.217*s
        m.tube((a,y,7.65+h),(a,y,7.927+h),.166,"Metal",DULL,12)
        m.tube((a,y,7.926+h),(a,y,7.932+h),.148,"Paint",(.024,.022,.018),12)
        for i in (-1,1):
            m.box((a+.142*i,y,7.961+h),(.023,.047,.198),"Metal",INK)
        m.tube((a,y,8.054+h),(a,y,8.109+h),.234,"Metal",DULL,12)


def rooftop(m):
    stack(m,7.375,10.735,1.448)
    stack(m,3.305,2.173,.854)
    m.begin(None,"aerial")
    x,y=8.403,10.848
    m.tube((x,y,7.528),(x,y,10.326),.037,"Metal",DULL)
    for i in (-1,1):
        m.box((8.113,y,8.345+i*.181),(.778,.061,.063),"Metal",DULL)
    for z in (9.466,10.237):
        m.tube((x-.448,y-.609,z),(x+.783,y+1.073,z),.023,"Metal",DULL)
        for j in range(7):
            a,b=x-.434+.196*j,y-.589+.269*j
            r=.562-j*.041
            m.tube((a-r,b+.732*r,z+.018),(a+r,b-.732*r,z+.018),.014,"Metal",ZINC,6)
    for x,y in ((6.13,1.565),(8.675,5.29),(1.161,10.887)):
        m.box((x,y,7.612),(.612,.651,.137),"Felt",.083)
        m.tube((x,y,7.608),(x,y,8.028),.103,"Metal",ZINC,12)
        m.tube((x,y,8.018),(x,y,8.094),.151,"Metal",DULL,12)
    m.box((6.428,6.91,7.744),(1.481,1.713,.424),"Cement",.446)
    m.box((6.428,6.91,7.983),(1.563,1.826,.128),"Metal",(.217,.262,.235))
    for j in range(7):
        m.box((5.842+.201*j,6.91,8.052),(.024,1.727,.029),"Metal",ZINC)
    for u in (6.1,6.77):
        m.box((u,6.015,7.942),(.116,.115,.155),"Metal",INK)


def annex(m):
    m.begin(None,"shed roof")
    for x in (10.11,11.816,13.691,15.43,17.118,17.882):
        m.box((x,10,top("stockS",x)-.136),(.157,8.456,.239),"Wood",(.292,.218,.156))
    # Broken groups of pressed steel panels follow the mono pitch across the yard.
    def z(x):
        return top("stockS",x)+.039
    for i in range(11):
        y=5.656+i*.79
        split=13.97 if i<6 else 14.286
        for x0,x1 in ((9.968,split),(split,18.23)):
            col=(.448,.483,.452) if i in (3,4) and x0>11 else ( .231,.224,.184)
            shade=mul(col,m.roll(f"stock/{i}/{x0}").uniform(.824,1.187))
            m.prism([(a,b,z(a)) for a,b in ((x0,y),(x1,y),(x1,y+.79),(x0,y+.79))],
                     (0,0,.035),"Sheet",shade)
            for j in range(5):
                v=y+.078+j*.158
                m.beam((x0,v,z(x0)+.046),(x1,v,z(x1)+.046),.032,.033,"Sheet",shade)
        m.box((split,y+.395,z(split)+.042),(.119,.791,.056),"Metal",DULL)
    m.box((10.025,10,4.523),(.181,8.731,.173),"Metal",ZINC)
    m.box((18.262,10,3.444),(.16,8.689,.125),"Metal",DULL)
    for y in (5.666,14.336):
        m.beam((9.983,y,z(10)),(18.276,y,z(18.276)),.099,.189,"Metal",DULL)
    m.begin("E","service")
    m.board(3,2.74,.486,2.102,.074,1.057,"Metal",DULL)
    for u in (2.078,3.931):
        m.tube(m.p(u,2.326,0),m.p(u,2.71,.912),.019,"Metal",DULL)
    m.board(1.318,1.641,.118,.579,.836,.269,"Enamel",(.331,.386,.332))
    for z in (1.352,1.398,1.447):
        m.board(1.317,z,.26,.326,.021,.033,"Metal",DULL)
    m.tube(m.p(1.312,2.052,.098),m.p(1.312,3.483,.098),.022,"Metal",DULL)
    m.begin("S","equipment")
    for x in (7.25,8.36):
        m.board(x,3.213,.259,.991,.662,.476,"Enamel",(.591,.62,.549))
        m.tube(m.p(x+.161,3.21,.497),m.p(x+.161,3.21,.528),.271,"Metal",INK,20)
        for i in range(-6,7):
            m.board(x+.16,3.21+i*.042,.541,2*(.271**2-(i*.042)**2)**.5,.011,.016,"Metal",ZINC)
        for i in (-1,1):
            m.board(x+i*.335,2.862,.251,.057,.072,.543,"Metal",DULL)
        m.tube(m.p(x-.511,3.024,.184),m.p(x-.511,2.095,.184),.024,"Enamel",CREAM)
        m.tube(m.p(x-.511,2.095,.184),m.p(x-.511,1.941,-.06),.024,"Enamel",CREAM)
    for w,span,z in (("S",10,4.342),("N",10,4.274)):
        m.begin(w,"feed")
        for u in (.421,span-.385):
            m.board(u,z,.042,.141,.174,.135,"Metal",DULL)
            m.tube(m.p(u,z,.07),m.p(u,z+.499,.07),.018,"Enamel",CREAM)
            m.tube(m.p(u,z+.499,.07),m.p(u,z+.54,-.014),.018,"Enamel",CREAM)
        for j in range(2):
            last=None
            for i in range(22):
                x=.421+i*(span-.806)/21
                p=m.p(x,z-.187*abs(sin(i*pi/10.5))+.056*j,.083)
                if last:
                    m.tube(last,p,.012,"Metal",INK,5)
                last=p


def service_box(m):
    # Match the existing map wire. This metal casting sits on solid plaster.
    m.begin("W","service box")
    m.board(4.987,4.991,.061,.285,.361,.127,"Metal",DULL)
    m.board(4.987,4.991,.127,.268,.326,.031,"Enamel",(.271,.296,.263))
    m.board(4.987,5.181,.081,.312,.036,.203,"Metal",ZINC)
    for y in (4.89,5.083):
        for z in (4.863,5.11):
            m.tube(m.p(y,z,.132),m.p(y,z,.161),.013,"Metal",ZINC,6)
    m.tube(m.p(5.019,5.014,.126),m.p(5.019,5.014,.214),.071,"Metal",INK,12)
    m.tube(m.p(5.019,5.014,.19),m.p(5.019,5.014,.231),.054,"Enamel",DULL,12)
    m.tube(m.p(4.928,4.823,.054),m.p(4.928,4.04,.054),.024,"Metal",DULL)
    for z in (4.661,4.248):
        m.board(4.928,z,.046,.112,.036,.081,"Metal",ZINC)


def assemble():
    m=build_shell()
    lettering(m)
    canopy(m)
    goods(m)
    felt(m)
    rooftop(m)
    annex(m)
    service_box(m)
    return m
