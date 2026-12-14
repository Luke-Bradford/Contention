"""The corner house next to the barn. All vertices are in metres about the area centroid."""
from math import pi,cos,sin,dist
from home_mesh import Mesh,add,sub,mul,dot
from home_plan import Opening
from linden_survey import SITE,feature
from rose_house import House,openings,IVORY,WALNUT,SAGE,ZINC,STEEL,STONE,LAYERS,planter

FLAX=(.72,.676,.514)
CREAM=(.852,.82,.697)
IRON=(.113,.109,.088)
PALE=(.62,.66,.55)
OXIDE=(.252,.069,.033)


def plan(doc):
    """Retain surveyed entries. The remaining bays are set out to suit these elevations."""
    import copy
    doc=copy.deepcopy(doc)
    def window(x,w,b=.96,t=2.264):
        return dict(kind="window",x=x,width=w,sill=b,head=t)
    def high(x,w):
        return window(x,w,3.812,5.227)
    rows=doc["walls"]
    if doc["address"]!="greybox_01/"+SITE or len(rows)!=9:
        raise ValueError("Recheck the corner lot")
    # Match the preserved holes explicitly before changing the other windows.
    for i in (0,2,3,4):
        if rows[i]["windows"][0]["sill"]!=(1.04 if i in (0,3) else .17):
            raise ValueError("Survey opening order")
        rows[i]["windows"]=rows[i]["windows"][:1]
    rows[0]["windows"] += [window(1.462,1.27),window(4.463,1.28),window(10.646,1.29),
                           high(1.462,1.27),high(4.463,1.28),high(7.69,1.32),high(10.646,1.29)]
    rows[2]["windows"].append(window(.967,.719,4.151,5.16))
    rows[3]["windows"] += [window(1.698,1.522),window(4.685,1.089,1.292),window(10.153,1.581),
                           high(1.698,1.522),window(4.686,1.224,3.241,5.29),high(7.265,1.405),high(10.589,1.263)]
    rows[4]["windows"] += [window(1.251,1.211),window(3.933,1.79),high(1.251,1.211),
                           high(3.933,1.79),window(6.46,.854,4.042,5.21)]
    rows[5]["windows"]=[window(1.395,1.224),window(4.083,.971,1.218,2.12),window(7.144,1.296)]
    rows[6]["windows"]=[window(1.32,1.002),window(3.855,1.012),window(2.693,.684,3.529,4.389)]
    rows[7]["windows"]=[window(1.338,1.22),window(4.194,1.17),window(7.139,1.288)]
    return doc


class Linden(House):
    key=SITE

    def __init__(self,doc):
        Mesh.__init__(self,self)
        self.doc=doc
        self.shift=(0.,0.)
        self.rows=doc["walls"]
        self.panes={}
        self.feature=feature("map.json","features",SITE)
        self.plot=feature("dressing.json","buildings",SITE)
        if [(p["roof"],p["eaves_m"],p["ridge_m"]) for p in self.plot["parts"]]!=[("hip",6,9),("gable",3,6)]:
            raise ValueError("Resurvey roofs")
        for idx,wall in enumerate(self.rows):
            self.begin(idx,"control")
            part=self.plot["parts"][wall["part"]]
            poly=part["polygon"]
            for station,j in ((0,0),(wall["span"],1)):
                at=add(self.p(station,0,0)[:2],doc["centroid"])
                if dist(at,poly[(idx-(5 if idx>=5 else 0)+j)%len(poly)])>.001:
                    raise ValueError("Rotated axis mismatch")
        if len(doc["entries"])!=4 or len(self.plot["entrances"])!=4:
            raise ValueError("Recheck game entries")
        for e in doc["entries"]:
            self.begin(e["wall_chart"],"entry")
            o=openings(self.rows[self.index])[0]
            centre=add(self.p(o.mid,0,0)[:2],doc["centroid"])
            if (not any(all(v[k]==e[k] for k in ("cell","side","kind")) for v in self.plot["entrances"])
                or ((o.kind=="door")!=(e["kind"]=="door"))
                or abs(o.width-e["aperture_width_m"])>.001 or dist(centre,e["opening_center_map_m"])>.001):
                raise ValueError("Preserve actual installed entrance, including the corner adjustment")

    def begin(self,i,label):
        self.index=i
        self.section(f"{i}/{label}","SEENWSENW"[i] if i is not None else None)

    def board(self,u,z,d,w,h,t,mat,tint):
        self.wall_prism([(u-w/2,z-h/2),(u+w/2,z-h/2),(u+w/2,z+h/2),(u-w/2,z+h/2)],d-t/2,d+t/2,mat,tint)

    def wall_prism(self,loop,start,end,mat,tint):
        # Both sides must follow this wall's own normal. A cardinal extrusion
        # leaves the balcony returns floating beside the corner posts.
        normal=(*self.rows[self.index]["normal"],0.)
        self.prism([self.p(x,z,start) for x,z in loop],mul(normal,end-start),mat,tint)


