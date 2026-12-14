"""Original forward-control truck and utility bodies for the terrain demo."""
from math import sin,cos,pi
from pool_mesh import Panels,badge,locker,wheels


def cabin(m,rear,nose,w,floor,roof):
    high=roof-floor
    belt=floor+high*.52
    slope=.28 if m.team in ('adc','psa') else .145
    length=nose-rear
    centre=(rear+nose)/2
    m.box((centre,0,(floor+belt)/2),(length,w*2,belt-floor),0)
    m.box((rear+.025,0,(belt+roof)/2),(.075,2*w,roof-belt),6)
    m.box((centre-slope/2,0,roof),(length-slope+.10,2*w+.094,.093),0)
    m.box((centre-.23,0,roof+.056),(.62,.65,.035),14)
    m.box((nose+.023,0,floor+.43*high*.52),(.084,1.12*w,.345*high),2,edge=11)
    for j in range(-2,3):
        m.box((nose+.072,j*w*.242,floor+.22*high),(.023,.028,.33*high),11)
    for s in (-1,1):
        y=s*w
        # A trapezoidal pane, separate seals, sill, mirror arms and wipers.
        l,r=sorted((s*.023,s*(w-.06)))
        m.face([(nose,l,belt),(nose,r,belt),(nose-slope,r,roof),(nose-slope,l,roof)],4)
        m.tube((nose+.016,l,belt),(nose-slope+.008,l,roof),.026,0)
        m.tube((nose+.018,r,belt),(nose-slope+.006,r,roof),.026,0)
        m.tube((nose+.014,.33*y,belt),(nose+.016-slope*.25,.73*y,belt+(roof-belt)*.25),.012)
        m.tube((nose+.017-slope*.25,.45*y,belt+(roof-belt)*.25),
               (nose+.017-slope*.25,.91*y,belt+(roof-belt)*.25),.014)
        m.box((nose+.04,.797*y,floor+.175),(.115,.306*w,.216),10,edge=11)
        m.box((nose+.058,.78*y,belt-.124),(.074,.30*w,.096),11)
        m.box((centre-.038,y*1.011,(floor+belt)*.5),(length-.27,.032,belt-floor-.057),5,edge=11)
        pts=[(rear+.04,y,belt),(nose-.02,y,belt),(nose-slope,y,roof),(rear+.04,y,roof)]
        m.face(pts[::(-s)],4)
        m.box((rear+.095,y,(belt+roof)*.5),(.125,.086,roof-belt),0)
        m.box((rear+length*.31,y*1.004,(belt+roof)/2),(.054,.049,roof-belt),11)
        m.tube((nose-slope,y,roof),(nose,y,belt),.048,0)
        for h in (.11,.33):
            m.tube((nose-.124,y,belt+h),(nose-.074,y+.24*s,belt+h+.04),.014)
        m.box((nose-.058,y+.235*s,belt+.258),(.076,.212,.354),11,edge=11)
        m.box((nose-.104,y+.235*s,belt+.258),(.018,.19,.322),4)
        badge(m,centre-.04,y+s*.037,floor+.227,.418)
        m.box((rear-.101,y*.87,(belt+roof)*.5),(.17,.234,roof-belt),2)
        for j in (0,1):
            m.box((centre-.46,y+.023*s,floor-.069-j*.191),(.557,.21,.049),15,edge=11)
            m.box((centre-.46,y-.048*s,floor-.142),(.383,.03,.296),11)
        for a in (-.635,.635):
            m.box((centre+a*.87,y+s*.013,(floor+belt)/2),(.04,.05,belt-floor-.1),0)
        m.box((nose+.129,.865*y,floor-.182),(.176,.173,.109),11)
    m.box((nose+.043,0,floor-.163),(.26,w*2+.10,.244),12,edge=11)
    m.box((nose+.175,0,floor-.165),(.022,.42,.105),11)
    for j in range(3):
        m.box((rear+.24+j*.27,0,roof+.062),(.053,1.78*w,.051),0)


def running(m,rear,front,axles,w,r,rise=0,make_wheels=wheels):
    centre=(front+rear)/2
    length=front-rear
    m.box((centre,0,.89*r+.22),(length,1.22,.38),11,edge=11)
    for s in (-1,1):
        y=s*w
        m.box((centre,.68*y,1.65*r),(length,.11,.21),15,edge=11)
        for x in axles:
            for a,b in [(-.71,-.47),(-.47,.47),(.47,.71)]:
                za=2.14*r+rise if abs(a)<.5 else 1.34*r
                zb=2.14*r+rise if abs(b)<.5 else 1.34*r
                m.face([(x+a,y-s*.49,za),(x+b,y-s*.49,zb),(x+b,y+s*.02,zb),(x+a,y+s*.02,za)][::s],12,.054)
            m.box((x-.708,y-s*.215,.89*r),(.05,.43,.88*r),9,edge=11)
        m.box((rear-.019,y*.79,.85),(.1,.37,.15),11)
        for j in (0,1):
            m.box((rear-.08,y*(.74+j*.135),.85),(.05,.081,.086),16)
    for x in axles:
        m.tube((x,-w+.14,r),(x,w-.14,r),.124,11)
    m.box((rear,0,.68),(.17,2*w,.12),12)
    make_wheels(m.team,axles,w-.218,r)


