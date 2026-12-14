"""Tram works runtime prototypes. This module contains geometry only."""
from dataclasses import asdict
import math
import random

import lane
import variation


# Pivots at the centre of the outside wall line at grade. x and y in Blender metres.
HOMES=((21,-29.6,.27),(23,-9.86,.02),(30,9.74,.58),(37,29.42,.11))
# Secondary elevations around the yard. These are outside the hero building family.
NEIGHBOURS={
    "SM_Exchange":(36,13,7,"panel",511),
    "SM_Weavers":(27,12,4,"brick",763),
    "SM_Estate":(22,14,9,"slab",977),
    "SM_Lockups":(18,6,1,"garages",26),
}
PLOTS=(
    ("Exchange",-26,45,180),("Weavers",13,39,180),("Estate",48,44,90),
    ("Lockups",-31,29,0),("Lockups",8,16,180),("Lockups",35,16,180),
    ("Weavers",-66,6,0),("Exchange",84,9,0),("Estate",-71,41,-90),
    ("Estate",-62,-46,180),("Weavers",56,-46,180),("Exchange",-94,-55,180),
    ("Exchange",39,84,0),("Estate",-7,79,0),("Weavers",-50,83,0),
    ("Weavers",-19,106,0),("Exchange",11,112,180),("Lockups",7,54,0),
    ("Estate",104,85,90),("Exchange",-97,77,-90),("Lockups",-37,61,0),
    ("Estate",127,13,-90),("Weavers",116,-48,180),("Exchange",82,-56,90),
    ("Weavers",185,-14,90),("Estate",198,13,0),("Estate",188,-48,90),
)
# Opening number is one-based, ordered left to right in the authored local frame.
SITES=(8,17)
GLASS={"WarmGlass","Reflex","Smoke","SootGlass","RainGlass","Pane"}
WALL={"OchreWash","Shop","Plinth","OldPatch","Sill","Kiln"}


def tramway(m):
    lane.ground(m,True,tram=True)
    m.group="Tram reservation"
    box=m.box
    r=random.Random(632)
    # Continue the ground through the full range of the game cameras.
    box("Earth",-560,-500,-1.75,560,500,-.239)
    for a,b in ((-163,-100),(100,174)):
        box("WetRoad",a,-11.72,-.337,b,-3.38,-.137)
        box("Paving",a,-3.38,-.212,b,2,-.024)
    box("Slab",174,-34,-.28,177,16,-.039)
    for key,x,y,yaw in PLOTS:
        w,d=NEIGHBOURS["SM_"+key][:2]
        if yaw%180:
            w,d=d,w
        ground=grade(x,y)
        box("Base",x-w/2-.22,y-d/2-.22,-.32,x+w/2+.22,y+d/2+.22,ground+.026)
    box("Grass",-183,14,-.53,187,170,-.152)
    box("Road",-154,19,-.25,146,25,-.126)
    box("Gravel",-156,-22.25,-.339,168,-14.51,.009)
    for centre in (-16.56,-20.045):
        for k in range(-141,142):
            x=k*.687+r.uniform(-.033,.033)
            box(r.choice(["OldWood","Bark","Oxide"]),x-.122,centre-1.21,-.04,x+.12,centre+1.21,.052)
        for u in (centre-.75,centre+.75):
            box("Oxide",-149,u-.074,.034,149,u+.074,.063)
            box("Iron",-149,u-.023,.058,149,u+.023,.164)
            box("Tin",-149,u-.04,.157,149,u+.04,.182)
    for x in (-65.2,-36.3,23.1,52.6):
        m.rod("Lip",(x,-22.46,-.12),(x,-22.46,6.834),.102,10)
        m.rod("Iron",(x,-22.46,6.45),(x,-16.18,6.39),.054)
        m.rod("Iron",(x,-22.46,5.57),(x,-19.82,6.399),.053)
    for x in (-30,3,48):
        for y in (-20.045,-16.56):
            for d in (-1,0,1):
                off=y+d*.534
                box("Slab",x-1.91,off-.207,.015,x+1.91,off+.206,.163)
    box("WetRoad",-130,-32,-.28,130,-23,-.118)
    box("Slab",-130,-35.63,-.2,130,-31.91,.004)
    for k in range(-75,76):
        x=1.5*k
        box("Concrete",x,-23.06,-.196,x+1.49,-22.789,.049)
        if k%5==0:
            box("Marking",x,-27.51,-.12,x+3.02,-27.391,-.107)
    # Patched paths join the rear courts to a service road.
    for x in (-29.6,-9.86,9.74,29.42):
        box("Paving",x+1.07,10.34,-.2,x+2.236,19.04,-.032)
    for x,y,n in ((-49,-37,16),(18,-37,20),(-32,17,9),(15,30,12)):
        for k in range(n):
            a=x+2.15*k
            h=1.44+r.uniform(-.054,.059)
            box("Base",a,y,-.21,a+.18,y+.236,h+.15)
            box("Plinth",a+.18,y+.024,-.18,a+2.15,y+.167,h)
            box("Slab",a+.15,y+.006,h,a+2.16,y+.193,h+.072)


