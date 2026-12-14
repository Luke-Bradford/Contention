"""The two-storey house by the saloon. Survey coordinates in metres, Z up."""
from math import cos,sin,pi
from home_mesh import Mesh,add,mul,dot,sub
from home_plan import feature,Opening
from car_plot_survey import SITE

BASE=(526,468)
IVORY=(.87,.815,.687)
SAGE=(.159,.254,.238)
WALNUT=(.156,.079,.041)
WINE=(.289,.057,.036)
ZINC=(.348,.354,.328)
STEEL=(.073,.076,.069)
STONE=(.552,.50,.426)
PEACH=(.785,.443,.325)
CLAY=(.365,.139,.068)
# texture repeat in metres, surface roughness and metal fraction
LAYERS={
    "Lime":("Plaster007",2.713,.85,0),
    "Mineral":("Concrete042A",1.443,.83,0),
    "Oak":("Wood099",1.638,.72,0),
    "Enamel":("Wood098",1.387,.51,0),
    "Zinc":("Metal064",1.737,.57,.52),
    "Clay":("Concrete034",1.557,.78,0),
    "Glass":(None,1.,.145,0),
    "Brick":("Bricks105",1.267,.89,0),
}


class House(Mesh):
    key=SITE

    def __init__(self,doc):
        super().__init__(self)
        self.doc=doc
        self.shift=sub(doc["centroid"],BASE)
        self.rows=doc["walls"]
        self.panes={}
        self.index=None
        self.plot=feature("dressing.json","buildings",SITE)
        self.feature=feature("map.json","features",SITE)
        if (doc["address"]!="greybox_01/"+SITE or len(self.rows)!=8 or
            self.feature["polygon"]!=[[526,468],[538,468],[538,470],[546,470],[546,476],[526,476]] or
            [(p["eaves_m"],p["ridge_m"],p["roof"]) for p in self.plot["parts"]]!=[(6,9,"gable"),(3,6,"gable")]):
            raise ValueError("Check the two surveyed volumes")
        self.check_entries()

    def begin(self,index,tag):
        self.index=index
        self.section(f"{index}/{tag}","SENW"[index%4] if index is not None else None)

    def p(self,u,z,d):
        w=self.rows[self.index]
        xy=add(add(self.shift,w["origin"]),add(mul(w["axis"],u),mul(w["normal"],d)))
        return (*xy,z)

    def face(self,ids,mat,tint):
        super().face(ids,mat,tint)
        f=self.faces[-1]
        self.faces[-1]=(*f[:3],self.index,self.window)

    def weather(self,pt,i):
        if i is None:
            return (.92,.993)
        w=self.rows[i]
        u=dot(sub(sub(pt[:2],self.shift),w["origin"]),w["axis"])/w["span"]
        v=pt[2]/w["height"]
        a,b=w["uv"]
        return (a[0]+(b[0]-a[0])*min(1,max(0,u)),2*(b[1]-(b[1]-a[1])*min(1,max(0,v))))

    def check_entries(self):
        for i,w in enumerate(self.rows):
            if i!=w["index"]:
                raise ValueError("Chart order")
            self.begin(i,"check")
            expected=("S","E","N","W")[i%4]
            if (self.wall!=expected or self.p(0,0,1)[:2]==self.p(0,0,0)[:2]):
                raise ValueError("Orientation")
        for ent in self.plot["entrances"]:
            idx="SENW".index(ent["side"])
            self.begin(idx,"check")
            axis=int(self.wall in "EW")
            centre=ent["cell"][axis]*2+1-BASE[axis]
            kind="door" if ent["kind"]=="door" else "window"
            if sum(o["sill"]<1.2 and o["kind"]==kind and abs(self.p(o["x"],0,0)[axis]-centre)<.001
                   for o in self.rows[idx]["windows"])!=1:
                raise ValueError("Opening moved "+str(ent))


def openings(w):
    return [Opening(o["kind"],o["x"],o["width"],o["sill"],o["head"]) for o in w["windows"]]


