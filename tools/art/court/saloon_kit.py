"""Original late-eighties four-door. Metres. The civil fleet points along +X."""
from math import sin,cos,pi,sqrt,atan2,hypot

AXLES=(-1.246,1.275)
TRACK=1.444
TYRE=.309
RIM=.183
ARCH=.36
SIDES=(-1,1)
# Coefficients for the world-space pivot in the Unreal material. Game Y is
# reversed at placement. Reflect and transpose the sample for other choices.
def channels(a,b):
    return {"paint":(a,b),"care":(a,-b),"load":(-b,-a)}


LOAD_THRESHOLD=.67


# Linear colour, roughness, metal flag for the shared trim section.
TRIM={
    "Black":((.009,.011,.012),.84,0),
    "Seal":((.019,.021,.021),.67,0),
    "Tyre":((.027,.026,.025),.793,0),
    "Tread":((.036,.034,.032),.88,0),
    "Rub":((.048,.047,.042),.787,0),
    "Chrome":((.59,.568,.51),.248,1),
    "Zinc":((.447,.453,.429),.443,1),
    "Steel":((.183,.173,.159),.54,1),
    "Seat":((.123,.087,.065),.918,0),
    "Web":((.079,.063,.054),.872,0),
    "Liner":((.229,.211,.187),.92,0),
    "Red":((.396,.019,.009),.219,0),
    "Orange":((.667,.176,.013),.27,0),
    "White":((.641,.627,.542),.219,0),
    "Mirror":((.396,.48,.521),.147,1),
    "Rim":((.258,.251,.223),.407,0),
    "Carrier":((.073,.069,.056),.458,1),
    "Cedar":((.327,.217,.133),.862,0),
    "Tie":((.117,.142,.118),.818,0),
    "Housing":((.025,.026,.024),.635,0),
    "Buffer":((.032,.033,.031),.593,0),
    "Rubber":((.027,.027,.026),.517,0),
    "Lens":((.482,.429,.327),.185,0),
    "Blink":((.491,.117,.013),.254,0),
    "Soot":((.022,.023,.022),.925,0),
    "Ash":((.084,.078,.067),.842,0),
}
PAINT={"Enamel":1.,"Door":.953,"Arch":.918,"Apron":.844,"Ridge":1.051,"Panel":.979}


def box(b,centre,size,finish,rot=None):
    assert min(size)>0
    if rot:
        b.box_rot(centre,size,rot,finish)
    else:
        b.box(tuple(x-v/2 for x,v in zip(centre,size)),tuple(x+v/2 for x,v in zip(centre,size)),finish)


def beam(b,p,q,w,h,finish):
    x,y,z=(j-i for i,j in zip(p,q))
    box(b,tuple((i+j)*.5 for i,j in zip(p,q)),(hypot(x,y,z),w,h),finish,
        (0,-atan2(z,hypot(x,y)),atan2(y,x)))


def pipe(b,points,rad,mat,count=6):
    from mathutils import Vector
    line=list(map(Vector,points))
    if len(line)==2:
        b.tube(*line,rad,mat,count)
        return
    loop=line[0]==line[-1]
    if loop:
        line.pop()
        # All the closed strips are planar. Transporting the side vector by
        # projection around a tight bend can flip it, twisting the seal shut.
        plane=(line[1]-line[0]).cross(line[-1]-line[0]).normalized()
        assert plane.length>.99 and all(abs(plane.dot(p-line[0]))<.0001 for p in line)
    rings=[]
    side=None
    for j,p in enumerate(line):
        prev=line[j-1] if j or loop else p
        after=line[(j+1)%len(line)] if j<len(line)-1 or loop else p
        axis=((p-prev).normalized()+(after-p).normalized()).normalized()
        if loop:
            side=plane
        else:
            side=(side-axis*side.dot(axis)).normalized() if side is not None else axis.orthogonal().normalized()
        up=axis.cross(side)
        if loop:
            # Miter each corner so the long runs stay parallel to the pane.
            up/=max(.25,axis.dot((p-prev).normalized()))
        rings.append([p+rad*(side*cos(2*pi*k/count)+up*sin(2*pi*k/count)) for k in range(count)])
    if loop:
        verts=[b.bm.verts.new(v) for ring in rings for v in ring]
        def at(j,k):
            return (j%len(line))*count+k%count
        b._faces(verts,[(at(j,k),at(j+1,k),at(j+1,k+1),at(j,k+1))
                        for j in range(len(line)) for k in range(count)],mat,True)
    else:
        b.loft(rings,mat,smooth=True)


