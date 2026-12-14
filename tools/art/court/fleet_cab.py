"""Coachwork for the road fleet. The frame, rebate, rubber and pane share one contour."""
from math import sin,cos,tau,pi
from mathutils import Vector


def round_loop(corners,amount):
    pts=list(map(Vector,corners))
    for j,p in enumerate(pts):
        prev,nxt=pts[j-1],pts[(j+1)%len(pts)]
        r=min(amount,(p-prev).length*.36,(p-nxt).length*.36)
        a=p+(prev-p).normalized()*r
        b=p+(nxt-p).normalized()*r
        for t in (0,.25,.5,.75,1):
            yield a*(1-t)**2+p*(2*t*(1-t))+b*t*t


def frame(m,project,normal,outer,inner,radius=.061,bolts=True):
    # A full surround with a raised rolled edge and an inset dark laminated face.
    normal=Vector(normal)
    def ring(vertices,f,z):
        return [Vector(project(*p))+normal*z for p in round_loop(vertices,f)]
    a,b,c,d=outer
    outer=[a,Vector(a).lerp(Vector(b),.55),b,c,Vector(c).lerp(Vector(d),.4),d]
    edge=ring(outer,.009,0)
    cx,cy=[sum(a)/len(inner) for a in zip(*inner)]
    def inset(r,z):
        loop=[(x+r*(cx-x)/max(.21,abs(cx-x)),y+r*(cy-y)/max(.18,abs(cy-y))) for x,y in inner]
        return ring(loop,radius-r*.42,z)
    def band(a,b,k):
        for i in range(len(a)):
            m.poly([a[i-1],a[i],b[i],b[i-1]],kind=k)
    band(edge,ring(outer,.009,-.061),16)
    for r,z,k in [(-.023,.001,1),(-.018,.016,16),(-.012,.023,1),(0,.024,1),
                  (.005,.017,2),(.016,.016,3),(.024,.006,3),(.027,-.024,16)]:
        inner_edge=inset(r,z)
        band(edge,inner_edge,k)
        edge=inner_edge
    m.poly(edge,kind=7)
    if bolts:
        for i in (0,2,3,5):
            x,y=inner[i]
            p=Vector(project(x+(x-cx)*.067,y+(y-cy)*.155))
            m.tube(p,p+.011*normal,.009,6,n=6)


