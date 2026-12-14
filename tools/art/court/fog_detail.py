"""The two elevations, roof covering and winter ground for the fog study."""
import math
import random
import fog
from variation import seed

SURFACES={
    "Precast":("Concrete034",3,(.82,.815,.772),.95,0),
    "Board":("Concrete034",2.83,(.73,.72,.69),.92,0),
    "Gable":("PaintedPlaster017",2.67,(.733,.486,.251),.91,0),
    "BurntBrick":("Bricks105",1.97,(.54,.307,.258),.93,0),
    "Firebrick":("Bricks105",1.97,(.411,.231,.196),.92,0),
    "Slate":("Concrete047A",2.39,(.378,.392,.414),.86,0),
    "Grey":("Concrete047A",2.7,(.475,.48,.499),.9,0),
    "Coping":("Concrete049",2.15,(.72,.68,.623),.84,0),
    "Steps":("Concrete046",2.65,(.323,.314,.298),.94,0),
    "Flag":("Concrete048",2.65,(.458,.437,.413),.96,0),
    "Tar":("Asphalt033",4.33,(.514,.49,.477),.83,0),
    "Turf":("Ground108",3.33,(.34,.352,.267),.93,0),
    "Litter":("ScatteredLeaves009",1.52,(.65,.452,.22),.87,0),
    "Pipe":("Metal027",2.09,(.557,.548,.514),.78,1),
    "Rust":("Metal064",1.62,(.424,.302,.255),.88,0),
    "Sash":("PaintedPlaster017",2.13,(.911,.91,.873),.69,0),
    "Plank":("Wood098",1.85,(.688,.653,.589),.89,0),
    "Screen":("Plaster007",1.3,(.367,.351,.298),.82,0),
    "Flax":("Plaster007",1.4,(.266,.234,.202),.79,0),
    "Mould":("Grass004",2.47,(.352,.32,.292),1,0),
    "Glass":(None,1,(.068,.078,.092),.144,0),
    "Clear":(None,1,(.031,.034,.042),.165,0),
    "Cloud":(None,1,(.11,.117,.133),.206,0),
    "Steel":(None,1,(.54,.56,.57),.46,1),
    "Field":(None,1,(.069,.067,.044),.88,0),
    "Duffle":(None,1,(.095,.092,.065),.9,0),
    "Skin":(None,1,(.35,.21,.129),.67,0),
}


def glass(m,r,x,z,width,height,frame,depth=.25,count=2,broken=False):
    left=x-width*.5
    top=z+height
    box=m.box
    box("Night",left,depth+.17,z,left+width,depth+.218,top)
    for k in range(count+1):
        u=left+.026+(width-.052)*k/count
        box(frame,u-.026,depth-.025,z,u+.026,depth+.047,top)
    for v in (z,top-.061):
        box(frame,left,depth-.032,v,left+width,depth+.054,v+.061)
    if r.random()<.68:
        box(frame,left,depth-.023,top-.384,left+width,depth+.016,top-.345)
    mat=r.choice(["Glass","Glass","Cloud","Clear"])
    for k in range(count):
        a=left+.048+(width-.052)*k/count
        b=left+.005+(width-.052)*(k+1)/count
        y=depth+r.uniform(.022,.042)
        if broken and k!=1:
            for side in (-1,1):
                u=a if side==1 else b
                tri=[(u,y,top-.047),(u+side*(b-a)*.69,y,top-.047),(u,y,top-r.uniform(.13,.56))]
                if side==-1:
                    tri.reverse()
                m.prism("Cloud",tri,[(xx,yy+.006,zz) for xx,yy,zz in tri])
            continue
        box(mat,a,y,z+.038,b,y+.018,top-.043)
        if r.random()<.42:
            # Partial blinds and net curtains sit just behind the glazing bars.
            u=a+(b-a)*r.uniform(.16,.7)
            v=z+height*r.uniform(.051,.655)
            box(r.choice(("Flax","Screen")),a,y-.012,v,u,y+.001,top-.067)
    box("Coping",left-.058,min(-.103,depth-.097),z-.072,left+width+.062,depth+.027,z+.006)
    box("Pipe",left-.074,min(-.125,depth-.119),z-.027,left+width+.076,min(-.093,depth-.083),z+.008)


