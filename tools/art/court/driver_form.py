"""A self-built seated cab study in local millimetres. X points through the windscreen."""
from math import pi,cos,sin,tau,radians,exp
from collections import Counter
import numpy as np
from variation import seed

# A single interior section with per-corner linear colour and roughness.
LOOK={
    "face":((.486,.251,.151),.63),"ear":((.363,.145,.085),.72),
    "lips":((.297,.104,.065),.66),"shadow":((.052,.022,.015),.78),
    "hair":((.036,.023,.015),.89),"beard":((.109,.061,.037),.79),
    "lens":((.017,.026,.022),.19),"rim":((.029,.024,.020),.46),
    "cap":((.141,.153,.089),.83),"tape":((.091,.092,.049),.89),
    "peak":((.048,.054,.03),.87),"stitch":((.248,.232,.155),.81),
    "shirt":((.121,.137,.077),.88),"fold":((.079,.091,.051),.86),
    "lining":((.037,.042,.029),.86),"belt":((.036,.033,.022),.79),
    "metal":((.247,.219,.159),.51),"leather":((.082,.064,.039),.69),
    "palm":((.034,.029,.022),.75),"grip":((.021,.019,.017),.57),
    "column":((.052,.055,.046),.6),"hub":((.085,.086,.072),.56),
}
CENTRE=np.array([308.,-530.,1671.])
UP=np.array([.358,0.,.93372373])
SIDE=np.array([0.,1.,0.])
AXIS=np.cross(SIDE,UP)
RADIUS=184.


def unit(v):
    return v/np.linalg.norm(v)


def rim(a):
    return CENTRE+RADIUS*(UP*cos(a)+SIDE*sin(a))


def hand_angle(side):
    return radians(61 if side<0 else 70)*side


def hand(side):
    return rim(hand_angle(side))


def wardrobe(key):
    """Derive art from the persistent crew ID, independently of the cab and the draw order."""
    if not isinstance(key,str) or not key or key.strip()!=key or "/" in key or "\0" in key:
        raise ValueError("Expected a stable crew key")
    def roll(channel):return seed("adc/crew/"+key,"driver/"+channel)/2**32
    skin=.38+1.14*roll("skin")
    warmth=.85+.24*roll("skinWarmth")
    olive=roll("jacket")
    uniform=(1.65-.89*olive,1.11-.29*olive,.88-.27*olive)
    knit=roll("cap")<.5
    dye=.59+.66*roll("cloth")
    cap=(.31,.36,.48) if knit else (1.,1.,1.)
    palette={}
    for tag,(colour,_) in LOOK.items():
        tone=np.array(colour)
        if tag in ("ear","face","lips"):tone*=skin*np.array((1.,warmth,warmth))
        if tag in ("shirt","fold"):tone*=uniform
        if tag in ("tape","cap","peak","stitch"):tone*=np.array(cap)*dye
        if tag=="leather":tone*=.68+.65*roll("gloves")
        palette[tag]=tone
    return dict(key=key,knit=knit,yaw=-17.+30.*roll("glance"),pitch=1.+6.*roll("pitch"),
                width=.90+.17*roll("face"),stubble=.30+.59*roll("beard"),
                forward=-16.+48.*roll("lean"),palette=palette)


def watch_cap(m):
    # Double folded wool. A raised rim and a gathered crown remain readable in silhouette.
    m.name="watch cap"
    n=m.detail(32,18,9)
    def wool(v,t,i):
        x,y,z=v
        folds=sin(6*t+.68*i)+sin(9*t+.4*i)
        return (x+folds*1.8,y+1.3*folds,z+.12*x+2.9*folds)
    dome=[(-6,0,1966,110,90),(-6,0,1984,114,91),(-11,0,2014,114,90),
          (-16,0,2049,102,82),(-22,0,2072,79,66),(-33,0,2083,53,49),(-39,0,2088,18,19)]
    m.oval(dome if m.lod<2 else dome[::2],"cap",n,wool)
    if m.lod<2:
        def band(v,t,i):
            x,y,z=v
            return x,y,z+.115*x+2*sin(3*t+i*.25)
        m.oval([(-7,0,1962,110,89),(-7,0,1967,117,94),(-8,0,1974,118,95),
                (-9,0,2001,119,96),(-9,0,2007,118,94),(-9,0,2011,111,90)],
               ["tape","fold","cap","tape","cap"],n,band)
        if not m.lod:
            for i in range(48):
                a=tau*i/48
                m.tube([band((x+119*cos(a),96*sin(a),z),a,j) for j,(x,z) in
                        enumerate([(-8,1974),(-8,1988),(-9,2001)])],1.25,"tape",4)