def cabin(m,p,back,cab,roof,bonnet,belt,h,doors,car):
    w=m.w
    z0=belt-.014
    top=h-.102
    hc=top-z0
    utility=m.key in ('dsa_pickup','scu_technical')
    soft=m.team in ('iof','dsa','scu') and car
    military=m.team in ('adc','psa')
    rake=.161 if soft else .119
    def width(z):return w-.012-rake*(z-z0)/hc
    def wind(y,z):return (bonnet+(roof-bonnet)*(z-z0)/hc+(.0 if utility else .033)*(1-abs(y)/w),y,z)
    rear=back+.272 if soft else p
    for s in (-1,1):
        def side(x,z):return (x,s*width(z),z)
        cuts=[(back,rear)]
        if back<cab-.3:cuts.append((cab+.025,cab+.025+(0 if soft else .053)))
        if doors==2:
            seam=(cab+bonnet)/2
            cuts.append((seam,min(seam+(.008 if soft else -.035),roof-.428)))
        cuts.append((bonnet,roof))
        for i,((a,b),(c,d)) in enumerate(zip(cuts,cuts[1:])):
            ends=[(a+.004,z0),(c-.004,z0),(d-.004,top),(b+.004,top)]
            rear_pane=len(cuts)==4 and i==0
            if rear_pane and military:
                # A narrow quarter light set into a solid rear shoulder.
                a+=.167
                b+=.064
                c-=.324
                d-=.263
            low=z0+(.102 if military else .068)+(.109 if rear_pane and military else 0)
            high=top-(.049 if soft else .063)
            lip=.058 if soft else .081
            bl=a+(b-a)*(low-z0)/hc+lip
            br=c+(d-c)*(low-z0)/hc-lip
            tl=b-(b-a)*.092+lip
            tr=d-(d-c)*.117-lip
            # Six corners let the back of a window kick upwards over the pillar.
            notch=.133 if m.team=='psa' and i==1 else .044 if soft else .014
            step=.084 if m.team=='psa' else .009
            inner=[(bl+notch,low),(br,low+step),(tr+(br-tr)*.18,high-.074),
                   (tr,high),(tl,high),(bl+(tl-bl)*.23,low+notch)]
            frame(m,side,(0,s,.15),ends,inner,.113 if soft else .043,not soft)
            m.line([side(*ends[0]),side(*ends[-1])],.009,2)
            m.line([side(a,z0),side(c,z0)],.016,16)
            if not rear_pane:
                for z in (z0+.061,top-.035):
                    u=a+(b-a)*(z-z0)/hc+.039
                    m.tube(side(u,z),(u,s*(width(z)+.014),z),.011,6,n=6)
        # Raked windscreen halves meet at a narrow pillar and share a cowl.
        def screen(y,z):return wind(s*y,z)
        high=top-.062
        end=width(top)
        start=width(z0)
        outer=[(0,z0),(start,z0),(end,top),(0,top)]
        inner=[(.029,z0+.064),(.49*w,z0+.071),(start-.098,z0+.092),
               (end-.063,high-.018),(.57*w,high),(.029,high)]
        n=Vector((1,0,(bonnet-roof)/hc)).normalized()
        if utility:
            if s==1:
                frame(m,wind,n,[(-start,z0),(start,z0),(end,top),(-end,top)],
                      [(-start+.061,z0+.041),(start-.061,z0+.041),(end-.041,high-.039),
                       (end-.073,high+.024),(-end+.073,high+.024),(-end+.041,high-.039)],.102,False)
        else:frame(m,screen,n,outer,inner,.083 if soft else .052)
        m.line([side(bonnet,z0),side(roof,top)],.034,1)
        m.line([wind(0,z0),wind(start*s,z0)],.022,2)
        m.line([wind(0,top),wind(end*s,top)],.027,1)
        def wiper(y,z,f):return Vector(screen(y*w,z0+hc*z))+n*f
        m.tube(wiper(.216,.067,0),wiper(.216,.067,.052),.031,2,n=14)
        m.line([wiper(.216,.064,.052),wiper(.28,.123,.064),wiper(.631,.228,.062),
                wiper(.66,.228,.029)],.012,2)
        m.line([wiper(.367,.175,.031),wiper(.66,.228,.029),wiper(.862,.267,.029)],.014,3)
        m.line([wiper(.413,.187,.038),wiper(.653,.239,.052),wiper(.803,.261,.037)],.007,6)
    # Crown follows a rolled perimeter with eased corners and a drip rail.
    def crown(f,z):
        dy=width(top)-f
        return list(round_loop([(rear+f,-dy,z),(roof-f,-dy,z),(roof-f,dy,z),(rear+f,dy,z)],
                               (.182 if soft else .081)+f*.22))
    rim=crown(-.018,top-.023)
    m.poly(rim[::-1],kind=16)
    for f,z,k in [(-.033,top+.001,2),(-.031,top+.025,1),(-.014,top+.037,1),
                  (-.005,h-.049,16),(.028,h-.026,1),(.119,h-.003,1),(.213,h+.006,1)]:
        dst=crown(f,z)
        for i in range(len(dst)):m.poly([rim[i-1],rim[i],dst[i],dst[i-1]],kind=k)
        rim=dst
    m.poly(rim,kind=1)
    m.sheet([(back,-width(z0),z0),(back,width(z0),z0),
             (rear,width(top),top),(rear,-width(top),top)],(.048,0,0),16,False)
    m.box(((back+bonnet)*.5,0,belt-.076),(bonnet-back,2*w-.074,.147),1)
    for side in (-1,1):
        x=roof-.498
        # Soft seat backs and headrests seen through dusty glass.
        for j in range(doors):
            for dx,dy,z,dz in [(.117,.534,.104,.374),(.141,.282,.317,.198)]:
                v=x-j*.877
                loop=list(round_loop([(v,side*w*.49+y*dy,belt+z+t*dz) for y,t in
                    [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]],.061))
                m.sheet(loop,(-dx,0,0),3,False)
        m.line([(roof-.036,side*w*.515,top-.063),(roof-.029,side*w*.517,top-.122),
                (roof+.084,side*w*.488,top-.122)],.022,16)
    m.box((bonnet-.18,0,z0+.026),(.282,1.55,.075),3)
    if utility:
        for i in (-2,-1,0,1,2):m.line([(rear+.19,i*.24,h+.009),(roof-.184,i*.24,h+.009)],.013,1)
        for s in (-1,1):
            m.line([(rear+.1,.671*s,h-.005),(rear+.181,.683*s,h+.049),(roof-.191,.683*s,h+.049),
                    (roof-.106,.671*s,h-.005)],.021,2)
        return
    if car and m.key not in ('scu_technical','edp_ltv'):
        rack(m,rear,roof,h)