def balcony(m,x,z,w,r):
    box=m.box
    L,R=x-w/2,x+w/2
    box("Steps",L-.067,-1.28,z-.171,R+.067,.01,z)
    box("Pipe",L-.069,-1.298,z-.162,R+.069,-1.262,z-.119)
    enclosed=r.random()<.69
    paint=r.choice(["Board","Sash","Steps","Rust","Grey"])
    trim=r.choice(["Sash","Plank","Pipe"])
    for k in range(4):
        u=L+k*w/4
        box(paint,u+.014,-1.221,z+.063,u+w/4-.013,-1.164,z+.916)
        box("Rust",u,-1.246,z,u+.021,-1.196,z+.982)
        if r.random()<.61:
            box("Rust",u+.014,-1.225,z+.064,u+w/4-.012,-1.218,z+.117)
    box("Rust",L,-1.244,z+.928,R,-1.136,z+.988)
    for u in (L,R-.067):
        box(paint,u,-1.221,z+.034,u+.067,0,z+.944)
        if enclosed:
            box("Glass",u+.011,-1.175,z+.98,u+.053,.0,z+2.699)
            for y in (-1.237,-.537,-.129):
                box(trim,u,y,z+.93,u+.067,y+.051,z+2.803)
    if enclosed:
        glass(m,r,x,z+.975,w-.047,1.758,trim,-1.207,r.choice((4,5,6)),r.random()<.093)
        m.solid("Pipe",[(L-.103,-1.32,z+2.731),(R+.112,-1.32,z+2.733),
                        (R+.1,.02,z+2.827),(L-.097,.02,z+2.827)],.072)
    else:
        for i in range(15):
            u=L+.065+i*(w-.13)/14
            m.rod("Rust",(u,-1.25,z+.074),(u,-1.25,z+.97),.013,5)
        if r.random()<.58:
            box("Plank",L+.26,-1.391,z+.721,L+1.22,-1.107,z+.937)
            box("Turf",L+.29,-1.35,z+.935,L+1.17,-1.141,z+.958)


def entry(m,x,depth,r):
    box=m.box
    box("Night",x-1.02,.163,.582,x+1.02,.49,2.976)
    for k in (-1,1):
        a=x+.447*k
        box("Plank",a-.427,.122,.58,a+.427,.179,2.734)
        box("Clear",a-.344,.105,1.471,a+.334,.127,2.528)
        box("Pipe",a-.39,.096,.62,a+.39,.12,.887)
        m.rod("Steel",(a-.306*k,.037,1.368),(a-.306*k,.037,1.71),.023)
    for i in range(4):
        box("Steps",x-1.348,-2.196+i*.315,-.018,x+1.348,.158,.17+.143*i)
    for k in (-1,1):
        a=x+1.227*k
        m.rod("Rust",(a,-1.86,.31),(a,-1.86,2.669),.042)
        m.rod("Pipe",(a,-1.86,2.494),(a,-1.21,2.833),.034)
        m.rod("Pipe",(a,-1.854,1.246),(a,-.746,1.593),.024)
    for i in range(8):
        a=x-1.604+i*.401
        h=2.68+r.uniform(-.024,.023)
        m.solid("Rust",[(a,-2.206,h),(a+.405,-2.206,h),(a+.405,.019,3.132),(a,.019,3.132)],.049)
        m.rod("Pipe",(a,-2.206,h),(a,0,3.132),.014,5)
    box("Pipe",x-1.65,-2.24,2.552,x+1.65,-2.192,2.692)


def drain(m,x,top):
    m.rod("Pipe",(x,-.133,.37),(x,-.133,top-.583),.083,12)
    m.rod("Pipe",(x,-.133,top-.583),(x,-.345,top-.021),.086,12)
    m.rod("Pipe",(x,-.133,.37),(x,-.4,.133),.077,10)
    for k in range(1,int(top),2):
        m.rod("Rust",(x,-.133,k),(x,-.133,k+.057),.094,10)


def spall(m,x,z,size,r):
    # Stepped lips of delaminating render around the surviving concrete.
    corners=[]
    for i in range(27):
        t=i*math.tau/27
        radius=r.uniform(.74,1.26)*size
        corners.append((math.cos(t)*radius,math.sin(t)*radius*.91))
    for n,(a,b) in enumerate(corners):
        c,d=corners[(n+1)%len(corners)]
        t=r.uniform(.84,1.31)
        tip=r.uniform(.014,.072)
        tri=[(x+a*.59,-.009,z+b*.59),(x+a*t,-tip,z+b*t),(x+c,-.026,z+d)]
        m.prism(r.choice(("Steps","Coping","Board")),[(u,.04,h) for u,v,h in tri],tri)
        tri=[(x+a*.59,-.009,z+b*.59),(x+c,-.026,z+d),(x+c*.59,-.011,z+d*.59)]
        m.prism("Steps",[(u,.04,h) for u,v,h in tri],tri)
        if r.random()<.19:
            u,v=x+a,z+b
            for k in range(5):
                xx=u+a*.27+r.uniform(-.098,.098)
                zz=v+b*.22+r.uniform(-.103,.103)
                m.rod("Rain",(u,-.003,v),(xx,-.004,zz),.009,5)
                u,v=xx,zz


