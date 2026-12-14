"""Separate jambs, recessed openings, footings and board skins for the Brodek plots."""
from math import ceil
from home_mesh import Mesh,CHART


def cuts(lo,hi,holes):
    pos=lo
    for a,b in sorted(holes):
        if b<=pos or a>=hi:
            continue
        if a>pos:
            yield pos,a
        pos=max(b,pos)
    if pos<hi:
        yield pos,hi


def shell(m,wall):
    p=m.plan
    half=p.span(wall)/2
    gable=wall in "EW"
    openings=p.walls[wall]
    thick=.25 if p.barn else .38
    shoulder=2.5 if p.barn else p.ridge
    # End walls run across the junction. Side wall ends are covered by those returns.
    reach=half if gable else half-thick
    splits={-reach,reach}
    if gable:
        splits.add(0.)
    for o in openings:
        splits.update(o.rect()[:2])
    marks=sorted(splits)
    for a,b in zip(marks,marks[1:]):
        voids=[o.rect()[2:] for o in openings if o.rect()[0]<(a+b)/2<o.rect()[1]]
        top=[min(shoulder,p.top(wall,x)-.203) for x in (a,b)]
        for low,high,mat in ((0,.292,"Stone"),(.292,max(top),"Brick" if p.barn else "Render")):
            for z,h in cuts(low,high,voids):
                m.section("body/"+mat,wall)
                lo,hi=min(top[0],h),min(top[1],h)
                outline=[(a,z),(b,z),(b,hi),(a,lo)]
                m.wall_prism(outline,-thick,0,mat)
    # A slightly projecting, capped skirt keeps the wall beds distinct from the soil.
    m.section("skirt",wall)
    half+=.023 if gable else 0
    gaps=[o.rect()[:2] for o in openings if "door" in o.kind]
    for a,b in cuts(-half,half,gaps):
        m.board((a+b)/2,.15,.017,b-a,.285,.049,"Stone",.69)
        m.board((a+b)/2,.312,.019,b-a,.052,.068,"Stone")
    if p.barn:
        cladding(m,wall)
    else:
        # A timber-framed gable apex clad in old lap boarding.
        if gable:
            m.section("gable",wall)
            rng=m.roll("gable/"+wall)
            for n in range(9):
                z=5.514+n*.149
                a=(7-z-.193)/p.pitch
                if a<.159:
                    break
                m.wall_prism([(-a,z),(a,z),(a-.152,z+.152),(-a+.152,z+.152)],.01,.051,"Ash",rng.uniform(.64,.96))
            m.board(0,5.496,.029,2.347,.092,.071,"Ash",.784)
            for k in range(5):
                m.board(0,5.766+.106*k,.068,.594-.048*k,.056,.039,"Gap")
        else:
            m.section("cornice",wall)
            m.board(0,3.211,.034,2*half,.095,.093,"Render",.935)
    for i,o in enumerate(openings):
        m.section(f"{o.kind}/{i}",wall)
        if o.kind=="big_door":
            gate(m,o)
        elif o.kind=="door":
            door(m,o)
        else:
            window(m,o)


