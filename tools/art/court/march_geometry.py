"""Optional soft luggage in the rest frame of each uniform. Distances in mm."""
from math import sin,cos,exp,pi
from kit_cloth import Cloth,add,power

# sRGB textile swatches. UV1 selects a swatch and carries baked contact shade.
SWATCH={"oat":"9a8569","reed":"667050","drill":"726648","slate":"515c59","tie":"554b38",
        "canvas":"7f795e","fray":"aa9979","welt":"363933","metal":"2d2b26","liner":"454f38"}


class Bundle(Cloth):
    def __init__(self,lod):
        super().__init__(lod)
        self.swatches=[]

    def face(self,indices,uv,material,label,smooth=True):
        # One slot. Give each closed shell a longitudinal seam.
        for i in range(1,len(indices)-1):
            t=(0,i,i+1)
            self.faces.append((tuple(indices[j] for j in t),tuple(uv[j] for j in t),smooth))
            self.triangles[label]+=1
            self.swatches.append(material)

    def ribbon(self,label,path,width,mat="tie",thick=5,side=(1,0,0)):
        self.tape(label,path,width,thick,mat,side,n=8 if not self.level and width>10 else 4)

    def cord(self,path,mat="welt",d=4):
        if not self.level:
            self.rail("piping",path,d,mat,5)

    def cinch(self,label,start,along,centre,width,mat,buckle_at=None):
        """Fit a taut tape around the full width of the filled bag.

        Intersect each edge with the strip. For each direction take a support
        line of this cross section. Adjacent lines meet just outside the bag,
        so even between rows a diagonal crease cannot swallow the strap.
        """
        across=2-along
        points=[]
        for tri,_,_ in self.faces[start:]:
            for i,j in zip(tri,tri[1:]+tri[:1]):
                a,b=self.points[i],self.points[j]
                if abs(a[along]-centre)<=width/2:
                    points.append((a[across],a[1]))
                for limit in (centre-width/2,centre+width/2):
                    if min(a[along],b[along])<limit<max(a[along],b[along]):
                        t=(limit-a[along])/(b[along]-a[along])
                        points.append(tuple(a[d]+t*(b[d]-a[d]) for d in (across,1)))
        count=(24,14,9)[self.level]
        support=[]
        for i in range(count):
            angle=(i+.5)*2*pi/count
            u,v=sin(angle),-cos(angle)
            support.append((u,v,2.+max(u*x+v*y for x,y in points)))
        loop=[]
        for (a,b,c),(p,q,r) in zip(support[-1:]+support[:-1],support):
            det=a*q-p*b
            x,y=(c*q-r*b)/det,(a*r-p*c)/det
            loop.append((centre,y,x) if not along else (x,y,centre))
        side=(1,0,0) if not along else (0,0,1)
        self.ribbon(label,[*loop,*loop[:2]],width,mat,6,side)
        if buckle_at is not None and not self.level:
            def front(h):
                return min((c-h*a)/b for a,b,c in support if b>.001)
            def tip(d,x,y):
                h=buckle_at+d
                return (centre+x,front(h)+y,h)
            self.buckle(*tip(0,0,3),width)
            self.ribbon("free end",[tip(0,0,6),tip(-18,0,10),tip(-38,4,8),
                                   tip(-51,7,10)],width-3,"canvas",4)

    def buckle(self,x,y,z,width):
        if self.level:
            return
        w=width/2+4
        for dz in (-9,1,9):
            self.ribbon("slider",[(x,y,z+dz-2),(x,y+1,z+dz+2)],width+11,"metal",6)
        for s in (-1,1):
            self.ribbon("slider",[(x+s*w,y,z-10),(x+s*w,y,z+10)],5,"metal",6)


def blanket(m):
    """Thick rolled wool, spiral edges, two indented straps and unequal free ends."""
    detail=m.level
    xc,yc,zc=-3,241,1453
    def centre(x):
        return (x+xc,yc+6*sin(x*.013),zc-.048*x-.00022*x*x)
    def radius(x):
        return 61.-9.*exp(-((abs(x)-86)/14)**2)-.29*max(0,abs(x)-154)+2*sin(.11*x)
    xs=[-193,-189,-180,-169,-152,-127,-111,-99,-92,-85,-78,-69,-57,-40,-20,0,23,41,61,74,82,89,95,107,124,148,165,180,190,194]
    if detail:
        xs=[-192,-168,-103,-86,-62,0,62,86,103,168,192] if detail==1 else [-184,-120,0,120,184]
    def squash(u,v,x,a,b,j):
        ridge=1.8*cos(x*.091+a*5)+2.1*sin(a*12+b*3+x*.03)+.83*cos(b*24+x*.11)
        return add(centre(x),(1.5*sin(a*4+b*7),u+ridge*a,(v+ridge*b)*.94))
    m.pillow("roll",[(x,0,0,radius(x),radius(x)) for x in xs],"oat",(24,12,7)[detail],squash,.93)
    for side in (-1,1):
        x=side*86
        r=radius(x)+2.
        steps=(18,10,5)[detail]
        path=[add(centre(x),(0,-r*cos(a*pi/steps),.955*r*sin(a*pi/steps))) for a in range(steps+1)]
        tail=add(centre(x),(3,44,-112+side*9))
        m.ribbon("compression",[add(centre(x),(0,-41,-71)),*path,add(centre(x),(1,55,-46)),tail],24,"liner",7)
        m.buckle(*add(centre(x),(0,55,-18)),24)
        if not detail:
            m.ribbon("loose end",[add(centre(x),p) for p in [(0,56,-18),(0,63,-37),(6,60,-68),(13,58,-73+side*9)]],19,"tie",3)
            ring=[]
            for j in range(67):
                t=j*.227
                r=7.+2.65*t
                ring.append(add(centre(193*side),(side*(2+1.8*sin(t*4)),r*cos(t),.94*r*sin(t))))
            m.cord(ring,"drill",5)
    m.cord([add(centre(x),(0,radius(x)*.81,radius(x)*.49)) for x in xs],"fray",4.5)


