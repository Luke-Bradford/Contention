"""Roll-cab, pressed panels and the cast frame. All detail levels use the same attachment points."""
from math import cos,sin,pi
from tractor_kit import TAU,SIDES,box,beam,pipe,wheel,wing


def engine(b,lod,f):
    n=(16,9,6)[lod]
    for x,z,r in ((-1.,.777,.158),(1.102,.473,.079)):
        b.tube((x,-.814,z),(x,.814,z),r,"Dark",n)
    box(b,(-.738,0,.645),(1.369,.498,.432),"Casting")
    box(b,(.867,0,.675),(1.79,.441,.256),"Casting")
    box(b,(.799,0,.97),(1.418,.476,.453),"Dark")
    box(b,(1.104,0,.55),(.205,.193,.277),"Steel")
    # Gently sloping pressed steel with rolled shoulders and an overhung nose.
    def panel(x,w,low,high):
        return [(x,y,z) for y,z in ((-w,low),(w,low),(w,high-.088),(w-.026,high-.037),
                                     (w-.084,high),(.084-w,high),(.026-w,high-.037),(-w,high-.088))]
    b.loft([panel(x,w,z,h) for x,w,z,h in ((-.041,.397,1.115,1.587),(.181,.402,1.116,1.604),
            (1.53,.347,1.098,1.537),(1.726,.335,1.088,1.492),(1.792,.304,1.086,1.425))],"Tint")
    box(b,(1.539,0,.948),(.435,.628,.441),"Enamel")
    box(b,(1.78,0,1.114),(.083,.577,.58),"Soot")
    box(b,(1.634,0,.688),(.423,.735,.119),"Casting")
    if f.weights:
        for i in range(-4,5) if not lod else (0,):
            b.extrude([(x,.085*i-(.038 if not lod else .375),z) for x,z in
                       ((1.76,.455),(2.084,.437),(2.132,.647),(1.976,.734),(1.796,.679))],
                      (0,.076 if not lod else .75,0),"Dark" if i%5 else "Steel")
        if not lod:
            b.tube((2.024,-.403,.57),(2.024,.403,.57),.031,"Zinc",8)
    else:
        box(b,(1.809,0,.567),(.22,.789,.137),"Dark")
    for s in SIDES:
        y=s*.413
        box(b,(1.592,y,.936),(.251,.209,.199),"Scuff")
        b.tube((1.679,y,.947),(1.753,y,.947),.103,"Dark",n)
        b.tube((1.737,y,.947),(1.781,y,.947),.082,"Lens",n)
        if lod<2:
            b.tube((1.741,y,.947),(1.766,y,.947),.094,"Chrome",n)
            box(b,(1.608,y,1.059),(.108,.117,.062),"Amber")
            beam(b,(.033,s*.401,1.36),(1.706,s*.344,1.282),.02,.056,"Cream")
            beam(b,(.023,s*.403,1.326),(1.697,s*.345,1.248),.017,.017,"Soot")
            box(b,(1.81,.302*s,1.114),(.044,.035,.609),"Steel")
            box(b,(.764,.29*s,.919),(.874,.145,.19),"Casting")
            pipe(b,[(.106,.271*s,.719),(.486,.329*s,.731),(.626,.348*s,.99),(1.244,.269*s,1.065)],
                 .044,"Dark",n)
        if not lod:
            for k in range(-4,5):
                length=(.081**2-(k*.017)**2)**.5
                b.tube((1.7815,y+k*.017,.947-length),(1.7815,y+k*.017,.947+length),.0024,"Milky",5)
            for j in range(12):
                x=1.139+.043*j
                box(b,(x,s*(.404-.033*x),1.167),(.021,.02,.131),"Soot",(0,-.204,0))
            for j in range(5):
                x=.294+j*.162
                b.tube((x,.334*s,.841),(x,.334*s,1.071),.047,"Steel",10)
                pipe(b,[(x,.366*s,.922),(x+.018,.387*s,1.038),(x+.051,.386*s,1.112),
                        (x+.096,.312*s,1.16)],.01,"Wire")
                b.tube((x,.341*s,.944),(x,.413*s,.944),.019,"Zinc",6)
            for j in range(2):
                x=.588+j*.144
                b.tube((x,.367*s,.626),(x,.367*s,.863),.058,"Cream" if not j else "Steel",12)
                b.tube((x,.367*s,.791),(x,.367*s,.812),.062,"Dark",12)
            pipe(b,[(.066,.39*s,.672),(.29,.412*s,.586),(.765,.408*s,.579),
                    (1.324,.321*s,.642)],.017,"Steel")
            beam(b,(.98,.213*s,.499),(1.207,.642*s,.486),.044,.056,"Steel")
            box(b,(.32,.4*s,1.237),(.287,.021,.079),"Scuff",(0,.039,-.035*s))
    if lod<2:
        for j in range(16 if not lod else 7):
            box(b,(1.828,0,.846+j*(.035 if not lod else .086)),(.031,.546,.013),"Steel",(0,.27,0))
        for z in (.821,1.398):
            box(b,(1.811,0,z),(.04,.602,.031),"Zinc")
        box(b,(1.848,0,1.229),(.019,.108,.115),"Cream",(pi/4,0,0))
        box(b,(1.86,0,1.229),(.017,.079,.081),"Scuff",(pi/4,0,0))
        b.tube((.196,0,1.589),(.196,0,1.638),.086,"Dark",n)
    # Inlet mushroom and weathered stack on opposite sides.
    for x,y,z,r in ((.966,.213,2.077,.087),(.668,-.234,2.567,.049)):
        b.tube((x,y,1.48),(x,y,z),r,"Dark",n)
        b.tube((x,y,1.511),(x,y,1.626),r*1.36,"Rubber",n)
        if y>0:
            b.tube((x,y,z-.092),(x,y,z),.125,"Steel",n)
            b.tube((x,y,z-.02),(x,y,z+.034),.139,"Dark",n)
        else:
            b.tube((x,y,1.722),(x,y,2.201),.089,"Dark",n)
            if not lod:
                for h in (1.733,1.816,2.144,2.212):
                    b.tube((x,y,h-.018),(x,y,h),.093,"Steel",n)
            pipe(b,[(x,y,z-.117),(x,y,z-.033),(x-.047,y,z+.02),(x-.154,y,z+.058)],r,"Soot",n)


