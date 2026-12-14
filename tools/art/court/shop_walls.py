"""Construction and infill on the seven elevations of the Brodek grocer."""
from math import pi,cos,sin
from shop_plan import ShopMesh,WALLS,top
from home_mesh import mul

LIME=(.772,.693,.503)
STORE=(.534,.558,.442)
SAGE=(.131,.295,.234)
MAROON=(.352,.084,.044)
CREAM=(.751,.69,.544)
TEAL=(.069,.186,.168)
INK=(.062,.059,.052)
DULL=(.21,.217,.193)
ZINC=(.415,.421,.382)


def wall(m,w):
    m.begin(w,"masonry")
    n,_,start,end,h,j,_=WALLS[w]
    back=w.startswith("stock")
    thickness=.25 if back else .38
    if n in "NS":
        start+=0 if back else thickness
        end-=thickness
    windows=m.plan.walls[w]
    stops=sorted(set([start,end]+[u for o in windows for u in o.rect()[:2]]))
    lime=STORE if back else LIME
    if w=="S":
        lime=(.76,.656,.462)
    for l,r in zip(stops,stops[1:]):
        holes=sorted((o.sill,o.head) for o in windows if o.mid-o.width/2<(r+l)/2<o.mid+o.width/2)
        z=-.075
        for a,b in holes+[(None,0)]:
            left=top(w,l) if a is None else a
            right=top(w,r) if a is None else a
            m.wall_prism([(l,z),(r,z),(r,right),(l,left)],-thickness,0,"Render",lime)
            z=b
    m.begin(w,"base")
    for l,r in ((start,end),) if w not in ("E","W") else (
            ((0,5.88),(8.12,14)) if w=="W" else ((0,2.362),(3.638,6.0))):
        if w=="W":
            # Narrow glazed tiles set into a sheltered shop plinth.
            m.board((l+r)/2,.221,.011,r-l,.569,.023,"Cement",DULL)
            for z in (.095,.311):
                s=l
                while s<r-.01:
                    q=min(s+.315,r)
                    m.board((s+q)*.5,z,.035,q-s-.007,.208,.033,"Enamel",
                            mul(TEAL,m.roll(f"tile{s}/{z}").uniform(.68,1.19)))
                    s=q
            m.board((l+r)*.5,.473,.037,r-l,.073,.094,"Cement",.51)
        else:
            m.board((l+r)*.5,.228,.011,r-l,.579,.037,"Cement",(.347,.341,.293))
            m.board((l+r)*.5,.529,.024,r-l,.042,.075,"Cement",.57)
    if not back:
        m.board((start+end)*.5,7.51,.042,end-start,.134,.107,"Cement",.742)
        m.board((start+end)*.5,7.617,.046,end-start,.042,.129,"Metal",ZINC)
        if n!="W":
            m.board((start+end)*.5,3.905,.015,end-start,.17,.056,"Render",mul(lime,.73))
    for u in WALLS[w][-1]:
        drain(m,w,u)


def drain(m,w,x):
    m.begin(w,"rainwater")
    top_z=top(w,x)-(.07 if w.startswith("stock") else .312)
    p=[m.p(x,.153,.39),m.p(x,.34,.136),m.p(x,top_z-.267,.136),
       m.p(x,top_z-.066,.203),m.p(x,top_z,-.035)]
    for a,b in zip(p,p[1:]):
        m.tube(a,b,.067,"Metal",ZINC,n=12)
    for z in [.402,1.887,top_z-.43]+([3.77,5.72] if top_z>6 else []):
        m.tube(m.p(x,z,.136),m.p(x,z+.056,.136),.078,"Metal",DULL,n=12)
        m.board(x,z+.02,.058,.082,.047,.122,"Metal",INK)
    m.board(x,.009,.419,.429,.043,.627,"Cement",.52)