def envelope(m,i):
    row=m.rows[i]
    span=row["span"]
    wing=i>=5
    thick=.25 if wing else .38
    m.begin(i,"render")
    holes=sorted(o.rect() for o in openings(row))
    # Stop the long walls behind the jambs of both near-corner doors.
    l=.374 if i==0 else (.398 if i==3 else 0)
    r=span
    base=(.565,.536,.433) if wing else FLAX
    if i==8:
        return
    stops={l,r}
    if i==6:
        stops.add(span/2)
    for a,b,z,t in holes:
        if a<l or b>r:
            raise ValueError("Opening crosses corner")
        stops.update((a,b))
    def top(x):
        # The wood bed crosses the wall face below the finished tile crest.
        return 2.804+2.812*(1-abs(2*x/span-1)) if i==6 else (2.797 if wing else 5.792)
    ordered=sorted(stops)
    for a,b in zip(ordered,ordered[1:]):
        bottom=-.12
        for z,t in sorted((z,t) for u,v,z,t in holes if u<(a+b)/2<v)+[(None,0)]:
            u,v=(top(a),top(b)) if z is None else (z,z)
            if min(u,v)<=bottom:
                raise ValueError("Invalid wall strip")
            m.wall_prism([(a,bottom),(b,bottom),(b,v),(a,u)],-thick,0,"Lime",base)
            bottom=t
    if i==1:
        return
    m.begin(i,"foot")
    end=min([a for a,b,z,t in holes if z<.5] or [span])
    m.board(end*.5,.235,.014,end,.64,.061,"Mineral",(.344,.342,.291))
    m.board(end*.5,.568,.034,end,.05,.099,"Mineral",(.465,.452,.374))
    if not wing:
        for z,h,d in ((5.558,.096,.034),(5.632,.056,.065),(5.691,.064,.081)):
            m.board(span*.5,z,d*.5,span,h,d,"Lime",CREAM)
        if i in (0,4):
            m.board(span/2,2.979,.021,span,.128,.077,"Lime",CREAM)
            m.board(span/2,3.073,.033,span,.039,.102,"Mineral",FLAX)
        # Shallow stone pilasters flank the long facade. Each has a separate foot.
        if i==0:
            for x in (.22,5.979,span-.235):
                for z,h,w,d in ((2.991,4.717,.29,.054),(.777,.338,.382,.101),(5.388,.197,.359,.08),(5.546,.119,.416,.121)):
                    m.board(x,z,d*.4,w,h,d,"Lime",CREAM)