def shell(m,i):
    w=m.rows[i]
    m.begin(i,"render")
    span=w["span"]
    side=i%4 in (0,2)
    small=i>=4
    thick=.26 if small else .362
    left=(0 if i==4 else thick) if side else 0.
    right=span-((0 if i==6 else thick) if side else 0.)
    if i==7:
        return
    # Gables lap both returns. The wing butts against the east party wall.
    rects=[o.rect() for o in openings(w)]
    top=lambda u:w["top"][0][1] if side else w["top"][0][1]+2.812*(1-abs(2*u/span-1))
    stops={left,right,span*.5}
    for l,r,_,_ in rects:
        if l<left or r>right:
            raise ValueError("Corner overlap")
        stops.update((l,r))
    colour=(.536,.472,.363) if small else mul(PEACH,(.948,.924,1.,1.)[i])
    for a,b in zip(sorted(stops),sorted(stops)[1:]):
        holes=sorted((z,t) for l,r,z,t in rects if l<(a+b)*.5<r)
        bottom=-.14
        for z,t in holes+[(None,0)]:
            u,v=(top(a),top(b)) if z is None else (z,z)
            if min(u,v)<=bottom:
                raise ValueError("Header above roof")
            m.wall_prism([(a,bottom),(b,bottom),(b,v),(a,u)],-thick,0,"Lime",colour)
            bottom=t
    m.begin(i,"plinth")
    gaps=[(0,span)]
    for o in openings(w):
        if o.kind=="door":
            l,r,_,_=o.rect()
            gaps=[(0,l),(r,span)]
    for l,r in gaps:
        for z,h,d in ((.253,.636,.046),(.585,.052,.074)):
            m.board((l+r)*.5,z,d*.46,r-l,h,d,"Mineral",(.327,.277,.219) if small else (.327,.292,.26))
    if not small:
        for z,h,d in ((3.03,.098,.04),(3.103,.033,.067),(5.65,.172,.061),(5.762,.059,.093)):
            m.board(span/2,z,d*.41,span,h,d,"Lime",IVORY)
        for x in (.116,span-.116):
            if i==1 and x>6:
                continue
            m.board(x,3.082,.009,.228,5.012,.026,"Lime",IVORY)


def reveal(m,i,o,k):
    l,r,b,t=o.rect()
    mid=o.mid
    h=t-b
    w=r-l
    z=(b+t)/2
    door=o.kind=="door"
    rng=m.roll(f"opening/{i}/{mid:.4f}/{b:.4f}")
    attic=o.kind=="attic"
    old=i>=4 or attic or (i==0 and b<2)
    colour=mul((SAGE if not old else WALNUT) if door else
               ((.311,.21,.129) if old else rng.choice((IVORY,IVORY,(.654,.649,.562)))),rng.uniform(.86,.99))
    m.begin(i,"casing/"+str(k))
    if i<4:
        for s in (-1,1):
            m.board(mid+s*(w/2+.049),z+.006,.018,.101,h+.063,.045,"Lime",IVORY)
        m.board(mid,t+.054,.02,w+.20,.109,.049,"Lime",IVORY)
        if not attic and i in (2,3):
            m.board(mid,t+.138,.046,w+.29,.06,.099,"Mineral",(.721,.677,.582))
    # Interior reveal liner returns into the wall independently of the wall weathering.
    for s in (-1,1):
        m.board(mid+s*(w/2-.009),z,-.117,.023,h,.236,"Lime",(.647,.568,.45))
    m.board(mid,t-.009,-.117,w,.021,.236,"Lime",IVORY)
    if not door:
        m.board(mid,b-.021,-.055,w+.171,.09,.372,"Mineral",STONE)
        m.board(mid,b+.022,-.038,w+.202,.023,.39,"Zinc",ZINC)
        m.board(mid,b+.006,.154,w+.202,.034,.01,"Zinc",(.243,.221,.185))
    m.begin(i,"joinery/"+str(k))
    for s in (-1,1):
        m.board(mid+s*(w*.5-.041),z,-.193,.082,h,.103,"Enamel",colour)
        m.board(mid,z+s*(h*.5-.04),-.193,w-.15,.081,.103,"Enamel",colour)
    if door:
        m.board(mid,z,-.206,w-.121,h-.124,.069,"Enamel",colour)
        for a in (-1,1):
            for j,p in enumerate((.45,1.05,1.585)):
                m.board(mid+.195*a,b+p,-.158,.318,.486 if j<2 else .357,.037,"Enamel",mul(colour,1.23))
                m.board(mid+.195*a,b+p,-.135,.269,.426 if j<2 else .302,.018,"Enamel",mul(colour,.79))
        m.board(mid,b+.189,-.117,w-.155,.116,.018,"Zinc",ZINC)
        m.board(mid+.353,b+.947,-.114,.058,.204,.032,"Zinc",ZINC)
        m.tube(m.p(mid+.333,b+.974,-.081),m.p(mid+.203,b+.974,-.081),.017,"Zinc",STEEL)
        m.board(mid,.249,.188,w+.42,.177,.88,"Mineral",STONE)
        m.board(mid,.337,.218,w+.48,.044,.895,"Mineral",(.408,.389,.349))
        m.board(mid,.206,.793,w+.52,.108,.314,"Mineral",(.298,.276,.241))
        if i==3:
            m.board(mid,.369,.355,.752,.025,.413,"Oak",(.121,.086,.051))
        return
    # Physical panes have independent reflection angles. Identical room IDs hold
    # the curtain pattern continuous behind the meeting rail and transom.
    number=i*16+k+1
    split=not attic
    cross=not attic and (old or b<2 or (i==3 and mid<6.))
    rough=rng.uniform(.096,.193)
    seed=rng.random()
    m.panes[number]=dict(wall=i,x=mid,width=w,sill=b,head=t,seed=seed,rough=rough,lights=(2 if split else 1)+int(cross))
    high=t-(.347 if cross else .056)
    if cross:
        m.board(mid,high,-.181,w-.102,.069,.111,"Enamel",colour)
    if split:
        m.board(mid,(b+high)*.5,-.179,.076,high-b-.037,.112,"Enamel",colour)
    for s in (-1,1):
        m.board(mid+s*(w*.5-.096),z,-.205,.045,h-.142,.058,"Enamel",mul(colour,.79))
    regions=[(l+.09,r-.09,b+.06,high+.011)] if not split else [
             (l+.09,mid-.012,b+.06,high+.011),(mid+.012,r-.09,b+.06,high+.011)]
    if cross:
        regions.append((l+.09,r-.09,high+.009,t-.054))
    m.begin(i,"glass/"+str(number))
    for a,c,u,v in regions:
        j=len(m.points)
        slope=rng.uniform(-.005,.005)
        m.points.extend(m.p(x,y,-.223+(y-u)*slope) for x,y in ((a,u),(c,u),(c,v),(a,v)))
        m.window=number
        m.face(range(j,j+4),"Glass",(.022,.031,.037))
        m.window=0
    m.board(mid,z,-.55,w+.05,h+.04,.053,"Oak",(.043,.044,.041))
    if not attic and ((i==3 and b<2) or (i==2 and b>3 and mid>7)):
        planter(m,i,o,k,rng)
    if (i==3 and 3<mid<5 and b>3) or (i==2 and 3<mid<5 and b>3) or (i==0 and 6<mid<9 and b<2):
        shutters(m,i,o,k)


