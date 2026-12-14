"""Small timber outbuildings for Brodek. Metres, local +Y faces the garden."""
from math import cos,sin,pi
from random import Random
from field_kit import box,brace,pent

# Interleaved gradient noise at the instance origin. CPU reference in map metres.
# Never seed from draw order, camera, frame or a position sampled on the surface.
HASH=(.06711056,.00583715,52.9829189,7)
def address(x,y):
    a,b,c,scale=HASH
    return (((a*x-b*y)*scale%1)*c)%1


FINISH={
    "Board":("Wood099",1.85,(.67,.695,.698),.97,0),
    "Sash":("Wood098",1.77,(.86,.95,1.05),.94,0),
    "Fir":("Wood098",1.53,(.524,.507,.439),.95,0),
    "Rack":("Wood099",1.51,(.733,.667,.565),.99,0),
    "Stack":("Wood098",1.38,(.593,.562,.464),1,0),
    "Tin":("Metal064",1.84,(.81,.974,1.184),.91,.33),
    "Pane":(None,1,(.039,.052,.063),.214,0),
}


def post(b,x,y,h):
    box(b,(x,y,.1+h/2),(.108,.108,h),"Fir")


def base(b,r,w,d,h=.18):
    box(b,(0,0,.065),(2*w-.07,2*d-.07,.22),"Block")
    for sign in (-1,1):
        for j in range(5):
            height=h+r.uniform(-.014,.014)
            box(b,(sign*(w-.077),d*(j-2)*.4,height*.5),(.142,d*.4-.007,height),"Block")
        box(b,(0,sign*(d-.08),h/2),(2*w-.3,.153,h),"Block")
    box(b,(0,0,h+.023),(2*w,2*d,.058),"Fir")


def door(b,r,x,y,width,top,twin=False):
    bottom=.238
    h=top-bottom
    z=bottom+h*.5
    box(b,(x,y+.009,z),(width,.082,h+.041),"Gap")
    for sign in (-1,1):
        box(b,(x+sign*(width+.067)/2,y+.085,z),(.091,.098,h+.002),"Sash")
    box(b,(x,y+.089,top+.046),(width+.225,.13,.092),"Sash")
    box(b,(x,y+.118,top+.101),(width+.257,.162,.023),"Tin")
    for hand in ([-1,1] if twin else [1]):
        w=width*.5 if twin else width
        centre=x+hand*w*.5 if twin else x
        count=5 if twin else 7
        for j in range(count):
            u=centre+((j+.5)/count-.5)*w
            box(b,(u,y+r.uniform(.071,.079),z),(w/count-.005,.051,h-r.uniform(.018,.033)),"Sash")
        for level in (bottom+.245,top-.24):
            if twin:
                box(b,(centre,y+.115,level),(w-.017,.032,.099),"Fir")
            dy=y+(.14 if twin else .108)
            edge=centre+hand*(w/2-.01)
            b.tube((edge,dy,level-.057),(edge,dy,level+.057),.022,"Bolt",8)
            box(b,(edge-hand*.138,dy,level),(.33,.019,.049),"Bolt")
            for t in (.058,.239):
                u=edge-hand*t
                b.tube((u,dy,level),(u,dy+.019,level),.012,"Metal",6)
    pull=x+(.071 if twin else -.5*width+.116)
    box(b,(pull,y+.106,1.115),(.067,.024,.171),"Bolt")
    for a in (1.063,1.16):
        b.tube((pull,y+.111,a),(pull,y+.163,a),.012,"Bolt")
    b.tube((pull,y+.163,1.054),(pull,y+.163,1.173),.013,"Metal")
    box(b,(x,y+.082,.143),(width+.238,.331,.178),"Block")


def casement(b,x,y,z,width,height,cols,rows,dark=False):
    # On +X. The visible panes sit 52 mm behind the outside of the frame.
    box(b,(x+.016,y,z),(.049,width+.038,height+.039),"Gap")
    for i in range(cols):
        for j in range(rows):
            u=y+width*((i+.5)/cols-.5)
            v=z+height*((j+.5)/rows-.5)
            box(b,(x+.049,u,v),(.014,width/cols-.012,height/rows-.014),
                "Pane" if not dark or (i+j)%4 else "Fir")
    for j in range(cols+1):
        box(b,(x+.072,y+width*(j/cols-.5),z),(.072,.056 if j in (0,cols) else .024,height+.06),"Sash")
    for i in range(rows+1):
        box(b,(x+.074,y,z+height*(i/rows-.5)),(.061,width+.045,.055 if i in (0,rows) else .022),"Sash")
    box(b,(x+.089,y,z-height/2-.04),(.162,width+.148,.058),"Fir")
    box(b,(x+.112,y,z-height/2-.007),(.15,width+.155,.015),"Tin")