def curtains(m,o,rand):
    w=o.width
    h=o.head-o.sill
    shade=rand.choice([(.78,.738,.62),(.607,.618,.49),(.633,.672,.634),(.781,.581,.455)])
    length=rand.uniform(.63,1.)*h
    origin=o.head-.064
    for s in (-1,1):
        opening=rand.uniform(.16,.73)
        offset=rand.random()*pi
        def edge(i):
            f=i/18.
            u=o.mid+s*w*(.47-(1-opening)*.5*f)
            depth=-.324+.027*sin(i*1.75+offset)
            return (m.p(u,origin,depth),m.p(u+.029*s*f,origin-length+.024*cos(1.3*i),depth-.04))
        for i in range(18):
            a,b=edge(i)
            c,d=edge(i+1)
            k=len(m.points)
            m.points.extend((a,b,d,c))
            # Cloth has a single visible side. The indoor walls hide its back.
            order=(k,k+1,k+2,k+3) if (s==1)==(m.wall in "NW") else (k+3,k+2,k+1,k)
            m.face(order,"Cloth",mul(shade,.88+.11*cos(i*1.75+offset)))


def rail(m,u,width,sill):
    m.board(u,sill-.037,.207,width+.26,.125,.531,"Cement",.696)
    for z,r in ((sill+.108,.019),(sill+.879,.024),(sill+.964,.028)):
        m.tube(m.p(u-width/2,z,.425),m.p(u+width/2,z,.425),r,"Metal",TEAL)
    for s in (-1,1):
        for z in (sill+.108,sill+.964):
            m.tube(m.p(u+s*width/2,z,.425),m.p(u+s*width/2,z,-.012),.026,"Metal",TEAL)
    for i in range(23):
        m.board(u-width/2+i*width/22,sill+.531,.425,.022,.845,.022,"Metal",SAGE)