class Model:
    def __init__(self,lod,key):
        self.style=wardrobe(key)
        self.lod=lod
        self.points=[]
        self.faces=[]
        self.tags=[]
        self.colours=[]
        self.part=[]
        self.name=""
        self.shells=[]

    def detail(self,a,b,c):return (a,b,c)[self.lod]

    def loft(self,sections,tag,loop=False,shade=None):
        p=np.array(sections,dtype=float)
        m,n,d=p.shape
        assert n>=3 and m>=2 and d==3
        base=len(self.points)
        start=len(self.faces)
        self.points.extend(p.reshape(-1,3))
        def vertex(i,j):return base+i*n+j%n
        def tri(a,b,c,strip):
            self.faces.append((a,b,c))
            self.tags.append(tag if isinstance(tag,str) else tag[strip])
            self.part.append(self.name)
        for i in range(m if loop else m-1):
            for j in range(n):
                a,b=vertex(i,j),vertex(i,j+1)
                c,d=vertex((i+1)%m,j+1),vertex((i+1)%m,j)
                tri(a,b,c,i)
                tri(a,c,d,i)
        if not loop:
            for i in (0,m-1):
                end=len(self.points)
                self.points.append(p[i].mean(0))
                for j in range(n):
                    a,b=vertex(i,j),vertex(i,j+1)
                    tri(end,b,a,0) if not i else tri(end,a,b,m-2)
        raw=self.faces[start:]
        xyz=np.array(self.points[base:])[np.array(raw)-base]
        q=xyz-xyz.mean((0,1))
        volume=(np.cross(q[:,0],q[:,1])*q[:,2]).sum()
        if volume<0:
            self.faces[start:]=[(a,c,b) for a,b,c in raw]
            xyz=xyz[:,[0,2,1]]
        for idx,points in enumerate(xyz,start):
            tone=self.style["palette"][self.tags[idx]]
            col=np.tile(tone,(3,1))
            if shade:col*=np.array([shade(v) for v in points]).reshape(3,-1)
            self.colours.append(col)
        self.shells.append((start,len(self.faces)))

    def tube(self,path,radius,tag,n=6,guide=None,loop=False):
        p=np.array(path,dtype=float)
        sections=[]
        prev=None
        for i,centre in enumerate(p):
            a=p[(i-1)%len(p) if loop else max(i-1,0)]
            b=p[(i+1)%len(p) if loop else min(i+1,len(p)-1)]
            direction=unit(b-a)
            if guide is not None:ref=np.asarray(guide)
            elif prev is not None:ref=prev
            else:ref=np.eye(3)[np.argmin(abs(direction))]
            second=unit(np.cross(direction,ref))
            prev=np.cross(second,direction)
            size=radius[i] if isinstance(radius,list) else radius
            x,y=size if isinstance(size,tuple) else (size,size)
            sections.append([centre+prev*x*cos(tau*j/n)+second*y*sin(tau*j/n) for j in range(n)])
        self.loft(sections,tag,loop)

    def oval(self,rows,tag,n,adjust=None,shade=None):
        rings=[]
        for i,(x,y,z,a,b) in enumerate(rows):
            ring=[]
            for j in range(n):
                t=j*tau/n
                q=np.array((x+a*cos(t),y+b*sin(t),z))
                ring.append(adjust(q,t,i) if adjust else q)
            rings.append(ring)
        self.loft(rings,tag,shade=shade)

    def spot(self,centre,size,tag,n=8,steps=5):
        x,y,z=centre
        w,d,h=size
        angle=np.linspace(-1.39,1.39,steps)
        self.oval([(x,y,z+h*sin(a),w*cos(a),d*cos(a)) for a in angle],tag,n)

    def finish(self):
        f=np.asarray(self.faces)
        p=np.asarray(self.points)
        labels=np.array(self.tags)
        if len(labels)!=len(f) or not np.isfinite(p).all():raise ValueError("Bad surface")
        area=np.linalg.norm(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]),axis=1)
        if area.min()<=.105:
            i=area.argmin()
            raise ValueError(("Sliver",labels[i],area[i],p[f[i]]))
        if p[:,2].max()>2140 or p[:,1].min()<-885 or p[:,1].max()>-170:
            raise ValueError("Outside driver space")
        return p,f


