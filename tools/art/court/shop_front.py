"""Original enamel sign, canopy, display cases and a produce delivery on the pavement."""
from math import sin,cos,pi
from shop_walls import SAGE,TEAL,CREAM,INK,MAROON,ZINC,DULL,build_shell,mul

# Stroke centre lines of nine individual raised letters. Positive reading direction is south.
P=[(0,0),(0,1),(.469,1),(.587,.937),(.65,.82),(.65,.665),(.585,.547),(.469,.491),(0,.491)]
SIGN={"P":[P],"O":[[(.193,0),(.054,.07),(0,.219),(0,.783),(.054,.93),(.193,1),(.484,1),
       (.606,.934),(.69,.78),(.69,.218),(.615,.068),(.484,0),(.193,0)]],
      "T":[[(0,1),(.702,1)],[(.351,1),(.351,0)]],"R":[P,[(.332,.491),(.688,0)]],
      "A":[[(0,0),(.326,1),(.43,1),(.748,0)],[(.096,.294),(.661,.294)]],
      "V":[[(0,1),(.324,0),(.437,0),(.757,1)]],"I":[[(.316,1),(.316,0)]],
      "N":[[(0,0),(0,1),(.095,1),(.711,0),(.711,1)]],
      "Y":[[(0,1),(.363,.534),(.706,1)],[(.363,.534),(.363,0)]]}


def lettering(m):
    m.begin("W","fascia")
    m.board(7,3.709,.116,11.754,.834,.218,"Enamel",(.032,.149,.147))
    for z in (3.311,4.107):
        m.board(7,z,.174,11.823,.063,.239,"Metal",ZINC)
    for i in range(9):
        u=7+(i-4)*1.44
        m.board(u,3.705,.233,.019,.746,.021,"Metal",DULL)
        for z in (3.401,3.998):
            m.tube(m.p(u,z,.231),m.p(u,z,.253),.018,"Metal",ZINC)
    for i,ch in enumerate("POTRAVINY"):
        colour=mul((.896,.783,.51),(.963,.928,1.013,.85,1.045,.905,1.,.985,.868)[i])
        def pos(p):
            return 7+(4-i)*.876-(p[0]-.344)*.522,3.462+p[1]*.478
        for path in SIGN[ch]:
            for p,q in zip(path,path[1:]):
                a,b=pos(p),pos(q)
                m.stripe(a,b,.282,.069,.067,"Letter",colour)
            for p in path:
                m.tube(m.p(*pos(p),.249),m.p(*pos(p),.316),.0346,"Letter",colour,10)
        # Mount the enamel on studs behind the strokes, never in a counter.
        for p in SIGN[ch][0][::2]:
            m.board(*pos(p),.236,.031,.03,.05,"Metal",DULL)
    for u in (1.796,12.204):
        for i in range(3):
            m.stripe((u-.15+i*.136,3.52),(u+.018+i*.136,3.89),.249,.073,.041,"Enamel",(.644,.376,.135))


def canopy(m):
    m.begin("W","canopy")
    for u in (.689,2.819,5.686,8.314,11.491,13.318):
        m.board(u,3.353,.061,.083,.609,.099,"Metal",DULL)
        m.beam(m.p(u,3.235,.03),m.p(u,3.124,1.537),.061,.069,"Metal",TEAL)
        if 5<u<9:
            m.tube(m.p(u,2.744,.045),m.p(u,3.15,1.164),.019,"Metal",DULL)
        else:
            m.tube(m.p(u,3.878,.081),m.p(u,3.139,1.396),.021,"Metal",DULL)
    for j in range(21):
        y=.26+(j+.5)*.642
        tint=mul((.211,.282,.253),m.roll("tin/"+str(j)).uniform(.79,1.14))
        m.prism([m.p(y+a,3.246-.073*d,d) for a,d in [(-.321,.02),(.321,.02),(.321,1.533),(-.321,1.533)]],
                 (0,0,.022),"Metal",tint)
        m.beam(m.p(y-.318,3.29,.019),m.p(y-.318,3.176,1.529),.018,.034,"Metal",ZINC)
    m.board(7,3.097,1.546,13.56,.17,.056,"Enamel",TEAL)
    m.board(7,3.13,1.581,13.594,.018,.021,"Metal",ZINC)
    # Partly lowered sunblind over one display, with a faded selvage.
    for j in range(22):
        y=1.03+j*.202
        shade=(.688,.51,.264) if j%4 else (.751,.674,.472)
        m.prism([m.p(y+a,3.081-.385*d,d) for a,d in [(-.101,.017),(.101,.017),(.101,1.2),(-.101,1.2)]],
                (0,0,.022),"Cloth",shade)
        m.board(y,2.548+.009*sin(j*.936),1.198,.202,.167,.028,"Cloth",mul(shade,.878))
    m.tube(m.p(.874,2.616,1.183),m.p(5.427,2.616,1.183),.023,"Metal",ZINC)
    for u in (.929,5.301):
        m.tube(m.p(u,2.358,.039),m.p(u,2.614,1.183),.017,"Metal",ZINC)
    # An enamel clock over the entrance and small warm diffuser underneath.
    m.board(7,3.137,.57,1.233,.048,.211,"Metal",DULL)
    m.board(7,3.088,.57,1.157,.061,.175,"Letter",CREAM)
    u=12.514
    m.board(u,2.537,.414,.051,.051,1.35,"Metal",INK)
    m.board(u,2.824,.859,.059,.615,.057,"Metal",INK)
    m.board(u,3.12,.859,.192,.109,.258,"Metal",TEAL)
    m.tube(m.p(u-.081,2.128,.859),m.p(u+.081,2.128,.859),.398,"Enamel",MAROON,32)
    for s in (-1,1):
        m.tube(m.p(u+s*.081,2.128,.859),m.p(u+s*.094,2.128,.859),.363,"Paint",CREAM,32)
        for j in range(12):
            a=j*pi/6
            m.board(u+s*.103,2.128+.308*cos(a),.859+.308*sin(a),.016,.036,.025,"Paint",INK)
        for a,r in ((.848,.184),(-1.047,.267)):
            m.tube(m.p(u+s*.11,2.128,.859),m.p(u+s*.11,2.128+r*cos(a),.859+r*sin(a)),.014,"Metal",INK)