def casement(m,i,k,o):
    x,w,b,t=o.mid,o.width,o.sill,o.head
    l=x-w*.5
    r=x+w*.5
    z=(b+t)*.5
    h=t-b
    code=16*i+k+1
    wing=i>=5
    rng=m.roll(f"rooms/{code}")
    arch=i in (0,4) and b<2
    balcony=i==3 and b>3 and b<3.6
    mat=(.246,.154,.086) if wing else mul((.524,.544,.449) if i!=0 else (.201,.247,.192),rng.uniform(.74,1.032))
    m.begin(i,"recess/"+str(k))
    for sign in (-1,1):
        m.board(x+sign*(w/2-.008),z,-.131,.018,h,.264,"Lime",(.517,.491,.367))
        m.board(x+sign*(w/2+.048),z,.013,.095,h+.104,.039,"Lime",CREAM)
    m.board(x,t-.011,-.13,w,.025,.26,"Lime",IVORY)
    m.board(x,b-.023,-.061,w+.219,.086,.414,"Mineral",STONE)
    m.board(x,b+.014,-.043,w+.241,.024,.428,"Zinc",ZINC)
    if arch:
        # A shallow segmental hood. Keep the rectangular structural opening below it.
        for j in range(11):
            def point(a,outer):
                f=(a/11-.5)
                return (x+f*(w+.236+.074*outer),t+.036+.119*(1-4*f*f)+.123*outer)
            m.wall_prism([point(j,0),point(j+.991,0),point(j+.991,1),point(j,1)],
                         .002,.088 if j==5 else .057,"Mineral",mul(CREAM,rng.uniform(.875,1.)))
    else:
        m.board(x,t+.051,.024,w+.23,.108,.074,"Lime",CREAM)
        if not wing:
            m.board(x,t+.116,.046,w+.316,.045,.12,"Mineral",FLAX)
    m.begin(i,"casement/"+str(k))
    for s in (-1,1):
        m.board(x+s*(w/2-.04),z,-.208,.077,h,.103,"Enamel",mat)
        m.board(x,z+s*(h/2-.031),-.208,w-.095,.066,.104,"Enamel",mat)
    n=3 if w>1.45 else (1 if w<.86 else 2)
    split=h>1.09 and (b<2 or balcony or i in (0,4))
    high=t-.384 if split else t-.052
    if split:
        m.board(x,high,-.195,w-.087,.077,.101,"Enamel",mat)
    for j in range(1,n):
        mid=l+.068+(w-.136)*j/n
        m.board(mid,(b+high)/2,-.192,.059,high-b-.045,.098,"Enamel",mat)
        if split and n==3 and i!=4:
            m.board(mid,(t+high)/2,-.203,.034,t-high-.012,.06,"Enamel",mat)
    cuts=[l+.066+(w-.132)*j/n for j in range(n+1)]
    panes=[(a,c,b+.048,high+.007) for a,c in zip(cuts,cuts[1:])]
    if split:
        panes+=[(cuts[0],cuts[-1],high,t-.048)]
    m.panes[code]=dict(wall=i,x=x,width=w,sill=b,head=t,seed=rng.random(),rough=rng.uniform(.108,.178),lights=len(panes))
    m.begin(i,f"glass/{code}")
    for a,c,u,v in panes:
        idx=len(m.points)
        slope=rng.uniform(-.006,.006)
        m.points.extend(m.p(j,y,-.231+(y-u)*slope) for j,y in ((a,u),(c,u),(c,v),(a,v)))
        m.window=code
        m.face(range(idx,idx+4),"Glass",rng.choice(((.015,.022,.027),(.03,.034,.037),(.039,.03,.023))))
        m.window=0
    m.board(x,z,-.544,w+.034,h+.022,.04,"Oak",(.054,.037,.025))
    if i==4 and (k==2 or k==3) or i==0 and k==3:
        planter(m,i,o,k,rng)


