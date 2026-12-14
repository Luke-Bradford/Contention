"""Door frames, glass, seat, exterior fittings and roof of the civilian tractor."""
from tractor_kit import box,beam,pipe,wheel,wing,cos,sin,TAU,SIDES
from tractor_body import engine,rear


def cab(b,lod,f):
    top=2.522
    box(b,(-.732,0,.942),(1.483,1.189,.131),"Casting")
    box(b,(-.995,0,1.238),(.89,1.167,.476),"Scuff")
    box(b,(-1.401,0,1.544),(.117,1.172,.326),"Enamel")
    box(b,(-.01,0,1.247),(.107,1.178,.565),"Enamel")
    box(b,(-.026,0,1.546),(.087,1.186,.063),"Dark")
    # Windscreen tilts back towards the roof. Each side includes a narrow quarter light.
    b.extrude([(.009,-.586,1.546),(.009,.586,1.546),(-.088,.586,top),(-.088,-.586,top)],
              (-.007,0,0),"Glass")
    b.extrude([(-1.43,-.586,1.69),(-1.43,.586,1.69),(-1.43,.586,top),(-1.43,-.586,top)],
              (.007,0,0),"Glass")
    for s in SIDES:
        y=.595*s
        beam(b,(.04,y,1.007),(-.094,y,top),.067,.073,"Dark")
        box(b,(-1.43,y,1.842),(.074,.072,1.375),"Dark")
        box(b,(-.713,y,1.694),(1.445,.043,.054),"Dark")
        b.extrude([(-1.428,y,1.697),(-.017,y,1.697),(-.092,y,top),(-1.428,y,top)],
                  (0,-.008*s,0),"Glass")
        box(b,(-1.,y,1.568),(.892,.051,.205),"Enamel")
        b.extrude([(-.618,y,1.),(.029,y,1.),(-.02,y,1.68),(-.843,y,1.68)],
                  (0,-.008*s,0),"Glass")
        if lod<2:
            # Boarding steps and handrail clear the arcs of the tyres.
            for x in (-.219,.082):
                beam(b,(x-.025,.46*s,.908),(x,.802*s,.344),.044,.033,"Dark")
            for j in range(3):
                h=.356+j*.226
                q=(.827-.113*j)*s
                box(b,(-.066,q,h),(.409,.197,.039),"Step")
                if not lod:
                    for k in range(7):
                        box(b,(-.242+.058*k,q,h+.022),(.018,.182,.014),"Steel")
            beam(b,(-.627,y,1.),(-.844,y,1.693),.055,.053,"Dark")
            box(b,(-.844,y,2.113),(.047,.068,.84),"Dark")
            box(b,(-.298,y,1.036),(.615,.067,.073),"Dark")
            box(b,(-.356,y,1.266),(.706,.033,.032),"Dark")
            pipe(b,[(.013,y,1.256),(.049,.722*s,1.28),(.035,.767*s,1.384),
                    (-.034,.767*s,1.79),(-.036,.608*s,1.839)],.019,"Steel")
            box(b,(-.693,s*.632,1.746),(.156,.044,.028),"Steel")
            # Mirror arm and partially angled housing.
            pipe(b,[(-.089,y,2.429),(-.019,.895*s,2.45),(.061,1.007*s,2.398),
                    (.069,1.025*s,2.203)],.016,"Dark")
            def mirror(depth,w,h):
                return [(.081+depth+.24*q,s*(1.019+q-.24*depth),2.185+u)
                        for q,u in ((-w,.75*h),(-.73*w,h),(.73*w,h),(w,.75*h),
                                    (w,-.75*h),(.73*w,-h),(-.73*w,-h),(-w,-.75*h))]
            b.loft([mirror(-.034,.084,.139),mirror(.012,.087,.142),mirror(.051,.062,.111)],"Black")
            b.loft([mirror(-.038,.074,.126),mirror(-.032,.074,.126)],"Mirror")
            box(b,(-.12,.466*s,2.423),(.212,.232,.132),"Dark")
            b.tube((-.025,.466*s,2.422),(.004,.466*s,2.422),.061,"Steel",16)
            b.tube((-.004,.466*s,2.422),(.011,.466*s,2.422),.049,"Lens",16)
            if not lod:
                for h in (1.106,1.972):
                    box(b,(.121-h*.089,s*.635,h),(.079,.031,.102),"Steel")
                for a in (-1,1):
                    box(b,(-.693+a*.067,.619*s,1.746),(.028,.054,.047),"Dark")
                pipe(b,[(-1.384,.604*s,1.726),(-1.384,.604*s,2.466),(-.876,.604*s,2.466),
                        (-.876,.604*s,1.726),(-1.384,.604*s,1.726)],.014,"Black")
                pipe(b,[(-.815,.605*s,1.724),(-.815,.605*s,2.465),(-.134,.605*s,2.465),
                        (-.057,.605*s,1.724),(-.815,.605*s,1.724)],.014,"Black")
    # Stamped roof with perimeter gutter.
    def rim(z,x0,x1,w):
        return [(x,y,z) for x,y in ((x0+.105,-w),(x1-.104,-w),(x1,-w+.088),(x1,w-.088),
                (x1-.104,w),(x0+.105,w),(x0,w-.088),(x0,.088-w))]
    box(b,(-.766,0,2.508),(1.446,1.257,.083),"Dark")
    b.loft([rim(2.533,-1.605,.102,.731),rim(2.589,-1.606,.106,.733),
            rim(2.648,-1.513,.021,.683),rim(2.663,-1.358,-.088,.591)],f.roof)
    if f.hatch:
        box(b,(-.692,0,2.684),(.695,.704,.076),"Black")
        box(b,(-.693,0,2.74),(.773,.756,.065),"Ivory",(0,-.059,0))
        if not lod:
            for j in range(4):
                box(b,(-.883+.139*j,0,2.774+.008*(j-1)),(.054,.524,.022),"Ivory",(0,-.059,0))
    if f.beacon:
        for i,(h,r) in enumerate(((2.704,.099),(2.827,.077),(2.851,.062))):
            b.tube((-1.212,-.45,(2.629,2.69,2.822)[i]),(-1.212,-.45,h),r,("Dark","Amber","Honey")[i],(16,10,6)[lod])
    if f.box:
        box(b,(-1.036,-.875,1.724),(.475,.263,.209),"Lid")
        box(b,(-1.036,-.875,1.839),(.498,.282,.044),"Step")
        box(b,(-1.036,-1.014,1.788),(.082,.036,.074),"Steel")
    if lod==2:
        return
    if not lod:
        for j in range(-3,4):
            if not f.hatch or abs(j)==3:
                box(b,(-.754,j*.147,2.666),(1.26,.041,.018),f.roof)
        pipe(b,[(.047,.042,1.55),(.033,.109,1.615),(-.024,.325,2.108)],.012,"Dark")
        beam(b,(.014,.204,1.836),(-.046,.431,2.316),.021,.018,"Black")
        for j in range(3):
            box(b,(-.151,.117*j-.117,1.68),(.049,.092,.093),"Steel",(0,-.322,0))
            b.tube((-.166,.117*j-.117,1.698),(-.194,.117*j-.117,1.707),.039,"Black",12)
        for s in SIDES:
            for j in (0,1):
                x=-.691+.081*j
                pipe(b,[(x,s*.324,1.432),(x+.027,s*.359,1.566),(x+.083,s*.359,1.629+.094*j)],.012,"Steel")
                b.tube((x+.083,s*.359,1.623+.094*j),(x+.104,s*.359,1.679+.094*j),.029,"Rubber",8)