def punched_rim(b,x,y,z,s):
    # Eight stamped, open ventilation holes with a rolled edge. One continuous
    # strip around the wheel avoids extra radial seams across the face.
    count=8
    def at(t,r,d):
        return (x+r*cos(t),y+s*d,z+r*sin(t))
    def vert(p):
        return b.bm.verts.new(p)
    def edge(j,outer):
        return vert(at(j*pi/count+x*.88,.15 if outer else .079,.079 if outer else .104))
    outer=[edge(j,True) for j in range(2*count)]
    inner=[edge(j,False) for j in range(2*count)]
    for j in range(count):
        angle=(2*j+1)*pi/count+x*.88
        u,v,w=2*j,2*j+1,(2*j+2)%(2*count)
        rim=[inner[v],inner[w],vert(at(angle+pi/count,.113,.095)),outer[w],
             outer[v],outer[u],vert(at(angle-pi/count,.113,.095)),inner[u]]
        for deg,rad,depth,layer in ((.225,.024,.091,"Rim"),(.182,.019,.077,"Steel")):
            inside=[vert(at(angle+deg*sin(k*pi/4),.115-rad*cos(k*pi/4),depth)) for k in range(8)]
            b._faces(rim+inside,[(k,(k+1)%8,8+(k+1)%8,8+k) for k in range(8)],layer,True)
            rim=inside


def lathe(b,x,y,z,sign,profile,material,count=32):
    # Closed ring swept around the axle, shared vertices across the last interval.
    verts=[]
    for j in range(count):
        t=j*2*pi/count
        verts.extend(b.bm.verts.new((x+r*cos(t),y+sign*d,z+r*sin(t))) for r,d in profile)
    width=len(profile)
    def at(j,k):
        return (j%count)*width+k%width
    b._faces(verts,[(at(j,k),at(j+1,k),at(j+1,k+1),at(j,k+1))
                    for j in range(count) for k in range(width)],material,True)


def wheel(b,x,s,burn):
    z=RIM if burn else TYRE
    y=s*TRACK/2
    def turn(profile,mat,count=24):
        lathe(b,x,y,z,s,profile,mat,count)
    def disc(offset,depth,r,mat,segments=24,u=0,v=0):
        b.tube((x+u,y+s*offset,z+v),(x+u,y+s*(offset+depth),z+v),r,mat,segments)
    if not burn:
        turn([(.174,-.077),(.193,-.086),(.251,-.093),(.285,-.087),(.301,-.078),
              (.308,-.064),(.309,.064),(.301,.078),(.285,.087),(.25,.093),(.197,.086),(.174,.077)],"Tyre")
        turn([(.279,.086),(.282,.091),(.286,.088)],"Tread",24)
        for k in range(26):
            t=k*2*pi/26
            box(b,(x+.307*cos(t),y,z+.307*sin(t)),(.008,.138,.025),"Tread",(s*.173,-t,0))
    # Rolled lip and a steel wheel with pressed recesses, valve and four lugs.
    disc(-.086,.135,.174,"Black",18)
    turn([(.137,.069),(.16,.068),(.169,.079),(RIM,.076),(RIM,.089),
          (.173,.093),(.164,.088),(.145,.084)],"Rim")
    turn([(.044,.058),(.055,.096),(.08,.105),(.081,.06)],"Rim",16)
    punched_rim(b,x,y,z,s)
    disc(.072,.041,.055,"Steel",16)
    disc(.11,.012,.037,"Rim" if not burn else "Steel",12)
    for j in range(4):
        a=j*pi/2+.88*x
        disc(.1,.018,.012,"Steel",6,.071*cos(a),.071*sin(a))
    if not burn:
        disc(.081,.028,.005,"Black",6,-.031,.151)