def threshold(m,i,o):
    m.begin(i,"door")
    x,b,t,w=o.mid,o.sill,o.head,o.width
    c=OXIDE if i==4 else (.194,.208,.158)
    m.board(x,(b+t)/2,-.188,w,t-b,.089,"Enamel",c)
    for s in (-1,1):
        m.board(x+s*(.5*w-.039),(b+t)/2,-.131,.078,t-b,.214,"Oak",WALNUT)
        m.board(x+s*(w/2+.03),(b+t)/2,.035,.068,t-b+.097,.093,"Mineral",FLAX)
        for z in (.753,1.339,1.895):
            m.board(x+.185*s,z,-.139,.312,.482,.056,"Enamel",mul(c,.694))
            m.board(x+.185*s,z,-.117,.254,.419,.038,"Enamel",mul(c,1.166))
    m.board(x,t-.026,-.118,w,.058,.169,"Oak",WALNUT)
    m.board(x,t+.087,.041,w+.161,.169,.094,"Mineral",FLAX)
    m.board(x+.313,1.06,-.064,.049,.242,.045,"Zinc",IRON)
    m.tube(m.p(x+.326,1.119,-.019),m.p(x+.203,1.119,-.019),.016,"Zinc",ZINC)
    m.board(x,.248,.249,w+.138,.191,1.004,"Mineral",STONE)
    m.board(x,.329,.249,w+.154,.039,1.031,"Mineral",(.493,.455,.412))
    m.board(x,.22,.951,w+.178,.109,.39,"Mineral",STONE)
    if i!=4:
        return
    m.begin(i,"awning")
    # Bracketed metal canopy at the western corner and a small wall lamp.
    for s in (-1,1):
        j=x+.476*s
        m.board(j,2.274,.069,.065,.643,.078,"Zinc",IRON)
        m.beam(m.p(j,2.013,.083),m.p(j,2.363,.813),.042,.042,"Zinc",IRON)
        m.beam(m.p(j,2.602,.007),m.p(j,2.341,1.042),.049,.046,"Zinc",IRON)
        for d in (.22,.37,.52):
            a=2.013+(d-.083)*.35/.73
            c0=2.602-(d-.007)*.261/1.035
            m.board(j,(a+c0)*.5,d,.018,c0-a,.018,"Zinc",IRON)
    for j in range(5):
        a=x-.746+j*.296
        m.prism([m.p(u,2.649-d*.246,d) for u,d in ((a,0),(a+.296,0),(a+.296,1.17),(a,1.17))],
                (0,0,.038),"Zinc",mul(ZINC,.752+.068*cos(j)))
        m.beam(m.p(a,2.698,0),m.p(a,2.41,1.17),.021,.045,"Zinc",ZINC)
    m.board(x,2.368,1.169,1.528,.091,.037,"Zinc",IRON)
    m.board(x-.88,1.533,.063,.178,.357,.136,"Enamel",(.422,.434,.306))
    m.board(x-.88,1.638,.143,.09,.093,.023,"Zinc",IRON)
    m.board(x-.88,1.51,.145,.079,.051,.023,"Enamel",IVORY)


def rail(m):
    # Shallow cantilever with corbels, cast uprights and a returned timber rail.
    m.begin(3,"landing")
    x=4.946
    m.board(x,3.121,.552,3.912,.167,1.132,"Mineral",(.549,.524,.45))
    m.board(x,3.188,1.119,3.948,.063,.061,"Zinc",ZINC)
    for j in range(4):
        u=x-1.674+1.116*j
        m.board(u,2.967,.39,.159,.122,.798,"Mineral",STONE)
        m.beam(m.p(u,2.606,.037),m.p(u,2.96,.672),.122,.113,"Mineral",STONE)
    for j in range(28):
        u=x-1.839+j*3.678/27
        size=.039 if j%9==0 else .018
        m.board(u,3.682,1.041,size,1.,size,"Zinc",IRON)
        if j%3==1:
            for s in (-1,1):
                m.beam(m.p(u,3.501,1.042),m.p(u+.118*s,3.716,1.042),.014,.014,"Zinc",IRON)
                m.beam(m.p(u+.118*s,3.716,1.042),m.p(u,3.943,1.042),.014,.014,"Zinc",IRON)
    for z in (3.34,4.071,4.16):
        m.board(x,z,1.041,3.755,.042,.046,"Zinc",IRON)
        for s in (-1,1):
            m.board(x+s*1.84,z,.516,.033,.036,1.041,"Zinc",IRON)
    for s in (-1,1):
        for j in range(7):
            m.board(x+1.84*s,3.748,.112+j*.131,.016,.833,.016,"Zinc",IRON)
    m.board(x,4.19,1.041,3.777,.044,.079,"Oak",WALNUT)


def masonry(doc):
    m=Linden(doc)
    for i,w in enumerate(m.rows):
        envelope(m,i)
        for k,o in enumerate(openings(w)):
            if o.kind=="door":
                threshold(m,i,o)
            else:
                casement(m,i,k,o)
    rail(m)
    return m