def elevation(m,key,side,length,offset):
    row=fog.PLAN[key]
    west=key=="west"
    material="Precast" if west else "BurntBrick"
    box=m.box
    m.frame(side,offset)
    m.group="Exterior"+str(side)
    bays=(18 if west else 21) if side%2==0 else 1
    pitch=length/bays
    edge=length*.5
    box("Steps",-edge,0,-.179,edge,.46,.625)
    box("Coping",-edge-.032,-.056,.576,edge+.032,.461,.683)
    for i in range(row["floors"]):
        z=.683+i*row["storey"]
        top=z+row["storey"]
        for j in range(bays):
            r=random.Random(seed(f"mill/{key}/{side}",f"{i}/{j}"))
            a=-edge+j*pitch
            b=a+pitch
            x=(a+b)/2
            cement=r.choice(("Precast","Precast","Board")) if west else material
            if side%2:
                cement="Gable" if west else material
                if west and side==3 and not i:
                    box(cement,a,0,z,-.843,.45,top)
                    box(cement,1.132,0,z,b,.45,top)
                    box(cement,-.843,0,2.873,1.132,.45,top)
                    entry(m,.14,offset,r)
                else:
                    box(cement,a,0,z,b,.451,top)
                if west:
                    box("Steps",-.019,-.019,z,.021,.011,top)
                continue
            door=i==0 and (j in (4,11,17) if not west else side==2 and j in (4,13))
            deck=west and i>0 and j in ((1,2,4,5,8,9,13,14,15) if side==0 else (3,6,11,15))
            if door:
                width=2.01
            elif not west:
                width=(1.31,1.56,1.256,1.48,1.68,1.372,1.46)[j%7]
            else:
                width=1.97 if deck else (1.721,1.294,1.864,1.457)[j%4]
            l,u=x-width/2,x+width/2
            sill=z+(.053 if deck else .836)
            lintel=z+(2.386 if west else 2.32)
            box(cement,a,0,z,l,.448,top)
            box(cement,u,0,z,b,.448,top)
            box(cement,l,0,lintel,u,.446,top)
            if door:
                entry(m,x,offset,r)
                continue
            box(cement,l,0,z,u,.445,sill)
            glass(m,r,x,sill,width,lintel-sill,r.choice(("Sash","Sash","Plank","Ash")),count=3 if width>1.58 else 2,
                  broken=(key,side,j,i) in (("east",0,20,3),("east",0,18,1),("west",0,0,5)))
            if deck:
                balcony(m,x,z,pitch-.115,r)
            if west:
                box("Steps",a,-.015,z,a+.027,0,top)
            else:
                box("Firebrick",l-.085,-.049,lintel+.021,u+.084,.028,lintel+.188)
        if west:
            box("Rain",-edge,-.017,top-.031,edge,.023,top)
    if west:
        if side==3:
            for x,z,size in ((2.94,8.08,.65),(1.74,10.43,.261),(3.63,17.55,.193),(-1.58,6.65,.068)):
                spall(m,x,z,size,r)
        box("Coping",-edge,-.026,top,edge,.344,top+.551)
        box("Pipe",-edge-.06,-.092,top+.541,edge+.06,.363,top+.61)
    else:
        if side==1:
            spall(m,-edge+1.98,4.88,.456,r)
        box("BurntBrick",-edge,-.097,top-.202,edge,.028,top+.124)
        box("Firebrick",-edge,-.164,top-.041,edge,.028,top+.155)
        m.rod("Pipe",(-edge,-.353,top-.077),(edge,-.353,top-.077),.108,12)
        if side%2==0:
            for pos in (-edge+.091,-edge+pitch*5,pitch*1.5,edge-pitch*3,edge-.089):
                drain(m,pos,top)
            for j in (4,11,17):
                u=-edge+j*pitch
                for i in (1,2,3):
                    m.rod("Coping",(u,-.182,.54+i*2.94),(u,-.244,.96+i*2.94),.267,12)
    m.frame(0)