def grade(x,y):
    return -.143 if y>14 else -.049


def placements():
    choices=variation.street([f"works/id{number}" for number,_,_ in HOMES])
    return [dict(address=num,centre=[x,y],settings=asdict(style))
            for (num,x,y),style in zip(HOMES,choices)]


def location(number):
    floor,column=divmod(number-1,len(lane.BAYS))
    if not 0<=floor<4 or column==3:
        raise ValueError(number)
    x,w=lane.BAYS[column]
    return x,.72+floor*3.22+.676,w,2.51-.676


def opening(x,z):
    i=max(0,min(3,math.floor((z-.72)/3.22)))
    j=min(range(6),key=lambda j:abs(x-lane.BAYS[j][0]))
    return 1+6*i+j


def render_home(m,style,split=False):
    """Omit independent inserts without shifting the stream for another window."""
    def glass(model,r,x,z,w,h,frame,lights):
        n=opening(x,z)
        if split and n in SITES:
            return
        lane.pane(model,r,x,z,w,h,frame,lights)
    lane.tenement(m,style,glass)
    back(m,style)
    if style.key=="works/id30":
        for site in SITES:
            room(m,site)


def room(m,number):
    """The room persists behind the removable window, including its furniture."""
    x,z,w,h=location(number)
    s=z-.676
    m.group="Interior"+str(number)
    box=m.box
    finish="Sage" if number==8 else "Paper"
    # Partition, half-open door and a recess leading into the unlit hall.
    box("Lath",x-1.34,.36,s-.12,x+1.34,4.38,s)
    box("Sill",x-1.34,.36,s+2.977,x+1.34,4.38,s+3.21)
    for u in (x-1.35,x+1.26):
        box(finish,u,.41,s,u+.09,3.41,s+3)
    box(finish,x-1.27,3.3,s,x-.97,3.42,s+2.98)
    box(finish,x-.011,3.3,s,x+1.3,3.42,s+2.98)
    box(finish,x-.97,3.3,s+2.14,x-.011,3.42,s+2.98)
    box("OldWood",x-1.01,3.24,s+2.08,x+.03,3.39,s+2.17)
    for u in (x-.99,x-.064):
        box("OldWood",u,3.24,s,u+.084,3.36,s+2.11)
    m.solid("Lath",[(x-.91,3.29,s+2.07),(x-.61,2.487,s+2.07),
                    (x-.56,2.51,s+2.07),(x-.86,3.313,s+2.07)],2.054)
    # Glazed cupboard without a reflective pane, books, and a pendant.
    box("OldWood",x+.371,1.55,s+.04,x+1.244,2.01,s+1.721)
    box("Void",x+.413,1.537,s+.53,x+1.192,1.558,s+1.68)
    for k in range(4):
        u=s+.52+.356*k
        box("Lath",x+.402,1.38,u,x+1.218,1.565,u+.031)
        for j in range(7-k):
            t=x+.427+j*.09
            box(("Iron","Petrol","Paper","Oxide")[(k+j)%4],t,1.416,u+.032,t+.078,1.555,u+.23+.019*(j%5))
    m.rod("Iron",(x+.018,1.88,s+2.94),(x+.018,1.88,s+2.145),.011)
    for r,height in ((.153,2.228),(.229,2.144)):
        m.rod("Lime",(x+.018,1.88,s+height),(x+.018,1.88,s+height+.09),r,16)


