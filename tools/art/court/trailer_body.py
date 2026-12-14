"""Dropped sides, hinges, tailboards and loads for the two Brodek trailer models."""
from math import cos,sin,pi
from random import Random
from saloon_kit import box,beam,pipe
from trailer_kit import frame,seed,TAU


def rear_plate(b,t):
    # Fictional yard numbers, raised strokes on a framed, dull plate.
    x,z=t.back,t.floor-.233
    box(b,(x-.027,0,z),(.026,.403,.122),"Black")
    box(b,(x-.041,0,z),(.009,.381,.102),"Plate")
    strokes={"a":(0,.032),"b":(.021,.016),"c":(.021,-.016),"d":(0,-.032),
             "e":(-.021,-.016),"f":(-.021,.016),"g":(0,0)}
    digits={"1":"bc","2":"abdeg","4":"bcgf","6":"acdefg","7":"abc","8":"abcdefg","-":"g"}
    for i,n in enumerate("8-26" if t.farm else "4-71"):
        for k in digits[n]:
            y,h=strokes[k]
            w,v=(.042,.009) if not y else (.009,.032)
            box(b,(x-.047,-.069*(i-1.5)-y,z+h),(.004,w,v),"Dark")
    for s in (-1,1):
        b.tube((x-.043,s*.16,z),(x-.051,s*.16,z),.006,"Dark",6)


def lamp(b,x,y,z,sign):
    # Recessed prism lenses behind a thin black lip.
    box(b,(x-.021,y,z),(.06,.315,.122),"Black")
    for off,size,tag,prism in ((-.102,.071,"Milky","White"),(-.011,.101,"Stop","RedLens"),(.089,.087,"Amber","Honey")):
        v=y+sign*off
        box(b,(x-.052,v,z),(.015,size,.087),tag)
        for j in range(5):
            box(b,(x-.059,v+(j-2)*size*.17,z),(.005,.004,.075),prism)
        for j in (-1,1):
            b.tube((x-.058,v+j*size*.38,z-.032),(x-.063,v+j*size*.38,z-.032),.004,"Steel",6)


def panels(b,t,r):
    w,z,top=t.w,t.floor,t.top
    # Independent oak planks with a pair of replaced boards.
    count=12 if t.farm else 9
    pitch=(w*2-.074)/count
    for j in range(count):
        y=(j+.5-count/2)*pitch
        box(b,(t.centre,y,z-.029+r.uniform(-.003,.003)),(t.length-.025,pitch-.004,.057),
            r.choice(("Old","Grey","Bed","Bed","Spare")))
    for s in (-1,1):
        box(b,(t.centre,s*w,z-.057),(t.length,.081,.138),t.paint)
        box(b,(t.centre,s*(w+.04),z-.113),(t.length,.025,.022),"Steel")
        box(b,(t.centre,s*w,top),(t.length,.061,.049),t.paint)
        for a,d in zip(t.posts,t.posts[1:]):
            for j in range(t.courses):
                layer=r.choice(("OchreWood","Half","OchreWood") if t.farm else ("Faded","Blue","BluePale"))
                if s<0 and ((t.farm and a==t.posts[2] and j==3) or (not t.farm and a==t.posts[1] and j==1)):
                    layer="Spare"
                # The steel face has raised pressings. Bare wood sits flush.
                height=z+.095+.156*j
                box(b,((a+d)*.5,s*w,height),(d-a-.016,.039,.148),layer,(0,r.uniform(-.004,.004),0))
                if layer in ("Blue","BluePale"):
                    box(b,((a+d)*.5,s*(w+.023),height),(d-a-.158,.028,.048),layer)
            centre=(a+d)*.5
            box(b,(centre,s*(w+.052),z-.028),(.108,.029,.12),"Strap")
            b.tube((centre-.095,s*(w+.072),z+.021),(centre+.095,s*(w+.072),z+.021),.024,"Steel")
            pipe(b,[(centre-.062,s*(w+.024),z-.064),(centre-.049,s*(w+.078),z-.158),
                    (centre+.049,s*(w+.078),z-.158),(centre+.062,s*(w+.024),z-.064)],.009,"Dark")
        for i,x in enumerate(t.posts):
            layer="Burnt" if t.farm and i%2 else t.paint
            box(b,(x,s*(w+.027),.5*(z+top)),(.079,.086,top-z+.055),layer)
            box(b,(x,s*(w+.055),z+.109),(.121,.045,.213),layer)
            for h in (z+.06,z+.171,top-.045):
                b.tube((x,s*(w+.066),h),(x,s*(w+.089),h),.013,"Zinc",6)
            if i in (0,len(t.posts)-1):
                box(b,(x,s*(w+.09),top-.097),(.058,.028,.095),"Steel")
                u=1 if i==0 else -1
                beam(b,(x,s*(w+.11),top-.101),(x+.134*u,s*(w+.112),top-.22),.021,.024,"Zinc")
            if i%2==0:
                box(b,(x,s*(w+.059),z-.048),(.093,.027,.061),"Black")
                box(b,(x,s*(w+.074),z-.048),(.08,.014,.046),"Amber")
    for v,x in ((-1,t.back),(1,t.head)):
        for i in range(t.courses):
            side=("Half" if i==1 else "OchreWood") if t.farm else ("Faded" if i!=1 else "Grey")
            box(b,(x,0,z+.095+i*.156),(.041,2*w-.02,.148),side)
        box(b,(x,0,top),(.066,w*2,.049),t.paint)
        for y in (-w*.73,0,w*.73):
            box(b,(x+v*.027,y,(z+top)*.5),(.056,.083,top-z+.05),t.paint)
            b.tube((x+v*.058,y-.089,z+.01),(x+v*.058,y+.089,z+.01),.021,"Steel")
            for h in (z+.181,top-.062):
                b.tube((x+v*.051,y,h),(x+v*.067,y,h),.014,"Zinc",6)
    # Tail rail, recessed lights with discrete lenses, reflectors and small latch pins.
    x=t.back
    box(b,(x+.035,0,z-.236),(.1,w*1.966,.141),"Frame")
    rear_plate(b,t)
    for s in (-1,1):
        y=s*(w-.219)
        lamp(b,x,y,z-.232,s)
        y=s*t.w*.379
        # A pressed red reflector on a plated backing.
        for extent,offset,layer in ((.114,.036,"White"),(.092,.048,"Stop")):
            b.extrude([(x-offset,y+extent*u,z+.282+extent*v) for u,v in ((-1,.55),(0,-.963),(1,.55))],
                      (.017,0,0),layer)


