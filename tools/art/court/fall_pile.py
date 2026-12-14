"""Fallen masonry, split joists and sheet fragments on the measured floor and outside it."""
from math import sin,cos,pi,sqrt
from home_mesh import add,mul,unit,cross
from fall_roof import BEAM,CEMENT,corrugation

# key, first state, centre x/y, foundation level, long and short radii, depth, rotation
HEAPS=(
 ("corner",1,-.39,7.29,.001,1.15,.624,.238,1.79),
 ("north",1,1.741,8.395,.001,1.51,.518,.186,-.27),
 ("parlour",2,1.982,6.712,3.003,1.774,1.116,.486,.09),
 ("eaves",2,3.137,8.631,.001,2.143,.973,.572,.095),
 ("hall",3,2.627,5.277,.157,3.184,2.228,1.293,1.04),
 ("bay",3,5.061,7.632,.15,2.386,1.428,1.054,.11),
 ("flank",3,-.533,5.951,.001,2.171,1.058,.896,-1.311),
 ("street",3,.13,.336,.001,1.732,1.289,.976,.285),
 ("kitchen",4,5.847,2.142,.15,3.188,2.024,1.513,-.18),
 ("inner",4,9.17,4.273,.15,3.614,2.474,1.903,1.33),
 ("front",4,1.578,2.852,.15,2.17,1.577,1.142,1.69),
 ("north wing",4,12.534,7.45,.15,3.357,1.696,.912,-.321),
 ("back",4,15.28,4.473,.15,2.874,2.381,1.208,-.119),
 ("end",4,18.766,5.42,.15,2.411,1.254,.847,1.073),
 ("south",4,6.519,-.22,.0,4.194,1.199,.584,.061),
 ("return",4,15.577,1.892,.0,2.655,1.016,.664,.143))


def shard(m,r,centre,size,angle,pitch,material,tint):
    # Clip two corners to leave a rough, thick fracture instead of a flat decal.
    a,b,h=size
    horizontal=(cos(angle),sin(angle),0.)
    long=add(mul(horizontal,cos(pitch)),(0.,0.,sin(pitch)))
    side=(-sin(angle),cos(angle),0.)
    up=cross(long,side)
    points=[]
    for l,w in ((-.5,-.49),(.32,-.5),(.5,-.16),(.5,.47),(-.24,.5),(-.5,.21)):
        p=add(centre,add(mul(long,a*(l+r.uniform(-.049,.049))),mul(side,w*b)))
        points.append(add(p,mul(up,-h*.57)))
    m.prism(points,mul(up,h),material,tint)