def back(m,style):
    """Back court windows and service entry. A fire wall at one end, stairs at the other."""
    m.group="Service court"
    for side,d,bays in ((2,10.43,(-7,-4.46,-1.61,1.53,4.5,7)),(1,8.65,(2.86,7.25))):
        m.frame(side,d)
        for i in range(4):
            for j,x in enumerate(bays):
                r=style.windows(i,side*10+j)
                # -Y outward in each local plane. Keep the inserts proud of the
                # uninterrupted rear masonry behind their windows.
                z=1.413+i*3.22
                if side==2 and j==2 and not i:
                    m.box("OldWood",x-.759,-.094,.134,x+.759,.02,2.677)
                    m.box("Pane",x-.602,-.108,1.344,x+.602,-.082,2.542)
                    m.box("Concrete",x-.91,-1.06,2.768,x+.91,.05,2.92)
                    m.box("Plinth",x-.84,-.633,-.114,x+.84,0,.17)
                    continue
                width=r.choice((1.286,1.344,1.55))
                m.box("Sill",x-width/2-.087,-.135,z-.077,x+width/2+.087,.012,z+1.847)
                lane.pane(m,r,x,z,width,1.714,r.choice(("Lime","DirtyWhite","OldWood")),2,-.246)
        for x in ((-8.126,8.29) if side==2 else (1.061,)):
            lane.pipe(m,x,13.78)
        if side==2:
            lane.cable(m,(-8.35,-.183,4.678),(8.57,-.169,4.258),.573,.022)
    m.frame(0)


def insert(m,style,number,broken=False):
    """One removable casement and reveal, reusable at an unchanged building pivot."""
    x,z,w,h=location(number)
    i,j=divmod(number-1,6)
    assert style.balcony!=j and (i,j) not in style.condenser
    m.group="Opening"+str(number)
    r=style.windows(i,j)
    frame=r.choice(["DirtyWhite","DirtyWhite","OldWood","Lime"])
    if not broken:
        return lane.pane(m,r,x,z,w,h,frame,3 if w>1.8 else 2)
    # Part of the timber frame still holds a few glazed triangles. The second
    # location also loses its outer skim and exposes brick and twisted metal.
    large=number==17
    a,b=x-w/2,x+w/2
    box,rod=m.box,m.rod
    # Pull the torn curtain to one jamb. A clear central opening looks into the room.
    for k in range(7 if large else 4):
        u=b-.079-k*.039
        bottom=z+r.uniform(.11,.28)+.064*k
        v=.286+.046*(k%2)
        box("Drape" if large else "Linen",u,v,bottom,u+.043,v+.052,z+h-.039)
    for u in (a,b-.066):
        box("Char" if large else frame,u,.178,z,u+.066,.26,z+h)
    box("OldWood",a,.18,z+h-.081,b,.253,z+h)
    box("Concrete",a-.081,-.137,z-.097,b+.081,.23,z+.014,.014)
    if not large:
        box("OldWood",x-.039,.166,z,x+.034,.243,z+h*.47)
        rod("OldWood",(x,.191,z+h),(x+.121,.008,z+h*.777),.036,6)
    else:
        rod("Iron",(a,.197,z+.72),(x-.073,-.319,z+.43),.032)
        rod("Iron",(x-.073,-.319,z+.43),(x+.281,-.223,z+.198),.032)
    # Only part of the original glass survives, mostly behind the rebates.
    for start,limit in ((a+.045,a+w*.24),(x-.14,x+.036),(b-w*.17,b-.046)):
        u=start
        while limit-u>.019:
            span=min(limit-u,r.uniform(.026,.139))
            length=r.uniform(.037,.224)*(1.7 if u<a+.114 else 1)
            top=z+h-.073
            points=[(u,.218,top),(u+span,.218,top),
                    (u+r.uniform(.004,span),.218,top-length)]
            m.prism("Glint",points,[(p,q+.005,t) for p,q,t in points])
            if r.random()<.4:
                rod("Tin",points[1],points[2],.0019,4)
            u+=span+r.uniform(-.009,.016)
    for sign in (-1,1):
        edge=x+sign*w/2
        if large or sign<0:
            spall(m,r,edge,z,sign,large)
        # A thin branching crack from one corner, tapering into the render.
        start=edge+sign*.111,-.011,z+h+.177
        for k in range(10 if large else 5):
            finish=start[0]+sign*r.uniform(.014,.054),-.009,start[2]+r.uniform(-.012,.066)
            rod("Char",start,finish,.006/(1+k*.22),5)
            if k==2:
                rod("Char",start,(start[0]+sign*.108,-.008,start[2]-.035),.002,4)
            start=finish
    for k in range(45 if large else 21):
        u=x+r.uniform(-w*.485,w*.485)
        fragment(m,r,u,r.uniform(-.097,.086),z+.014,r.uniform(.007,.055))
    for k in range(82 if large else 29):
        u=x+r.gauss(0,.47)
        v=r.uniform(-1.66,-.38)
        fragment(m,r,u,v,.011,r.uniform(.015,.11))