def cladding(m,wall):
    p=m.plan
    rng=m.roll("boarding/"+wall)
    half=p.span(wall)/2
    # Shadow inside gaps, including behind the casement of the hay loft.
    m.section("frame",wall)
    a,b=-half,half
    door=next((o for o in p.walls[wall] if o.kind=="big_door"),None)
    holes=[door.rect()[:2]] if door else []
    for l,r in cuts(a,b,holes):
        m.board((l+r)*.5,3.146,-.077,r-l,1.292,.1,"Gap")
        m.board((l+r)*.5,2.513,.021,r-l,.123,.125,"Ash",.66)
    if door:
        m.board(door.mid,3.676,-.07,door.width,.287,.099,"Gap")
    if wall in "EW":
        m.wall_prism([(-half,3.783),(half,3.783),(0,6.783)],-.132,-.051,"Gap")
    # Station each plank against the actual pitch so the end grain follows the verge.
    points=sorted({a,b,0.0,*[x for hole in holes for x in hole]})
    m.section("boarding",wall)
    for l,r in zip(points,points[1:]):
        n=round((r-l)/.204)
        edges=[l]+[l+i*(r-l)/n+rng.uniform(-.024,.024) for i in range(1,n)]+[r]
        for i,(u,v) in enumerate(zip(edges,edges[1:])):
            u+=.003
            v-=.003
            z=door.head+.017 if door and abs((u+v)*.5-door.mid)<door.width/2 else 2.523+rng.uniform(-.051,.018)
            d=rng.uniform(.026,.041)
            shade=rng.uniform(.53,.991)
            if rng.random()<.081:
                tone=(.96,.764,.491)
            else:
                tone=(shade*.706,shade*.919,min(.979,shade*1.4))
            m.wall_prism([(u,z),(v,z+rng.uniform(-.026,.018)),(v,p.top(wall,v)-.208),(u,p.top(wall,u)-.208)],
                         d-.052,d,"Ash",tone)
            if i%3==1 or rng.random()<.291:
                h=p.top(wall,u)-.225
                m.board(u,(z+h)*.5,.051,.04,h-z,.027,"Ash",shade)
    # Diagonal boards flank a loft door at the west end. East side has slatted vents.
    if wall=="W":
        m.section("loft",wall)
        m.board(.018,4.914,.064,1.452,1.574,.052,"Gap")
        for j in range(8):
            m.board((j-3.5)*.152,4.944,.108,.142,1.451,.033,"Ash",rng.uniform(.77,1.))
        for sign in (-1,1):
            m.board(.696*sign,4.896,.147,.109,1.624,.147,"Ash",.656)
            m.board(0,4.917+sign*.721,.141,1.31,.112,.144,"Ash",.528)
        m.stripe((-.586,4.256),(.58,5.578),.159,.088,.046,"Ash",.8)
        m.board(0,4.092,.175,1.677,.084,.411,"Sheet",.678)
        m.board(0,5.958,.462,.147,.194,1.092,"Ash",.614)
        m.stripe((-.65,5.595),(0,5.936),.225,.062,.073,"Ash",.618)
        m.tube(m.p(0,5.94,.862),m.p(0,5.684,.862),.018,"Iron")
    if wall=="E":
        m.section("vent",wall)
        for s in (-1,1):
            m.board(s,4.68,.045,.665,.964,.054,"Gap")
            for k in range(8):
                m.board(s,4.25+k*.117,.105,.699,.079,.111,"Ash",.71)


def window(m,o):
    p=m.plan
    c,w,z,h=o.mid,o.width,o.sill,o.head-o.sill
    head=z+h
    m.board(c,z+h/2,-.271,w-.006,h-.006,.055,"Gap")
    m.pane(o)
    rng=m.roll(m.tag)
    # Barn has rebated industrial lights. Cottage has blue-green timber casements.
    mat="Iron" if p.barn else "Paint"
    f=.043 if p.barn else .066
    for sign in (-1,1):
        m.board(c+sign*(w/2-f/2),z+h/2,-.146,f,h,.12,mat,.935)
        m.board(c,z+h/2+sign*(h/2-f/2),-.146,w-2*f,f,.12,mat,.919)
    n=4 if p.barn else 3 if w>1.49 else 2 if w>.75 else 1
    for i in range(1,n):
        m.board(c+w*(i/n-.5),z+h/2,-.143,.026 if p.barn else .059,h-2*f,.089,mat)
    m.board(c,z+h*(.525 if p.barn else .702),-.143,w-2*f,.026 if p.barn else .054,.085,mat)
    m.board(c,z-.048,-.036,w+.136,.091,.344,"Stone",.874)
    m.board(c,z+.005,-.018,w+.083,.014,.321,"Sheet",.616)
    if p.barn:
        # A row of end-on bricks projects slightly proud of the wall.
        count=ceil((w+.226)/.087)
        for k in range(count):
            dx=(w+.226)/count
            m.board(c+(k-(count-1)/2)*dx,head+.119,.007,dx-.006,.226,.046,"Brick",rng.uniform(.67,1.))
    elif o.kind!="attic":
        for sign in (-1,1):
            m.board(c+sign*(w*.5+.049),z+h*.5,.014,.102,h+.082,.05,"Render",(.887,.981,.975))
        m.board(c,head+.059,.027,w+.268,.113,.092,"Render",1.)
        m.board(c,head+.127,.049,w+.329,.037,.107,"Stone",.98)
        # Unequal stays, knobs and hinges rather than a black aperture.
        for dz in (.236,.79):
            m.board(c-w*.5+.035,z+h*dz,-.073,.021,.082,.029,"Iron")
        m.board(c+.024,z+h*.451,-.082,.025,.138,.051,"Iron")
        if m.wall=="N" and c>0:
            for s in (-1,1):
                x=c+s*.39
                m.board(x,z-.24,.132,.044,.058,.313,"Iron")
                m.board(x,z-.16,.21,.046,.189,.057,"Iron")
            m.board(c,z-.095,.21,1.072,.156,.215,"Ash",.837)
            m.board(c,z-.018,.21,1.01,.025,.169,"Gap")
            for j in range(13):
                x=c+rng.uniform(-.454,.454)
                m.tube(m.p(x,z-.025,.211),m.p(x+rng.uniform(-.07,.07),z+rng.uniform(.038,.248),.225),.005,"Ash",.93,5)