def arch_z(x):
    dx=min(abs(x-k) for k in AXLES)
    if dx>ARCH+1e-8:
        return .224
    return .311+sqrt(max(0.,ARCH**2-dx**2))


def waist(x):
    return .9-.041*max(0,x-.56)-.012*max(0,-x-1.3)


def width(x):
    return .835-.057*(max(0,abs(x)-1.61)/.458)**2


def shell(b,burn):
    # The wheel openings are part of the skin, not tyres embedded in a solid cuboid.
    box(b,(0,0,.217),(3.963,1.129,.128),"Black")
    for x in AXLES:
        b.tube((x,-.731,.302),(x,.731,.302),.086,"Black",12)
    for s in SIDES:
        if not burn:
            box(b,(-.021,s*.757,.244),(1.86,.142,.089),"Apron")
            box(b,(-.02,s*.831,.262),(1.883,.022,.023),"Zinc")
        for x in AXLES:
            # Dark curved liner and a paint-coloured return lip.
            for offset,mat in ((.001,"Arch"),(-.024,"Black")):
                sections=[]
                steps=16 if mat=="Arch" else 8
                for j in range(steps+1):
                    t=pi*j/steps
                    ring=[]
                    profile=((.36,.831),(.366,.864),(.384,.859),(.402,.832),(.398,.792),(.36,.79))
                    if mat=="Black":
                        profile=((.36,.831),(.402,.832),(.398,.792),(.36,.79))
                    for radius,extent in profile:
                        if mat=="Black" and extent<.8:
                            extent=.531
                        ring.append((x+radius*cos(t),s*(extent+offset),.311+radius*sin(t)))
                    sections.append(ring)
                b.loft(sections,mat,smooth=True)
            for e in SIDES:
                box(b,(x+e*.376,s*.819,.289),(.046,.061,.103),"Arch")
    xs=[-2.066,-2.024,-1.873,-1.681,-.825,-.547,-.138,.22,.63,.839,1.692,1.883,2.024,2.066]
    for x in AXLES:
        xs.extend([x+ARCH*cos(pi*j/16) for j in range(17)]+[x-ARCH-.017,x+ARCH+.017])
    for s in SIDES:
        rings=[]
        for x in sorted(xs):
            h=waist(x)
            w=width(x)
            z=arch_z(x)
            rings.append([(x,s*y,t) for y,t in ((w-.236,z+.011),(w-.063,z),(w-.013,z+.035),
                    (w-.001,z+.067),(w+.008,.757),(w+.002,h-.031),(w-.03,h-.009),(w-.246,h-.024))])
        b.loft(rings,"Enamel")
        for x in (-.193,.813,-.851):
            low=.707 if x<-.8 else .258
            points=[(x,s*.83,low),(x,s*.844,.758),(x,s*.838,waist(x)-.027)]
            if x<-.8:
                points.insert(0,(-1.157,s*.839,.689))
            pipe(b,points,.006,"Black")
        for u,v in ((-1.831,-.885),(-.826,-.219),(-.173,.794),(.837,1.835)):
            box(b,((u+v)*.5,s*.843,.754),(v-u,.017,.021),"Seal")
            box(b,((u+v)*.5,s*.854,.759),(v-u,.007,.006),"Zinc")
        if burn:
            continue
        for x in (-.713,-.055):
            box(b,(x,s*.846,.813),(.161,.026,.044),"Black")
            box(b,(x,s*.859,.82),(.136,.024,.016),"Zinc")
            b.tube((x+.109,s*.833,.807),(x+.109,s*.851,.807),.012,"Chrome",10)
        box(b,(1.788,s*(width(1.788)+.008),.692),(.103,.023,.039),"Orange")
        box(b,(1.787,s*(width(1.788)+.015),.696),(.097,.013,.012),"White")
    # Twin decks with pressed centre ridges and a break at each wing.
    for front in (True,False):
        span=(.835,1.074,1.365,1.661,1.886,2.026,2.055) if front else (-2.055,-2.026,-1.847,-1.524,-1.33)
        sections=[]
        for x in span:
            w=width(x)-.118
            h=waist(x)
            if front and burn:
                h+=.18*(sin((x-.831)*2.625)**2)-.079*(x-1.106)
            sections.append([(x,a*w,h+v) for a,v in ((-1,-.031),(-1,-.006),(-.91,.01),
                        (-.71,.012),(-.68,.024),(0,.036),(.68,.024),(.71,.012),(.91,.01),(1,-.006),(1,-.031))])
        b.loft(sections,"Panel")
        for s in SIDES:
            pipe(b,[(x,s*(width(x)-.119),waist(x)-.008) for x in span],.006,"Black",5)
    box(b,(0,0,.316),(2.824,1.427,.148),"Black")
    box(b,(1.387,0,.624),(1.254,1.494,.37),"Black")
    box(b,(-1.694,0,.671),(.666,1.52,.377),"Ash" if burn else "Enamel")
    if not burn:
        b.tube((-1.752,-.518,.185),(-2.123,-.518,.168),.041,"Steel",10)
        b.tube((-2.124,-.518,.168),(-2.127,-.518,.168),.032,"Black",10)