def shutters(m,i,o,k):
    """Side-hung slatted timber. One leaf has swung off its wall catch."""
    from math import radians
    m.begin(i,"shutters/"+str(k))
    rng=m.roll(m.tag)
    h=o.head-o.sill
    z=o.sill+.5*h
    for sign in (-1,1):
        size=.485*o.width
        hinge=o.mid+sign*(.5*o.width+.032)
        theta=radians(38 if sign==1 and i==2 else rng.uniform(3,8))
        tint=mul(SAGE,rng.uniform(.789,1.095))
        def at(u,a,d=0):
            return m.p(hinge+sign*(u*cos(theta)-d*sin(theta)),a,.112+u*sin(theta)+d*cos(theta))
        def slat(l,r,y,b,d,c,mat="Enamel",tilt=0.):
            m.prism([at(u,y+b*v*.5,-d*.5+v*tilt) for u,v in ((l,-1),(r,-1),(r,1),(l,1))],
                    sub(at(0,0,d),at(0,0)),mat,c)
        for s in (-1,1):
            a=z+s*(h/2-.143)
            m.tube(at(.001,a-.067,.009),at(.001,a+.067,.009),.017,"Zinc",STEEL,8)
            m.board(hinge,a,.065,.044,.048,.14,"Zinc",STEEL)
            slat(.056,size-.056,z+s*(h/2-.041),.082,.051,tint)
        for l in (0,size-.056):
            slat(l,l+.056,z,h,.055,tint)
        n=16
        dz=(h-.164)/n
        for j in range(n):
            col=mul(tint,rng.uniform(.705,1.069))
            if i==3 and sign<0 and j==4:
                col=(.364,.248,.156)
            slat(.054,size-.054,o.sill+.082+(j+.5)*dz,.907*dz,.017,col,tilt=-.018)


def planter(m,i,o,k,rng):
    m.begin(i,"box/"+str(k))
    mid=o.mid
    h=o.sill+.127
    for s in (-1,1):
        m.board(mid+s*.274,h-.09,.109,.025,.025,.244,"Zinc",STEEL)
        m.board(mid+s*.274,h-.156,.041,.025,.172,.027,"Zinc",STEEL)
    m.board(mid,h,.104,.804,.159,.173,"Oak",WINE)
    m.board(mid,h+.071,.104,.832,.041,.195,"Oak",(.474,.169,.071))
    m.board(mid,h+.095,.104,.78,.012,.144,"Oak",(.047,.034,.021))
    for _ in range(rng.randint(12,20)):
        x=mid+rng.uniform(-.363,.363)
        u=h+.093
        a=m.p(x,u,.103)
        b=m.p(x+rng.uniform(-.062,.062),u+rng.uniform(.073,.252),rng.uniform(.037,.203))
        m.tube(a,b,.0034,"Oak",(.305,.166,.064),4)
        j=len(m.points)
        m.points.extend((b,add(b,(.049,.017,-.012)),add(b,(.076,.012,-.068)),add(b,(.041,0,-.037))))
        m.face(range(j,j+4),"Oak",rng.choice(((.175,.126,.047),(.125,.129,.061),(.304,.16,.046))))


def masonry(doc):
    m=House(doc)
    for i,w in enumerate(m.rows):
        shell(m,i)
        for k,o in enumerate(openings(w)):
            reveal(m,i,o,k)
    return m