def head(m):
    # Horizontal sections through chin, jaw, lips, nose base, cheek, temples and skull.
    # Each row sets height, front, back and half-width in mm.
    rows=[(1836,74,37,19),(1842,90,0,35),(1850,96,-27,45),(1861,91,-45,55),
          (1866,92,-49,57),(1870,97,-52,58),(1874,94,-55,59),(1878,97,-58,60),
          (1884,93,-62,61),(1896,93,-73,63),(1906,91,-84,66),(1921,89,-96,71),
          (1936,85,-104,74),(1951,82,-109,72),(1964,88,-110,73),(1971,93,-110,74),
          (1986,93,-107,76),(2009,89,-95,76),(2034,74,-75,65),(2052,43,-47,41),(2059,24,-31,26)]
    choose=(range(len(rows)),[0,2,4,7,9,11,13,15,17,18,20],[0,2,9,12,16,18,20])[m.lod]
    n=m.detail(32,20,10)
    first=len(m.points)
    m.name="head"
    def shape(v,t,i):
        x,y,z=v
        if cos(t)>0:
            f=rows[choose[i]][1]
            x=f+(x-f)*(1.-cos(t))**.59
            # Cheekbones and hollows beneath them.
            x+=6*exp(-((abs(y)-39)/17)**2-((z-1932)/14)**2)
            x-=7*exp(-((abs(y)-42)/19)**2-((z-1894)/19)**2)
            x-=4*exp(-((abs(y)-30)/17)**2-((z-1952)/11)**2)
        return [x,y,z]
    def tone(v):
        x,y,z=v
        jaw=(1-min(1,max(0,(z-1850-.009*y*y)/39.)))*min(1,max(0,(x+45)/80))
        sockets=exp(-((z-1952)/13)**2-((abs(y)-30)/17)**2)
        temple=1.-.29*(abs(y)/77.)**2
        return temple*(1-m.style["stubble"]*jaw)*(1.-.37*sockets)*(.67+.33*min(1,max(0,(x+81)/80)))
    m.oval([((x+b)*.5,0,z,(x-b)*.5,w) for z,x,b,w in (rows[i] for i in choose)],"face",n,shape,tone)
    if m.lod<2:
        m.oval([(88,0,1894,8,6),(97,0,1900,14,14),(102,0,1907,17,15),
                (101,0,1915,15,12),(91,0,1944,13,8),(83,0,1962,9,9)],
               "face",m.detail(12,7,5),shade=lambda v:.74 if v[2]<1903 else 1.05)
        if not m.lod:
            m.tube([(91,-22,1873),(95,-10,1874),(96,0,1874),(95,10,1874),(91,22,1872)],
                   [1.4,3.8,4.1,3.8,1.4],"lips",7)
            m.tube([(92,-20,1873),(98,-9,1875),(100,0,1875),(98,9,1875),(92,20,1872)],
                   1.1,"shadow",5)
        m.name="hair"
        m.oval([(-60,0,1889,11,30),(-57,0,1908,28,49),(-46,0,1948,65,70),
                (-22,0,1985,84,79),(-11,0,2020,79,73)],"hair",m.detail(18,10,6))
        for sign in (-1,1):
            m.name="ear"
            m.spot((-9,sign*72,1927),(17,10,31),"ear",m.detail(10,6,4),m.detail(7,4,3))
            if not m.lod:
                m.spot((-9,sign*80,1928),(8,2.7,17),"shadow")
                m.tube([(-8,sign*79,1908),(-18,sign*80,1924),(-22,sign*77,1946),
                        (-14,sign*74,1955),(0,sign*74,1953),(4,sign*78,1941)],3.6,"face",6)
                m.spot((101,sign*10,1900),(5,4,2.5),"shadow",7,4)
                m.spot((93,sign*12,1904),(10,7,7),"face")
    m.name="glasses"
    if m.lod==2:
        for s in (-1,1):
            m.spot((94,s*36,1947),(11,34,23),"lens",6,3)
    else:
        for s in (-1,1):
            # Curved lenses and temples tuck behind the ears.
            profile=[(9,1962),(18,1967),(50,1967),(65,1962),(69,1952),
                     (64,1937),(57,1930),(37,1926),(21,1928),(14,1934),(8,1951)]
            path=np.array([(105.-.0052*y*y,s*y,z) for y,z in profile])
            m.loft([path+(-3,0,0),path],"lens")
            if not m.lod:
                m.tube(path,2.2,"rim",6,(1,0,0),True)
            m.tube([(85,s*64,1958),(73,s*71,1957),(32,s*76,1951),
                    (-9,s*77,1949),(-22,s*76,1941)],(3.,4.),"rim",5,(0,1,0))
        m.tube([(101,-12,1957),(106,0,1960),(101,12,1957)],3.2,"rim",6)
    if m.style["knit"]:
        watch_cap(m)
    else:
        m.name="hat"
        def cloth(v,t,i):
            x,y,z=v
            x+=4*sin(5*t)*sin(i*.74)
            z+=.083*x-2.5*cos(t*3+i*.7)
            return (x,y,z)
        cap=[(-4,0,1970,106,82),(-5,0,1977,110,84),(-3,0,1987,109,83),
             (-2,0,2008,109,84),(-7,0,2029,102,80),(-7,0,2045,89,72),
             (-9,0,2056,68,60),(-11,0,2061,34,39),(-9,0,2060,10,10)]
        m.oval(cap if m.lod<2 else cap[::2],"cap",m.detail(24,14,9),cloth,
               lambda v:.72+.27*max(0,min(1,(v[2]-1960)/59)))
        if m.lod<2:
            m.oval([(-4,0,1969,108,83),(-5,0,1973,111,86),(-5,0,1980,111,86)],"tape",22,cloth)
        m.name="visor"
        pts=[]
        for a in np.linspace(-1,1,m.detail(17,11,6)):
            y=a*81
            x=85-56*a*a
            front=165-84*abs(a)**2.55
            z=1989-21*a*a
            pts.append([(x,y,z-4),(x,y,z+2),(front,y,z-4),(front,y,z-9)])
        m.loft(pts,"cap")
        if not m.lod:
            m.tube([q[-1] for q in pts],1.7,"peak",5)
            for side in (-1,1):
                arc=[(87,41,1993),(83,44,2010),(62,42,2039),(32,32,2056),(-3,6,2061)]
                m.tube([(x,y*side,z) for x,y,z in arc],1.3,"stitch",5)
    # Small glance off the centreline, with a slight forward pitch.
    a,b=radians(m.style["yaw"]),radians(m.style["pitch"])
    turn=np.array(((cos(a),-sin(a),0),(sin(a),cos(a),0),(0,0,1)))
    pitch=np.array(((cos(b),0,sin(b)),(0,1,0),(-sin(b),0,cos(b))))
    q=np.asarray(m.points[first:])-[0,0,1950]
    q[:,1]*=m.style["width"]
    m.points[first:]=list(q@(turn@pitch).T+[-131+m.style["forward"],-529,1971])