def crate(m,x,y,z,angle_key,fill):
    rnd=m.roll(angle_key)
    shade=rnd.choice(((.493,.337,.181),(.38,.234,.103),(.396,.279,.166)))
    for s in (-1,1):
        for j in (-1,1):
            m.box((x+.163*s,y+.251*j,z+.138),(.039,.038,.286),"Wood",shade)
        for level in (.058,.176,.258):
            m.box((x+.189*s,y,z+level),(.02,.544,.057),"Wood",mul(shade,rnd.uniform(.76,1.19)))
            m.box((x,y+.28*s,z+level),(.396,.017,.057),"Wood",mul(shade,rnd.uniform(.78,1.17)))
    m.box((x,y,z+.018),(.37,.54,.029),"Wood",shade)
    if fill:
        colour=rnd.choice(((.461,.112,.027),(.379,.325,.091),(.562,.274,.05)))
        m.box((x,y,z+.123),(.354,.503,.194),"Paint",mul(colour,.36))
        for i in range(3):
            for j in range(5):
                a=x+(i-1)*.107+rnd.uniform(-.015,.015)
                b=y+(j-2)*.098+rnd.uniform(-.014,.014)
                h=z+rnd.uniform(.249,.276)
                # Low polygonal fruit with a shoulder and a smaller flat crown.
                c=mul(colour,rnd.uniform(.645,1.248))
                k=len(m.points)
                for dz,rad in ((-.041,.037),(.009,.055),(.043,.021)):
                    m.points.extend((a+rad*cos(t*pi/3),b+rad*sin(t*pi/3),h+dz) for t in range(6))
                for v in (k,k+6):
                    for t in range(6):
                        n=(t+1)%6
                        m.face((v+t,v+n,v+6+n,v+6+t),"Paint",c)
                m.face(tuple(range(k+12,k+18)),"Paint",c)


def ticket(m,u,z,d,number,size,paper,ink):
    # Raised brushed strokes on a card. Reading direction faces the street.
    alphabet={
        "1":[[(.02,.77),(.316,1),(.316,0)],[(.04,0),(.59,0)]],
        "2":[[(0,.812),(.141,1),(.499,1),(.621,.852),(.621,.681),(0,.081),(0,0),(.683,0)]],
        "3":[[(0,1),(.482,1),(.616,.822),(.519,.559),(.228,.501),(.54,.408),(.644,.239),(.463,0),(0,0)]],
        "5":[[(.608,1),(0,1),(0,.553),(.482,.553),(.607,.372),(.585,.128),(.431,0),(0,0)]],
        "7":[[(0,1),(.686,1),(.156,0)]],
        "8":[[(.16,.49),(.012,.69),(.017,.84),(.161,1),(.46,1),(.61,.83),(.594,.674),(.46,.49),
              (.16,.49),(.01,.341),(.01,.157),(.167,0),(.452,0),(.611,.159),(.611,.343),(.46,.49)]],
        "-":[[(.064,.454),(.558,.454)]]}
    m.board(u,z,d,(len(number)+.295)*size,size*1.49,.012,"Paint",paper)
    for j,ch in enumerate(number):
        for path in alphabet[ch]:
            def position(p):
                return u+((len(number)-1)*.5-j+.327-p[0])*size,z+(p[1]-.5)*size
            for a,b in zip(path,path[1:]):
                m.stripe(position(a),position(b),d+.008,.104*size,.005,"Paint",ink)


