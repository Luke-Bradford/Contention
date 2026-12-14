"""Original cab trim for the existing project transport. All coordinates in metres."""
import math
import numpy as np

# Painted and upholstered fittings, linear reflectance and microsurface roughness.
PAINT={
    "rubber":(.018,.020,.017,.76), "reveal":(.031,.032,.026,.81),
    "seal":(.027,.024,.020,.58), "black":(.041,.044,.041,.57),
    "fabric":(.085,.082,.058,.89), "piping":(.125,.119,.087,.79),
    "aluminium":(.28,.284,.245,.39), "grey":(.162,.158,.129,.59),
    "iron":(.079,.072,.06,.48), "canvas":(.146,.136,.079,.82),
    "dust":(.177,.156,.107,.71), "olive":(.121,.113,.066,.65),
    "lamp":(.61,.55,.396,.15), "amber":(.55,.146,.016,.28),
    "mirror":(.258,.31,.317,.11), "glass":(.084,.128,.141,.109),
}


def unit(v):
    return v/np.linalg.norm(v)


def aperture(pts):
    """Separate the glazing and its painted bottom stripe from the original outer returns."""
    lo,hi=np.min(pts,axis=0),np.max(pts,axis=0)
    x,y,z=(lo+hi)*.5
    height=hi[2]-lo[2]
    if lo[2]<1.70 or hi[2]>2.14 or max((hi-lo)[:2])<.53:
        return
    if hi[0]<-2.17 and lo[0]>-2.248:
        name="tail"+str(int(y>0))
    elif lo[0]>.537 and hi[0]<.753:
        name="front"+str(int(y>0))
    elif min(abs(lo[1]),abs(hi[1]))>.91 and max(abs(lo[1]),abs(hi[1]))<.997 and hi[0]<.51:
        name=("passenger" if x<-.9 else "driver")+str(int(y>0))
    else:
        return
    if height>.23:
        return name,True
    if .018<height<.047 and hi[2]<1.85:
        return name,False


def order(corners):
    if len(corners)!=4:
        raise ValueError("Expected four glass corners")
    q=np.asarray(sorted(corners,key=lambda p:p[2]))
    right=unit(np.cross((0,0,1),q.mean(axis=0)-[-.72,0,0]))
    a,b=sorted(q[:2],key=lambda p:p@right)
    d,c=sorted(q[2:],key=lambda p:p@right)
    return np.array([a,b,c,d])


def spread(q,w,h):
    v=q.mean(axis=0)
    return np.array([p+(p-v)*(2*w/np.linalg.norm(q[0]-q[1]),2*w/np.linalg.norm(q[0]-q[1]),
                               2*h/(q[3,2]-q[0,2])) for p in q])


class Fittings:
    def __init__(self,lod):
        self.lod=lod
        self.faces=[]

    def face(self,finish,points,normal=None):
        q=np.array(points,dtype=float)
        n=np.cross(q[1]-q[0],q[2]-q[0])
        if not np.isfinite(q).all() or np.linalg.norm(n)<1e-8:
            raise ValueError((finish,q))
        if normal is not None and n@normal<0:
            q=q[::-1]
        self.faces.append((finish,q))

    def band(self,mat,outer,inner,normal=None):
        for i in range(len(outer)):
            self.face(mat,[outer[i-1],outer[i],inner[i],inner[i-1]],normal)

    def solid(self,mat,lower,upper):
        a,b=np.asarray(lower),np.asarray(upper)
        d=b.mean(axis=0)-a.mean(axis=0)
        self.face(mat,a,-d)
        self.face(mat,b,d)
        for i in range(len(a)):
            self.face(mat,[a[i-1],a[i],b[i],b[i-1]],(a[i]+a[i-1])*.5-a.mean(axis=0))

    def rod(self,mat,a,b,r,n=6):
        d=unit(np.subtract(b,a))
        u=unit(np.cross(d,(0,0,1) if abs(d[2])<.88 else (0,1,0)))
        v=np.cross(d,u)
        ring=np.array([r*(u*math.cos(t)+v*math.sin(t)) for t in np.arange(n)*math.tau/n])
        self.solid(mat,a+ring,b+ring)

    def box(self,mat,centre,size,chamfer=0,axis=0):
        a,b,c=np.roll(size,-axis)*.5
        k=chamfer
        if min(a,b,c)<=0 or k>=min(b,c):
            raise ValueError(size)
        shape=[(-b,-c),(b,-c),(b,c),(-b,c)] if not k else [
            (-b+k,-c),(b-k,-c),(b,-c+k),(b,c-k),(b-k,c),(-b+k,c),(-b,c-k),(-b,-c+k)]
        self.solid(mat,*[centre+np.roll(np.array([(x,y,z) for y,z in shape]),axis,axis=1) for x in (-a,a)])

    def window(self,name,q):
        # Build an overlapping bead across the old slit. Every ring follows the
        # actual plane, including the rake on both halves of the windscreen.
        n=unit(np.cross(q[1]-q[0],q[3]-q[0]))
        def rim(w,h,depth):
            d=spread(q,w,h)-q
            return q+d-n*(d@n)[:,None]+n*depth
        self.face("glass",rim(.005,.005,0),n)
        self.band("rubber",rim(.023,.018,.019),rim(-.014,-.013,.018),n)
        self.band("black",rim(-.014,-.013,.018),rim(-.018,-.017,-.007))
        self.band("reveal",rim(-.022,-.022,-.062),rim(.16,.106,-.061),-n)
        self.band("reveal",rim(-.018,-.017,-.007),rim(-.022,-.022,-.062))
        if self.lod<2:
            self.band("iron",rim(.042,.04,.038),rim(.021,.019,.034),n)
            self.band("rubber",rim(.021,.019,.034),rim(.019,.017,.016))
            self.band("black",rim(.044,.042,.025),rim(.042,.04,.038))
        if self.lod==0:
            self.band("grey",rim(.027,.025,.035),rim(.023,.021,.035),n)
            self.band("seal",rim(.016,.012,.021),rim(.009,.005,.022),n)
            outer=rim(.032,.03,.037)
            for i in range(4):
                for f in ((.06,.5,.94) if i%2 else (.2,.8)):
                    p=outer[i-1]*(1-f)+outer[i]*f
                    self.rod("grey",p-.002*n,p+.005*n,.0067)
        if name.startswith("front") and self.lod<2:
            s=1 if name=="front1" else -1
            p=np.array([.646,s*.50,1.99])
            a=p+[.039,-s*.253,-.072]
            b=p+[-.033,s*.219,.058]
            self.rod("seal",a,b,.010)
            self.rod("iron",a+n*.009,b+n*.009,.005)
            self.rod("black",p,p+n*.022,.021)


