"""Lived-in details following the edges of the existing plot, road and service lane."""
import math
import random
import block

SURFACES = {
    "Bark": ("Wood098",1.55,(.34,.28,.19),.95,0),
    "Asphalt": ("Asphalt033",3.75,(.37,.36,.36),.84,0),
    "Litter": ("ScatteredLeaves009",1.54,(.51,.412,.287),.9,0),
    "Amber": (None,1,(.34,.154,.047),.87,0),
    "Weed": (None,1,(.106,.096,.044),.97,0),
    "Faded": ("Metal064",1.68,(.3,.52,.56),.93,.2)
}


def yard(m):
    box,rod = m.box,m.rod
    r = random.Random(4735)
    m.group = "Motor court"
    # Staggered individual lock-ups beside the rear service road.
    box("Asphalt",-10.67,17,-.07,12.1,31,-.021)
    for i in range(6):
        x,y=-9+i*3.38,17.65+r.uniform(-.16,.16)
        color=r.choice(["Oxide","Base","Petrol","Faded","Iron"])
        box("Base",x-1.66,y,-.06,x+1.66,y+5.16,2.42)
        box(color,x-1.52,y-.036,.021,x+1.52,y+.021,2.24)
        for j in range(20):
            a=x-1.46+j*.151
            box(color,a,y-.053,.043,a+.023,y-.023,2.205)
        for a in (x-1.51,x,x+1.51):
            box("Iron",a-.023,y-.062,.024,a+.023,y-.036,2.257)
        box("Stone",x+.098,y-.068,1.025,x+.315,y-.06,1.165)
        m.solid(r.choice(["Faded","Zinc","Oxide","Pitch"]),[
            (x-1.686,y-.19,2.5),(x+1.686,y-.19,2.5),(x+1.686,y+5.33,2.81),(x-1.686,y+5.33,2.81)],.094)
        for j in range(11):
            u=x-1.54+j*.296
            rod("Zinc",(u,y-.19,2.5),(u,y+5.33,2.81),.019,5)
    # Utility poles on the far verge with insulated cross pieces and slack spans.
    m.group = "Service wires"
    for x in range(-62,70,22):
        y=-21.39
        rod("Stone",(x,y,-.18),(x,y,8.15),.106)
        box("Iron",x-.055,y-.94,7.72,x+.055,y+.94,7.79)
        for d in (-.78,.11,.78):
            rod("Lime",(x,y+d,7.78),(x,y+d,7.98),.072)
            def p(t):
                return x+t*22,y+d,7.98-2.38*t*(1-t)
            for k in range(14):
                rod("Iron",p(k/14),p((k+1)/14),.015,5)