def cabin(b,burn):
    # Continuous rolled roof, distinct seals and pillars. The inclination of
    # each pillar follows both the screen rake and the tumblehome of the sides.
    roof=[]
    for x,w,h in [(-1.059,.63,1.36),(-.974,.688,1.398),(-.748,.701,1.421),
                  (-.276,.709,1.433),(.148,.686,1.426),(.322,.668,1.404),(.409,.617,1.36)]:
        roof.append([(x,t*w,h-v) for t,v in [(-1,.064),(-1,.042),(-.949,.019),(-.782,.008),
            (0,0),(.782,.008),(.949,.019),(1,.042),(1,.064),(.845,.056),(0,.045),(-.845,.056)]])
    b.loft(roof,"Ridge",smooth=True)
    def side(s,x,z,raise_by=0):
        return (x,s*(.792-(z-.9)*.272+raise_by),z)
    for s in SIDES:
        foot=side(s,.894,.885,-.008)
        peak=side(s,.343,1.363,-.007)
        brace=side(s,-1.452,.883)
        rear=side(s,-1.014,1.342)
        # Wide quarter panel, framed main pillars and bright window surrounds.
        b.extrude([side(s,x,z,.004) for x,z in [(-1.461,.876),(-1.028,1.351),
                  (-.869,1.366),(-1.182,.891)]],(0,-s*.064,0),"Door")
        beam(b,foot,peak,.076,.061,"Enamel")
        # Close the turn between the roof skin, gutter and screen frame.
        b.extrude([side(s,x,z) for x,z in ((.244,1.321),(.426,1.313),(.342,1.389),(.201,1.385))],
                  (0,-s*.136,0),"Door")
        beam(b,brace,rear,.079,.068,"Enamel")
        beam(b,side(s,-.186,.876),side(s,-.218,1.37),.086,.081,"Door")
        beam(b,peak,rear,.093,.082,"Enamel")
        beam(b,side(s,-1.422,.884),side(s,.882,.884),.082,.041,"Door")
        if burn:
            continue
        pipe(b,[side(s,x,z,.054) for x,z in [(-1.36,.925),(-1.014,1.356),(-.675,1.383),
                                         (-.228,1.394),(.299,1.374),(.409,1.319)]],.012,"Zinc")
        for coords in (((-.146,.926),(.799,.906),(.364,1.307),(.276,1.338),(-.175,1.337)),
                       ((-1.179,.926),(-.229,.926),(-.255,1.337),(-.816,1.331),(-.906,1.301))):
            shape=[side(s,x,z) for x,z in coords]
            # One outward face per pane. Reverse on the left side of the car.
            b.extrude(shape,(0,-s*.009,0),"Pane")
            pipe(b,shape+shape[:1],.021,"Seal",7)
            chrome=[side(s,x,z,.017) for x,z in coords]
            pipe(b,chrome+chrome[:1],.007,"Chrome",5)
        beam(b,side(s,-.932,.923,.009),side(s,-.807,1.331,.009),.029,.028,"Black")
        beam(b,side(s,.603,.927,.009),side(s,.59,1.092,.009),.019,.022,"Black")
        beam(b,side(s,-1.256,.904,.029),side(s,.878,.888,.029),.029,.017,"Chrome")
        # Stem, black gasket, painted pod and reflector facing the driver.
        b.extrude([side(s,.559,.91,.02),side(s,.595,1.098,.02),side(s,.803,.917,.02)],
                  (0,s*.023,0),"Seal")
        beam(b,(.676,s*.783,.951),(.611,s*.907,.991),.039,.038,"Black")
        box(b,(.62,s*.929,1.029),(.086,.17,.105),"Buffer",(0,-.12,s*.19))
        box(b,(.576,s*.929,1.023),(.01,.146,.082),"Mirror",(0,-.12,s*.19))
        box(b,(.656,s*.929,1.032),(.027,.145,.081),"Housing",(0,-.12,s*.19))
    for f in SIDES:
        # Curved windscreen and backlight on their own four-sided seals.
        x0,x1=(.897,.354) if f==1 else (-1.443,-1.013)
        def pt(t,v):
            return (x0+(x1-x0)*v+f*.056*(1-t*t),(.772-.114*v)*t,.903+.443*v+.011*(1-t*t))
        if burn:
            continue
        rings=[]
        for k in range(11):
            a=pt(k*.2-1,0)
            c=pt(k*.2-1,1)
            rings.append([a,c,(c[0]-.008*f,c[1],c[2]-.006),(a[0]-.008*f,a[1],a[2]-.006)])
        b.loft(rings,"Pane",smooth=True)
        for k in (0,1):
            strip=[pt(j*.25-1,k) for j in range(9)]
            pipe(b,strip,.023,"Seal",7)
            pipe(b,[(x+.018*f,y,z+.008) for x,y,z in strip],.007,"Zinc")
        for s in SIDES:
            pipe(b,[pt(s,0),pt(s,1)],.023,"Seal",7)
        if f==1:
            for a in (-.81,.07):
                p=pt(a,.053)
                q=pt(a+.49,.138)
                p=(p[0]+.031,p[1],p[2])
                q=(q[0]+.027,q[1],q[2])
                b.tube(p,q,.009,"Black",6)
                beam(b,(q[0],q[1]-.211,q[2]-.015),(q[0]-.018,q[1]+.209,q[2]+.017),.018,.014,"Seal")


