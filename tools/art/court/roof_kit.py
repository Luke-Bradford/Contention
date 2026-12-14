"""Dated roof alterations. Keep the original pitches, heights and water paths."""
from math import atan2,hypot,exp
from random import Random
from variation import seed
from field_kit import box,brace

CENTRE=(488.6666564941406,465.6666564941406)
# Surveyed top surfaces at the verge and ridge of the installed mesh, in map metres.
RANGES=((486,498.34,466,4.34,8.912,5.861),(477.66,486,465,3.34,5.912,2.781))
SELECTION={"Loft":"Sage","Granary":"Ochre"}


def roof_z(y,wing=0):
    _,_,ridge,run,high,low=RANGES[wing]
    return high-(high-low)*abs(y-ridge)/run


def vent(b,x,y,wing,duo=True):
    foot=roof_z(y,wing)-.48
    head=8.556 if not wing else 5.73
    assert head>foot+.47
    w=.702 if duo else .453
    box(b,(x,y,(foot+head)/2),(w,.456,head-foot),"Brick")
    for z,width in ((head-.197,.044),(head-.097,.081)):
        box(b,(x,y,z),(w+width,.456+width,.076),"Brick")
    box(b,(x,y,head),(w+.133,.587,.084),"Block")
    for k in ((-.167,.167) if duo else (0,)):
        b.tube((x+k,y,head+.033),(x+k,y,head+.301),.121,"Brick",12)
        b.tube((x+k,y,head+.27),(x+k,y,head+.322),.144,"Brick",12)
        b.tube((x+k,y,head+.319),(x+k,y,head+.324),.096,"Gap",12)
    for side in (-1,1):
        n=y+side*.251
        box(b,(x,n,roof_z(n,wing)+.096),(w+.128,.067,.161),"Lead")
        s=x+side*(w/2+.029)
        brace(b,(s,y-.277,roof_z(y-.277,wing)+.127),
              (s,y+.277,roof_z(y+.277,wing)+.127),.134,.084,"Lead")


def dormer(b,x,w,front,top,light_count,shed=False):
    # Cheeks step down onto the existing slope. A standing seam covers the timber cheeks.
    sill=roof_z(front)+.097
    mid=(sill+top)*.5
    left,right=x-w/2,x+w/2
    toe=front-.141
    assert top-sill>.78
    back=466+(8.912-top)*4.34/3.051
    for edge in (left,right):
        b.extrude([(edge-.044,front,top),(edge-.044,front,sill-.193),
                   (edge-.044,back-.028,top)],(.088,0,0),"Lead")
        brace(b,(edge,front+.043,sill+.014),(edge,back-.023,top+.09),.098,.171,"Lead")
        box(b,(edge,front+.012,mid),(.125,.116,top-sill+.036),"Larch")
    box(b,(x,front-.052,mid-.053),(w,.086,top-sill+.21),"Brown")
    box(b,(x,front+.072,sill+.093),(w+.177,.221,.072),"Metal")
    box(b,(x,front+.068,sill-.001),(w+.189,.169,.189),"Lead")
    unit=(w-.296)/light_count
    start=left+.148
    for j in range(light_count):
        box(b,(start+unit*(j+.5),front+.021,mid+.039),(unit-.048,.038,top-sill-.248),"Glaze")
    for j in range(light_count+1):
        box(b,(start+j*unit,front+.066,mid+.041),(.053 if j%2 else .083,.093,top-sill-.188),"Batten")
    for z in (sill+.154,top-.077):
        box(b,(x,front+.071,z),(w-.173,.106,.062),"Batten")
    if shed:
        b.extrude([(left,front-.027,top-.018),(left,back-.479,top+.29),
                   (left,back-.479,top-.038)],(w,0,0),"Plank")
        tip=front+.201
        width=(w+.286)/10
        for j in range(10):
            side=left-.143+j*width
            points=[(side,tip,top+.053),(side+width,tip,top+.053),
                    (side+width,back-.507,top+.339),(side,back-.507,top+.339)]
            b.extrude(points,(0,0,-.054),"Metal")
            brace(b,points[0],points[3],.038,.018,"Lead")
        box(b,(x,tip,top-.004),(w+.306,.056,.111),"Brown")
    else:
        peak=top+.491
        span=w*.5+.144
        back=466+(8.912-peak)*4.34/3.051-.058
        b.extrude([(left,toe,top-.023),(right,toe,top-.023),(x,toe,peak)],
                  (0,front-toe+.061,0),"Plank")
        box(b,(x,front+.095,top),(w+.181,.091,.087),"Batten")
        for s in (-1,1):
            e=x+span*s
            points=[(e,front+.211,top-.033),(x,front+.211,peak+.04),
                    (x,back,peak+.04),(e,back,top-.033)]
            b.extrude(points,(0,0,-.064),"Lead")
            brace(b,points[0],points[1],.088,.061,"Batten")
            for j in range(1,4):
                p=front+.201-(front+.201-back)*j/4
                brace(b,(e,p,top-.016),(x,p,peak+.056),.031,.023,"Metal")
        b.tube((x,front+.239,peak+.038),(x,back,peak+.038),.056,"Metal",9)