def stock(m,bay,level,j):
    # Keep neighbouring products in recognisable batches. Each batch has
    # its own fill level, independent of the footprint and window dressing.
    key=f"batch/{bay}/{level}/{j}"
    draw=m.roll(key)
    colour=draw.choice((SAGE,CREAM,MAROON,(.523,.392,.113),(.097,.191,.235),(.294,.134,.052)))
    paper=draw.choice((CREAM,(.591,.48,.236),(.454,.489,.341)))
    kind=draw.choice(("jar","gable","packet","bottle"))
    size=draw.uniform(.113,.142)
    tall=draw.uniform(.198,.356)*(.641 if kind=="jar" else 1.)
    z=.702+level*.526
    tag=draw.uniform(.074,.124)
    fill=m.roll(key+"/sales")
    nos=fill.sample(range(6),fill.randint(3,6))
    for k in sorted(nos):
        if j==1 and k==5:
            continue
        place=m.roll(key+"/"+str(k))
        u=bay-2.09+j*1.075+.161*k+place.uniform(-.006,.006)
        d=-place.uniform(1.128,1.293)
        tint=mul(colour,place.uniform(.82,1.16))
        if kind in ("jar","bottle"):
            neck=kind=="bottle"
            rings=[(0,1),(.707,.98),(.814,.46),(1,.46)] if neck else [(0,.91),(.14,1),(.84,1),(.94,.87)]
            start=len(m.points)
            for h,r in rings:
                m.points.extend(m.p(u+.5*size*r*cos(t*pi/5),z+tall*h,d+.5*size*r*sin(t*pi/5)) for t in range(10))
            for b in range(start,start+30,10):
                for a in range(10):
                    n=(a+1)%10
                    m.face((b+a,b+n,b+10+n,b+10+a),"Paint",tint)
            lid=z+rings[-1][0]*tall
            m.tube(m.p(u,lid,d),m.p(u,lid+.018,d),size*(.263 if neck else .48),"Metal",MAROON if neck else ZINC,10)
            m.tube(m.p(u,z+tall*.213,d),m.p(u,z+tall*.539,d),size*.505,"Paint",paper,10)
        else:
            m.board(u,z+tall*.5,d,size,tall,.14,"Paint",tint)
            if kind=="gable":
                m.prism([m.p(u-size/2,z+tall+h,d+r) for r,h in ((-.07,0),(.07,0),(0,.061))],
                        (0,size,0),"Paint",mul(tint,.807))
                m.board(u,z+tall+.066,d,size,.013,.007,"Paint",paper)
            m.board(u,z+tag,d+.071,size*.83,.069,.004,"Paint",paper)
            m.board(u,z+tag+.012,d+.074,size*.63,.014,.003,"Paint",MAROON)
            m.board(u,z+tag-.015,d+.074,size*.41,.009,.003,"Paint",INK)


def goods(m):
    # Two separate window displays with shallow shelves and the darker room beyond.
    m.begin("W","stock")
    for bay in (3.15,10.85):
        m.board(bay,1.555,-3.814,4.823,2.801,.138,"Paint",(.164,.151,.128))
        m.board(bay,.581,-.989,4.752,.11,1.592,"Wood",(.284,.199,.099))
        for i in range(3):
            m.board(bay,.674+i*.526,-1.228,4.579,.056,.394,"Wood",(.372,.241,.139))
        for y in (bay-2.235,bay-.396,bay+2.235):
            m.board(y,1.38,-1.212,.054,1.563,.332,"Wood",(.198,.124,.063))
        for i in range(3):
            for j in range(4):
                stock(m,bay,i,j)
        items=[(-1.467,"12"),(-.868,"15"),(.27,None),(1.064,"23")] if bay<7 else [
               (-1.418,None),(.179,"8"),(.787,None)]
        for i,(delta,price) in enumerate(items):
            y=bay+delta
            crate(m,.531,y,.645,f"apples/{bay}/{i}",i!=2)
            if price:
                ticket(m,y,.821,-.328,price,.063,(.804,.718,.428),INK)
    # One hours sign, and metal kick plates on the door. The card hangs
    # inside the glass, on two strands tied to the rail above it.
    for s in (-1,1):
        m.tube(m.p(6.514+s*.153,1.693,-.41),m.p(6.514+s*.041,2.574,-.41),.004,"Metal",INK,5)
    ticket(m,6.514,1.628,-.409,"7-18",.091,MAROON,CREAM)
    m.begin("W","entrance")
    # A worn tiled apron and two shallow risers aligned with the approach.
    for i in range(22):
        for j in range(3):
            shade=m.roll(f"walk{i}/{j}").uniform(.52,.751)
            m.box((-.291-j*.574,.457+i*.623,.001-.012*j),(.567,.619,.094),"Cement",shade)
    m.board(7,.079,.431,2.774,.138,.88,"Cement",.737)
    m.board(7,.152,.113,2.363,.049,.291,"Cement",.633)
    m.board(7,.155,.536,1.516,.019,.519,"Cloth",(.114,.093,.062))
    for i,(x,y,count) in enumerate(((-.562,11.838,2),(-.581,12.484,1),(-.989,12.517,1),(-.496,1.711,3))):
        for j in range(count):
            crate(m,x,y,.048+j*.288,f"crate{i}/{j}",i in (1,2))
    # Door bell on the hinge side. The second pier is bare.
    m.board(5.65,1.38,.058,.151,.191,.12,"Enamel",DULL)
    m.board(5.65,1.407,.123,.112,.062,.021,"Paint",INK)
    m.tube(m.p(5.65,1.408,.061),m.p(5.65,3.091,.061),.012,"Metal",DULL)