def roof(m,a,b,low,high):
    """Lapped hip roof. All four skirts are cut to the same mitre and ridge."""
    a+=.29
    b+=.29
    r=random.Random(419)
    slope=(high-low)/b
    m.group="Slates"
    box=m.box
    for side in range(4):
        span=b if side%2 else a
        m.frame(side,a if side%2 else b)
        # Three battens are visible below the lost sheet on the street pitch.
        def p(x,v,dz=0):
            return (x,v,low+v*slope+dz)
        for i in range(5):
            u,v=i*b/5,(i+1)*b/5
            left,right=-span+v,span-v
            for j in range(math.floor(-span),math.ceil(span)):
                if j>=right or j+1<=left:
                    continue
                x0,x1=max(j,left),min(j+1,right)
                if x1-x0<.005:
                    continue
                start=-span+u if x0==left else x0
                end=span-u if x1==right else x1
                if (side,i,j)==(0,1,21):
                    for x in (21.04,21.96):
                        m.rod("Plank",p(x,u-.21,-.108),p(x,v+.21,-.108),.045,6)
                    m.rod("Plank",p(x0,u+.46,-.146),p(x1,u+.46,-.146),.039,6)
                    continue
                mat="Slate" if r.random()<.8 else "Grey"
                z=r.uniform(.0,.014)
                m.solid(mat,[p(start,u,z+.021),p(end,u,z+.021),p(x1,v,z),p(x0,v,z)],.07)
                for k in range(7):
                    x=j+.064+k*.143
                    if x0<x<x1:
                        m.rod(mat,p(x,u,z+.023),p(x,v,z+.003),.023,6)
                if r.random()<.21:
                    m.rod("Mould",p(start,u,.031),p(start+(end-start)*r.uniform(.22,.78),u,.031),.026,6)
            if side%2 and i==4:
                m.solid("Slate",[p(-b+u,u,.016),p(b-u,u,.016),p(0,b)],.071)
            m.rod("Rust",p(span-u,u,.046),p(span-v,v,.046),.142,8)
    m.frame(0)
    m.rod("Grey",(-a+b,0,high),(a-b,0,high),.165,10)
    m.group="Stacks"
    for x,y,h in fog.flues():
        toe=high-abs(y)*slope
        box("Firebrick",x-.514,y-.366,low-.27,x+.514,y+.366,h)
        sign=-1 if y>0 else 1
        m.solid("Rust",[(x+i,y+j,toe+j*slope*sign+.09)
                for i,j in ((-.697,-.578),(.697,-.578),(.697,.578),(-.697,.578))],.062)
        box("BurntBrick",x-.572,y-.413,h-.157,x+.572,y+.413,h-.016)
        box("Steps",x-.619,y-.456,h-.03,x+.619,y+.456,h+.097,.015)
        for t in (-.244,.244):
            box("Night",x+t-.136,y-.172,h+.095,x+t+.136,y+.172,h+.102)


def house(m,key):
    row=fog.PLAN[key]
    w,d=row["size"]
    a,b=w/2,d/2
    for side in range(4):
        elevation(m,key,side,d if side%2 else w,a if side%2 else b)
    m.group="Shell"
    z=row["eave"]
    m.box("Night",-a+.51,-b+.51,.12,a-.51,b-.51,z-.21)
    if key=="east":
        roof(m,a,b,z,row["ridge"])
    else:
        m.box("Rain",-a,-b,z-.21,a,b,z+.026)
        r=random.Random(51)
        for i in range(9):
            x=i*6-24
            y=r.uniform(-1.18,.412)
            h=z+r.uniform(.77,1.45)
            m.box("Board",x-1.05,y-.482,z,x+1.05,y+.482,h)
            m.box("Pipe",x-1.12,y-.559,h,x+1.12,y+.559,h+.119)
            m.box("Night",x-.873,y-.49,h-.273,x+.873,y-.46,h-.045)
            if i in (2,7):
                m.rod("Pipe",(x,y,z),(x,y,h+2.08),.024)
                for k in range(3):
                    t=h+2-k*.253
                    m.rod("Pipe",(x-1,y,t),(x+1,y,t),.012,6)