def gable(b,r):
    w,d=.893,.956
    base(b,r,w,d)
    box(b,(0,0,1.174),(1.743,1.867,1.92),"Gap")
    for side in (-1,1):
        for end in (-1,1):
            post(b,side*w,end*d,2.046)
        # Slightly uneven lap boards and an irregular skirt.
        for row in range(16):
            z=.286+row*.123
            shade="Board" if (side,row)!=(-1,4) else "Fir"
            b.box_rot((side*(w+r.uniform(-.002,.005)),0,z),(.036,1.885,.133),
                      (0,side*.093,0),shade+"Thin")
            b.box_rot((0,side*(d+r.uniform(-.004,.004)),z),(1.756,.04,.134),
                      (-side*.087,0,0),shade+"Thin")
            for y in (-.817,.808):
                b.tube((side*.903,y,z-.031),(side*.923,y,z-.031),.006,"Bolt",6)
        b.extrude([(-.893,side*.93,2.169),(.893,side*.93,2.169),(0,side*.93,2.748)],
                  (0,side*.048,0),"Fir")
        for j in range(-6,7):
            rise=.578-abs(j)*.079
            box(b,(j*.126,side*.989,2.161+rise/2),(.12,.04,rise),"Board")
        for j in range(4):
            box(b,(0,side*1.026,2.31+j*.052),(.302,.067,.033),"Fir")
        for j in range(5):
            t=-.851+j*.427
            brace(b,(side*.794,t,2.193),(side*1.057,t,2.028),.103,.075,"Fir")
        # Folded seams, raking fascia, rolled gutter and one downpipe.
        for j in range(5):
            y=-1.112+j*.447
            b.extrude([(0,y,2.797),(side*1.073,y,2.111),(side*1.073,y+.45,2.111),(0,y+.45,2.797)],
                      (0,0,-.052),"TinThin")
            brace(b,(.02*side,y,2.806),(side*1.076,y,2.13),.032,.025,"TinThin")
        for end in (-1,1):
            brace(b,(0,1.114*end,2.746),(side*1.093,1.114*end,2.048),.128,.073,"Sash")
        b.tube((side*1.099,-1.124,2.059),(side*1.099,1.124,2.059),.057,"TinThin",10)
    b.tube((0,-1.145,2.783),(0,1.148,2.783),.049,"TinThin")
    b.tube((-1.093,-.866,2.071),(-1.014,-.866,1.851),.047,"TinThin")
    b.tube((-1.014,-.866,1.873),(-1.014,-.866,.212),.047,"TinThin")
    b.tube((-1.014,-.866,.241),(-1.154,-.866,.115),.047,"TinThin")
    for z in (.43,1.607):
        box(b,(-.985,-.866,z),(.17,.113,.024),"Bolt")
    door(b,r,-.204,.987,.878,2.006)
    casement(b,.907,.325,1.408,.813,.68,3,2)
    box(b,(.46,1.02,.37),(.274,.073,.117),"Fir")