def chair(b,lod):
    box(b,(-.988,0,1.491),(.484,.521,.066),"Black")
    box(b,(-.999,0,1.565),(.449,.484,.116),"Vinyl",(0,-.077,0))
    box(b,(-1.242,0,1.784),(.093,.465,.426),"Vinyl",(0,-.151,0))
    if lod==2:
        return
    for s in SIDES:
        box(b,(-.991,.232*s,1.61),(.428,.068,.118),"Seat",(0,-.083,0))
        box(b,(-1.21,.204*s,1.817),(.128,.08,.364),"Seat",(0,-.151,0))
    box(b,(-.124,0,1.486),(.207,.47,.406),"Black",(0,-.146,0))
    b.tube((-.111,0,1.353),(-.467,0,1.775),.038,"Dark",10)
    def point(t):
        return (-.46+.157*cos(t),.21*sin(t),1.762+.139*cos(t))
    n=24 if not lod else 12
    pipe(b,[point(j*TAU/n) for j in range(n)]+[point(0)],.018,"Black",6 if not lod else 4)
    for i in range(3):
        beam(b,(-.46,0,1.762),point(i*TAU/3),.033,.021,"Dark")
    if not lod:
        b.tube((-.445,0,1.733),(-.489,0,1.796),.068,"Black",16)
        for j in range(5):
            box(b,(-1.175-.012*j,0,1.659+.068*j),(.034,.339,.057),"Seat",(0,-.151,0))


def build(b,lod,f):
    for s in SIDES:
        for i in range(2):
            wheel(b,i,s,lod)
        wing(b,s,lod)
    engine(b,lod,f)
    rear(b,lod)
    chair(b,lod)
    cab(b,lod,f)