def sash(b,x,y,w,length,wing):
    slope=(RANGES[wing][4]-RANGES[wing][5])/RANGES[wing][3]
    angle=-atan2(slope,1)
    surface=roof_z(y,wing)
    for width,span,dz,material in ((w+.185,length+.23,.082,"Lead"),(w,length,.135,"Brown"),
                                     (w-.082,length-.1,.173,"Glaze")):
        b.box_rot((x,y,surface+dz),(width,span,.053),(angle,0,0),material)
    for i in (-1,0,1):
        b.box_rot((x+i*w*.448,y,surface+.209),(.044,length,.024),(angle,0,0),"Metal")


def additions(b,key):
    if key=="Loft":
        dormer(b,490.43,1.571,469.075,7.966,2)
        dormer(b,493.61,1.571,469.075,7.966,2)
        vent(b,487.56,467.379,0)
        sash(b,482.71,467.121,1.322,1.48,1)
    elif key=="Granary":
        dormer(b,491.352,4.615,468.868,8.148,6,True)
        for x in (495.015,496.487):
            sash(b,x,468.548,1.093,1.767,0)
        vent(b,479.39,466.484,1,False)
        # A ventilating louvre above the kitchen, away from the chimney.
        for x in (483.525,484.14):
            y=466.113
            z=roof_z(y,1)
            b.tube((x,y,z-.142),(x,y,z+.513),.137,"Metal",10)
            for d,r in ((.384,.195),(.454,.195),(.532,.224)):
                b.tube((x,y,z+d-.021),(x,y,z+d+.01),r,"Lead",12)
    else:
        raise ValueError(key)


def covering(key):
    """Low-poly interlocking pans with a toe, side roll, course lip and local tile batches."""
    if key not in SELECTION:
        raise ValueError(key)
    rng=Random(seed("greybox_01/"+key,"kiln"))
    for wing,(a,b,centre,run,high,low) in enumerate(RANGES):
        count=round((b-a)/.261)
        width=(b-a)/count
        rows=round(hypot(run,high-low)/.338)
        spacing=(run-.048)/rows
        batch=((.194,.058,.028),(.111,.041,.026))[int(key=="Granary")^wing]
        for sign in (-1,1):
            # A local repair has irregular edges. Only disturb the courses by
            # the new joinery or a stack, and leave complete slopes untouched.
            work={("Loft",0,1):(487.65,467.38),("Granary",1,1):(479.39,466.46),
                  ("Granary",0,-1):(495.3,464.6)}.get((key,wing,sign))
            runs=[(rng.uniform(a,b),rng.uniform(.125,.46),rng.uniform(.09,.28))
                  for _ in range(rng.randint(4,9))]
            flush=[rng.uniform(-.044,.045) for _ in range(count)]
            for j in range(rows):
                y0=centre+sign*(run-j*spacing)
                y1=y0-sign*spacing
                for i in range(count):
                    x=a+i*width
                    # Existing brick flue has its own lead apron.
                    if not wing and sign<0 and 494.925<x+width/2<495.566 and 464.264<(y0+y1)/2<464.721:
                        continue
                    u,v=x+width*.5,(y0+y1)*.5
                    stain=sum(strength*exp(-((u-centre_x)/spread)**2)
                              for centre_x,spread,strength in runs)
                    scale=rng.uniform(.87,1.135)+flush[i]
                    scale*=1-stain*(1-j/rows)-.18*exp(-j/1.5)-.13*exp((j-rows)/2)
                    gap=hypot((u-work[0])*.74,v-work[1]) if work else 10
                    fitted=gap<rng.uniform(.37,1.0) or rng.random()<.005
                    tone=(.247,.087,.047) if fitted else batch
                    colour=tuple(c*scale for c in tone)
                    bias=rng.uniform(-.003,.003)
                    # Downslope edges stand proud of the next course by 12-20 mm.
                    def row(y,rise):
                        return [(x+w*width,y,roof_z(y,wing)+z+rise+bias)
                                for w,z in ((0,.027),(.16,.046),(.31,.023),(.63,.008),(1,.025))]
                    toe=row(y0,.024)
                    head=row(y1,.006)
                    lip=[(s,t,z-.026) for s,t,z in toe]
                    for upper,lower in ((head,toe),(toe,lip)):
                        for k in range(4):
                            quad=[upper[k],upper[k+1],lower[k+1],lower[k]]
                            yield (quad if sign>0 else quad[::-1]),colour
