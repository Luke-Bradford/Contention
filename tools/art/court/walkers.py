"""Original scale figures for the static street. Metres, upright, forward +Y."""
import math
import random

from variation import seed


def walker(mesh,key,px,py):
    rng=random.Random(seed(key,"anatomy"))
    gait=random.Random(seed(key,"step"))
    phase=gait.uniform(-math.pi,math.pi)
    stride=math.cos(phase)
    heading=gait.uniform(-.22,.22)
    scale=rng.uniform(.977,1.093)
    bulk=rng.uniform(.916,1.064)
    shade=rng.choice(("Cloth","Field","Duffle"))
    bag=rng.choice(("Duffle","Straw","Field"))
    c,s=math.cos(heading),math.sin(heading)

    kit=random.Random(seed(key,"pack"))
    style=kit.randrange(4)
    high=kit.uniform(.399,.463) if style<2 else kit.uniform(.49,.586)
    w=kit.uniform(.104,.142) if style==0 else kit.uniform(.144,.173)
    bend_forward=gait.uniform(-.044,.127)
    head=gait.uniform(-.43,.43)
    roll=.061*stride
    swing=gait.uniform(.88,1.5)

    def pt(x,y,z):
        # The shoulders counter-rotate against the hips. Weight stays over the planted leg.
        k=max(0,min(1,(z-hip)/.39))
        y+=k*(bend_forward*(z-hip)+.19*x*stride)
        x+=.024*math.sin(phase)*min(1,z/.88)
        z+=x*roll*k
        if z>hip+.56:
            t=head*min(1,(z-hip-.56)/.104)
            pivot=.10+bend_forward*(z-hip)
            x,y=x*math.cos(t)-(y-pivot)*math.sin(t),pivot+x*math.sin(t)+(y-pivot)*math.cos(t)
        return px+scale*(c*x-s*y),py+scale*(c*y+s*x),scale*z

    def layer(mat,sections,n=12,roundness=1):
        # Elliptical sections with independently controlled offsets and thickness.
        def superellipse(v):
            return math.copysign(abs(v)**roundness,v)
        rings=[]
        for x,y,z,a,b in sections:
            rings.append([pt(x+bulk*a*superellipse(math.cos(i*math.tau/n)),
                             y+b*superellipse(math.sin(i*math.tau/n)),z) for i in range(n)])
        mesh.loft(rings,mat,smooth=True)

    def torso(mat,rows,power=1):
        layer(mat,[(0,y,z,a,b) for z,y,a,b in rows],16,power)

    # The pelvis drops during the long step. The jacket overlaps the waistband.
    hip=.901-.049*stride**2
    def body(mat,rows,power=1):
        torso(mat,[(hip+z,y,a,b) for z,y,a,b in rows],power)
    body(shade,[(-.11,0,.171,.122),(.01,.013,.178,.112),(.094,.011,.151,.123),
                (.14,.032,.164,.112),(.27,.057,.183,.131),(.456,.066,.222,.119),
                (.512,.077,.207,.09),(.535,.078,.112,.083)],.82)
    body("Field",[(.111,.031,.167,.139),(.128,.031,.177,.143),(.264,.048,.194,.15),
                  (.411,.064,.205,.13),(.484,.073,.183,.114)],.77)
    body("Soot",[(.049,.019,.18,.135),(.099,.022,.177,.133)],.76)
    body("Cloth",[(.493,.069,.132,.098),(.53,.078,.133,.112),(.587,.087,.117,.099)],.74)
    # Cheek and skull, then the cloth-covered helmet and its shallow brim.
    body("Skin",[(.572,.118,.051,.072),(.599,.122,.072,.085),(.663,.115,.086,.103),
                 (.715,.103,.093,.112),(.787,.089,.082,.086),(.803,.086,.038,.048)])
    body("Soot",[(.677,.1,.112,.134),(.693,.107,.118,.142)])
    body(bag,[(.686,.102,.118,.134),(.705,.106,.124,.14),(.737,.099,.121,.133),
              (.776,.097,.108,.12),(.812,.092,.083,.092),(.833,.092,.047,.05),
              (.839,.094,.013,.016)])
    body("Field",[(.716,.106,.125,.139),(.737,.101,.126,.137)])
    body("Cloth",[(.539,.046,.126,.117),(.574,.032,.117,.113),(.618,.063,.105,.078)],.83)
    body("Field",[(.038,.003,.187,.141),(.043,.007,.19,.146),(.06,.01,.175,.137)])
    # A soft valise, top flap and two shoulder straps. Some carry an outer pocket or rolled coat.
    body(bag,[(.145,-.106,w*.63,.049),(.175,-.112,w*.95,.081),(.21,-.115,w,.091),
              (high-.072,-.092,w*1.02,.103),(high,-.072,w*.88,.079)],.52)
    body(shade,[(high-.102,-.12,w*1.02,.106),(high-.077,-.124,w*1.05,.112),
                (high-.011,-.105,w*1.04,.109),(high+.027,-.081,w*.81,.087)],.55)
    if style in (0,2):
        body(bag,[(.175,-.21,w*.72,.025),(.201,-.216,w*.84,.044),
                  (high-.158,-.205,w*.81,.042),(high-.114,-.193,w*.68,.036)],.54)
    else:
        body(shade,[(.113,-.191,.171,.042),(.146,-.196,.222,.073),(.197,-.19,.221,.078),
                    (.226,-.187,.191,.041)],.61)
    for dz in (.072,.215,.342,.513):
        if dz>.1 and dz>high-.02:
            continue
        depth=-.146 if dz<.1 else -.2
        body("Field",[(dz,depth,.142,.023),(dz+.014,depth,.143,.024)],.51)

    for side in (-1,1):
        hand=side*stride
        layer(bag,[(side*.132,.03,hip+.328,.026,.146),(side*.143,.033,hip+.458,.029,.149),
                   (side*.132,.049,hip+.518,.023,.092)],9,.7)
        layer("Soot",[(side*.078,-.218,hip+.191,.014,.009),
                      (side*.085,-.241,hip+high-.067,.014,.01),
                      (side*.089,-.19,hip+high,.014,.009)],7,.5)
        layer("Soot",[(side*.105,.08,hip+.617,.019,.04),
                      (side*.111,.085,hip+.708,.027,.038)],9)
        layer(shade,[(side*.165,-.086,hip+.061,.061,.069),
                     (side*.174,-.088,hip+.154,.066,.071)],9,.51)
        u=side*.093
        # Two equal leg segments meet in a forward-bending knee.
        lift=.101*max(0,side*math.sin(phase))
        heel=.127+lift
        travel=hand*.312
        dist=math.hypot(hip-heel,travel)
        bend=math.sqrt(max(0,.421**2-(dist/2)**2))
        ky=travel*.5+bend*(hip-heel)/dist
        kz=(hip+heel)*.5+bend*travel/dist
        knee=u*1.16
        foot=u*1.28
        layer("Field",[(foot,travel,heel+.027,.059,.071),
              (foot,travel,heel+.083,.064,.072),(foot,travel*.91+ky*.09,heel+.109,.075,.079),
              (foot,travel*.55+ky*.45,(kz+heel)/2,.074,.081),
              (knee,ky,kz-.033,.066,.073),(knee,ky,kz+.031,.081,.084),
              (knee,ky*.87,kz+.09,.081,.087),(u,.41*ky,hip-.154,.089,.103),
              (u,0,hip+.019,.091,.114)])
        layer(shade,[(knee,ky+.062,kz-.071,.047,.027),(knee,ky+.066,kz-.017,.064,.044),
                     (knee,ky+.064,kz+.056,.063,.031)],10,.67)
        layer("Soot",[(foot,travel+.049,lift,.059,.134),(foot,travel+.052,lift+.041,.061,.141),
              (foot,travel+.042,lift+.083,.059,.133),(foot,travel,lift+.12,.055,.076),
              (foot,travel,lift+.205,.066,.071)],12,.69)
        layer(bag,[(u*1.86,0,hip-.011,.053,.065),(u*1.86,0,hip+.109,.053,.065)],8,.4)
        # Arm swing is opposed to the ipsilateral leg. Sleeves taper at each wrist.
        layer(shade,[(side*.158,ky*.55,hip-.267,.042,.065),
                   (side*.164,ky*.51,hip-.244,.052,.09),
                   (side*.166,ky*.38,hip-.146,.049,.098),
                   (side*.158,ky*.36,hip-.137,.045,.089)],9,.5)
        for dz in (.191,.249):
            layer(shade,[(foot,travel,heel+dz-.103,.074,.079),
                         (foot,travel,heel+dz-.085,.082,.092),
                         (foot,travel,heel+dz-.071,.071,.081)],10)
        elbow=.033-.134*hand*swing
        wrist=.142-.223*hand*swing
        layer(shade,[(side*.251,wrist,hip+.025,.044,.049),
              (side*.253,wrist,hip+.061,.059,.06),(side*.278,(wrist+elbow)*.5,hip+.156,.067,.077),
              (side*.274,elbow,hip+.211,.061,.077),(side*.268,elbow,hip+.253,.074,.074),
              (side*.235,.057-.08*hand,hip+.411,.074,.083),
              (side*.213,.063,hip+.485,.081,.083),(side*.203,.067,hip+.512,.044,.054)])
        layer("Soot",[(side*.239,wrist+.043,hip-.061,.031,.04),
                      (side*.25,wrist+.012,hip-.014,.043,.056),(side*.251,wrist,hip+.041,.041,.049)])
        if style>=2 or side<0:
            layer(bag,[(side*w,-.125,hip+.201,.038,.056),(side*(w+.01),-.132,hip+.316,.045,.06),
                       (side*w,-.12,hip+.366,.039,.048)],9,.55)
        layer("Cloth",[(side*.265,elbow,hip+.249,.077,.078),
                       (side*.259,elbow,hip+.276,.081,.083),
                       (side*.255,elbow+.006,hip+.29,.073,.072)],10)
    return scale*(hip+.839)


def column(mesh,people):
    return [walker(mesh,f"mill/{i}",*pos) for i,pos in enumerate(people)]