def interior(b,burn):
    box(b,(.653,0,.809),(.367,1.486,.179),"Black")
    box(b,(.506,0,.884),(.158,1.436,.081),"Rub")
    box(b,(.478,.361,.918),(.213,.405,.119),"Seal",(0,.173,0))
    if not burn:
        box(b,(-1.214,0,.833),(.46,1.421,.131),"Web")
        box(b,(-.914,0,.753),(.245,1.466,.608),"Seat",(0,-.228,0))
        box(b,(-.933,0,1.052),(.191,1.393,.069),"Web")
        box(b,(-.258,0,1.347),(1.19,1.23,.037),"Liner")
        b.tube((.376,0,1.309),(.256,0,1.235),.013,"Seal")
        box(b,(.26,0,1.238),(.039,.235,.081),"Seal")
    for s in SIDES:
        y=s*.377
        if burn:
            for v in (-.209,.209):
                pipe(b,[(.218,y+v,.405),(-.152,y+v,.418),(-.249,y+v,1.021)],.017,"Ash")
            for j in range(6):
                b.tube((-.177-.014*j,y-.208,.549+.087*j),(-.177-.014*j,y+.208,.549+.087*j),
                       .007,"Steel",6)
            continue
        box(b,(-.003,y,.502),(.528,.51,.158),"Seat")
        box(b,(-.193,y,.783),(.171,.492,.571),"Seat",(0,-.215,0))
        for v in (-.096,.096):
            b.tube((-.243,y+v,.954),(-.281,y+v,1.18),.012,"Steel")
        for x in (-.266,-.999):
            box(b,(x,y,1.14 if x>-.5 else 1.086),(.139,.291,.163),"Web",(0,-.191,0))
        for v in (-.217,.217):
            box(b,(-.166,y+v,.802),(.194,.08,.469),"Web",(0,-.215,0))
    # Angled steering column and three spokes visible through the glass.
    b.tube((.553,.36,.746),(.273,.36,.931),.032,"Black",10)
    ring=[(.253-.082*cos(k*pi/10),.36+.179*sin(k*pi/10),.931+.159*cos(k*pi/10)) for k in range(21)]
    pipe(b,ring,.016,"Seal",4)
    for i in (4,10,16):
        b.tube((.252,.36,.932),ring[i],.014,"Seal",6)
    box(b,(.261,.36,.921),(.064,.139,.082),"Black",(0,-.339,0))


