"""Pantile courses and folded metal roofs. No change to mapped access or gameplay bounds."""
from math import cos,hypot,pi,ceil
from home_mesh import Mesh
from home_plan import CHART,Plan
from home_walls import shell,barn_yard


def roof(m):
    p=m.plan
    x,y=p.half
    gable=x+(.458 if p.barn else .364)
    run=y+(.417 if p.barn else .353)
    peak=p.ridge-.114
    fall=p.pitch
    def level(q):
        return peak-q*fall
    for side,sign in (("S",-1),("N",1)):
        m.section("roof/bed/"+side)
        m.prism([(-gable,0,peak-.138),(gable,0,peak-.138),
                 (gable,sign*run,level(run)-.138),(-gable,sign*run,level(run)-.138)],
                (0,0,.139),"Ash",.542)
        # Every rafter bears on the long wall and ends just behind the fascia.
        n=round((2*gable-.237)/.635)
        for k in range(n+1):
            a=(k/n-.5)*(2*gable-.237)
            m.beam((a,sign*(y-.32),level(y-.32)-.184),
                   (a,sign*(run-.017),level(run-.017)-.184),.083,.124,"Ash",.692,axis=(1,0,0))
        for a in (-1,1):
            start=(a*(gable+.013),0,peak-.027)
            end=(a*(gable+.013),sign*run,level(run)-.027)
            m.beam(start,end,.173,.063,"Ash",.939,axis=(1,0,0))
            m.beam((start[0],0,start[2]+.103),(end[0],end[1],end[2]+.103),.029,.093,"Sheet",.76,axis=(1,0,0))
        m.box((0,sign*run,level(run)-.089),(2*gable,.061,.228),"Ash",.674)
        if p.barn:
            steel(m,side,sign,gable,run,level)
        else:
            pans(m,side,sign,gable,run,level)
        if p.pipes[side]:
            drain(m,side,gable,run-y,level(run))
    m.section("roof/ridge")
    if p.barn:
        for sign in (-1,1):
            m.prism([(-gable-.056,0,6.965),(gable+.056,0,6.965),
                     (gable+.056,sign*.271,6.786),(-gable-.056,sign*.271,6.786)],
                    (0,0,.031),"Sheet",.852)
    else:
        n=round((2*gable+.09)/.343)
        rng=m.roll("ridge")
        for i in range(n):
            a=-gable-.045+i*(2*gable+.09)/n
            m.tube((a,0,6.899),(a+(2*gable+.09)/n+.009,0,6.899),.101,"Tile",rng.uniform(.61,.947),10)
        chimney(m)
        porch(m)


def pans(m,side,sign,gable,run,level):
    """Raised side roll and overlapping, slightly chipped lower lips. Repair near the stack."""
    m.section("pantiles/"+side)
    rng=m.roll(m.tag)
    n=round(2*gable/.229)
    rows=round(hypot(run,run*m.plan.pitch)/.333)
    batch=[rng.uniform(.62,.936) for i in range(n)]
    for j in range(rows):
        a=run*(1-j/rows)+.058
        b=run*(1-(j+1)/rows)
        for i in range(n):
            x=gable*(2*i/n-1)
            pitch=2*gable/n
            if sign==1 and abs(x+pitch*.5+1.678)<.282 and abs((a+b)*.5-.851)<.224:
                continue
            newer=sign==1 and hypot(x+1.697,a-.982)<rng.uniform(.483,1.15)
            light=rng.uniform(.618,1)*batch[i]*(.834 if j==0 else 1)
            streak=max(0,1-abs(x+1.678)/.54)*min(1,max(0,a-1.1))
            light*=1-.38*streak
            tint=(.904,.935,.752) if newer else (light,light*.77,light*.745)
            lo=a+rng.uniform(-.009,.009)
            shift=rng.uniform(-.004,.003)
            # A tile has a shaped top, exposed toe and a return at each verge.
            def span(q,h):
                return [(x+u*pitch,sign*q,level(q)+z+h+shift) for u,z in
                        [(0,.026),(.177,.051),(.319,.021),(.68,.003),(1,.025)]]
            toe=span(lo,.043)
            head=span(b,.011)
            bottom=[(u,v,z-.023) for u,v,z in toe]
            start=len(m.points)
            m.points+=toe+head+bottom
            for k in range(4):
                for band in ((k,k+1,k+6,k+5),(k+10,k+11,k+1,k)):
                    face=[start+v for v in band]
                    m.face(face if sign==-1 else face[::-1],"Tile",tint)


def steel(m,side,sign,gable,run,level):
    m.section("steel/"+side)
    rng=m.roll(m.tag)
    # Pressed profile. Replacement sheets share the same pitch but carry less oxide.
    n=round(2*gable/1.041)
    lines=12
    for j in range(2):
        lo=run*(j+1)/2+.061
        hi=run*j/2
        for i in range(n):
            x=gable*(2*i/n-1)
            scale=rng.uniform(.476,.96)
            if i in (3,4) and sign>0 and j==1 or (i==9 and j==0 and sign<0):
                tint=(.948,.972,.999)
            elif rng.random()<.289:
                tint=(scale,scale*.556,scale*.38)
            else:
                tint=(scale*.691,scale*.811,scale*.909)
            edge=lo+rng.uniform(-.019,.012)
            root=len(m.points)
            for k in range(lines*4+1):
                u=x+2*gable*k/(n*lines*4)
                z=.009*(1+cos(pi*k*.5))+.016*(1-j)
                m.points.extend([(u,sign*hi,level(hi)+.01+z),(u,sign*edge,level(edge)+.021+z),
                                 (u,sign*edge,level(edge)+.012+z)])
            for k in range(lines*4):
                for q in ((0,3,4,1),(1,4,5,2)):
                    f=[root+3*k+t for t in q]
                    m.face(f if sign>0 else f[::-1],"Sheet",tint)
            if j==1:
                for f in (.133,.798):
                    u=x+2*gable*f/n
                    v=run-.143
                    m.tube((u,sign*v,level(v)+.003),(u,sign*v,level(v)+.063),.017,"Iron",.95,6)