def fragment(m,r,x,y,z,size):
    """Unequal tilted fragments resting on the sill or the paving."""
    a=r.random()*math.tau
    lower=[]
    for i in range(5):
        angle=a+i*math.tau/5
        radius=size*r.uniform(.64,1)
        lower.append((x+math.cos(angle)*radius,y+math.sin(angle)*radius*.72,z))
    tilt=r.uniform(.12,.66)
    upper=[(x+(u-x)*.56,y+(v-y)*.65,z+size*tilt+.12*(u-x)) for u,v,_ in lower]
    m.prism(r.choice(("Fireclay","Char","Sill","OldWood","Core","Glint")),lower,upper)


def spall(m,r,edge,z,sign,large):
    """An irregular exposed patch at the jamb, undercoat at its torn edge."""
    # Sample a continuous broken contour, with most loss on only one side.
    top=.98 if sign==1 else 1.37
    vertical=.737 if large and sign==1 else .34 if large else .193
    reach=.493 if large and sign==1 else .236 if large else .105
    n=47 if large else 21
    phase=r.uniform(-3,3)
    profile=[]
    for k in range(n+1):
        v=k/n
        lobe=.73+.16*math.sin(15*v+phase)+.12*math.cos(21*v)
        f=.004+reach*(math.sin(v*math.pi)**.58)*(lobe+r.uniform(-.127,.126))
        profile.append((f,z+top+vertical*(2*v-1)))
    # The brick surface follows the scan continuously across the damaged area.
    for layer,(material,front,factor) in enumerate((("Plinth",-.037,1),("Char",-.044,.84),("Fireclay",-.05,.73))):
        if not large and layer==2:
            break
        for (f,t),(g,u) in zip(profile,profile[1:]):
            outside=edge+sign*(.034+factor*f)
            next_edge=edge+sign*(.034+factor*g)
            points=[(edge,front,t),(edge,front,u),(next_edge,front,u),(outside,front,t)]
            if sign<0:
                points.reverse()
            m.prism(material,points,[(p,q+.009,h) for p,q,h in points])
    for k in range(39):
        d,t=r.choice(profile[1:-1])
        xx=edge+sign*(d+.035+r.uniform(-.023,.038))
        size=r.uniform(.002,.024)
        points=[(xx-size,-.047,t),(xx,-.049,t+size*1.62),(xx+size,-.048,t-.5*size)]
        m.prism(r.choice(("Plinth","Char","Fireclay")),points,[(p,q+.054,v) for p,q,v in points])