def window(m,w,o,key):
    u=o.mid
    l,r,b,t=o.rect()
    width=r-l
    h=t-b
    z=(t+b)/2
    label=f"{w}/{u}/{o.sill}"
    m.begin(w,"joinery")
    m.pane_ids[key]=label
    shop=o.kind in ("display","shopfront")
    service=o.kind in ("door","strip")
    style=m.roll(label+"/finish")
    updated=(w=="W" and 3<u<6) or style.random()<.17
    col=TEAL if shop else DULL if service else CREAM if updated else style.choice((SAGE,CREAM,(.33,.203,.099)))
    old=not updated and not service and not shop
    mat="Wood" if old else "Enamel"
    d=-.139 if not service else -.085
    if o.kind=="shopfront":
        d=-.374
    if o.kind not in ("shopfront","door"):
        m.board(u,b-.029,.005,width+.152,.073,.354,"Cement",.773)
        m.board(u,b+.014,.038,width+.117,.013,.422,"Metal",ZINC)
        m.board(u,b-.009,.243,width+.118,.048,.019,"Metal",ZINC)
    else:
        m.board(u,b-.026,-.034,width+.085,.068,.764,"Cement",.677)
    if o.kind=="door":
        m.board(u,z,d-.055,width-.04,h-.05,.029,"Metal",SAGE)
        for j in range(8):
            m.board(u,b+.155+j*.175,d-.039,width-.18,.024,.028,"Enamel",SAGE)
        m.board(u+.345,b+.97,d+.034,.189,.032,.066,"Metal",ZINC)
        m.board(u,z,d+.027,.184,.091,.009,"Paint",CREAM)
        m.board(u,b-.094,.366,1.586,.154,.714,"Cement",.653)
        m.pane_ids.pop(key)
        return
    n=3 if o.kind=="display" else 2 if o.kind=="shopfront" else 5 if o.kind=="strip" else (
        3 if width>1.93 else 2 if width>1.16 else 1)
    tbar=t-(.49 if shop else .411 if width>1.23 else .322)
    lower=b+.072
    if o.kind=="shopfront":
        for s in (-1,1):
            m.board(u+s*width/4,b+.192,d,width/2-.051,.386,.054,"Enamel",mul(TEAL,.89))
            m.board(u+s*width/4,b+.069,d+.033,width/2-.067,.117,.023,"Metal",ZINC)
            m.tube(m.p(u+s*.125,b+.826,d+.113),m.p(u+s*.125,b+1.28,d+.113),.016,"Metal",CREAM)
            for k in (.85,1.257):
                m.tube(m.p(u+s*.125,b+k,d),m.p(u+s*.125,b+k,d+.12),.018,"Metal",ZINC)
        lower=b+.38
    for j in range(n+1):
        a=l+j*width/n
        m.board(a,z,d,.082 if shop else .068,h,.113,mat,col)
        m.board(a,z,d+.064,.024,h,.027,mat,mul(col,.829))
    for a in (lower,tbar,t-.023):
        m.board(u,a,d,width,.079,.097,mat,col)
        m.board(u,a-.044,d+.047,width,.016,.043,mat,mul(col,.674))
    if o.kind=="rail":
        rail(m,u,width+.122,b)
    glass_tint=style.choice(((.111,.182,.202),(.104,.139,.153),(.126,.165,.154)))
    for j in range(n):
        x=l+(j+.5)*width/n
        for bot,head in ((lower,tbar),(tbar,t-.023)):
            m.glass(key,x,(head+bot)/2,d-.019,width/n-.035,head-bot-.031,glass_tint)
        if old:
            for s in (-1,1):
                m.board(x+s*(width/n*.5-.058),(tbar+lower)*.5,d+.005,.031,tbar-lower,.054,"Wood",col)
            m.board(x,tbar-.055,d+.009,width/n-.056,.041,.072,"Wood",col)
    if shop:
        return
    m.begin(w,"room")
    style=m.roll(label+"/room")
    depth=style.uniform(1.51,2.31) if not service else .724
    m.board(u,z,-depth,width+.49,h+.509,.081,"Paint",style.choice(((.119,.089,.069),(.064,.088,.086),(.175,.144,.115))))
    for s in (-1,1):
        m.board(u+s*(width*.5+.124),z,-depth*.5-.12,.06,h+.49,depth-.191,"Paint",(.274,.258,.229))
        m.board(u,z+s*(h*.5+.108),-depth*.5-.12,width+.398,.075,depth-.194,"Paint",.27)
    choice=style.random()
    shade="curtain"
    if service or o.kind in ("high","stair"):
        shade="frost"
        for j in range(4):
            m.board(u,b+h*(j+1)/5,d-.09,width-.04,.029,.042,"Metal",DULL)
    elif choice<.334 or (w=="W" and 3<u<6):
        shade="blind"
        drop=style.uniform(.21,.83)
        textile=style.choice((CREAM,(.534,.392,.251),(.523,.578,.496)))
        m.board(u,t-h*drop*.5,d-.167,width-.017,h*drop,.024,"Cloth",textile)
        for j in range(int(drop*h/.084)):
            m.board(u,t-h*drop+.081*j,d-.15,width-.036,.012,.016,"Cloth",mul(textile,.578))
    else:
        curtains(m,o,style)
    m.details[key]=shade
    if w=="W" and o.kind in ("flat","rail") and u>6:
        m.begin(w,"window box")
        height=b+.128
        m.board(u,height,.145,width*.706,.198,.205,"Wood",MAROON)
        m.board(u,height+.099,.145,width*.706+.034,.035,.22,"Wood",mul(MAROON,1.38))
        m.board(u,height+.124,.144,width*.673,.013,.179,"Paint",INK)
        for j in range(23):
            x=u+width*style.uniform(-.306,.306)
            start=m.p(x,height+.128,.158)
            end=m.p(x+style.uniform(-.125,.125),height+style.uniform(.16,.47),style.uniform(.083,.25))
            m.tube(start,end,.0047,"Wood",(.242,.164,.083),5)


def build_shell():
    m=ShopMesh()
    key=0
    for w in WALLS:
        wall(m,w)
        for o in m.plan.walls[w]:
            key+=1
            window(m,w,o,key)
    m.begin(None,"slabs")
    for z in (.058,3.816,7.388):
        m.box((5,7,z),(9.39,13.39,.211),"Cement",.59)
    m.box((14,10,.089),(7.79,7.58,.147),"Cement",.41)
    m.box((4.94,7,4.986),(7.88,10.337,2.196),"Paint",.061)
    m.box((6.97,7,1.837),(.118,13.37,3.441),"Paint",.246)
    return m