def door(m,o):
    c,w,z,h=o.mid,o.width,o.sill,o.head-o.sill
    tint=.835 if m.plan.barn else .967
    wood="Ash" if m.plan.barn else "Paint"
    m.board(c,z+h*.5,-.194,w,h,.092,"Gap")
    for sign in (-1,1):
        m.board(c+sign*(w-.085)*.5,z+h/2,-.073,.085,h,.148,wood,tint)
    m.board(c,z+h-.05,-.072,w-.144,.109,.148,wood,tint)
    n=8
    for j in range(n):
        dx=(w-.15)/n
        m.board(c+(j-(n-1)*.5)*dx,z+h/2-.043,-.132,dx-.004,h-.12,.064,wood,.83+j*.017)
    for q in (z+.205,z+h*.552,z+h-.264):
        m.board(c,q,-.078,w-.174,.139,.055,wood,.929)
    if m.plan.barn:
        m.stripe((c-w*.365,z+.264),(c+w*.365,z+h-.334),-.049,.079,.041,"Ash")
    else:
        m.board(c,z+1.524,-.086,.664,.447,.028,"Gap")
        for j in (-1,0,1):
            m.board(c+j*.212,z+1.524,-.061,.193,.385,.027,"Sheet",(.106,.125,.132))
        for j in (-1,1):
            m.board(c+j*.196,z+.67,-.079,.284,.613,.059,"Paint",.719)
    m.board(c+.298,z+.994,-.031,.057,.219,.038,"Iron")
    m.board(c+.248,z+1.054,.005,.127,.031,.058,"Sheet")
    m.board(c,z-.05,.041,w+.17,.098,.466,"Stone",.869)