def rear(b,lod):
    box(b,(-1.48,0,.733),(.299,.515,.507),"Casting")
    box(b,(-1.518,0,.482),(.61,.156,.083),"Steel")
    if lod==2:
        return
    for s in SIDES:
        for z in (.394,.987):
            beam(b,(-1.155,.278*s,.638),(-1.897,.49*s,z),.066,.067,"Dark")
        beam(b,(-1.639,.418*s,.876),(-1.76,.457*s,.415),.047,.041,"Steel")
        if not lod:
            pipe(b,[(-1.603,.194*s,.745),(-1.772,.267*s,.669),(-1.852,.239*s,.839),
                    (-1.786,.221*s,1.058),(-1.453,.183*s,1.143)],.023,"Black")
            for z in (.758,.871):
                b.tube((-1.59,s*.167,z),(-1.707,s*.167,z),.045,"Zinc",8)
            b.tube((-1.885,s*.434,.393),(-1.885,s*.545,.393),.056,"Steel",10)
    b.tube((-1.772,0,.411),(-1.772,0,.596),.032,"Zinc",9)
    box(b,(-1.472,0,1.548),(.041,.419,.145),"Black")
    box(b,(-1.494,0,1.548),(.012,.392,.121),"Plate")
    if not lod:
        # A small depot plate. Raised paint, viewed from behind the tractor.
        for y,glyph in zip((.127,.047,-.047,-.127),("abdeg","abcdefg","g","bcfg")):
            for j,ch in enumerate("abcdefg"):
                if ch in glyph:
                    u,v=((0,.039),(.024,.019),(.024,-.019),(0,-.039),(-.024,-.019),(-.024,.019),(0,0))[j]
                    dims=(.004,.051,.009) if j%3==0 else (.004,.009,.041)
                    box(b,(-1.501,y-u,1.548+v),dims,"Black")
