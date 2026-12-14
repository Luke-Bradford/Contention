"""Brodek back yards. Geometry in metres. A front faces local map north (+Y)."""
from math import atan2,cos,sin,hypot,pi
from random import Random
from variation import seed

# The game reads consecutive variant numbers until the first missing file.
COUNTS={"garage":3,"privy":3,"hen_house":1,"lean_to":1}
# Generic CC0 surfaces already in the private Court library. Repeat in metres.
FINISH={
    "Felt":("Asphalt033",1.63,(.25,.25,.26),.94,0),
    "Tar":("Asphalt031",1.28,(.13,.119,.108),.86,0),
    "Lime":("PaintedPlaster017",2.2,(.44,.422,.359),.91,0),
    "Block":("Concrete034",1.7,(.39,.383,.369),.97,0),
    "Plank":("Wood099",1.62,(.52,.437,.323),1,0),
    "Larch":("Wood098",1.95,(.455,.355,.225),.97,0),
    "Brown":("Wood099",1.56,(.29,.23,.18),.93,0),
    "Metal":("Metal064",1.63,(.53,.54,.549),.9,1),
    "Bolt":("Metal064",1.42,(.165,.152,.137),1,1),
    "Wash":("Metal064",1.91,(.321,.435,.405),.96,0),
    "Ochre":("Metal064",1.95,(.527,.286,.183),.98,0),
    "Rain":("Metal064",1.72,(.243,.302,.341),.84,0),
    "Wire":(None,1,(.058,.055,.05),.72,1),
    "Gap":(None,1,(.017,.023,.026),.59,0),
    "Glass":(None,1,(.039,.054,.066),.196,0),
    "Rubber":(None,1,(.019,.018,.016),.93,0),
    "Brick":("Bricks105",1.6,(.598,.46,.351),.99,0),
    "Batten":("Wood098",1.16,(.635,.548,.402),.92,0),
    "Lead":("Metal064",1.18,(.302,.295,.318),.96,1),
    "Glaze":(None,1,(.037,.047,.051),.181,0),
}


def stable_hash(name,plan_seed):
    value=2166136261
    for char in plan_seed.to_bytes(4,"little")+name.encode("utf-16-le"):
        value=((value^char)*16777619)&0xffffffff
    return value


def box(b,p,size,layer):
    assert min(size)>0,(layer,size)
    if min(size)<.05 and layer not in ("Wire","Bolt","Tar","Metal","Lead","Gap"):
        layer+="Thin"
    b.box(tuple(x-y*.5 for x,y in zip(p,size)),tuple(x+y*.5 for x,y in zip(p,size)),layer)


def brace(b,a,c,width,depth,layer):
    x,y,z=(u-v for u,v in zip(c,a))
    d=hypot(x,y)
    b.box_rot(tuple((u+v)*.5 for u,v in zip(a,c)),(hypot(d,z),depth,width),
              (0,-atan2(z,d),atan2(y,x)),layer)


def pent(b,width,length,front,back,mat,under="Plank",strips=4):
    """Roof boards and individually lapped rolls, with drip edges and a nailed fascia."""
    k=(front-back)/length
    def h(y):
        return (front+back)*.5+y*k
    def cover(x0,x1,y0,y1,lift,thick,layer):
        b.extrude([(x0,y0,h(y0)+lift),(x1,y0,h(y0)+lift),
                   (x1,y1,h(y1)+lift),(x0,y1,h(y1)+lift)],(0,0,-thick),layer)
    x,y=width*.5,length*.5
    cover(-x,x,-y,y,-.022,.068,under)
    for j in range(strips):
        a=-y+length*j/strips
        c=a+length/strips
        cover(-x-.009,x+.009,a,c,.002,.027,mat)
        if j:
            cover(-x-.01,x+.01,a-.036,a+.022,.013,.014,"Tar")
    for side in (-1,1):
        s=x*side
        brace(b,(s,-y,back-.062),(s,y,front-.062),.133,.043,under)
        brace(b,(s,-y,back+.002),(s,y,front+.002),.018,.062,"Metal")
        box(b,(0,side*y,h(side*y)-.054),(width+.042,.045,.119),under)
        box(b,(0,side*y,h(side*y)+.005),(width+.046,.071,.025),"Metal")
    return h