def bumper(b,end):
    # One swept rubber skin with tapered returns and rounded shoulders.
    rings=[]
    for s in SIDES:
        corner=[(1.793,.81,pi/2,.56),(1.818,.813,pi/2,.83),(1.94,.815,pi/2,.97)]
        for j in range(6):
            a=pi*(5-j)/10
            corner.append((1.977+.131*cos(a),.684+.131*sin(a),a,1.))
        corner.append((2.11,.5,0.,1.))
        profile=[(-.055,-.054),(.024,-.054),(.042,-.049),(.051,-.034),
                 (.053,.024),(.048,.041),(.031,.052),(-.045,.052)]
        for x,y,angle,t in (corner if s<0 else reversed(corner)):
            rings.append([(end*(x+cos(angle)*u*t),s*(y+sin(angle)*u*t),.47+z*t) for u,z in profile])
    b.loft(rings,"Rubber",smooth=True)
    box(b,(end*2.161,0,.485),(.009,1.35,.021),"Zinc")
    for s in SIDES:
        box(b,(end*2.159,s*.512,.47),(.046,.052,.117),"Housing")


def ends(b,burn):
    for end in SIDES:
        x=2.036*end
        box(b,(x,0,.561),(.085,1.473,.451),"Apron")
        box(b,(2.062*end,0,.688),(.068,1.479,.233),"Black" if end>0 or burn else "Door")
        if not burn:
            bumper(b,end)
            # Fictional plates with stamped strokes rather than legible real registrations.
            level=.384 if end>0 else .673
            u=end*(2.128 if end>0 else 2.109)
            box(b,(u,0,level),(.029,.477,.122),"Black")
            box(b,(u+.014*end,0,level),(.01,.451,.104),"Liner")
            for i in (-6,-5,-3,-2,-1,1,2,4,5,6):
                box(b,(u+.021*end,i*.031,level),(.005,.017,.049 if i%3 else .039),"Seal")
        for s in SIDES:
            if end==1:
                box(b,(2.097,s*.579,.694),(.054,.367,.211),"Housing")
                if burn:
                    box(b,(2.129,s*.579,.68),(.033,.286,.159),"Black")
                    continue
                box(b,(2.124,s*.545,.698),(.02,.254,.17),"Zinc")
                box(b,(2.136,s*.546,.697),(.019,.227,.141),"Lens")
                box(b,(2.129,s*.713,.696),(.025,.073,.173),"Blink")
                for k in range(4):
                    box(b,(2.141,s*.713,.633+k*.04),(.006,.069,.009),"Orange")
                for j in range(11):
                    y=s*(.44+j*.021)
                    box(b,(2.148,y,.698),(.008,.005,.132),"Chrome")
                for z in (.657,.73):
                    box(b,(2.148,s*.551,z),(.008,.21,.005),"Zinc")
            else:
                box(b,(-2.098,s*.555,.702),(.053,.411,.191),"Housing")
                if not burn:
                    box(b,(-2.13,s*.556,.663),(.021,.377,.077),"Red")
                    box(b,(-2.13,s*.469,.746),(.021,.202,.065),"Red")
                    box(b,(-2.13,s*.653,.746),(.021,.155,.065),"Orange")
                    box(b,(-2.144,s*.421,.741),(.009,.087,.052),"White")
                    for j in range(4):
                        box(b,(-2.142,s*.556,.644+j*.017),(.008,.362,.004),"Red")
    for j in range(7):
        box(b,(2.107,0,.605+j*.03),(.028,.815,.011),"Steel" if j%3 else "Zinc")
    for k in range(-4,5):
        box(b,(2.101,k*.086,.688),(.019,.012,.197),"Seal")
    box(b,(2.117,0,.787),(.019,.813,.014),"Chrome")
    box(b,(2.114,0,.594),(.019,.813,.014),"Chrome")
    if burn:
        for j in range(5):
            beam(b,(2.133,-.681,.414+j*.011),(2.112,.591,.342+j*.011),.036,.011,"Ash")
    else:
        box(b,(2.117,0,.318),(.025,.636,.047),"Black")
        for j in range(-6,7):
            box(b,(2.133,j*.046,.315),(.018,.012,.042),"Seal")
        box(b,(-2.105,0,.811),(.023,.167,.023),"Zinc")