def rack(m,a,b,h):
    left=a+.137
    span=(b-a)*.754
    for s in (-1,1):
        for i in (0,.5,1):
            x=left+span*i
            m.box((x,s*.632,h+.057),(.107,.077,.136),16)
            m.line([(x,s*.623,h+.083),(x,s*.713,h+.123),(x,s*.713,h+.33)],.019)
        for z in (.103,.326):
            path=list(round_loop([(left,-.714,h+z),(left+span,-.714,h+z),(left+span,.714,h+z),
                                  (left,.714,h+z)],.092))
            m.line(path+[path[0]],.016)
    for j in range(7):
        m.box((left+span*(j+.5)/7,0,h+.103),(.097,1.409,.038),16)
    for j in (-1,1):
        x=left+span*(.26 if j<0 else .735)
        length=span*.435
        if m.team in ('adc','psa','dsa') and j>0:
            m.box((x,0,h+.263),(length,1.141,.285),16)
            m.box((x,0,h+.414),(length+.031,1.161,.043),1)
            for k in (-1,1):
                u=x+k*length*.306
                m.line([(u,-.581,h+.131),(u,-.593,h+.452),(u,.593,h+.452),(u,.581,h+.133)],.019,2)
                m.box((u,-.602,h+.346),(.074,.025,.104),6)
            m.handle(x,-.099,h+.441)
        else:
            for k in (-1,1):
                m.bag(x,k*.296,h+.294,length,.569,.442,j*8+k)
            for i in (-1,1):
                u=x+i*length*.299
                m.line([(u,-.716,h+.315),(u,-.461,h+.493),(u,-.201,h+.517),
                        (u,.362,h+.516),(u,.715,h+.319)],.016,13)