def drain(m,side,gable,out,height):
    m.section("drain",side)
    x=m.plan.pipes[side][0]
    z=height-.108
    for s in (-1,1):
        m.tube(m.p(0,z,out+.081),m.p(s*gable,z-s*.019,out+.081),.078,"Sheet",.658,10)
    for k in range(round(gable*2)):
        u=k-gable+.37
        m.board(u,z-.033,out+.073,.038,.074,.197,"Iron")
    joint=[(height-.083,out+.081),(height-.289,out+.081),(height-.562,.105),(.286,.105),(.182,.346)]
    for i,(a,b) in enumerate(zip(joint,joint[1:])):
        m.tube(m.p(x,*a),m.p(x,*b),.054,"Sheet",.733,10)
        if i in (1,2):
            m.tube(m.p(x,b[0]+.012,b[1]),m.p(x,b[0]-.037,b[1]),.062,"Iron")
    for v in (.56,1.8):
        m.board(x,v,.064,.154,.049,.194,"Iron")
    m.board(x,.096,.419,.378,.117,.938,"Stone",.573)


def chimney(m):
    m.section("flashing")
    x,y=-1.678,.851
    m.prism([(x+u,v,6.886-v+.082) for u,v in [(-.486,.424),(.486,.424),(.486,1.263),(-.486,1.263)]],
            (0,0,.036),"Sheet",.724)
    m.box((x,y,6.48),(.672,.573,2.066),"Brick",.821)
    m.box((x,y,6.451),(.705,.61,.162),"Sheet",.723)
    for z,w in ((7.349,.758),(7.462,.816)):
        m.box((x,y,z),(w,w-.115,.115),"Brick")
    m.box((x,y,7.561),(.864,.751,.103),"Stone",.879)
    for i in (-1,1):
        m.tube((x+i*.169,y,7.602),(x+i*.169,y,7.83),.115,"Tile",.757,12)
        m.tube((x+i*.169,y,7.788),(x+i*.169,y,7.842),.137,"Tile",.527,12)
        m.tube((x+i*.169,y,7.84),(x+i*.169,y,7.846),.099,"Gap",1,12)


def porch(m):
    m.section("porch","E")
    c=m.plan.walls["E"][0].mid
    m.board(c,.092,.653,1.718,.183,1.382,"Stone",.909)
    m.board(c,.049,1.453,1.795,.098,.327,"Stone",.764)
    for sign in (-1,1):
        u=c+sign*.787
        m.board(u,.265,1.115,.197,.247,.198,"Stone",.973)
        m.board(u,1.403,1.115,.111,2.137,.116,"Paint",.742)
        m.board(u,2.425,.615,.121,.114,1.296,"Ash",.755)
        m.stripe((c+sign*.433,2.391),(u,1.951),1.112,.077,.084,"Paint",.835)
        m.beam(m.p(u,2.01,1.114),m.p(u,2.404,.689),.072,.077,"Ash",.918)
        m.board(u,2.15,1.119,.139,.134,.163,"Paint",.749)
    m.board(c,2.395,1.104,1.958,.126,.163,"Paint",.816)
    m.board(c,2.58,.055,2.21,.132,.154,"Ash")
    for j in range(15):
        u=c+(j-7)*.151
        m.prism([m.p(x,h,d) for x,h,d in [(u-.078,2.742,-.036),(u+.078,2.742,-.036),
                    (u+.078,2.474,1.388),(u-.078,2.474,1.388)]],(0,0,.035),"Sheet",.61+.06*(j%5))
        m.tube(m.p(u-.076,2.779,-.034),m.p(u-.076,2.51,1.386),.018,"Sheet",.745,6)
    m.board(c,2.453,1.377,2.268,.128,.079,"Paint",.837)
    # A garden seat under the north window and stacked split wood along the blank west return.
    m.section("seat","N")
    for u in (-.143,.815):
        m.board(u,.262,.291,.115,.456,.352,"Ash",.655)
    for j in range(3):
        m.board(.337,.494,.146+j*.146,1.361,.069,.14,"Ash",.812+j*.073)
    m.section("fuel","W")
    rng=m.roll("fuel")
    for j in range(6):
        for k in range(9-j//3):
            u=-3.177+.176*k+.077*(j%2)
            z=.176+.148*j+rng.uniform(-.012,.012)
            m.tube(m.p(u,z,.064),m.p(u,z,rng.uniform(.435,.566)),rng.uniform(.073,.093),"Ash",rng.uniform(.53,.96),7)
    m.board(-2.476,1.049,.34,1.739,.046,.622,"Sheet",.596)


def assemble(key):
    m=Mesh(Plan(key))
    for side in CHART:
        shell(m,side)
    if m.plan.barn:
        barn_yard(m)
    roof(m)
    return m