def gate(m,o):
    c,w,h=o.mid,o.width,o.head
    rng=m.roll(m.tag)
    m.board(c,h/2,-.214,w-.002,h-.006,.041,"Gap")
    # Two unequal track stops and a narrow opening between the leaves.
    m.board(c+.51,h+.204,.094,w+2.029,.167,.238,"Ash",.847)
    m.board(c+.511,h+.217,.241,w+2.127,.058,.079,"Iron")
    m.board(c+.51,h+.339,.158,w+2.272,.046,.448,"Sheet",.637)
    for s in (-1,1):
        m.board(c+s*(w/2+.092),h/2,.028,.173,h,.198,"Ash",.674)
        a=c+s*(w*.25+.084)+(.175 if s==1 else -.023)
        dx=(w/2+.161)/11
        m.board(a,h/2+.026,.158,11*dx,h-.121,.059,"Gap")
        for j in range(11):
            bottom=rng.uniform(.069,.145)
            m.board(a+(j-5)*dx,(bottom+h)/2,.203,dx-.007,h-bottom,.058,"Ash",rng.uniform(.597,1.0))
        for z in (.399,1.795,3.226):
            m.board(a,z,.254,dx*11,.121,.054,"Ash",.694)
            for k in (-1,1):
                m.board(a+k*.705,z,.292,.115,.089,.036,"Iron")
        for x in (a-.519,a+.519):
            m.board(x,h-.108,.261,.079,.583,.055,"Iron")
            m.tube(m.p(x,h+.16,.245),m.p(x,h+.16,.327),.088,"Iron",.969,12)
            m.tube(m.p(x,h+.16,.321),m.p(x,h+.16,.343),.032,"Sheet")
        m.stripe((a+s*.795,.477),(a-s*.785,1.729),.262,.112,.059,"Ash",.76)
        m.stripe((a-s*.785,1.863),(a+s*.795,3.156),.262,.109,.059,"Ash",.83)
        x=a-s*.693
        m.board(x,1.119,.293,.032,.321,.083,"Iron")
    m.board(c,.062,.103,w+.212,.117,.664,"Stone",.93)
    # The lower part of one split leaf was strapped with a strip of salvaged steel.
    m.board(c-1.046,.303,.257,1.699,.339,.055,"Sheet",(.512,.414,.346))
    for j in range(9):
        u=c-1.81+j*.19
        m.tube(m.p(u,.334,.268),m.p(u,.334,.31),.016,"Iron",.78,7)
    # A narrow patch of replacement boards sits inside the original frame.
    for j in (0,1):
        m.board(c+1.458+j*.164,.809,.234,.149,1.342,.022,"Ash",(.997,.846,.658))
    # A simple stone apron projects slightly beyond the dry ground at the threshold.
    for j in range(6):
        m.board(c+(j-2.5)*.566,.063,.778,.559,.126,.663,"Stone",rng.uniform(.474,.764))


def barn_yard(m):
    m.section("trestle","N")
    # A pair of apple pallets lean against the dry stretch by the service door.
    rng=m.roll(m.tag)
    for j,(x,w,h,k) in enumerate(((.464,1.195,1.324,.18),(1.542,.856,1.04,.313))):
        def depth(z):
            return .124+(h-z)*k
        def slat(a,b,z0,z1,d,e,tint):
            m.prism([m.p(u,z,depth(z)+d) for u,z in ((a,z0),(b,z0),(b,z1),(a,z1))],
                    (0,e,0),"Ash",tint)
        for u in (-.436,0,.436):
            a=x+w*u
            slat(a-.043,a+.043,.06,h+.06,0,.087,.673)
        for i in range(7):
            z=.066+i*(h-.142)/6
            slat(x-.5*w,x+.5*w,z,z+rng.uniform(.112,.146),.088,.031,rng.uniform(.65,1))
            if i in (0,2,6):
                slat(x-.5*w,x+.5*w,z,z+.12,-.024,.026,.589)
            for d in (-.42,.429):
                a=x+d*w
                m.tube(m.p(a,z+.057,depth(z+.057)+.113),m.p(a,z+.057,depth(z+.057)+.128),.008,"Iron",.724,6)
    m.section("gate-stop","W")
    # Offcuts on a low trestle below the uninterrupted end of the gable.
    for u in (1.74,3.141):
        for d in (.254,.617):
            m.board(u,.325,d,.127,.632,.161,"Ash",.625)
        m.board(u,.614,.432,.146,.129,.662,"Ash",.789)
    for j in range(5):
        m.board(2.44,.708,.147+j*.139,1.832,.072,.13,"Ash",rng.uniform(.593,.972))
    for j in range(4):
        m.board(2.493+rng.uniform(-.071,.126),.777+j*.061,.265,rng.uniform(1.2,1.79),.059,.274,"Ash",rng.uniform(.698,.962))
    m.section("masonry-repair","N")
    # Two older mineral buttresses, with projecting caps beneath the timber sill.
    for u in (-5.536,4.742):
        m.board(u,1.207,.117,.426,2.402,.285,"Brick",.736)
        m.board(u,.228,.132,.531,.433,.371,"Stone",.743)
        m.board(u,2.406,.146,.509,.089,.399,"Stone",.861)