def crates(b,t,r):
    # Unequal fruit boxes. Wet battens, open corners, a hand gap at both ends.
    for j,(x,y,angle) in enumerate(((.468,.41,.029),(.423,-.107,-.067),
                                     (-.28,-.18,.217),(-1.097,.303,-.31))):
        z=t.floor+.006
        marker=b.mark()
        p=lambda a,d,h:(x+a,y+d,z+h)
        for n in range(5):
            box(b,p(0,(n-2)*.084,.013),(.616,.079,.025),r.choice(("Gold","Crate","Spare")))
        for s in (-1,1):
            for u in (-1,1):
                box(b,p(.281*s,.179*u,.154),(.047,.046,.298),"Old" if j==3 else "Gold")
            for i in range(3):
                box(b,p(0,.206*s,.06+i*.108),(.618,.018,.088),r.choice(("Gold","Crate","Spare")))
            for h in (.057,.138):
                box(b,p(.311*s,0,h),(.019,.407,.072),"Crate")
            box(b,p(.311*s,0,.283),(.019,.416,.065),"Gold")
            for u in (-1,1):
                box(b,p(.311*s,.146*u,.211),(.019,.117,.077),"Crate")
                for h in (.065,.282):
                    b.tube(p(.313*s,.173*u,h),p(.325*s,.173*u,h),.006,"Dark",5)
        if j==1:
            for i in range(7):
                box(b,p(0,.042*(i-3),.075),(.52,.033,.09),"Faded",(0,0,.011*i))
        from mathutils import Matrix
        b.move(marker,Matrix.Translation((x,y,0)) @ Matrix.Rotation(angle,4,"Z") @ Matrix.Translation((-x,-y,0)))
    # Tangled coil on the bed.
    for j in range(6):
        points=[]
        for i in range(29):
            a=TAU*i/28+.25*j
            radius=.194+.041*sin(3*a+j*.62)
            points.append((-.938+radius*cos(a),-.326+radius*sin(a),z+.021+j*.012+.009*sin(2*a+.31*j)+i*.0001))
        pipe(b,points,.011,"Cord",5)


def tarpaulin(b,t):
    # One continuous irregular canvas surface with reinforced hems. The
    # shallow crowns sit under the ropes and the cloth sags between them.
    a,d=t.back+.161,t.head-.339
    w=t.w+.004
    def point(u,v):
        x=a+(d-a)*u
        y=v*w
        across=abs(v)
        h=.21*(1-across**2)+.018*sin(u*28+1.9*v)+.012*cos(51*u-8*v)
        h+=.014*sin(19*v+11*u)+.019*sin(8*u)
        h*=.65+.35*sin(pi*u)
        h-=.081*(1-sin(pi*u))**4
        return x,y,t.top+.116+h-.064*across**8
    def span(u):
        points=[point(u,(k-10)/10) for k in range(21)]
        x=points[0][0]
        for s in (1,-1):
            hem=t.top-.126+.042*sin(u*28+s*3)+.022*cos(43*u+s)
            side=w+.076+.019*sin(u*54+s*.62)
            fold=[(x,s*(w+.114),t.top+.024),(x,s*(side+.063),hem),
                  (x,s*(side+.054),hem-.009),(x,s*(w-.154),hem-.026)]
            if s>0: points.extend(fold)
            else: points[:0]=reversed(fold)
        return points
    rows=[span(i/56) for i in range(57)]
    b.loft(rows,"Canvas",True)
    for index in (1,-2):
        pipe(b,[row[index] for row in rows],.012,"Seam",5)
    for i in (0,14,28,42,56):
        u=i/56
        row=rows[i]
        x=row[0][0]
        if i in (0,56):
            pipe(b,row[1:-1],.014,"Seam",5)
        else:
            # Strap down to separate iron eyes. Keep a little tension
            # outside the uprights, especially at the centre of the bed.
            low=t.floor-.046
            for s in (-1,1):
                box(b,(x,s*(t.w+.081),low),(.062,.127,.032),"Steel")
                b.tube((x,s*(t.w+.119),low),(x,s*(t.w+.157),low),.021,"Zinc")
            drape=[(x,y*1.012,z+.012) for _,y,z in row[1:-1]]
            pipe(b,[(x,-t.w-.144,low),*drape,(x,t.w+.144,low)],.014,"Cord",6)


def build(b,t):
    r=Random(seed("brodek/trailer",str(t.farm)))
    frame(b,t)
    panels(b,t,r)
    if t.farm:
        tarpaulin(b,t)
    else:
        crates(b,t,r)