def walk(m,key,r):
    left=key=="footpath"
    a,b=(-1.72,2.16) if left else (10,15.25)
    kerb=b-.15 if left else a
    n=5 if left else 7
    step=(b-a-.15)/n
    start=a if left else a+.15
    for j in range(-12,144):
        y=j*.75
        m.box(r.choice(("Steps","Steps","Coping")),kerb,y,.037,kerb+.15,y+.741,r.uniform(.133,.152),.012)
        for i in range(n):
            x=start+i*step
            earth=not left and i<=1 and (j%18 in (6,7,8,9) or
                any(abs(y+.375-t[1])<1.14 for t in fog.PLAN["limes"]["trees"]))
            mat="Turf" if earth else "Flag"
            top=r.uniform(.119,.128)
            if not earth and r.random()<.017:
                mat="Litter"
            m.box(mat,x+.008,y+.009,.099,x+step-.006,y+.744,top)
            if earth and r.random()<.51:
                for _ in range(16):
                    u=x+r.uniform(.01,.71)
                    v=y+r.uniform(.01,.71)
                    m.rod("Mould",(u,v,.114),(u+.031,v+.015,top+r.uniform(.02,.092)),.006,4)


def scatter(m,key,r):
    # Broken lines of leaf litter sit in the gutter and below the street trees.
    m.group="Windrows"
    road=key=="road"
    for bank in ((2.23,9.94) if road else ((1.67,-1.43) if key=="footpath" else (11.38,14.81))):
        for i in range(185):
            y0=r.uniform(20,85)
            x0=bank+r.gauss(0,.362)
            for j in range(r.randint(3,12)):
                x=x0+r.gauss(0,.247)
                y=y0+r.gauss(0,.393)
                if road and not 2.16<x<10:
                    continue
                h=(.011 if road else .133)+r.uniform(0,.007)
                size=r.uniform(.036,.087)
                t=r.uniform(-math.pi,math.pi)
                a,b=size*math.sin(t),size*math.cos(t)
                m.solid(r.choice(("Leaf","Dust","Rust","Mould","Straw")),
                  [(x+a,y+b,h+.012),(x-.51*b,y+.51*a,h),(x-a,y-b,h+.006),(x+.46*b,y-.46*a,h)],.003)


def verge(m,r):
    m.group="Saplings"
    for x,y,h in ((-3.54,36,2.96),(-5.59,32,1.75),(-8.07,37.66,1.14),(-2.93,43.9,3.49),
                  (-2.19,54,4.32),(-5.6,62,1.74),(-9.91,32.1,1.33),(-4.52,28,4.92)):
        ox,oy=r.uniform(-.32,.32),r.uniform(-.27,.27)
        m.rod("Bark",(x,y,.03),(x+ox,y+oy,h*.57),.042,7)
        for k in range(13):
            angle=k*2.39996+r.uniform(-.23,.23)
            rad=h*r.uniform(.174,.393)
            root=r.uniform(.21,.56)
            a,b=x+ox*root/.57,y+oy*root/.57
            xx,yy=a+rad*math.cos(angle),b+rad*math.sin(angle)
            z=h*(root+r.uniform(.21,.484))
            m.rod("Bark",(a,b,root*h),(xx,yy,z),.016,6)
            for j in range(4):
                u=xx+r.uniform(-.341,.348)
                v=yy+r.uniform(-.327,.351)
                t=z+r.uniform(.143,.496)
                m.rod("Bark",(xx,yy,z),(u,v,t),.008,4)
                for _ in range(r.randrange(1,6)):
                    px,py=u+r.gauss(0,.091),v+r.gauss(0,.095)
                    pz=t+r.gauss(0,.07)
                    m.solid(r.choice(("Leaf","Dust","Straw")),
                            [(px-.043,py,pz),(px,py-.045,pz+.057),
                             (px+.052,py,pz+.069),(px,py+.04,pz+.014)],.005)


def debris(m,r,key):
    m.group="LooseMasonry"
    for x,y in ([(14.76,31.54),(14.63,34.37),(14.54,42.13)] if key=="pavement" else
                [(-.147,39.24),(.852,41.23),(-1.32,42.5)]):
        for i in range(133):
            u,v=x+r.gauss(0,.53),y+r.gauss(0,.672)
            w=.014+.139*r.random()**3
            h=.123+w*r.uniform(.37,.641)
            m.solid(r.choice(("Steps","Coping","Rust","Precast","Rain")),
                     [(u-w,v-w*.53,h),(u+w,v-w*.85,h+.23*w),
                      (u+.44*w,v+w*.59,h+.49*w),(u-.79*w,v+w*.62,h+.33*w)],w*.54)
    if key=="footpath":
        # Buckled sheet and discarded rim beside the wreck.
        m.solid("Pipe",[(.014,39.24,.14),(.81,39.16,.197),(.69,39.71,.28),(.11,39.67,.169)],.021)
        m.rod("Rain",(1.24,39.29,.129),(1.24,39.29,.31),.318,22)
        m.rod("Rust",(1.24,39.29,.31),(1.24,39.29,.318),.186,20)
        m.rod("Soot",(1.24,39.29,.318),(1.24,39.29,.32),.107,18)


