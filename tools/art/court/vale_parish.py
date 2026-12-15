"""The old parish church. Full replacement exterior, origin at the survey centroid."""
from math import sin,cos,pi,tau,sqrt,hypot,ceil,exp
from random import Random
from vale_plan import height
from vale_surfaces import coat,finish

IRON=(.039,.034,.029)
BLACK=(.009,.008,.006)
LEAD=(.075,.079,.081)
GLASS=coat('LeadedGlass',(.038,.058,.064))
LIMESTONE=coat('Dress',(.946,.889,.759))
OAK=coat('Joinery',(.327,.236,.174))
SLATE=coat('RoofSlate',(.85,.92,.98))
def ashlar(k=1):return coat('RubbleStone',(.78,.792,.828),k)
def trim(k=1):return coat('Binder',(.913,.896,.753),k)

def parish(world):
    from vale_geometry import Batch
    m=Batch([])
    rng=Random(803)
    # X and Y are local to the original 30 x 10 m surveyed footprint.
    def box(x,y,z,w,d,h,c):m.box(x,y,z,w,d,h,c)
    def facade(x,y,n,half,eaves,windows):
        # Positive depth faces outdoors. Build the reveals into the wall,
        # preserving a recessed dark opening and a continuous stone soffit.
        i,j=n
        def p(u,h,d=0):return (x-j*u+i*d,y+i*u+j*d,h)
        def block(u,h,w,t,d,l,c):
            if w>.0001 and t>.0001:box(*p(u,h,d),*((w,l) if j else (l,w)),t,c)
        def panel(l,r,b,t):
            if r-l<.001 or t<=b:return
            # Continuous masonry UVs. Colour is interpolated across the wall,
            # so damp collects under sills, at the foot and below projections.
            def wash(u,h):
                a,bb,_=p(u,h)
                weather=sin(a*1.716+bb*.962+sin(h*1.217))*.103+sin(a*3.407+bb*2.59-h*.46)*.056
                water=.11*sin(7.11*u+sin(h*.883))+.089*sin(11.24*u-h*.31)
                damp=.62*exp(-max(0,h-.184)*.783)*(1+weather+water)
                drops=[eaves]+([12.07,15.52,21.21] if eaves>15 else [])
                for ledge in drops:
                    if h<=ledge:damp+=(.252+water)*exp((h-ledge)*1.431)
                for mid,base,high,r,_,kind in windows:
                    if h<base:
                        damp+=.422*exp(-((abs(u-mid)-r)*4.5)**2-(base-h)*1.37)
                damp=min(.812,damp)
                old=.91+weather+water*.437
                return tuple(max(.043,min(.982,old*c*(1-damp*f))) for c,f in
                             ((.683,.919),(.706,.71),(.756,1.081)))
            cols=ceil((r-l)/.31)
            rows=ceil((t-b)/.389)
            for a in range(cols):
                for q in range(rows):
                    coords=[(l+(r-l)*(a+du)/cols,b+(t-b)*(q+dv)/rows)
                            for du,dv in ((0,0),(1,0),(1,1),(0,1))]
                    m.face([p(*pt) for pt in coords],('RubbleStone',[wash(*pt) for pt in coords]))
            for a,c in [((l,b),(r,b)),((r,b),(r,t)),((r,t),(l,t)),((l,t),(l,b))]:
                m.face([p(*a),p(*c),p(*c,-.273),p(*a,-.273)],ashlar(.74))
        def bar(a,b,w,c,d=.038,sides=6):
            m.rod(p(*a,d),p(*b,d),w,c,sides=sides)
        def arch(u,h,r,rise,radius,c,off,steps=9):
            origin=(r*r-rise*rise)/(2*r)
            for s in (-1,1):
                def point(k):
                    t=rise*k/steps
                    return (u+s*(origin+sqrt(max(0,(r-origin)**2-t*t))),h+t)
                for k in range(steps):bar(point(k),point(k+1),radius,c,off)
        def light(u,base,spring,r,rise,kind):
            door=kind=='door'
            belfry=kind=='bells'
            bottom=base-.01
            block(u,(spring+base)/2,2*r,spring-base,-.216,.041,BLACK if belfry or door else GLASS)
            centre=(r*r-rise*rise)/(2*r)
            def wid(v):return centre+sqrt(max(0,(r-centre)**2-v*v))
            for s in (-1,1):
                for k in range(12):
                    a,b=k*rise/12,(k+1)*rise/12
                    A=(u+s*wid(a),spring+a)
                    B=(u+s*wid(b),spring+b)
                    # Splayed jamb and tapered spandrel above the pointed head.
                    verts=[p(*A),p(*B),p(u+s*r,spring+b)]
                    if k:verts.append(p(u+s*r,spring+a))
                    m.prism(verts,(i*-.288,j*-.288,0),ashlar())
                    q=[p(u,spring+a,-.208),p(*A,-.208)]
                    if k<11:q.append(p(*B,-.208))
                    m.face(q+[p(u,spring+b,-.208)],BLACK if belfry else GLASS)
                block(u+s*(r+.048),(base+spring)/2,.185,spring-base,.024,.265,LIMESTONE)
                block(u+s*(r-.071),(base+spring)/2,.081,spring-base,-.073,.17,trim(.691))
                for radius,depth,colour in ((.064,.133,trim()),(.039,-.008,trim(.57))):
                    bar((u+s*(r-.014),base),(u+s*(r-.014),spring),radius,colour,depth)
            arch(u,spring,r+.041,rise+.095,.129,LIMESTONE,.037,14)
            arch(u,spring,r-.058,rise-.061,.055,trim(.583),-.056,13)
            arch(u,spring,r+.156,rise+.254,.047,trim(1.044),.128,15)
            block(u,bottom-.051,r*2+.484,.154,.008,.45,trim(.807))
            if door:
                for k in range(-7,8):
                    du=k*r/7.6
                    high=spring+sqrt(max(0,(r-centre)**2-(abs(du)-centre)**2))-.072
                    block(u+du,(base+high)/2,r/7.98,high-base,-.141,.06,OAK)
                for s in (-1,1):
                    for h in (.83,2.068):
                        block(u+s*r*.54,h,r*.764,.079,-.085,.041,BLACK)
                    m.rod(p(u+s*.142,1.209,-.113),p(u+s*.142,1.209,-.017),.069,IRON,sides=9)
                return
            count=2 if belfry else 3
            rr=r/count
            low=spring-.21*r
            for k in range(1,count):
                du=u-r+2*k*rr
                block(du,(base+low)/2,.117 if not belfry else .083,low-base,-.041,.251,trim(.826))
                bar((du,base),(du,low),.043,trim(),.092)
            for k in range(count):
                cx=u-r+(2*k+1)*rr
                arch(cx,low,rr,rr*1.593,.058,trim(.878),.014)
                for b in range(1,int((low-base)/(.203 if belfry else .548))+1):
                    t=base+b*(.203 if belfry else .548)
                    block(cx,t,rr*1.86,.108 if belfry else .025,-.125,.061,LEAD if belfry else IRON)
                if not belfry:
                    for s in (-1,1):
                        block(cx+s*rr*.326,(base+low)/2,.014,low-base,-.159,.029,IRON)
                    for t in range(3):
                        block(cx,base+.473+t*.975,rr*1.52,.112,-.174,.027,
                              rng.choice([(.045,.027,.015),(.012,.034,.048),(.037,.029,.028)]))
            # Three open tracery wheels above three lancets.
            for du,dz,a in ([(0,.91,.299),(-.357,.495,.201),(.357,.495,.201)] if count==3 else [(0,.798,.294)]):
                def node(t):return (u+r*(du+a*cos(t)),spring+r*(dz+a*sin(t)))
                for k in range(16):bar(node(k*tau/16),node((k+1)*tau/16),.054,trim(.933),.01,5)
                for k in range(4):
                    angle=(k+.5)*pi/2
                    bar(node(angle),(u+r*(du+.47*a*cos(angle)),spring+r*(dz+.47*a*sin(angle))),.032,trim(.75),-.016)
        # Cut openings by height as well as width. The west facade has
        # three lights on one axis, each with different jamb positions.
        levels=sorted({-.18,eaves}|{v for u,b,h,r,rise,kind in windows for v in (b,h+rise)})
        for low,high in zip(levels,levels[1:]):
            a=-half
            for u,b,h,r,rise,kind in sorted(windows):
                if b>=high or h+rise<=low:continue
                panel(a,u-r,low,high)
                a=u+r
            panel(a,half,low,high)
        for window in windows:light(*window)
        starts=[-half]+[u+r+.15 for u,b,h,r,rise,kind in windows if kind=='door']
        ends=[u-r-.15 for u,b,h,r,rise,kind in windows if kind=='door']+[half]
        for a,b in zip(starts,ends):
            block((a+b)/2,.316,b-a+.063,.716,.018,.16,ashlar(.57))
            block((a+b)/2,.713,b-a+.116,.091,.06,.169,trim(.644))

    def cross(x,y,h):
        box(x,y,h+.747,.099,.122,1.513,trim())
        box(x,y,h+.915,.101,1.088,.122,trim())
        def pt(k):return x,y+.395*cos(k*tau/18),h+.912+.395*sin(k*tau/18)
        for k in range(18):m.rod(pt(k),pt(k+1),.069,trim(.948),sides=6)
        box(x,y,h+.103,.312,.427,.241,ashlar())

    def roof(left,right,w,h,peak):
        # Slightly overlapping slate courses, staggered butt joints and
        # rainwater goods. Ridge and verge caps turn the gable corners.
        for x,side in ((left,-1),(right,1)):
            m.prism([(x,-w,h-.022),(x,w,h-.022),(x,0,peak)],(-side*.303,0,0),ashlar())
        for side in (-1,1):
            slope=hypot(w,peak-h)
            def q(x,t,z=0):return x,side*w*t/slope,peak+(h-peak)*t/slope+z
            a,b=left-.137,right+.129
            m.prism([q(a,0),q(b,0),q(b,slope+.273),q(a,slope+.273)],(0,0,.089),SLATE)
            n=round((slope+.276)/.281)
            for k in range(n):
                top=k*(slope+.276)/n
                bot=(k+1)*(slope+.276)/n
                u=a
                while u<b-.005:
                    v=min(b,u+(.236 if u==a and k%2 else rng.uniform(.436,.511)))
                    if b-v<.146:v=b
                    shade=rng.uniform(.617,1.222)*(.713 if k in (0,n-1) or u==a or v==b else 1.)
                    moss=sin(2.06*u+sin(bot*2.743))+sin(u*.628-bot*1.41)+rng.uniform(-.66,.665)
                    pigment=(.367,.419,.48)
                    if moss>1.09: pigment=(.388,.448,.311)
                    if -5.4<u<-3.74 and 3.31<bot<4.79:pigment=(.191,.266,.318)
                    colour=coat('RoofSlate',pigment,shade*2.06)
                    t1=bot+rng.uniform(-.016,.029)
                    t2=bot+rng.uniform(-.023,.032)
                    if rng.random()<.027:t2-=rng.uniform(.05,.121)
                    rise=rng.uniform(.117,.147)
                    m.face([q(u,top,.092),q(v-.012,top,.092),q(v-.012,t2,rise),q(u,t1,rise)],colour)
                    m.face([q(u,t1,rise),q(v,t2,rise),q(v,t2,.088),q(u,t1,.088)],LEAD)
                    u=v
            for x in (a,b):m.rod(q(x,0,.099),q(x,slope+.198,.099),.111,trim(.778),sides=7)
            m.rod(q(a,slope+.341),q(b,slope+.341),.106,IRON,sides=9)
            for x in [left+.37,right-.37]:
                dest=(x,side*(w+.092),h-.45)
                m.rod(q(x,slope+.362),dest,.077,IRON,sides=7)
                m.rod(dest,(x,side*(w+.092),.183),.077,IRON,sides=7)
        m.rod((left-.193,0,peak+.11),(right+.17,0,peak+.11),.148,LEAD,sides=9)
        cross(right+.123,0,peak+.147)

    # Tall east light and small chancel, lower than the nave as in the survey.
    for s in (-1,1):
        facade(12,s*3,(0,s),3,6.65,[(0,1.62,4.31,1.06,1.67,'glass')])
        facade(0,s*5,(0,s),9,8.06,[(u,1.89,5.15,1.227,1.921,'glass') for u in (-6.54,-2.49,2.49,6.54)]+
               ([(0,.267,2.237,.894,1.063,'door')] if s<0 else [(0,2.37,4.81,.696,1.29,'glass')]))
        for q in (-1,1):
            facade(q*9,s*4,(q,0),1,8.06,[])
        for u in (-8.623,-4.618,4.618,8.623):
            for low,high,width,depth in [(0,1.33,.814,.899),(1.39,4.722,.688,.668),(4.775,6.793,.577,.456)]:
                box(u,s*(5+depth/2-.04),(low+high)/2,width,depth,high-low,ashlar(.878))
                box(u,s*(5+depth/2-.04),high+.022,width+.089,depth+.12,.142,trim(.88))
    facade(15,0,(1,0),3,6.65,[(0,1.116,4.082,1.536,2.344,'glass')])
    box(8.772,0,7.208,.456,6.,1.693,ashlar())
    roof(9,15,3,6.65,10.04)
    roof(-9,9,5,8.06,13.513)
    for k in range(2):box(0,-5.49+k*.164,.092+.122*k,2.761-k*.231,.88-k*.32,.163,trim(.72))

    # Recessed belfry, horizontal string courses and an open parapet.
    for i,j in ((-1,0),(0,-1),(0,1),(1,0)):
        windows=[(0,16.91,19.307,.813,1.183,'bells')]
        if i<0:windows.extend([(0,.224,2.66,1.009,1.127,'door'),(0,6.449,9.42,.901,1.441,'glass')])
        if j:windows.append((0,8.457,10.945,.454,.743,'bells'))
        facade(-12+i*3,j*3,(i,j),3,21.884,windows)
        for k in range(4):
            u=1.37*(k-2)
            wear=rng.uniform(.004,.085) if k else .013
            for h,r,w,t,c in [(22.204-wear/2,2.795,.687,.709-wear,ashlar(rng.uniform(.56,.871))),
                              (22.607-wear,2.795,.749,.133,trim(rng.uniform(.56,.893)))]:
                box(-12+i*r-j*u,j*r+i*u,h,w,w,t,c)
        box(-12+i*2.861,j*2.861,21.89,6.33 if j else .61,.61 if j else 6.33,.136,trim(.731))
    for h,w,t,c in [(1.603,6.244,.162,trim(.67)),(11.936,6.124,.205,ashlar(.747)),
                    (12.078,6.321,.126,trim(.819)),(15.521,6.242,.179,trim(.739)),
                    (21.067,6.27,.16,ashlar(.641)),(21.213,6.439,.169,trim(.764)),(21.431,5.93,.095,IRON)]:
        box(-12,0,h,w,w,t,c)
    for sx in (-1,1):
        for sy in (-1,1):
            for k in range(53):
                d=.532 if k%2 else .373
                box(-12+sx*(3.039-d/2),sy*(3.039-(.903-d)/2),.209+k*.409,d,.903-d,.399,
                    coat('Dress',(.769,.784,.742),rng.uniform(.663,.972)))
    for k in range(2):box(-15.39+k*.13,0,.087+.117*k,.835-.239*k,2.74,.137,trim(.749))
    m.rod((-14.316,2.31,21.46),(-14.316,2.31,25.826),.034,LEAD,.017,sides=6)
    # Ivy follows the damp corners of the tower and aisle. Leave the
    # windows, entrance thresholds and the stonework at the head clear.
    for x,y,top in [(-14.24,-3,4.18),(-9.77,-3,6.436),(-7.996,-5,2.563),
                    (3.913,-5,1.674),(8.012,-5,4.21),(10.31,-3,2.863),
                    (-10.204,3,5.947),(5.434,5,1.909)]:
        side=1 if y>0 else -1
        for a in range(10):
            high=top*(1-.114*abs(a-5))*rng.uniform(.643,1.207)
            def tip(z):
                return (x+(a-5)*.143+.119*sin(z*3+a),y+side*(.214 if z<.88 else .071)+side*.041*sin(2*z+a),z)
            for j in range(int(high/.107)):
                z=j*.107
                m.rod(tip(z),tip(z+.107),.018,IRON,sides=4)
                for k in range(3):
                    u,v,h=tip(z+rng.uniform(-.061,.11))
                    w=rng.uniform(.046,.105)
                    u+=rng.uniform(-.096,.096)
                    v+=side*rng.uniform(.011,.108)
                    tone=rng.choice([(.022,.033,.014),(.071,.082,.029),(.04,.056,.018),(.116,.099,.042)])
                    m.face([(u-w,v,h),(u,v+.052,h+w),(u+w,v,h+.046),(u+w*.36,v+side*.072,h-w*1.497)],tone)
    # Bake the geographic offset only for the editable map. Both exporters
    # use exactly the same origin, geometry, UVs and relief on each face.
    church=next(f for f in world['features'] if f['id']=='church')
    z=min(height(*p) for p in church['polygon'])-.10
    ob=finish(m,'SM_church',(0,0,0))
    ob.location=(*[(max(a)+min(a))*.5 for a in zip(*church['polygon'])],z)
    return ob