def cabin(m):
    b=m.box
    # Upholstered backs, seam piping, seat stays and shadows inside the door liners.
    for s in (-1,1):
        for x in (-.28,-1.32):
            centre=x-.305,s*.528,1.887
            if m.lod<2:
                b("fabric",centre,(.151,.327,.237),.039)
                if m.lod==0:
                    for t in (-1,1):
                        b("piping",(x-.306+t*.053,s*.528,1.887),(.008,.333,.242),.042)
                        m.rod("grey",(x-.299,s*.528+t*.088,1.73),(x-.299,s*.528+t*.088,1.82),.009)
                    b("canvas",(x-.216,s*.528,1.878),(.043,.278,.158),.028)
            else:
                b("fabric",centre,(.156,.327,.237))
        # Seal the three vertical door gaps. The strips sit just behind the outer panels.
        b("rubber",(-.912,s*.972,1.389),(.148,.076,.613))
        b("reveal",(-.794,s*.927,1.405),(3.117,.067,.636))
        b("black",(-.816,s*.941,1.682),(3.101,.109,.097))
        for lo,hi,w in ((-.913,-.907,.142),(-2.303,-2.102,.159),(.743,.398,.106)):
            l=np.array([(lo+t*w/2,s*y,1.627) for t,y in ((-1,.913),(1,.913),(1,1.019),(-1,1.019))])
            m.solid("reveal",l,l+[hi-lo,-s*.127,.622])
        b("reveal",(-.83,s*.819,2.189),(2.59,.15,.11))
        b("rubber",(-.921,s*.844,1.953),(.208,.122,.504))
        if m.lod<2:
            b("black",(.442,s*.454,2.147),(.107,.586,.073),.031)
            b("reveal",(.570,s*.456,1.57),(.306,.882,.153),.042,1)
            b("rubber",(-.258,s*.758,1.698),(.133,.282,.036))
    b("fabric",(-.851,0,2.197),(2.575,1.74,.076))
    b("black",(.411,0,2.19),(.121,1.657,.089))
    b("black",(.416,0,2.09),(.049,.264,.083),.014)
    b("rubber",(.422,0,2.172),(.044,.027,.155))
    b("black",(-2.202,0,1.516),(.124,1.84,.502))
    b("black",(-2.135,0,1.947),(.07,.169,.584))
    b("reveal",(.605,0,1.631),(.246,1.793,.115))
    b("black",(.526,0,1.685),(.118,1.771,.021))
    if m.lod<2:
        b("fabric",(.392,0,1.51),(.249,.308,.31),.047)
        for k in (-1,1):
            m.rod("black",(.486,-.53,1.69),(.519,-.53+k*.142,1.693),.018)
        b("black",(.49,-.53,1.69),(.069,.106,.074),.013)