def jacket(m):
    m.name="jacket"
    n=m.detail(20,12,7)
    body=[(-254,-528,1240,136,167),(-261,-528,1297,158,172),(-266,-528,1374,154,165),
          (-255,-528,1440,148,159),(-248,-530,1514,141,161),(-236,-531,1605,153,177),
          (-220,-531,1687,149,195),(-209,-529,1738,133,214),(-204,-528,1772,116,204),
          (-201,-529,1795,101,188),(-191,-529,1819,91,113),(-187,-529,1826,74,75)]
    def crumple(q,t,i):
        x,y,z=q
        f=sin(3*t+i*1.96)+.66*sin(8*t-i*.8)
        return x+f*5*cos(t),y+f*5*sin(t),z+f*6-(y+528)*.039
    m.oval(body if m.lod<2 else body[::2],"shirt",n,crumple,
           lambda p:.64+.36*min(1,max(0,(p[2]-1450)/300)))
    m.name="neck"
    lean=m.style["forward"]
    m.oval([(-186,-528,1755,87,87),(-175,-528,1822,76,68),(-161+lean*.7,-529,1884,61,56),
            (-142+lean,-529,1920,55,54)],"face",n,shade=lambda p:.56)
    if m.lod<2:
        m.name="collar"
        def rise(q,t,i):
            x,y,z=q
            return x,y,z-32*cos(t)-25*max(0,cos(t))**7+5*sin(t*3)+i*3
        m.oval([(-199,-529,1798,119,126),(-187,-528,1828,110,110),(-183,-528,1844,108,106),
                (-181,-528,1847,100,97),(-181,-528,1841,82,80)],["shirt","fold","tape","lining"],n,rise)
        m.tube([(-97,-529,1793),(-73,-529,1713),(-81,-529,1612),(-101,-529,1489)],
               (10.,3.),"lining",5,(0,1,0))
        m.name="belt"
        positions=[(-276,-711,1769),(-228,-707,1806),(-170,-687,1816),(-116,-655,1788),
                   (-88,-620,1757),(-65,-580,1701),(-66,-528,1644),(-84,-471,1573),
                   (-111,-412,1491),(-172,-366,1419),(-216,-351,1331)]
        m.tube(positions,(25.,5.),"belt",8,(0,1,1))
        if not m.lod:
            for s in (-1,1):
                m.tube([np.array(v)+(4.,s*14.,s*12.) for v in positions],2.,"lining",5)