def bed(m,back,end,w,z,high,sections=5):
    length=end-back
    x=(back+end)/2
    m.box((x,0,z-.089),(length,2*w,.18),15,edge=11)
    m.box((back,0,z+high*.5),(.077,w*2,high),6)
    for s in (-1,1):
        y=s*w
        for j in range(sections):
            ht=z+high*.5
            m.box((back+(j+.5)*length/sections,y,ht),(length/sections-.022,.052,high),6)
            m.box((back+j*length/sections,y+s*.037,ht),(.066,.072,high+.08),12)
            m.box((back+j*length/sections,y+s*.081,z+.107),(.092,.053,.19),11)
        m.box((x,y,z+high),(length,.084,.063),0)
        m.box((x,y,z),(length,.126,.071),12)
        badge(m,end-.42,y+s*.04,z+high*.61,.43)


def tarp(m,back,end,w,z,h):
    length=end-back
    bays=5 if length>4 else 3
    # Sag between bows, tension creases at the bottom of each bay.
    for s in (-1,1):
        for j in range(bays):
            for i in range(8):
                def p(u,v):
                    a=sin(u*pi)
                    return (back+(j+u)*length/bays,s*(w+.03-.055*a+.036*sin((3+j%2)*pi*u)*v),z+(h-(.046+.013*j)*a)*v)
                a=i/8
                b=(i+1)/8
                m.poly([p(a,0),p(b,0),p(b,1),p(a,1)],7,[(.5+(u-.5)*(-1 if j%2 else 1)*(1-j%3*.125),v) for u,v in [(a,0),(b,0),(b,1),(a,1)]])
                m.poly([p(a,1),p(b,1),(p(b,1)[0],0,z+h+.17-.062*sin(b*pi)),(p(a,1)[0],0,z+h+.17-.062*sin(a*pi))],7,
                       [(a,.27),(b,.27),(b,.83),(a,.83)])
            x=back+length*j/bays
            m.tube((x,s*(w+.04),z-.12),(x,s*(w+.035),z+h),.015,11)
            m.tube((x,s*(w+.035),z+h),(x,0,z+h+.175),.014,11)
    for x in (back,end):
        m.poly([(x,-w,z),(x,w,z),(x,w,z+h),(x,0,z+h+.17),(x,-w,z+h)],7,
               [(0,0),(1,0),(1,.89),(.5,1),(0,.89)])


PACKHORSE_RISE=.064


def truck(row):
    team,family,role=row['team'],row['family'],row['design']
    m=Panels(team)
    compact=family in ('open','scout')
    if compact:
        rear,front,w,r,axles=-2.73,2.66,1.02,.474,[-1.61,1.62]
        running(m,rear,front,axles,w,r)
        cabin(m,-.51,1.29,.974,1.035,2.12)
        m.box((1.944,0,1.20),(1.358,1.91,.344),0)
        m.box((2.638,0,1.13),(.073,1.19,.34),2)
        m.box((2.675,0,.819),(.23,2.127,.201),12)
        for s in (-1,1):
            m.box((2.65,s*.795,1.172),(.092,.29,.187),10)
            m.box((1.88,s*.958,1.205),(.499,.046,.23),2)
            m.tube((-.61,s*.91,1.21),(-.61,s*.91,2.137),.044)
            m.tube((-1.58,s*.91,1.16),(-.61,s*.91,2.137),.043)
        m.tube((-.61,-.91,2.137),(-.61,.91,2.137),.044)
        bed(m,-2.67,-.61,.98,1.08,.323,3)
        if family=='scout':tarp(m,-2.66,-.63,.974,1.39,.642)
        return m.finish('Utility body'),(-.13,-.28,2.196),(.781,.36,2.196)
    long=family=='carrier' or team in ('psa','iof')
    rear,front=(-4.63,4.28) if long else (-3.89,3.92)
    w=1.249
    r=.591
    axles=[rear+.93,rear+2.34,front-1.09]
    if long:axles.insert(2,front-2.51)
    running(m,rear,front,axles,w,r,PACKHORSE_RISE if row['id']=='adc_logistics' else 0)
    front_cab=front-.14
    back_cab=front-(2.41 if team in ('adc','iof') else 2.22)
    roof=3.02 if team in ('adc','iof','edp') else 2.84
    cabin(m,back_cab,front_cab,w-.073,1.31,roof)
    if team in ('adc','iof','psa'):
        m.box((front_cab-.20,0,roof+.006),(.406,2.51,.076),0,(0,13,0))
        for s in (-1,1):
            m.box((back_cab+.07,1.22*s,roof-.427),(.182,.12,.695),1)
            m.tube((front_cab-.1,1.21*s,roof-.876),(front_cab-.241,1.21*s,roof-.19),.045,11)
    if team in ('edp','iof','scu'):
        x=front_cab+.276
        for z in (1.24,1.69,1.936):
            m.tube((x,-1.141,z),(x,1.141,z),.042,11)
        for y in (-1.102,-.724,.724,1.102):
            m.tube((x,y,1.106),(x,y,1.949),.041,11)
            m.tube((x,y,1.142),(x-.256,y,1.142),.049,11)
    x1=back_cab-.33
    x0=rear+.105
    for s in (-1,1):
        m.box((-.27,s*.885,.733),(1.393,.518,.795),13,edge=11)
        for j in (-.8,.193):m.box((j,s*1.153,.72),(.068,.021,.81),11)
        m.tube((back_cab-.125,s*.924,.913),(back_cab-.125,s*.924,roof+.18),.072,11)
    if role=='logistics':
        bed(m,x0,x1,w-.041,1.44,.61)
        if team not in ('scu','dsa'):
            tarp(m,x0,x1,w-.045,2.01,roof-1.769)
        else:
            from depot_parts import Parts
            from depot_gear import case,canvas
            load=Parts('adc')
            load.id=14
            for j in range(4):
                for s in (-1,1):case(load,(x0+.77+1.167*j,s*.507,1.45),1.74)
            canvas(load,(x0+1.13,0,2.211),1.64,.31)
            load.finish('Pallets',.003)
            if team=='dsa':tarp(m,x0+.058,x0+2.36,w-.045,2.02,.91)
    else:
        bed(m,x0,x1,w-.08,1.44,.115)
        if role=='signals':
            for s in (-1,1):
                m.box(((x0+x1)/2,s*.748,1.479),(x1-x0-.284,.135,.121),11)
            shelter(m,x0+.1,x1-.12,1.146,1.49,1.74)
            radome(m,x0+1.33,0,3.26,.683)
        else:
            fairing(m,(x0+x1)*.5,1.53,role,team)
    return m.finish('Hauler'),(back_cab+.58,-.44,roof+.095),(front_cab-.692,.43,roof+.095)