def doors(m):
    for s in (-1,1):
        b=m.box
        # Large mirrors have a dipped lower pane and a folded lip.
        b("black",(.752,s*1.179,1.986),(.098,.198,.252),.033)
        if m.lod==2:
            # The original far mesh omitted its mirrors and their arms together.
            m.rod("rubber",(.754,s*1.176,1.918),(.647,s*.966,1.756),.032,5)
        if m.lod<2:
            b("mirror",(.699,s*1.181,2.013),(.016,.173,.158),.023)
            b("mirror",(.701,s*1.181,1.903),(.015,.164,.056),.018)
            b("iron",(.798,s*1.179,1.976),(.024,.172,.203),.024)
            b("iron",(.64,s*1.044,1.801),(.101,.076,.092),.014,1)
            m.rod("iron",(.698,s*1.156,1.884),(.762,s*1.181,1.953),.027)
            m.rod("rubber",(.741,s*1.20,1.91),(.703,s*.973,1.751),.016)
        # Continuous tread plate behind the doors with raised ribs and a worn edge.
        b("iron",(-.003,s*1.183,.874),(2.179,.036,.076))
        b("rubber",(-.002,s*1.121,.907),(2.135,.143,.017))
        if m.lod==0:
            for i in range(32):
                x=-1.026+i*.067
                m.face("grey",[(x+u,s*(1.121+v),.917) for u,v in
                               ((-.021,-.046),(.005,-.046),(.028,.046),(.002,.046))],(0,0,1))
        for x,x1 in ((-2.372,-.925),(-.902,.763)):
            if m.lod<2:
                b("seal",((x+x1)*.5,s*1.048,1.67),(x1-x-.068,.026,.037))
                b("iron",((x+x1)*.5,s*1.061,1.678),(x1-x-.072,.012,.012))
                for i in (-1,1):
                    m.rod("iron",(x+.214+i*.072,s*1.061,1.555),(x+.214+i*.072,s*1.124,1.555),.014)
                m.rod("grey",(x+.139,s*1.124,1.555),(x+.291,s*1.124,1.555),.015)
                m.rod("rubber",(x+.154,s*1.124,1.555),(x+.252,s*1.124,1.555),.016)
                if m.lod==0:
                    for z in (1.259,1.538):
                        for dz in (-.021,.021):
                            m.rod("grey",(x1-.089,s*1.039,z+dz),(x1-.089,s*1.076,z+dz),.009)
                    m.rod("aluminium",(x+.316,s*1.062,1.522),(x+.316,s*1.081,1.522),.016)
        # Reflectors on the front corner and the trailing step.
        b("black",(2.639,s*.919,1.221),(.114,.089,.071),.014)
        b("amber",(2.694,s*.919,1.221),(.026,.077,.059),.012)
        if m.lod<2:
            for x in (-1.03,.996):
                b("dust",(x,s*1.201,.855),(.104,.017,.037))
    b("seal",(2.771,0,.901),(.041,1.213,.043))
    b("reveal",(2.815,0,.779),(.023,.52,.126),.016)
    b("dust",(2.826,0,.785),(.016,.457,.090),.008)
    if m.lod==0:
        for x in (-1,1):
            m.rod("black",(2.827,x*.201,.786),(2.839,x*.201,.786),.011)


def bonnet(m):
    # Follow the crown instead of bridging the angled front panel.
    ground=((.84,1.62),(1.36,1.574),(2.28,1.443),(2.66,1.302))
    def at(x,y,h):
        return np.array((x,y,np.interp(x,*zip(*ground))+h))
    for s in (-1,1):
        def quad(mat,x,xx,a,b,h,j):
            m.face(mat,[at(x,s*a,h),at(xx,s*a,j),at(xx,s*b,j),at(x,s*b,h)],(0,0,1))
        base=[at(x,y*s,h) for x,y,h in ((1.03,.26,.046),(1.378,.26,.023),
                                        (1.378,.682,.023),(1.03,.682,.046))]
        m.solid("seal",np.array(base)-[0,0,.071],base)
        quad("olive",1.061,1.363,.278,.662,.047,.028)
        for i in range((9,6,3)[m.lod]):
            x=1.088+i*.241/(8,5,2)[m.lod]
            h=.047-(x-1.061)*.063
            quad("rubber",x-.011,x+.013,.309,.638,h+.001,h+.002)
            quad("olive",x+.002,x+.016,.31,.636,h+.013,h+.002)
            if m.lod<2:
                quad("iron",x+.001,x+.002,.31,.636,h+.002,h+.013)
        a=[at(x,.698*s,.037 if x<1.36 else .012) for x in (1.012,1.36,2.28,2.545)]
        for p,q in zip(a,a[1:]):
            m.solid("seal",np.array([p,q,q+[0,.012,0],p+[0,.012,0]])-[0,0,.062],
                    [p,q,q+[0,.012,0],p+[0,.012,0]])
        if m.lod<2:
            for x in (1.485,2.28):
                z=at(x,.718,.016)[2]
                m.box("black",(x,.718*s,z),(.093,.061,.041),.01,2)
                m.box("dust",(x,.718*s,z+.023),(.062,.028,.014))
        # The grille has narrow louvres and a return on either side.
        m.box("iron",(2.724,.586*s,1.109),(.078,.036,.339))
    for h in (.947,1.273):
        m.box("black",(2.728,0,h),(.077,1.208,.023))
    if m.lod<2:
        for i in range(10):
            m.box("iron",(2.742,0,.971+i*.03),(.006,1.131,.006))
        m.box("rubber",(2.77,0,1.109),(.016,.031,.302))


def build(panes,lod):
    m=Fittings(lod)
    for name,q in sorted(panes.items()):
        m.window(name,order(q))
    cabin(m)
    doors(m)
    bonnet(m)
    return m.faces
