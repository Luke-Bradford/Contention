"""Old tread, separately fitted wheel dish, winter straw and stone along the barn sill."""
from math import sin,cos,pi,hypot
from random import Random
from saloon_kit import lathe
from apron_survey import ORIGIN

PHASE=(.09,.033)
def has_rim(x,y):
    # Local pivot to UE world in cm. The north axis is reversed.
    return (PHASE[0]*x-PHASE[1]*y)%1<.5


RUBBER={"Carcass":(.026,.024,.022),"Heel":(.041,.037,.032),
        "Lug":(.058,.046,.033),"Side":(.039,.034,.029)}
RIM={"Enamel":(.31,.241,.152),"Oxide":(.171,.074,.027),
     "Iron":(.098,.071,.054),"Cast":(.16,.128,.092)}
STRAW={"Wheat":(.346,.246,.108),"Straw":(.45,.322,.165),"Damp":(.201,.14,.079),
       "Dock":(.144,.151,.067),"Reed":(.285,.215,.111),"Fibre":(.247,.169,.071),
       "Flint":(.109,.095,.083),"Slate":(.15,.131,.117),"Brick":(.196,.092,.057)}


def spare(b):
    from mathutils import Matrix
    # Lay the carcass flat. Battle sinks dressing pieces by 5 cm before scaling.
    def spin(profile,tag,n=40):
        lathe(b,0,0,0,1,profile,tag,n)
    spin([(.206,-.078),(.236,-.095),(.274,-.115),(.321,-.111),(.364,-.098),
          (.386,-.07),(.387,.069),(.37,.091),(.345,.11),(.312,.116),
          (.261,.112),(.232,.091),(.216,.087),(.204,.082),
          (.203,.064),(.237,.055),(.288,.081),(.339,.069),(.363,.04),
          (.357,-.042),(.298,-.076),(.25,-.054),(.208,-.057)],"Carcass")
    for radius,d in ((.237,.096),(.292,.117),(.306,.118),(.338,.112)):
        spin([(radius-.004,d-.009),(radius-.003,d+.003),(radius+.003,d+.003),
              (radius+.006,d-.009)],"Side")
    for j in range(31):
        for s in (-1,1):
            a=(j+.22*s)*2*pi/31
            rings=[]
            for y,t,r in ((.005,0,.401),(.063,.044,.398),(.093,.057,.377)):
                rings.append([((r-q)*cos(a+t+u),s*y,(r-q)*sin(a+t+u))
                              for u,q in ((-.068,.021),(-.063,0),(.061,0),(.078,.021))])
            b.loft(rings,"Lug" if (j+2*s)%7 else "Heel")
    # A separate, optional pressed centre. The empty opening retains the inner liner.
    spin([(.184,-.089),(.218,-.091),(.205,.081),(.224,.094),(.224,.105),(.202,.109),
          (.187,.095),(.181,.079),(.171,.008),(.151,-.001),(.115,.067),(.073,.093),
          (.05,.09),(.048,.074),(.084,.066),(.148,-.023),(.177,-.012)],"Enamel",36)
    spin([(.162,.006),(.175,.001),(.181,.054),(.169,.019)],"Oxide",36)
    spin([(.198,.099),(.216,.101),(.217,.112),(.196,.115)],"Cast",36)
    for j in range(6):
        a=j*pi/3
        x,z=.084*cos(a),.084*sin(a)
        b.tube((x,.049,z),(x,.097,z),.011,"Iron",8)
        x,z=.137*cos(a+.26),.137*sin(a+.26)
        b.tube((x,.001,z),(x,.049,z),.019,"Oxide",10)
    b.move(0,Matrix.Translation((0,0,.162)) @ Matrix.Rotation(pi/2,4,"X"))