def drybag(m):
    """A lopsided roll-top bag tied to the face of the ADC pack."""
    lod=m.level
    def wilt(x,y,z,a,b,j):
        pinch=exp(-((z-1305)/30)**2)+.68*exp(-((z-1147)/42)**2)
        crease=6.*sin(a*9+b*3-z*.019)+3.4*cos(19*b+13*a+.057*z)+1.5*sin(34*b+z*.083)
        t=crease*(.4+pinch)
        return x+a*t,y+b*t-6.*b*exp(-((x-58)/19)**2),z+sin(a*7+b*4)*4+.117*x
    p=[(1126,41,316,54,23),(1135,40,318,73,39),(1149,38,321,80,48),
       (1172,36,320,79,55),(1205,39,322,83,55),(1231,43,320,81,58),
       (1269,40,314,85,54),(1287,35,309,82,48),(1306,33,303,76,44),
       (1323,29,301,81,47),(1351,24,290,86,44),(1377,19,291,84,31),(1394,17,287,78,16)]
    rows=(range(len(p)),[0,2,4,6,8,10,12],[0,3,6,12])[lod]
    m.pillow("sack",[p[k] for k in rows],"slate",(28,13,7)[lod],wilt,.78)
    m.ribbon("top turn",[(-71,285,1378),(-53,288,1388),(8,295,1399),(85,282,1408),(100,278,1396)],
             27,"reed",18,(0,0,1))
    m.cinch("girth",0,2,1252,24,"drill")
    m.cinch("stay",0,0,58,20,"tie",1324)
    m.cord([(-31,336,1150),(-40,339,1193),(-47,337,1241),(-47,330,1281),(-52,318,1317),(-61,304,1377)],"reed",5)


def wrap(m):
    """A folded groundsheet. Three heavy canvas turns under the ties."""
    lod=m.level
    def crease(x,y,z,a,b,j):
        w=4*sin(x*.071-b*3)+2.3*cos(y*.132+a*.85+z*.019)
        return x+2*w*a,y+1.42*w*b,z+1.1*w-.045*x
    for i in range(3 if not lod else 1):
        w=201.-i*9
        z=1286+i*28
        q=35 if not lod else 90
        m.pillow("folds",[(z,-7+i*5,244,w*.91,54),(z+7,-3+i*7,250,w,72),
                          (z+q-8,1,252,w-2,75),(z+q,2+i*4,248,w*.92,62)],
                 ("drill","canvas","reed")[i],(24,14,8)[lod],crease,.43)
    for s in (-1,1):
        x=104*s
        path=[(x,y,z-.045*x) for y,z in [(199,1240),(182,1305),(175,1359),(198,1384),
                       (254,1389),(314,1382),(328,1369),(330,1320),(328,1274),(301,1223)]]
        m.ribbon("keeper",path,27,"welt",7)
        m.buckle(x,331,1326-.045*x,27)
        if not lod:
            m.ribbon("strap end",[(x,332,1326-.045*x),(x,344,1298),(x+s*2,338,1258),(x+6*s,345,1235+13*s)],20,"tie",4)
    for sign in (-1,1):
        m.cord([(sign*(180+6*sin(j*.45)),215+j*9,1367-sign*8+4*cos(j*.7)) for j in range(11)],"fray",4)


def pannier(m):
    """Two unequal canvas bags with storm flaps, laces and cinched corners."""
    lod=m.level
    for s in (-1,1):
        x=s*71-11
        z=1110+18*s
        h=194-21*s
        start=len(m.faces)
        def bulge(px,py,pz,a,b,i):
            q=1.9*cos(a*16+py*.05)+2.9*sin(6*a+pz*.042)+sin(14*b+pz*.076)
            pinch=exp(-((px-x+3)/16)**2)
            fold=2.5*cos(a*14-pz*.09)+1.8*sin(a*21+pz*.14)
            return px+a*(q+.45*fold),py+(q+fold-6*pinch)*b,pz+.045*(px-x)+1.1*q
        rings=[(z,x,338,47,28),(z+6,x,345,60,46),(z+24,x,351,67,52),
               (z+.46*h,x,354,64,52),(z+.78*h,x,352,63,49),(z+h,x-4,348,56,42)]
        m.pillow("bellows",rings if lod<2 else rings[::2]+rings[-1:],"reed" if s==1 else "drill",
                 (26,10,6)[lod],bulge,.55)
        m.pillow("storm flap",[(z+.58*h,x,393,55,13),(z+.65*h,x,388,66,24),
                    (z+.9*h,x-3,360,68,53),(z+h+9,x-6,345,61,52),(z+h+18,x-8,344,51,39)],
                    "canvas" if s==1 else "reed",(25,9,5)[lod],bulge,.49)
        m.cinch("stay",start,0,x-3,22,"tie",z+.62*h)
        m.cord([(x+i,408-.002*i*i,z+.63*h+.0018*i*i) for i in range(-56,57,8)],"liner",4.5)
    m.ribbon("waist",[(-103,309,1151),(-135,340,1143),(-125,375,1142),(0,378,1144),
                     (105,376,1149),(127,351,1151),(106,302,1155)],29,"liner",6,(0,0,1))


def build(kit,lod):
    m=Bundle(lod)
    dict(bedroll=blanket,drybag=drybag,wrap=wrap,pannier=pannier)[kit](m)
    return m
