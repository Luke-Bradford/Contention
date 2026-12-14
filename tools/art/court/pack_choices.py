"""Stable clothing choices for repeated figures. Local preview only, mm."""
from math import sin,cos,pi,exp
from variation import seed
from kit_cloth import Cloth,satchel

DYES={"reed":(.46,.66,.60),"sand":(1.22,1.1,.98),"umber":(.68,.47,.35)}
LOADS=("plain","roll","cover")
KEYS=("adc/0","adc/1","adc/2")


def choose(keys):
    # Resolve a small group once at authoring time. Sorted stable IDs avoid
    # dependence on draw order. Persist the record if group membership changes.
    ids=sorted(keys)
    if len(set(ids))!=len(ids):
        raise ValueError("Duplicate individual key")
    garments={}
    loads=set()
    dyes=set()
    for key in ids:
        def pick(options,used):
            if len(used)==len(options):
                used.clear()
            name=min((v for v in options if v not in used),key=lambda v:(seed(key,v),v))
            used.add(name)
            return name
        garments[key]=dict(load=pick(LOADS,loads),dye=pick(DYES,dyes),
            dust=round(.09+.47*(seed(key,"soil")/2**32),5),
            offset=round(seed(key,"weave")/2**32,5))
    return garments


def roll(m):
    # Gather the ends, compress the fabric under the two ties and turn
    # the cylinder onto its side, leaving the folded edges visible.
    start=len(m.points)
    def shape(a,b,x,u,v,j):
        f=2.1*sin(.045*x+v*5)+1.8*cos(u*14+v*7)+1.6*sin(x*.11+u*6)
        return a+f*u,b+f*v,x+sin(v*5+u*3)*min(4,abs(x)*.02)
    sizes=[(-197,36),(-194,47),(-187,54),(-168,56),(-148,54),(-121,56),
           (-105,52),(-98,48),(-90,47),(-81,48),(-68,54),(-48,55),(-21,58),
           (3,57),(26,58),(48,56),(67,54),(82,48),(89,47),(98,48),
           (107,53),(124,56),(147,57),(163,54),(181,55),(190,53),(195,47),(197,36)]
    m.pillow("blanket",[(x,0,0,r*1.03,r) for x,r in sizes],"carrier",26,shape,.94)
    for i in range(start,len(m.points)):
        a,b,x=m.points[i]
        m.points[i]=x,232+a,1470+b+.038*x+.00013*x*x
    def ridge(s,a):
        r=10+2.66*a
        return (s*(199-2.8*sin(5*sin(a)+3*cos(a))),232+(r+2*cos(a*7))*cos(a),
                1475+s*7.4+(r+sin(a*8))*sin(a))
    for s in (-1,1):
        m.rail("selvage",[ridge(s,i*.223) for i in range(68)],6.2,"web",5)
        arc=[(232-54*cos(a*pi/16),1471+53*sin(a*pi/16)) for a in range(17)]
        m.tape("tie",[(s*90,y,z+s*3.5) for y,z in [(161,1382),*arc,(282,1426),(271,1368)]],22,5,"web")
        m.tape("slider",[(s*90,285,1445+s*3.5),(s*90,286,1453+s*3.5)],27,8,"metal",n=4)


def rain(m):
    # Thin gathered cover. Angular wrinkles radiate from the elastic at
    # the top and bottom, with heavier vertical pleats on the flanks.
    rows=[(1050,82,55),(1056,106,72),(1068,131,89),(1088,140,101),
          (1117,147,108),(1160,150,110),(1210,150,111),(1264,148,108),
          (1300,147,108),(1343,144,103),(1374,138,100),(1400,130,91),
          (1426,118,82),(1446,98,69),(1455,70,49)]
    def warp(x,y,z,a,b,i):
        q=cos(.019*z+x*.032)+sin(y*.018+z*.009)
        u=sin(a*12+b*17+.012*z+q*.67)+.6*sin(a*22-b*31+.023*z+.5*q)
        pinch=.54+1.3*exp(-((z-1075)/39)**2)+exp(-((z-1420)/20)**2)
        gather=(.7*sin(.052*x+.071*z+q*1.8)+sin(.071*z-.058*x+1.3*q))
        run=sin(.126*x+.036*z+q*2.1)*exp(-((z-1200)/164)**2)
        return x+a*5.8*u*pinch,y+b*(u*6.2*pinch+q*4+4*gather+2*run),z+q*3+5*a
    rows=[(z+t*(zz-z),w+t*(ww-w),d+t*(dd-d)) for (z,w,d),(zz,ww,dd) in zip(rows,rows[1:])
          for t in (0,.25,.5,.75)]+[rows[-1]]
    m.pillow("shroud",[(z,1,218,w,d) for z,w,d in rows],"carrier",64,warp,.77)
    for s in (-1,1):
        m.rail("cord",[(s*x,y,z) for x,y,z in [(98,162,1086),(111,149,1118),
               (122,147,1170),(123,151,1247),(118,149,1316),(112,157,1370),
               (95,163,1410),(66,176,1437)]],4.6,"web")
    # Offset utility pocket sewn on the cover.
    m.pillow("repair",[(z,-58,326,w,d) for z,w,d in
        [(1120,12,12),(1126,36,17),(1153,42,22),(1192,42,19),(1201,32,14)]],"canvas",14)
    m.rail("repair edge",[(-96,326,1192),(-88,343,1187),(-64,346,1184),
                    (-35,346,1187),(-21,335,1191)],5,"web")
    m.tape("tag",[(-40,345,1186),(-39,352,1176),(-35,353,1153)],11,3.2,"thread",n=4)


def model(load):
    m=Cloth(0)
    # The opaque cover replaces the shell and all concealed hardware.
    if load!="cover":
        satchel(m)
    if load=="roll":
        roll(m)
    elif load=="cover":
        rain(m)
    elif load!="plain":
        raise ValueError(load)
    return m