def controls(m):
    m.name="wheel"
    count=m.detail(40,24,14)
    m.tube([rim(i*tau/count) for i in range(count)],17.,"grip",m.detail(10,7,4),AXIS,True)
    m.name="column"
    m.tube([CENTRE+AXIS*j for j in (-31,7,58,145,243)],[41,55,32,28,44],"column",m.detail(14,8,5),SIDE)
    if m.lod<2:
        m.name="spokes"
        for t in (1.734,pi,-1.734):
            d=UP*cos(t)+SIDE*sin(t)
            m.tube([CENTRE+d*k+AXIS*h for k,h in ((29,0),(84,13),(147,6),(179,1))],
                   [(34.,14.),(22.,13.),(23.,13.),(32.,14.)],"hub",6,guide=np.cross(AXIS,d))
        m.tube([CENTRE+AXIS*k for k in (-42,-39,-25,0)],[39,53,61,58],"grip",12,SIDE)


def arm(m,s):
    end=hand(s)
    offset=SIDE*s
    elbow=np.array([29,-530+243*s,1529+6*s])
    wrist=end-np.array([84,-15*s,51])
    shoulder=np.array([-194,-528+178*s,1732])
    m.name="sleeves"
    n=m.detail(12,9,5)
    for i,(a,b) in enumerate(((shoulder,elbow),(elbow,wrist))):
        shape=([(0,90),(.13,99),(.29,90),(.53,77),(.72,71),(.78,63),(.84,72),(.96,67),(1,56)],
               [(-.09,52),(.03,68),(.15,78),(.20,74),(.42,72),(.65,56),(.72,66),(.89,56),(1,46)])[i]
        shape=shape[::m.detail(1,2,4)]
        path=[a+(b-a)*t+np.array((0,sin(t*pi)*s*16,2*sin(t*9))) for t,r in shape]
        m.tube(path,[(r*.89,float(r)) for t,r in shape],"shirt",n,SIDE)
    if m.lod<2:
        m.spot(shoulder,(87,86,86),"shirt",n,6)
        m.spot(elbow,(69,65,69),"fold",n,5)
        m.name="cuffs"
        m.tube([wrist+t*(end-wrist) for t in (-.32,-.19,.03,.18)],[51,56,58,47],"fold",n)
    m.name="hands"
    m.tube([wrist,end-AXIS*36+offset*10,end-AXIS*17+offset*15],
           [(41.,31.),(47.,30.),(43.,30.)],"leather",n,guide=UP)
    if m.lod==2:return
    m.name="fingers"
    for j in range(4):
        theta=hand_angle(s)+(j-1.5)*s*.113
        radial=unit(rim(theta)-CENTRE)
        finger=radius=10.9-.5*abs(j-1)
        arc=[rim(theta)+radial*rr+AXIS*h for rr,h in ((14,-28),(26,-12),(23,9),(13,22),(-6,23),(-16,15))]
        m.tube(arc,[finger*1.2,finger*1.12,radius,radius,radius*.93,radius*.75],"palm" if j==3 else "leather",
               m.detail(7,5,4),np.cross(AXIS,radial))
    m.tube([end-AXIS*42-offset*14,end-AXIS*24-offset*28+UP*9,end-AXIS*14-offset*22+UP*29,
            end-offset*11+UP*41],[18,16,13,9],"leather",7,guide=UP)


def build(lod,key="11"):
    m=Model(lod,key)
    jacket(m)
    head(m)
    controls(m)
    for side in (-1,1):arm(m,side)
    m.finish()
    return m


if __name__=="__main__":
    for i in range(3):
        m=build(i)
        v,f=m.finish()
        print(i,len(f),Counter(m.part),v.min(0),v.max(0))
