"""Seed the garden at its permanent address. The ground is at 20 cm in the street study."""
from dataclasses import dataclass
from math import cos,sin,pi,ceil
from random import Random
from home_mesh import Mesh,add,mul,sub
from variation import seed


@dataclass(frozen=True)
class Garden:
    address:str
    boundary:str
    setback:float
    paving:str
    finish:tuple
    pots:int
    height:float
    width:float

    def roll(self,feature):
        return Random(seed(self.address,feature))


def choose(address):
    def draw(feature):
        return Random(seed(address,feature)).random()
    rail=draw("rail")
    edge="rails" if rail<.28 else "paling" if rail<.58 else "open" if rail<.76 else "brick"
    finish=((.211,.155,.086),(.149,.222,.184),(.135,.145,.13),(.313,.271,.196))[int(4*draw("finish"))]
    path=draw("path")
    paving="slabs" if path<.24 else "flags" if path<.57 else "setts"
    return Garden(address,edge,4.47+draw("length")*2.71,paving,finish,int(draw("tub")*4),
                  .82+.245*draw("post"),1.41+.36*draw("width"))


def pavers(m,g,start,y):
    if g.paving=="setts":
        return
    m.section("walk")
    rng=g.roll("courses")
    lo=-9.485
    for i in range(2 if g.paving=="slabs" else 3):
        n=2 if g.paving=="slabs" else 3
        w=g.width/n
        x=lo
        while x<start:
            dx=min(start-x,rng.uniform(.62,.87) if n==2 else rng.uniform(.361,.796))
            if start-x-dx<.23:
                dx=start-x
            tint=rng.uniform(.27,.43)
            gap=rng.uniform(.006,.023)
            m.box((x+dx*.5,y+w*(i+.5-n*.5),.18),(dx-gap,w-gap,.086+rng.uniform(-.009,.007)),
                  "Stone",mul((1,.927,.812) if n==2 else (.881,.903,.931),tint))
            x+=dx
    for k in range(152):
        x=rng.uniform(lo,start-.273)
        yy=y+rng.choice((-1,1))*(g.width*.5+rng.expovariate(10.))
        s=rng.uniform(.009,.059)
        m.box((x,yy,.197),(s,s*.714,s*.527),"Stone",rng.uniform(.039,.183))


def fence(m,g,x,lo,hi,side):
    m.section("front/"+side)
    rng=g.roll("fence/"+side)
    if g.boundary=="open":
        return
    if g.boundary=="brick":
        rows=7
        step=.082
        length=hi-lo
        m.box((x,(lo+hi)/2,.2+rows*step*.5),(.197,length,.565),"Mortar",(.161,.14,.118))
        for i in range(rows):
            p=lo
            while p<hi:
                d=min(hi-p,.125 if i%2 and p==lo else .25)
                if hi-p-d<.082:
                    d=hi-p
                t=rng.uniform(.578,1.18)*(.72 if i<2 else 1.)
                colour=mul(rng.choice(((.282,.114,.054),(.192,.094,.043),(.261,.129,.07))),t)
                m.box((x,p+d/2,.2+step*(i+.5)),(.212+rng.uniform(-.005,.007),d-.011,.072),"Brick",colour)
                p+=d
        count=ceil(length/.637)
        for i in range(count):
            m.box((x,lo+(i+.5)*length/count,.805),(.289,length/count-.006,.072),"Stone",rng.uniform(.194,.37))
        p=hi-.166 if side=="south" else lo+.166
        m.box((x,p,.688),(.323,.323,.978),"Mortar",(.209,.182,.133))
        for j in range(12):
            # Turn the bond a quarter turn between courses.
            for a,b,l,w in ((-.056,-.115,.22,.104),(.115,-.056,.104,.22),
                            (.056,.115,.22,.104),(-.115,.056,.104,.22)):
                if j%2:
                    a=-a
                m.box((x+a,p+b,.239+step*j),(l,w,.071),"Brick",
                      mul((.256,.112,.052),rng.uniform(.704,1.11)))
        for h,w in ((1.189,.368),(1.247,.414),(1.302,.325)):
            m.box((x,p,h),(w,w,.066),"Stone",(.24,.22,.196))
        return
    split=g.boundary=="rails"
    h=g.height
    n=ceil((hi-lo)/1.997)
    width=(hi-lo-.132)/n
    for j in range(n+1):
        y=lo+.066+j*width
        height=h+rng.uniform(.083,.145)
        m.box((x,y,.173+height*.5),(.111,.119,height),"Oak",mul(g.finish,rng.uniform(.81,1.06)))
        m.box((x,y,.187+height),(.135,.141,.041),"Oak",mul(g.finish,1.39))
        if j==n:
            continue
        for f in ((.248,.568,.901) if split else (.213,.737)):
            m.box((x,y+width/2,.2+f*h),(.052,width-.117,.132 if split else .085),"Oak",mul(g.finish,.837))
        if split:
            continue
        pieces=int(width/.119)
        for k in range(pieces):
            u=y+(k+.51)*width/pieces
            z=.2+h+rng.uniform(-.034,.023)
            t=rng.uniform(.592,1.374)
            w=rng.uniform(.036,.044)
            lean=rng.uniform(-.012,.012)
            tip=rng.uniform(.035,.068) if rng.random()>.069 else -.023
            m.prism([(x-.084,u+a+lean*(b-.26),b) for a,b in
                     ((-w,.252),(w,.252),(w,z-.056),(rng.uniform(-.009,.009),z-.056+tip),(-w,z-.056))],
                    (.028,0,0),"Oak",mul(g.finish,t))
            for level in (.213,.737):
                height=.2+level*h
                pos=u+lean*(height-.26)
                m.tube((x-.087,pos,height),(x-.082,pos,height),.006,"Dirt",(.041,.029,.019),7)