def backyards(m,r):
    """Continuity beyond the close camera. Two rear lanes with opposing garage courts."""
    m.group="Rear lanes"
    for x in (-39,46):
        m.box("Tar",x-2.44,-13,-.145,x+2.44,108,.016)
        for k in (-1,1):
            u=x+k*2.54
            m.box("Steps",u-.098,-13,-.13,u+.098,108,.074)
        for j in range(8):
            y=17+j*10.16+r.uniform(-2.1,1.6)
            width=r.uniform(3.79,6.71)
            for side in (-1,1):
                u=x+side*5.63
                m.box("Flag",u-3.15,y-width/2,-.139,u+3.15,y+width/2,.029)
        for k in range(4):
            u=x+(-1 if x<0 else 1)*9.58
            offset=15.24+k*22.16+r.uniform(-.92,.95)
            for j in range(r.choice((4,5,6))):
                v=offset+j*3.16
                top=r.uniform(2.49,2.76)
                tint=r.choice(("Steps","Board","BurntBrick"))
                m.box(tint,u-2.91,v,-.136,u+2.91,v+3.151,top)
                m.box(r.choice(("Slate","Rain","Grey")),u-3.01,v-.017,top,u+3.01,v+3.163,top+.12)
                f=u+(2.911 if x<0 else -2.911)
                m.box(r.choice(("Pipe","Rust","Plank")),f-.033,v+.29,-.081,f+.033,v+2.85,2.19)
    m.box("Tar",-94,-13,-.145,107,-6,.0)
    m.box("Tar",2.16,-6,-.145,10,0,0)
    for x in (-22,30):
        m.box("Flag",x-1.06,-6,-.142,x+1.06,108,.087)
        for j in range(4):
            y=16+j*23.42
            a,b=(x,-1.72) if x<0 else (15.25,x)
            m.box("Flag",a,y,-.128,b,y+1.68,.093)
    # A shelter on the far side of the transverse road.
    for x in (-12,24):
        m.box("Flag",x-2.98,115.51,-.138,x+2.98,118.34,.134)
        m.box("Plank",x-2.14,117.31,.456,x+2.14,117.79,.537)
        for i in (-1,1):
            v=x+i*2.07
            m.rod("Pipe",(v,117.75,.09),(v,117.75,2.53),.074)
        m.box("Coping",x-2.5,116.09,2.51,x+2.5,118.1,2.69)


def model(m,key):
    r=random.Random(seed("november",key))
    if key in ("east","west"):
        house(m,key)
    elif key=="column":
        from walkers import column
        column(m.kit,fog.PLAN[key]["people"])
    elif key=="lamps":
        fog.fixtures(m)
        for x,y in fog.PLAN["lamps"]["posts"]:
            m.rod("Steps",(x,y,0),(x,y,1.36),.147,12)
            m.rod("Pipe",(x,y,1.31),(x,y,1.49),.134,12)
            m.rod("Ash",(x-2.57,y,9.47),(x-3.27,y,9.545),.103,10)
    else:
        fog.strip(m,key)
        if key=="garden":
            backyards(m,random.Random(741))
            verge(m,r)
            for j in range(19):
                for i in range(3):
                    u=-16+j*.789
                    v=33+i*.804-(u+14)*.142
                    m.box("Flag",u,v,.033,u+.774,v+.789,.105)
            for i in range(85):
                x=r.uniform(-8.3,-1.97)
                y=r.uniform(27,78)
                for j in range(11):
                    a=x+r.gauss(0,.138)
                    b=y+r.gauss(0,.183)
                    m.rod("Straw",(a,b,.046),(a+r.gauss(0,.11),b+.038,r.uniform(.16,.484)),.011,4)
        if key in ("pavement","footpath"):
            walk(m,key,r)
            debris(m,r,key)
        if key in ("pavement","footpath","road"):
            scatter(m,key,r)