def utility_front(m,a,belt,floor):
    # Rounded old pickup body with a narrow painted grille, continuous bonnet
    # pressings and two rectangular lamps tucked into the front corners.
    w=m.w
    l=m.l
    nose=l-.072
    a-=.076
    z=belt-.081
    for s in (-1,1):
        def panel(t,f):
            k=f**6
            return (a+(nose-a)*t-.123*k*t, s*f*(w-.02-t*.034),
                    belt+.103-.144*t*t-.025*f*f-.097*k)
        for j in range(12):
            for i in range(10):
                patch=[panel((i+u)/10,(j+v)/12) for u,v in ((0,0),(1,0),(1,1),(0,1))]
                m.poly(patch,kind=1)
                if i==9:
                    m.poly([patch[1],patch[2],(patch[2][0],patch[2][1],z-.135),
                            (patch[1][0],patch[1][1],z-.135)],kind=1)
                if j==11:
                    m.poly([patch[2],patch[3],(patch[3][0],patch[3][1],1.012),
                            (patch[2][0],patch[2][1],1.012)],kind=1)
        for f,r,k in ((.557,.009,1),(.792,.007,2)):
            m.line([panel(i/16,f) for i in range(17)],r,k)
        m.line([panel(1,i/16) for i in range(17)],.01,2)
        def lens(d,y,z):
            return (nose+.046+d-.337*(y-.581),s*y,z)
        for t,offset,k in ((0,0,16),(.019,.017,6),(.031,.022,7)):
            loop=list(round_loop([lens(offset,y,h) for y,h in
                      [(.49+t,z-.251+t),(.976-t,z-.247+t),(.961-t,z-.053-t),(.496+t,z-.019-t)]],.05))
            m.sheet(loop,(-.117,0,0),k,False)
        for i in range(12):
            y=.549+i*.029
            m.line([lens(.026,y,z-.084),lens(.026,y,z-.201)],.007,14 if i%3 else 6)
        m.line([lens(.03,.88,z-.067),lens(.03,.88,z-.21)],.025,14)
        # Wrap the bumper around the wings and down to a dark lower valance.
        for j,(h,k) in enumerate(((floor+.053,2),(z-.505,16),(z-.382,1))):
            loop=list(round_loop([(nose-.233,0,h),(nose+.11,0,h),(nose+.125,s*.682,h),
                  (nose-.067,s*(w+.021),h),(nose-.413,s*(w+.021),h),(nose-.274,s*.588,h)],.087))
            m.sheet(loop,(0,0,.12 if j else .155),k,False)
        m.line([(nose-.322,s*(w-.017),z-.026),(nose-.169,s*(w-.014),z-.03)],.018,14)
        m.line([(a+.284,s*(w-.023),z-.11),(a+.376,s*(w-.023),z-.112)],.017,6)
        m.box((nose+.072,s*.611,z-.439),(.128,.187,.081),3)
    m.box((nose-.191,0,(floor+z+.113)/2),(.355,2*w-.194,z-floor-.133),1)
    m.box((nose-.012,0,z-.149),(.124,1.016,.294),3)
    for i in range(28):
        y=-.454+i*.0336
        m.line([(nose+.054,y,z-.274),(nose+.054,y,z-.023)],.006,16)
    for i in range(4):
        m.box((nose+.067,0,z-.253+i*.074),(.045,.985,.022),6 if i in (0,3) else 2)
    m.box((nose+.121,0,z-.441),(.022,.41,.086),3)


def pickup_bed(m,h,a,b,axle):
    w=m.w
    top=h+.276
    m.box(((a+b)*.5,0,h-.047),(b-a,2*w-.132,.145),16)
    for s in (-1,1):
        y=w*s
        # One stamped side with the arch and rear corner cut out.
        pts=[(a,y,top),(a,y,.617),(axle-.524,y,.617)]
        pts.extend((axle-.524*cos(i*pi/18),y,.552+.508*sin(i*pi/18)) for i in range(1,18))
        pts.extend([(axle+.527,y,.623),(b,y,.623),(b,y,top)])
        m.sheet(pts,(0,-s*.072,0))
        m.line([(a,y,top),(b,y,top)],.026,1)
        for k in (0,1):m.line([(a,y,top-.074-.034*k),(b,y,top-.074-.034*k)],.009,16)
        m.box((a+.012,s*(w-.057),h+.012),(.123,.124,.363),8)
        m.box((a+.012,s*(w-.055),h+.067),(.127,.129,.061),6)
        m.line([(a+.047,y,top-.094),(a+.047,y,top+.029),(a+.329,y,top+.068),
                (b-.568,y,top+.069),(b-.307,y,top+.111),(b-.073,y,top+.014)],.019,2)
        path=[(a+.187,s*.872,top),(b-.329,s*.855,top+.594),(b-.183,s*.743,top+.697),(b-.181,0,top+.697)]
        m.line(path,.042,16)
        m.line([(b-.105,s*.882,top),(b-.183,s*.743,top+.697)],.047,2)
        for f in (.282,.544):
            m.line([(b-.134,s*f,top),(b-.196,s*f,top+.684)],.019,2)
        # Two canvas bundles cinched into the bed, below the top of the hoop.
        m.bag(a+.806,s*.433,h+.345,1.254,.802,.626,4+s)
        for x in (a+.337,a+1.17):
            m.line([(x,y,h+.253),(x+.089,s*.624,h+.674),(x+.102,s*.283,h+.69),
                    (x+.087,0,h+.628)],.017,13)
    m.box((a,0,h+.14),(.073,1.879,.281),1)
    m.box((a-.048,0,h+.177),(.041,.284,.068),3)