def planter(m,g,origin,j):
    rng=g.roll("pot/"+str(j))
    m.section("pots")
    scale=rng.uniform(.69,1.156)
    def point(r,a,z):
        return add(origin,mul((r*cos(a),r*sin(a),z),scale))
    colour=mul((.396,.154,.073),rng.uniform(.65,1.08))
    shape=[(.147,0),(.147,.031),(.153,.048),(.213,.312),(.229,.318),(.229,.389),(.205,.389),(.195,.33)]
    for (r,z),(q,h) in zip(shape,shape[1:]):
        for k in range(24):
            a,b=k*pi/12,(k+1)*pi/12
            i=len(m.points)
            m.points.extend((point(r,a,z),point(r,b,z),point(q,b,h),point(q,a,h)))
            m.face(range(i,i+4),"Clay",mul(colour,.718 if z<.048 else 1.))
    m.tube(point(0,0,.312),point(0,0,.337),scale*.198,"Dirt",(.039,.022,.013),22)
    # Dormant rosemary. Bend side branches away from a woody pair of stems.
    for _ in range(rng.randint(17,31)):
        a=rng.uniform(0,2*pi)
        length=rng.uniform(.228,.575)
        spread=rng.uniform(.059,.303)
        def branch(t):
            return point(.025+spread*t,a,.331+length*(t-.312*t*t))
        for k in range(3):
            m.tube(branch(k/3),branch((k+1)/3),scale*(.0047-.0011*k),"Oak",(.164,.079,.029),5)
        for k in range(17):
            t=rng.uniform(.22,1.)
            c=branch(t)
            a2=a+k*2.39
            d=rng.uniform(.019,.059)
            along=(d*cos(a2),d*sin(a2),d*rng.uniform(.225,1.052))
            cross=(-.006*sin(a2),.006*cos(a2),.0016)
            mid=add(c,mul(along,.585))
            i=len(m.points)
            m.points.extend((c,add(mid,cross),add(c,along),sub(mid,cross)))
            m.face((i,i+1,i+2,i+3),"Leaves",mul((.091,.116,.05),rng.uniform(.378,1.373)))


def build(g,start,y,limits):
    m=Mesh(None)
    pavers(m,g,start,y)
    x=start-g.setback
    gap=max(1.988,g.width+.24)
    for side,a,b in (("south",limits[0],y-gap/2),("north",y+gap/2,limits[1])):
        if b-a<.6:
            raise ValueError("Check gate clearance")
        fence(m,g,x,a,b,side)
    sign=1 if limits[1]-y>y-limits[0] else -1
    for j in range(g.pots):
        planter(m,g,(start-1.148-.564*j,y+sign*(1.293+.116*(j%2)),.2),j)
    return m