def garage(b,n,r):
    paint=("Rain","Ochre","Wash")[n]
    eave=(2.48,2.46,2.5)[n]
    low=2.226
    width,depth=3.,5.96
    box(b,(0,0,.115),(3.048,5.96,.23),"Block")
    for s in (-1,1):
        x=s*1.415
        # Through-thickness render over the tapered block walls, reveal at the doors.
        b.extrude([(x-.085,-2.97,.23),(x-.085,2.97,.23),(x-.085,2.97,eave-.07),
                   (x-.085,-2.97,low-.07)],(.17,0,0),"Lime")
        box(b,(s*1.382,2.848,1.215),(.13,.227,2.04),"Block")
        for j in (0,1):
            y=(-1.23 if not j else .63)+.16*n
            if n==1 and j:
                continue
            # Small high factory lights, roughcast return and individual glazing bars.
            box(b,(s*1.512,y,1.715),(.03,1.26,.526),"Block")
            box(b,(s*1.532,y,1.724),(.021,1.145,.391),"Glass")
            for i in range(5):
                box(b,(s*1.557,y-.579+.2895*i,1.724),(.042,.032,.44),paint)
            for i in (-1,1):
                box(b,(s*1.558,y,1.724+.212*i),(.045,1.196,.042),paint)
            box(b,(s*1.565,y,1.464),(.156,1.34,.062),"Block")
        # Rainwater staining follows the rear downpipe.
        if s==(-1 if n==1 else 1):
            b.tube((s*1.36,-3.028,.159),(s*1.36,-3.028,low-.041),.047,"Metal")
            b.tube((s*1.36,-3.028,.169),(s*1.36,-3.176,.065),.05,"Metal")
    box(b,(0,-2.88,(low+.134)/2),(2.66,.18,low-.326),"Lime")
    box(b,(0,2.849,(eave+2.135)/2),(2.66,.232,eave-2.297),"Block")
    box(b,(0,2.733,1.136),(2.68,.041,2.244),"Gap")
    for s in (-1,1):
        x=s*.65
        box(b,(x,2.873,1.133),(1.288,.066,2.133),paint)
        for j in range(7):
            u=x+(j-3)*.173
            box(b,(u,2.921,1.135),(.037,.032,2.054),paint)
        for z in (.137,1.061,2.133):
            box(b,(x,2.944,z),(1.288,.048,.049),paint)
        for z in (.432,1.891):
            box(b,(s*1.216,2.969,z),(.228,.032,.051),"Bolt")
            b.tube((s*1.327,2.984,z-.093),(s*1.327,2.984,z+.093),.024,"Bolt",7)
        if n==1:
            brace(b,(s*1.24,2.97,.23),(s*.09,2.97,2.056),.056,.031,paint)
    box(b,(.087,2.943,1.134),(.069,.062,.183),"Bolt")
    b.tube((.073,2.997,1.133),(.236,2.997,1.133),.014,"Metal",6)
    pent(b,3.206,6.237,eave,low,"Felt","Brown",7)
    b.tube((-1.59,-3.15,low-.064),(1.59,-3.15,low-.064),.067,"Metal",10)
    # Repairs to separate bays. Flashing laps around the flue and the patch.
    y=(-1.25,1.41,-1.89)[n]
    z=(eave+low)*.5+y*(eave-low)/6.237
    if n!=1:
        b.box_rot((.852,y,z+.027),(.64,.53,.024),(atan2(eave-low,6.237),0,.02),"Tar")
        b.tube((.852,y,z),(.852,y,z+.238),.093,"Metal",12)
        b.tube((.852,y,z+.222),(.852,y,z+.267),.143,"Metal",12)
    else:
        b.box_rot((-.436,y,z+.021),(1.314,1.443,.019),(atan2(eave-low,6.237),0,.051),"Tar")


def store(b,n,r):
    width,length=(1.18,1.46) if n!=1 else (1.315,1.365)
    wall=("Brown","Plank","Larch")[n]
    x,y=width*.5,length*.5
    for side in (-1,1):
        box(b,(side*(x-.118),0,.068),(.158,length,.136),"Block")
        for j in range(10):
            s=-y+(j+.5)*length/10
            high=1.965+.245*(j+.5)/10
            box(b,(side*x,s,(high+.134)*.5),(.043,length/10-.004,high-.134),
                "Larch" if j==n*3+1 else wall)
        for end in (-1,1):
            box(b,(side*(x-.069),y*end,1.043),(.087,.092,1.892),wall)
    box(b,(0,-y,1.028),(width,.062,1.84),wall)
    box(b,(0,y-.065,1.06),(width,.044,1.87),"Gap")
    for j in range(8):
        s=(j-3.5)*width/8
        box(b,(s,y+.02,1.003),(width/8-.004,.052,1.746),wall)
    for h in (.371,1.611):
        box(b,(0,y+.068,h),(width*.97,.046,.111),"Plank")
        box(b,(-x+.146,y+.101,h),(.289,.022,.043),"Bolt")
    brace(b,(-x+.077,y+.067,.428),(x-.078,y+.067,1.553),.09,.046,"Plank")
    box(b,(x-.123,y+.081,.995),(.048,.095,.172),"Bolt")
    for j in range(3):
        box(b,(0,y+.04,1.919+j*.072),(width,.058,.055),wall)
    pent(b,width+.201,length+.243,2.233,1.989,"Felt",wall,2)


