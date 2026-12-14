"""A single lasted boot from tread to collar. Body coordinates in millimetres."""
from math import cos, sin, pi, exp
from kit_cloth import Cloth, power

# Tags occupy the unused space between the pack hardware and existing textiles.
TAGS={"outsole":.201,"welt":.203,"leather":.205,"collar":.207,"lace":.209,"tread":.211}
# Height, front, back and half width. Rings share vertices across material breaks.
SECTIONS=[
 (7.,-223.,54.,57.),(12.,-226.,57.,60.),(20.,-226.,57.,60.),
 (22.,-224.,55.,58.),(26.,-225.,56.,59.),(30.,-223.,55.,58.),
 (32.,-219.,53.,55.),(38.,-217.,52.,55.),(51.,-213.,52.,54.),
 (59.,-204.,51.,53.),(64.,-189.,51.,51.),(69.,-151.,50.,50.),
 (78.,-123.,49.,49.),(89.,-103.,48.,47.),(101.,-87.,47.,45.),
 (113.,-81.,45.,46.),(123.,-78.,47.,48.),(136.,-77.,48.,49.),
 (151.,-79.,50.,51.),(166.,-79.,51.,52.),(174.,-77.,50.,51.),
 (179.,-82.,54.,55.),(191.,-82.,55.,56.),(197.,-79.,53.,54.),
 (199.,-73.,49.,49.)]
LEVELS=(tuple(range(25)),(0,2,5,7,9,11,12,14,17,20,22,24),(0,5,9,12,14,18,23))


def ramp(low,high,x):
    t=min(1.,max(0.,(x-low)/(high-low)))
    return t*t*(3.-2.*t)


def weights(y,z):
    toe=ramp(103.,176.,-y)*(1.-ramp(36.,79.,z))
    shin=ramp(64.,161.,z)*(1.-ramp(68.,111.,-y))
    return 1.-toe-shin,toe,shin


def lift(y):
    return 10.*ramp(159.,228.,-y)+6.6*exp(-((y+63.)/31.)**2)


def last(team,side):
    if team not in ("adc","edp") or side not in (-1,1):
        raise ValueError((team,side))
    return (194.4,-9.3) if team=="adc" else (196.5,-13.)


def location(team,side,x,y,z):
    xc,yc=last(team,side)
    # Offset slightly towards the big toe at the tip and narrow the instep.
    x+=side*(.027*(-y-11.)-10.2*ramp(151.,226.,-y)-.1*max(0.,z-92.))
    return side*xc+x,y+yc+9.3,z


def point(side,j,a):
    z,front,rear,width=SECTIONS[j]
    h=power(sin(a),.69 if z<95 else .83)
    y=(front+rear)*.5+h*(rear-front)*.5
    x=width*power(cos(a),.77 if z<98 else .85)
    instep=exp(-((y+60.)/41.)**2)*(1.-ramp(68.,104.,z))
    x*=1.-(.155-.063*side*cos(a))*instep
    x*=1.-.108*ramp(-106.,-5.,y)*(1.-ramp(65.,100.,z))
    z+=lift(y)*(1.-ramp(32.,65.,z))
    # Compressed leather at the ankle and a slightly uneven padded rim.
    fold=ramp(73.,105.,z)*(1.-ramp(154.,175.,z))
    wrinkle=fold*(1.9*sin(z*.182+4*a+side*.72)+1.1*sin(9*a-z*.073))
    return (x+wrinkle*cos(a),y+wrinkle*sin(a),
            z+.31*wrinkle+(.04*y+.064*x*side)*ramp(148.,187.,z))


class Upper(Cloth):
    def __init__(self,level):
        super().__init__(level)
        self.materials=[]

    def face(self,indices,uv,material,label,smooth=True):
        # Split a single connected surface into finish regions without opening it.
        if label=="boot":
            h=min(self.points[v][2] for v in indices)
            r=min(indices)//self.around
            row=self.rows[min(r,len(self.rows)-1)]
            if len(indices)==3:
                label="collar" if h>100. else "outsole"
            elif row<2:label="outsole"
            elif row<6:label="welt"
            elif row>=20:label="collar"
            else:label="leather"
            smooth=label!="welt" or row in (4,5)
        self.materials.extend([label]*(len(indices)-2))
        super().face(indices,uv,material,label,smooth)


def build(team,side,lod):
    if lod not in range(3):
        raise ValueError(lod)
    last(team,side)
    m=Upper(lod)
    m.rows=LEVELS[lod]
    m.around=n=(24,12,7)[lod]
    rings=[]
    for j in m.rows:
        ring=[]
        for i in range(n):
            x,y,z=point(side,j,2*pi*i/n)
            if j==0 and lod>0:
                z-=6.4
            ring.append(m.vertex((x,y,z),"boot"))
        rings.append(ring)
    m.connect(rings,"rubber","boot")
    if lod==0:
        # Heel and forefoot lugs. Each short chevron is embedded in the sole.
        for y,width in ((34,36),(11,44),(-14,42),(-39,35),(-86,41),(-111,46),
                        (-136,51),(-161,49),(-186,41),(-207,25)):
            for s in (-1,1):
                path=[]
                for t in (0.,.52,1.):
                    v=y+(1.-t)*(-8 if y<-60 else 8)
                    path.append((s*(5.+t*(width-5.)),v,7.7+lift(v)))
                m.tape("tread",path,16.,15.,"rubber",side=(0,1,0),n=5)
        # The stays continue up either side of the tongue, under the padded rim.
        eyelets=[(-143.,72.),(-115.,82.),(-95.,96.),(-81.,114.),
                 (-78.,134.),(-80.,152.),(-80.,170.)]
        def eye(i,s):
            y,z=eyelets[i]
            return (s*(20.+.4*i),y+6.,z)
        for s in (-1,1):
            m.tape("collar",[eye(i,s) for i in range(len(eyelets))],14.,11.,"web",side=(1,0,0),n=6)
        for j,((y,z),(v,w)) in enumerate(zip(eyelets,eyelets[1:])):
            for s in (-1,1):
                cord=[eye(j,s)]
                for f in (.21,.5,.79):
                    x=(1.-2.*f)*s*(20.+.4*j)
                    bias=5.5 if (j+side)*s>=0 else 1.5
                    cord.append((x,y+(v-y)*f-bias*ramp(70.,106.,z),z+(w-z)*f+bias*(1.-ramp(70.,106.,z))))
                cord.append(eye(j+1,-s))
                m.tape("lace",cord,5.,4.2,"web",side=(0,0,1) if j<2 else (0,1,0),n=5)
        # Narrow leather counter across the back of the heel.
        m.tape("collar",[(0.,51.,38.),(0.,52.,56.),(0.,50.,78.),
                         (0.,46.,113.),(0.,50.,149.),(0.,52.,177.)],20,8,"web",n=6)
    m.influences=[weights(y,z) for x,y,z in m.points]
    m.points=[location(team,side,*p) for p in m.points]
    return m