def store(b,r):
    w,d=.984,.885
    base(b,r,w,d)
    height=pent(b,2.217,2.128,2.369,1.926,"Felt","Fir",4)
    box(b,(0,0,1.023),(1.904,1.72,1.73),"Gap")
    for sign in (-1,1):
        for j in range(14):
            y=d*((j+.5)/7-1)
            top=height(y)-.036
            box(b,(sign*(w+r.uniform(-.005,.006)),y,.106+top/2),(.063,d/7-.004,top-.212),"Board")
            if j%2:
                box(b,(sign*1.028,y-.063,.116+top/2),(.031,.051,top-.241),"Fir")
        top=height(d*sign)-.045
        for j in range(16):
            x=w*((j+.5)/8-1)
            box(b,(x,sign*d,.104+top/2),(w/8-.006,.054,top-.208),"Board")
        for end in (-1,1):
            post(b,end*w,sign*d,top-.102)
        box(b,(sign*1.042,0,.36),(.042,1.852,.11),"Fir")
        brace(b,(sign*1.021,-d,height(-d)-.172),(sign*1.021,d,height(d)-.172),.147,.075,"Fir")
    door(b,r,0,.915,1.511,2.05,True)
    box(b,(1.035,-.192,1.526),(.072,.77,.396),"Gap")
    for j in range(6):
        b.box_rot((1.084,-.192,1.365+j*.066),(.034,.779,.064),(0,-.38,0),"SashThin")
    for y in (-.61,.23):
        box(b,(1.063,y,1.529),(.116,.076,.46),"Sash")
    # Narrow replacement patch laid up the slope, held down with laths.
    for x in (-.732,-.254):
        brace(b,(x,-1.066,height(-1.066)+.025),(x,.096,height(.096)+.025),.036,.043,"FirThin")
    b.extrude([(-.769,-1.063,height(-1.063)+.012),(-.223,-1.063,height(-1.063)+.012),
               (-.223,.101,height(.101)+.012),(-.769,.101,height(.101)+.012)],(0,0,-.014),"TinThin")


def nursery(b,r,annex=False):
    # A reclaimed sash house and a shorter cold frame on a tall brick footing.
    w,d=(.885,1.004) if not annex else (1.006,.857)
    base(b,r,w,d)
    sill=.824 if not annex else 1.238
    box(b,(0,0,sill/2+.074),(2*w,2*d,sill-.105),"Brick")
    box(b,(0,0,sill),(2*w+.114,2*d+.09,.092),"Block")
    edge=2.119
    slope=.36 if not annex else .211
    for side in (-1,1):
        for end in (-1,1):
            post(b,side*w,end*d,edge-.11)
        b.extrude([(-w,d*side,edge),(w,d*side,edge),(0,d*side,edge+w*slope)],(0,-.051*side,0),"Fir")
        box(b,(0,d*side,edge-.063),(w*2,.141,.126),"Sash")
        box(b,(0,d*side,.5*(sill+edge)),(w*2,.036,edge-sill),"Pane")
        for j in range(-3,4):
            box(b,(w*j/4,(d+.029)*side,.5*(sill+edge)),(.049,.066,edge-sill),"Sash")
        sign=b.mark()
        casement(b,w,-.02,(sill+edge+.013)/2,2*d-.121,edge-sill-.148,6,3 if not annex else 2,True)
        if side==-1:
            from mathutils import Matrix
            b.move(sign,Matrix.Rotation(pi,4,"Z"))
        for j in range(6):
            y=(j/3-1)*d
            rise=edge+w*slope
            b.extrude([(0,y,rise),(side*(w+.087),y,edge-.087*slope),
                       (side*(w+.087),y+d/3-.008,edge-.087*slope),(0,y+d/3-.008,rise)],
                       (0,0,-.032),"PaneThin" if not annex or j%3 else "TinThin")
        for j in range(7):
            y=(j/3-1)*d
            brace(b,(0,y,rise),(side*(w+.11),y,edge-.11*slope),.069,.053,"Sash")
        box(b,(side*(w+.078),0,edge-.086),(.096,2*d+.12,.144),"Fir")
        for y in (-.74,-.192,.47):
            if annex:
                box(b,(side*(w+.131),y,.329),(.167,.218,.51),"Brick")
    box(b,(0,0,edge+w*slope+.025),(.105,d*2+.148,.096),"Tin")
    door(b,r,.274,d+.035,.765,2.009)
    box(b,(-.504,d+.135,sill+.08),(.75,.218,.069),"Fir")
    for i,rad in enumerate((.084,.099,.068)):
        x=-.772+i*.25
        h=sill+.118
        for z,s,t in [(h,rad*.72,rad*1.6),(h+rad*1.41,rad,.029)]:
            b.tube((x,d+.14,z),(x,d+.14,z+t),s,"OchreThin",10)
        b.tube((x,d+.14,h+rad*1.43),(x,d+.14,h+rad*1.48+.031),rad*.8,"Gap",10)


