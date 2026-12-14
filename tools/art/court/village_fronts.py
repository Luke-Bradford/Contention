"""Original exterior fittings. Attach at the house origin without changing the shell."""
import math
from random import Random
from model import Mesh
import buildings as kit
from variation import seed


# Two households of the same village, with regional joinery and different upkeep.
# Each row records an art-directed choice of fittings, never a gameplay random draw.
FRONTS={"Sage":dict(key="greybox_01/study/nursery",paint=(.115,.309,.217),
                    shutters={1:"half",2:"open",3:"open",5:"open",6:"half",7:"shut"},
                    slatted=True,boxes=(1,2,3),rack=False),
        "Ochre":dict(key="greybox_01/study/workroom",paint=(.421,.19,.068),
                     shutters={1:"half",2:"half",4:"shut",5:"open"},
                     slatted=False,boxes=(),rack=True)}


def fixtures(base,w,plan):
    m=Mesh(base.survey,0)
    metal=(.109,.101,.086)
    wood=(.315,.233,.158)
    def board(tag,mat,x,y,z,dx,dy,dz,tint):
        w.block(m,tag,mat,x,-y,z,(dx,dy,dz),tint,grain=True)
    def p(s,d,h):
        return w.point(s,-d,h)
    def strut(tag,mat,a,b,r,tint):
        m.beam(p(*a),p(*b),r,r*.82,mat,tag,tint=tint)

    def shutter(o,index,side,closed):
        rng=Random(seed(plan["key"],f"leaf/{index}/{side}"))
        tag=f"leaf/{index}/{side}"
        # An open timber leaf needs clearance along the wall for the rainwater goods.
        if not closed:
            for outlet in w.outlets:
                gap=side*(outlet-o.mid)-o.width*.5
                if -.07<gap<o.width*.5+.07:
                    raise ValueError(f"{tag} intersects downpipe at {outlet}")
        paint=tuple(c*rng.uniform(.81,1.064) for c in plan["paint"])
        mid=(o.bottom+o.top)*.5+.018
        height=o.top-o.bottom-.022
        span=o.width/2-.008
        hinge=o.mid+side*o.width*.5
        s=hinge+side*span*(-.5 if closed else .5)
        def piece(u,d,v,dx,dy,dz,t=paint,mat=kit.PAINT):
            board(tag,mat,s+u,.073+d,mid+v,dx,dy,dz,t)
        for j in (-1,1):
            piece(j*(span-.066)/2,0,0,.066,.044,height)
            piece(0,0,j*(height-.084)/2,span-.132,.046,.084)
            z=j*(height*.38)
            piece(hinge-s,-.034,z,.05,.078,.064,metal,kit.SHEET)
            piece((hinge-s)*.68,.028,z,span*.362,.009,.031,metal,kit.SHEET)
        if plan["slatted"]:
            piece(0,0,0,span-.132,.043,.055)
            run=(height-.223)/2
            for side in (-1,1):
                for j in range(9):
                    h=mid+side*(.028+run*(j+.5)/9)
                    scale=rng.uniform(.72,1.072)
                    y=.073+rng.uniform(-.002,.002)
                    a,b=s-span/2+.059,s+span/2-.059
                    points=[p(a,y-.015,h+.024),p(b,y-.015,h+.024),p(b,y+.017,h-.024),p(a,y+.017,h-.024)]
                    m.prism(points,p(a,0,h-.008)-p(a,0,h),kit.PAINT,tag,
                            uv=w.surface(kit.PAINT),weather=w.weather,tint=tuple(c*scale for c in paint))
        else:
            dx=(span-.132)/5
            for j in range(5):
                piece((j-2)*dx,-.011,0,dx-.003,.026,height-.168,
                      tuple(c*rng.uniform(.63,1.022) for c in paint))
            strut(tag,kit.PAINT,(s-side*(span/2-.064),.088,mid-height*.366),
                  (s+side*(span/2-.064),.088,mid+height*.366),.047,paint)
        if not closed:
            piece(0,-.047,-height*.32,.031,.064,.074,metal,kit.SHEET)
            piece(0,.028,-height*.32,.034,.014,.074,metal,kit.SHEET)

    for index,state in plan["shutters"].items():
        for side in (-1,1):
            shutter(w.openings[index],index,side,state=="shut" or state=="half" and side==1)
    for index in plan["boxes"]:
        tag=f"box/{index}"
        o=w.openings[index]
        x,z=o.mid,o.bottom-.142
        for side in (-1,1):
            board(tag,kit.SHEET,x+side*.37,.167,z-.099,.037,.342,.026,metal)
            strut(tag,kit.SHEET,(x+side*.37,.003,z-.295),(x+side*.37,.287,z-.107),.023,metal)
            board(tag,kit.TIMBER,x,.21+.103*side,z,1.075,.026,.175,wood)
            board(tag,kit.TIMBER,x+.523*side,.21,z,.027,.184,.175,wood)
        board(tag,kit.TIMBER,x,.21,z-.022,1.024,.184,.13,(.082,.059,.038))
        # Dormant stems and seed heads, not a repeating row of summer flowers.
        rng=Random(seed(plan["key"],tag))
        for j in range(rng.randrange(10,22)):
            s=x+rng.uniform(-.467,.467)
            d=rng.uniform(.162,.258)
            h=rng.uniform(.113,.262)
            root=(s,d,z+.039)
            tip=(s+rng.uniform(-.098,.098),d+rng.uniform(-.075,.074),z+h)
            strut(tag,kit.TIMBER,root,tip,.007,(.49,.37,.182))
            if j%3==1:
                board(tag,kit.TIMBER,*tip,.019,.021,.034,(.285,.238,.103))
    if plan["rack"]:
        # Galvanised hood over the workroom and a pair of braced, empty drying rails.
        x=w.openings[0].mid
        for side in (-1,1):
            s=x+side*.732
            strut("hood",kit.SHEET,(s,.002,2.574),(s,.728,2.406),.048,metal)
            strut("hood",kit.SHEET,(s,.008,2.124),(s,.598,2.423),.035,metal)
        for j in range(18):
            a=x-.936+j*.104
            b=a+.104
            points=[p(a,0,2.612),p(b,0,2.612),p(b,.81,2.428),p(a,.81,2.428)]
            m.prism(points,p(x,0,2.58)-p(x,0,2.61),kit.SHEET,"hood",
                    uv=w.surface(kit.SHEET),weather=w.weather,tint=(.47,.495,.514))
            strut("hood",kit.SHEET,(a,0,2.62),(a,.81,2.437),.018,(.33,.361,.378))
        for x in (8.78,11.615):
            strut("rail",kit.SHEET,(x,0,2.46),(x,.55,2.46),.026,metal)
            strut("rail",kit.SHEET,(x,0,2.15),(x,.49,2.46),.026,metal)
        for y in (.256,.535):
            def line(i):
                return (8.78+2.835*i/15,y,2.467-.124*math.sin(i*math.pi/15))
            for i in range(15):
                strut("line",kit.TIMBER,line(i),line(i+1),.006,wood)
                if i in (1,2,5,12):
                    board("peg",kit.TIMBER,*line(i),.026,.021,.084,(.851,.761,.607))
    return m