def shelter(m,x0,x1,w,z,h):
    x=(x0+x1)/2
    length=x1-x0
    m.box((x,0,z+.5*h),(length,2*w,h),0)
    for s in (-1,1):
        y=s*w
        for j,k in enumerate([2,1,5,2]):
            m.box((x0+length*(j+.5)/4,y+s*.02,z+h*.51),(length/4-.07,.061,h*.83),k)
        for k in (0,h):
            m.box((x,y,z+k),(length+.064,.061,.084),11)
        badge(m,x0+length*.42,y+s*.06,z+h*.61)
        for k in (x0,x1):
            m.box((k,y,z+h*.5),(.083,.083,h),12)
    m.box((x1+.01,0,z+h*.5),(.06,1.14,h*.84),1)
    m.box((x,0,z+h+.021),(1.12,1.125,.065),14)


def radome(m,x,y,z,r):
    m.tube((x,y,z-.11),(x,y,z+.234),r*.62,11,24)
    for i in range(20):
        a,b=i*pi/10,(i+1)*pi/10
        def p(t,u):
            return x+r*cos(t)*cos(u),y+r*sin(t)*cos(u),z+.22+r*sin(u)
        for j in range(-1,5):
            m.poly([p(a,j*.305),p(b,j*.305),p(b,(j+1)*.305),p(a,(j+1)*.305)],0)
    m.tube((x,y,z+.22+.93*r),(x,y,z+.22+r),r*.051,0,20)
    m.tube((x,y,z+.193),(x,y,z+.246),r*1.009,11,24)


def fairing(m,x,z,role,team):
    # Opaque silhouette props for the fictional support roles.
    for s in (-1,1):
        m.box((x,s*.71,z-.036),(3.264,.206,.214),11,edge=11)
        m.box((x-.533,s*.702,z+.573),(1.206,.317,.328),11,edge=11)
    m.box((x,0,z+.22),(3.422,2.105,.42),13)
    for s in (-1,1):
        m.box((x,s*1.059,z+.221),(2.937,.067,.355),2)
        badge(m,x+.86,s*1.1,z+.21)
    if role=='air_defence':
        radome(m,x+.795,0,z+.434,.597)
        for s in (-1,1):
            m.box((x-.52,.743*s,z+.91),(2.225,.527,.638),1,(0,-16,0))
            m.box((x-.527,.743*s,z+.91),(2.234,.537,.096),11,(0,-16,0))
    else:
        slope={'pod':0,'bank':-14,'artillery':-6}[role]
        height=.77 if role=='pod' else 1.036
        m.box((x,0,z+1.086),(3.78,1.972,height),1,(0,slope,0))
        for j in range(6 if role=='pod' else 4):
            n=6 if role=='pod' else 4
            u=3.73*((j+.5)/n-.5)
            for s in (-1,1):
                m.box((x+u,.993*s,z+1.086-u*sin(slope*pi/180)),
                      (3.58/n,.065,height-.092),6 if role=='bank' else 1,(0,slope,0))
        for u in (-1.41,0,1.41):
            m.box((x+u,0,z+1.086-u*sin(slope*pi/180)),(.083,2.08,height+.07),11,(0,slope,0),11)