def scatter(b,ground):
    # Drifts on the sheltered side of the barn, loose straw dragged across the sill.
    rng=Random(73582)
    def here(x,y,lift):
        return (x-ORIGIN[0],y-ORIGIN[1],ground(x,y)+lift)
    def face(vs,tag):
        b._faces([b.bm.verts.new(p) for p in vs],[tuple(range(len(vs)))],tag)
    def drift(x,y,r):
        for j in range(rng.randint(15,39)):
            a=rng.uniform(-.83,.83)+(0 if j%3 else 1.54)
            u,v=x+r*rng.gauss(0,.7),y+r*.52*rng.gauss(0,.87)
            length=rng.uniform(.044,.232)
            dx,dy=length*cos(a),length*sin(a)
            w=rng.uniform(.003,.009)
            s,t=-w*sin(a),w*cos(a)
            h=.008+rng.uniform(.001,.018)
            face([here(u-s,v-t,.008),here(u+dx-s,v+dy-t,h),
                  here(u+dx+s,v+dy+t,h),here(u+s,v+t,.008)],
                 rng.choice(("Damp","Wheat","Straw","Fibre")))
    def herb(x,y,size):
        for j in range(rng.randint(8,19)):
            a=rng.uniform(0,2*pi)
            k=size*rng.uniform(.5,1.13)
            u,v=x+cos(a)*.037,y+sin(a)*.037
            lean=k*rng.uniform(.18,1.06)
            dx,dy=lean*cos(a),lean*sin(a)
            w=rng.uniform(.008,.024)
            s,t=-w*sin(a),w*cos(a)
            tag=rng.choice(("Dock","Dock","Reed","Fibre","Damp"))
            root=[here(u-s*.38,v-t*.38,-.008),here(u+s*.38,v+t*.38,-.008)]
            mid=[here(u+.41*dx-s,v+.41*dy-t,k*.66),here(u+.41*dx+s,v+.41*dy+t,k*.66)]
            face([root[0],mid[0],mid[1],root[1]],tag)
            face([mid[0],here(u+dx,v+dy,k*(1.19-lean/k*.58)),mid[1]],tag)
    def chip(x,y):
        r=.012+.071*rng.random()**2
        h=r*rng.uniform(.28,.96)
        a=rng.uniform(-pi,pi)
        low,top=[],[]
        for j in range(5):
            u=a+2*pi*j/5
            dx,dy=r*rng.uniform(.69,1.12)*cos(u),r*.72*sin(u)
            low.append(here(x+dx,y+dy,-.005))
            top.append(here(x+.62*dx,y+.63*dy,h+.007))
        b.loft([low,top],rng.choice(("Flint","Slate","Brick","Flint")))
    # Two jambs, a windrow against the boards and a diminishing spill past the doors.
    for i in range(74):
        x=rng.uniform(208.26,233.98)
        if abs(x-221)>1.71:
            drift(x,376.19+rng.uniform(0,.375),rng.uniform(.14,.46))
    for i in range(57):
        a=rng.gauss(221,1.32)
        drift(a,376.37+4.38*rng.random()**2,.32)
    for x,y in ((209.1,376.41),(215.1,376.27),(218.72,376.32),(223.16,376.25),
                (230.1,376.56),(233.76,376.1),(234.31,374.11),(234.35,367.08),
                (207.74,373.56),(207.66,365.11),(182.09,370.25),(191.81,393.96)):
        for i in range(16):
            u,v=x+rng.gauss(0,.33),y+rng.gauss(0,.127)
            if 208<u<234 and 364<v<376:
                continue
            herb(u,v,rng.uniform(.095,.325))
    for i in range(422):
        a=rng.randrange(4)
        x,y=((rng.uniform(208,234),376.1+2.2*rng.random()**3),
             (221.3+rng.gauss(0,.75),rng.uniform(377,392)),
             (rng.uniform(223,232),387.035+rng.gauss(0,1.22)),
             (rng.uniform(215.4,219.5),rng.uniform(385.9,392.1)))[a]
        if (216.8<x<219.2 and 385.7<y<390.1) or (223.95<x<230.4 and 385.9<y<388.1):
            continue
        chip(x,y)