def coop(b,n,r):
    for x in (-.853,.188):
        for y in (-.809,.809):
            box(b,(x,y,.958),(.093,.093,1.916),"Brown")
    box(b,(-.344,0,.369),(1.163,1.711,.136),"Plank")
    for i in range(11):
        z=.47+i*.126
        for x in (-.915,.228):
            box(b,(x,0,z),(.049,1.74,.121),"Brown" if i%4 else "Plank")
        for y in (-.86,.86):
            box(b,(-.341,y,z),(1.104,.045,.121),"Plank")
    box(b,(-.376,.901,.741),(.405,.04,.565),"Gap")
    box(b,(-.376,.933,1.073),(.53,.122,.068),"Brown")
    for x in (-.638,-.109):
        box(b,(x,.931,.749),(.059,.096,.644),"Brown")
    mark=b.mark()
    pent(b,1.341,1.927,2.033,1.846,"Felt","Brown",3)
    from mathutils import Matrix
    b.move(mark,Matrix.Translation((-.337,0,0)))
    # Run inside the original 2 m plot.
    for y in (-.766,.766):
        box(b,(.893,y,.631),(.066,.066,1.262),"Brown")
        for j in range(9):
            b.tube((.247,y,.138+j*.122),(.896,y,.138+j*.122),.006,"Wire",4)
        for j in range(6):
            b.tube((.281+.11*j,y,.08),(.281+.11*j,y,1.211),.006,"Wire",4)
    for j in range(14):
        b.tube((.894,-.76+j*.115,.093),(.894,-.76+j*.115,1.18),.006,"Wire",4)
    for j in range(10):
        b.tube((.894,-.759,.104+j*.117),(.894,.759,.104+j*.117),.006,"Wire",4)
    for z in (.071,1.197):
        box(b,(.895,0,z),(.043,1.598,.081),"Brown")


def shelter(b,n,r):
    for x in (-1.827,0,1.827):
        for y in (-.797,.797):
            box(b,(x,y,1.1),(.115,.128,2.2),"Brown")
            brace(b,(x,y,1.504),(x,y*.21,2.116),.098,.089,"Plank")
    for i in range(13):
        box(b,(0,-.842,.123+i*.151),(3.842,.063,.147),"Brown" if i%5 else "Larch")
    for i in range(8):
        y=-.393+.117*i
        box(b,(-.916,y,.093),(1.597,.095,.177),"Brown")
    for i in range(7):
        box(b,(-.96+r.uniform(-.08,.08),-.02,.231+i*.109),(1.557,.829,.099),"Plank" if i%3 else "Larch")
    # Mower wheels, deck, exhaust housing and bent handle.
    for x in (.661,1.256):
        for y in (-.296,.352):
            b.tube((x-.052,y,.154),(x+.052,y,.154),.154,"Rubber",12)
    box(b,(.952,.018,.21),(.524,.829,.15),"Ochre")
    b.tube((.951,-.087,.252),(.951,-.087,.512),.191,"Bolt",12)
    for x in (.746,1.176):
        b.tube((x,.23,.22),(x,.739,1.164),.018,"Metal",7)
    b.tube((.746,.739,1.164),(1.176,.739,1.164),.021,"Metal",7)
    for side in (-1,1):
        box(b,(0,.84*side,2.124+side*.093),(3.926,.118,.127),"Larch")
    for i in range(8):
        s=-1.976+i*.494
        def edge(y,h):
            return [(s+j*.494/16,y,2.314+y*.112+h+(.031 if j%4 in (1,2) else 0)) for j in range(17)]
        b.loft([edge(t,0)+edge(t,-.015)[::-1] for t in (-.996,.995)],"Metal")


BUILDERS={"garage":garage,"privy":store,"hen_house":coop,"lean_to":shelter}


def assemble(builder,kind,n):
    assert kind in COUNTS and 0<=n<COUNTS[kind]
    BUILDERS[kind](builder,n,Random(seed(kind,str(n))))