def seats(m):
    m.group = "Waiting area"
    box,rod=m.box,m.rod
    for x,y in ((-6.7,-8.78),(8.5,-8.78)):
        for a in (-.72,.72):
            box("Iron",x+a-.057,y-.21,-.025,x+a+.057,y+.22,.45)
            rod("Iron",(x+a,y+.182,.402),(x+a,y+.299,.936),.031)
        for i in range(5):
            q=y-.242+i*.092
            box("Lath",x-1.085,q,.45,x+1.085,q+.078,.504,.012)
        for i in range(3):
            q=y+.16+i*.022
            box("Lath",x-1.08,q,.591+i*.108,x+1.08,q+.05,.684+i*.108,.009)
        u=x-1.6
        rod("Iron",(u,y,-.01),(u,y,.67),.221,12)
        rod("Petrol",(u,y,.11),(u,y,.636),.243,12)
        rod("Zinc",(u,y,.66),(u,y,.7),.23,12)
        rod("Iron",(u,y,.69),(u,y,.707),.197,12)
    m.group = "Noticeboard"
    x,y=-2.71,-7.95
    for u in (x-.47,x+.47):
        box("Iron",u-.038,y-.042,-.038,u+.038,y+.045,1.9)
    box("Petrol",x-.66,y-.065,.864,x+.66,y+.08,1.828,.019)
    box("Bark",x-.614,y-.071,.91,x+.614,y-.06,1.773)
    for i in range(5):
        for j in range(2):
            if (i,j)==(1,0):
                continue
            u=x-.57+i*.235
            h=.99+.373*j+.028*math.sin(67*i+j)
            box(("Stone","Paper","Linen","Lime")[i%4],u,y-.078,h,u+.207,y-.07,h+.31)
            for k in range(4):
                box("Base",u+.025,y-.081,h+.129+k*.032,u+.18,y-.077,h+.137+k*.032)
    box("Tin",x-.712,y-.21,1.872,x+.712,y+.177,1.928,.012)
    m.group = "Collection point"
    for i,x in enumerate((11.37,12.74,14.10)):
        y=-6.5
        for dx in (-.49,.49):
            for dy in (-.31,.31):
                rod("Iron",(x+dx-.042,y+dy,.093),(x+dx+.042,y+dy,.093),.101,10)
        box(("Petrol","Iron","Faded")[i],x-.567,y-.43,.167,x+.567,y+.43,1.17,.043)
        box("Base",x-.613,y-.482,1.121,x+.613,y+.482,1.212,.026)
        box("Iron",x-.34,y-.494,1.086,x+.34,y-.463,1.142)
        box("Stone",x-.16,y-.438,.671,x+.161,y-.428,.836)
        for j in range(3):
            u=x-.11+j*.083
            box("Zinc",u,y-.443,.698,u+.05,y-.437,.804)


def verge(m):
    m.group = "Edges"
    r=random.Random(2231)
    # Broken lines of fallen foliage gather along the curb, leaving entrances clear.
    for i in range(85):
        x=r.uniform(-23,23)
        if abs(x)<1.78:
            continue
        y,z=r.choice([(-10.51,-.007),(-10.99,-.145),(-8.37,-.007),(-19.11,-.145)])
        for k in range(r.randint(7,21)):
            a=x+r.gauss(0,.485)
            b=y+r.gauss(0,.075)
            if y==-8.37 and (abs(a)<2.8 or abs(a)>10.2):
                continue
            size=r.uniform(.027,.093)
            h=z+r.uniform(.001,.014)
            m.solid(r.choice(["Litter","Weed","Bark","Amber"]),
                    [(a-size,b,h),(a,b-.56*size,h+.004),(a+size,b,h+.016),(a,b+.71*size,h+.009)],.002)
    for x in (-15.7,-12.76,12.63,15.81):
        for k in range(54):
            y=r.uniform(-5.6,10.37)
            u=x+r.uniform(-.52,.54)
            for j in range(4):
                dx,dy=r.uniform(-.11,.11),r.uniform(-.13,.13)
                m.rod(r.choice(["Weed","Bark"]),(u,y,-.045),(u+dx,y+dy,r.uniform(.071,.33)),.009,3)
    # Utility cuts, repairs, asphalt joints and a crossing beside the return lane.
    for a,b,w in ((-31,-21,.56),(-15,-4,.37),(5.6,14,.45),(21,39,.73)):
        m.box("Asphalt",a,-18.662,-.16,b,-18.662+w,-.144)
    for x in (-17.08,18.47):
        for j in range(9):
            y=-18.96+j*.924
            m.box("Stone",x-1.245,y,-.152,x+1.245,y+.414,-.14)
    for x in (-16.1,17.52):
        m.rod("Iron",(x,-9.934,-.015),(x,-9.934,2.96),.046)
        m.box("Lime",x-.326,-9.999,2.365,x+.326,-9.922,3.034,.017)
        m.box("Petrol",x-.294,-10.007,2.394,x+.294,-9.995,3.002)
        for j in range(3):
            m.box("Lime",x-.211,-10.011,2.45+j*.073,x+.213,-10.006,2.478+j*.073)


def scene(m):
    yard(m)
    seats(m)
    verge(m)