def rack(b):
    # A removable carrier above the gutter. All pieces share one visibility mask.
    for x in (-.789,.187):
        for s in SIDES:
            box(b,(x,.69*s,1.371),(.097,.057,.063),"Carrier")
            beam(b,(x,.692*s,1.361),(x,.612*s,1.494),.029,.029,"Carrier")
        box(b,(x,0,1.485),(.043,1.452,.036),"Carrier")
        for s in SIDES:
            box(b,(x,s*.672,1.532),(.027,.027,.122),"Carrier")
    for s in SIDES:
        box(b,(-.308,s*.672,1.582),(1.384,.027,.024),"Carrier")
    for i in range(4):
        box(b,(-.287,(i-1.5)*.258,1.51),(1.377,.062,.022),"Carrier")
    for i in range(5):
        box(b,(-.417+.06*sin(i),-.112+(i%3)*.128,1.55+.054*(i//3)),
            (2.383+.078*cos(i),.116,.052),"Cedar")
    for x in (-.793,.197):
        box(b,(x,.014,1.636),(.052,.392,.016),"Tie")
        for s in SIDES:
            beam(b,(x,.013+s*.189,1.635),(x,.013+s*.257,1.461),.049,.015,"Tie")


def build(b,burn):
    shell(b,burn)
    cabin(b,burn)
    interior(b,burn)
    ends(b,burn)
    if burn:
        # The body settles on its bare rims. Keep shared vertices aligned while
        # pulling the roof down on the driver's side and buckling the bonnet.
        for v in b.bm.verts:
            p=v.co
            if p.z>.42:
                bow=max(0.,1-abs(p.x+.257)/1.22)*max(0.,(p.z-.796)*1.67)
                p.z-=bow*(.097+.136*(p.y+.6)+.044*sin(p.x*11))
                p.y-=bow*.086
                if p.x>1.414:
                    p.z+=.042*cos(p.y*7+p.x)*min(1,(p.x-1.414)*2)
            p.z-=.122
    for x in AXLES:
        for s in SIDES:
            wheel(b,x,s,burn)