def pile(m,spec):
    tag,first,x,y,z,a,b,h,yaw=spec
    r=m.stream("debris/"+tag)
    m.begin(None,"fall/"+tag)
    scale=1.+min(m.stage-first,2)*.33
    h*=scale
    a*=sqrt(scale)
    b*=sqrt(scale)
    def spot(t,angle):
        u,v=t*a*cos(angle),t*b*sin(angle)
        return (x+u*cos(yaw)-v*sin(yaw),y+v*cos(yaw)+u*sin(yaw),
                z+h*(1.-t**1.91)*(.94+.181*sin(angle*3+t)+.129*cos(7*angle-t))-.057)
    # The rubble core drops below the supporting surface at its rim.
    n=19
    rows=[]
    for j,t in enumerate((.062,.314,.543,.761,1.)):
        ring=[]
        for k in range(n):
            ring.append(len(m.points))
            m.points.append(spot(t*r.uniform(.938,1.084),2*pi*k/n))
        if rows:
            for k in range(n):
                l=(k+1)%n
                prev=rows[-1]
                shade=mul((.168,.138,.118),r.uniform(.519,1.083))
                m.face([prev[k],ring[k],ring[l]],"Brick",shade)
                m.face([prev[k],ring[l],prev[l]],"Brick",shade)
        rows.append(ring)
    for j in (0,-1):
        t=len(m.points)
        m.points.append((x,y,z+(.97*h-.049 if j==0 else -.19)))
        for k in range(n):
            ids=(t,rows[j][k],rows[j][(k+1)%n])
            m.face(ids if j==0 else ids[::-1],"Mineral",(.193,.141,.107))
    # Sample the actual core triangles so fragments sit on the uneven pile.
    def on_top():
        j=r.choices((0,1,2,3),weights=(.11,.2,.283,.407))[0]
        k=r.randrange(n)
        l=(k+1)%n
        p=m.points[rows[j][k]]
        q=m.points[rows[j+1][l]]
        v=m.points[rows[j+1][k] if r.random()<.5 else rows[j][l]]
        f,g=r.random(),r.random()
        if f+g>1:
            f,g=1-f,1-g
        return add(mul(p,1.-f-g),add(mul(q,f),mul(v,g)))
    for k in range(int(26+28*a*b)):
        centre=on_top()
        angle=r.random()*pi
        pitch=r.uniform(-.718,.731)
        f=r.random()
        if f<.47:
            mat,tint="Brick",r.choice(((.459,.193,.089),(.312,.127,.067),(.36,.239,.154)))
            size=(r.uniform(.117,.381),r.uniform(.083,.198),r.uniform(.059,.167))
        elif f<.66:
            mat,tint="Lime",(.553,.387,.281)
            size=(r.uniform(.135,.493),r.uniform(.105,.333),r.uniform(.05,.117))
        elif f<.85:
            mat,tint="Mineral",(.281,.247,.193)
            size=(r.uniform(.076,.353),r.uniform(.053,.21),r.uniform(.041,.134))
        elif f<.93:
            mat,tint="Oak",BEAM
            size=(r.uniform(.458,1.389),r.uniform(.045,.117),r.uniform(.049,.083))
        else:
            mat,tint="Mineral",CEMENT
            size=(r.uniform(.315,.891),r.uniform(.215,.499),.033)
        shard(m,r,centre,size,angle,pitch,mat,mul(tint,r.uniform(.63,1.208)))
    if h>.62:
        for _ in range(6):
            u,v=on_top(),on_top()
            if (u[0]-v[0])**2+(u[1]-v[1])**2>.75:
                m.beam(u,v,.092,.148,"Oak",mul(BEAM,r.uniform(.574,1.193)))
    if tag in ("parlour","landing","inner","bay","lobby","end","south","flank","kitchen","back"):
        # Broken sheets rest across an uneven pile. One end has slipped
        # downhill. Snap the tips across the ribs at different lengths.
        for j in range(2 if h>1 else 1):
            angle=r.uniform(-pi,pi)
            toe=spot(.82,angle)
            head=spot(.19,angle+.36)
            axis=unit(cross((0,0,1),add(toe,mul(head,-1.))))
            strips=[]
            for k in range(r.randrange(12,24)):
                rib=add(mul(axis,(k-8)*.046),(0,0,.067+.027*sin(k*pi*.5)))
                def p(t):
                    return add(rib,add(mul(head,1.-t),mul(toe,t)))
                strips.append((p(r.uniform(-.078,.091)),p(.76+.17*sin(k*.33)+r.uniform(-.061,.083))))
            corrugation(m,-1,strips,mul(CEMENT,r.uniform(.55,.924)))


def debris(m):
    if m.stage==3:
        pile(m,("landing",3,6.44,2.116,3.014,2.243,1.382,.601,.11))
        pile(m,("study",3,7.228,5.014,3.014,1.511,.687,.42,-.104))
        pile(m,("lobby",3,2.014,4.591,.15,1.852,1.614,1.899,.53))
    for spec in HEAPS:
        if m.stage>=spec[1] and (spec[0]!="parlour" or m.stage==2):
            pile(m,spec)
    if m.stage<1:
        return
    m.begin(None,"fall/apron")
    # Keep the front path clear of the overspill at the west door.
    for tag,x,y,a,b,count in (("front",-.82,6.84,.52,.981,31),("side",2.227,8.649,.861,.521,29)):
        r=m.stream("fall/"+tag)
        for _ in range(count*m.stage):
            px=x+a*r.gauss(0,1)
            py=y+b*r.gauss(0,1)
            if px<0 and 1.81<py<4.17 or px< -2.67 or py>10.85:
                continue
            f=r.uniform(.038,.245)
            shard(m,r,(px,py,.016),(f,f*r.uniform(.4,.84),f*.45),r.random()*pi,
                  r.uniform(-.2,.2),"Brick",mul((.337,.167,.088),r.uniform(.46,1.13)))
    if m.stage<3:
        return
    m.begin(None,"fall/beams")
    for a,b in (((.21,1.535,3.049),(-1.17,4.623,.032)),((.437,4.605,.167),(3.609,7.935,1.04)),
                ((4.562,8.274,.074),(1.355,9.13,.032)),((1.32,1.727,.14),(3.,4.073,2.58))):
        if m.stage==4 and max(a[2],b[2])>2:
            continue
        m.beam(a,b,.123,.185,"Oak",(.116,.071,.044))