def fittings(b,n):
    # Mutually exclusive closed geometry. Keep out of baked occlusion.
    def box(b,p,size,layer):
        b.box(tuple(a-s/2 for a,s in zip(p,size)),tuple(a+s/2 for a,s in zip(p,size)),layer)
    r=Random(940+n)
    if n==0:
        # Short orchard ladder against the lap siding, with round worn rungs.
        for y in (-.747,-.352):
            brace(b,(1.242,y,.015),(.925,y+.082,1.905),.074,.061,"Rack")
        for j in range(7):
            z=.232+j*.234
            x=1.242-(z-.015)*.317/1.89
            y=z*.043
            b.tube((x,-.791+y,z),(x,-.303+y,z),.022,"Rack",8)
        # High vent, hood and split billets on the barn plot.
        box(b,(-.36,-.414,2.701),(.318,.314,.55),"Stack")
        for j in range(4):
            box(b,(-.36,-.414,2.824+j*.055),(.39,.384,.031),"Stack")
        for sign in (-1,1):
            b.box_rot((-.36+sign*.113,-.414,3.045),(.258,.488,.041),(0,sign*.366,0),"Stack")
        for y in (-.836,.828):
            box(b,(1.094,y,.506),(.309,.05,1.021),"Stack")
        box(b,(1.09,0,.139),(.313,1.687,.075),"Stack")
        b.box_rot((1.087,0,1.026),(.363,1.764,.043),(0,.134,0),"Stack")
        for j in range(8):
            y=-.81+r.uniform(0,.058)
            while y<.678:
                w=r.uniform(.076,.169)
                y+=w
                if j>=6 and abs(y-.23)<.21*(j-5):
                    continue
                z=.226+j*.094+r.uniform(-.011,.011)
                h=r.uniform(.04,.059)
                if r.random()<.7:
                    # Flat cleft, curved bark and a short wedge of sapwood.
                    arc=r.uniform(1.45,2.97)
                    points=[(-.28,0)]+[(cos(t)*1.22-.25,sin(t)) for t in
                                       (-arc*.5+arc*k/6 for k in range(7))]
                    centre=sum(p[0] for p in points)/len(points)
                    points=[(x-centre,v) for x,v in points]
                else:
                    points=[(cos(k*pi/5),sin(k*pi/5)) for k in range(10)]
                a=r.uniform(-.38,.38)+pi*r.randrange(2)
                profile=[(u*.52*w*cos(a)-v*h*sin(a),u*.52*w*sin(a)+v*h*cos(a)) for u,v in points]
                x=r.uniform(1.173,1.27)
                tilt=r.uniform(-.32,.32)
                b.loft([[(end+v*tilt,y-w*.5+u,z+v) for u,v in profile] for end in (.957,x)],"Stack")
    if n==2:
        for sign in (-1,1):
            brace(b,(sign*.693,1.029,.524),(sign*.065,1.029,1.763),.092,.048,"Rack")
            brace(b,(sign*.685,1.031,.519),(sign*.076,1.031,1.151),.089,.044,"Stack")
            brace(b,(sign*.685,1.032,1.762),(sign*.076,1.032,1.151),.089,.044,"Stack")
        for j in range(3):
            brace(b,(-.87,-.934,.445+j*.161),(.19,-.934,.619+j*.161),.139,.043,"Stack")
        # Side-mounted crate shelves on one plot. Reclad the other in battens.
        for y in (-.791,.513):
            box(b,(1.145,y,.546),(.218,.06,1.112),"Rack")
        for z in (.225,.611,.99):
            box(b,(1.153,-.126,z),(.232,1.424,.054),"Rack")
            for j in range(3):
                y=-.56+j*.42+r.uniform(-.04,.04)
                if (j==1 and z>.7) or (j==2 and z<.3):
                    continue
                count=r.randint(2,3)
                for k in (-.141,.141):
                    box(b,(1.16,y+k,z+.031+.038*count),(.18,.022,.076*count),"Rack")
                for i in range(count):
                    box(b,(1.248,y,z+.065+i*.075),(.023,.303,.061),"Rack")
                    box(b,(1.072,y,z+.065+i*.075),(.018,.303,.061),"Rack")
                box(b,(1.156,y,z+.056),(.181,.301,.047),"Rack")
        for i in range(6):
            box(b,(1.099,-.148,.401+i*.132),(.056,1.456,.121),"Stack")
        for y in (-.713,.395):
            box(b,(1.145,y,.74),(.047,.083,.906),"Stack")
        brace(b,(1.165,-.757,.312),(1.165,.451,1.121),.095,.034,"Stack")


def build(b,n):
    r=Random(2380+n)
    (gable,nursery,store,nursery)[n](b,r,**({"annex":True} if n==3 else {}))
