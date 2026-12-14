"""Wheeled vehicles built from the art boards. Maintain usable passenger space."""
from math import tau,cos,sin,pi
from mathutils import Vector
from fleet_surface import Panel,materials
from fleet_design import ROAD
from fleet_tracks import hull,rear,upper_group,wheel
from yard_data import BUSES,TRUCKS
from yard_parts import figure

def rolling(row,mat,layout,m,axles,r):
    for j,x in enumerate(axles):
        a=Panel(row,mat,layout)
        y=m.w-.228
        for s in (-1,1):
            u=layout[7][j]
            if m.key=='dsa_logistics':u=768-u
            q=min(r*m.scale[0],r*m.scale[1])*.998
            if m.key=='dsa_logistics':q=49;u=(604,486,123)[j]
            wheel(a,0,0,s,r,y,.174 if r<.51 else .21,(u,layout[2]-q,q),True)
        a.tube((0,-y,0),(0,y,0),.098,2,n=12)
        obj=a.finish('Axle '+str(j+1),0)
        obj.location=(x,0,r)
        for s in (-1,1):
            pts=[(x+r*dx,r*(1+dz)) for dx,dz in ((-1.131,.13),(-.968,.705),(-.621,1.119),
                  (.52,1.119),(.947,.728),(1.141,.133))]
            if m.src in ('patrol','scout') and m.team in ('scu','dsa','iof'):
                pts=[(x-1.125*r*cos(t*pi/16),r*(1.107+1.022*sin(t*pi/16))) for t in range(17)]
            for (u,v),(q,t) in zip(pts,pts[1:]):
                m.sheet([(u,(m.w+i)*s,v) for i in (-.493,.045)]+[(q,(m.w+i)*s,t) for i in (.045,-.493)],
                        (0,0,.042),16,False)
                if m.src not in ('wheels','carrier'):
                    top=(2.26*r)
                    m.sheet([(u,s*(m.w+.006),v),(q,s*(m.w+.006),t),
                             (q,s*(m.w-.025),top),(u,s*(m.w-.025),top)],(0,-s*.063,0),1,False)
            m.line([(u,(m.w+.052)*s,v+.02) for u,v in pts],.025,1)
            for u,v in pts[1:-1:2]:
                m.tube((u,s*(m.w+.047),v+.022),(u,s*(m.w+.083),v+.022),.014,6,n=6)
            if j==0:m.box((x-r*1.097,y*s,r*.79),(.067,.421,r*.812),3)


def glass(m,pts,delta):
    m.sheet(pts,delta,7,False)
    m.line(pts+[pts[0]],.024,3)


def boarding(row,layout,m,mat,states):
    l,w,h=m.l,m.w,m.h
    carrier=row['role'] in ('ifv','apc')
    hull(m,carrier,True)
    if carrier:rear(row,mat,layout,m,states)
    if row['role']!='apc':upper_group(row,mat,layout,m,states)
    else:
        for s in (-1,1):
            x=.31 if s<0 else -.814
            m.tube((x,s*.463,h-.066),(x,s*.463,h+.053),.381,16,n=32)
            m.tube((x,s*.463,h+.051),(x,s*.463,h+.077),.329,1,n=32)
            m.handle(x,s*.47,h+.083)
            if m.team in ('scu','iof'):
                m.basket(-l+.974,s*.863,h+.06,1.533,.664,.409)
                m.bag(-l+.805,s*1.481,h-.192,1.084,.414,.48,2)
            elif m.team=='dsa':m.bag(-l+.783,s*.334,h+.244,1.423,.626,.423,1)
            else:m.vent(-.726,s*1.05,h,.773,.464)
            x=.166
            y=s*(w+.107)
            a=[(x+u,y,v) for u,v in [(-.48,.721),(.328,.721),(.517,1.133),(.517,h-.331),
                                    (.412,h-.229),(-.391,h-.229),(-.48,h-.365)]]
            m.sheet(a,(0,-s*.175,0))
            m.line(a+[a[0]],.026,2)
            m.box((x-.289,y+s*.03,1.679),(.054,.071,.227),2)
            for k in (-1,1):m.box((x+.493,y+s*.03,1.565+k*.358),(.184,.097,.091),16)
            m.line([(x+u,s*v,z) for u,v,z in [(-.483,w-.142,.697),(-.43,w+.112,.585),
                    (.302,w+.112,.585),(.391,w-.117,.724)]],.032)
    for s in (-1,1):
        def roof(u):
            return h-.1*h*(u-.67)/(.68*l-.67)
        # Roof lip and recessed glass follow the sloping cab.
        def visor(u,v):
            return (u,s*v,roof(u)+.033+(1.986-u)*.181)
        from fleet_cab import frame
        frame(m,visor,(.29,0,.95),[(1.409,.045),(1.959,.045),(1.959,.969),(1.409,.912)],
              [(1.482,.128),(1.882,.128),(1.882,.418),(1.849,.857),(1.487,.813),(1.482,.578)],.071)
        for y in (.042,.912):
            m.sheet([visor(1.41,y),visor(1.96,y),(1.96,s*y,roof(1.96)-.016),
                     (1.41,s*y,roof(1.41)-.023)],(0,.048*s,0),16,False)
        m.sheet([visor(1.41,.045),visor(1.41,.912),(1.312,s*.912,roof(1.31)-.031),
                 (1.312,s*.045,roof(1.31)-.031)],(-.017,0,-.032),1,False)
        m.line([(1.96,s*(w-.22),roof(1.96)-.102),(2.03,s*(w+.093),roof(2.03)+.077),
                (1.91,s*(w+.146),h+.105)],.021)
        m.box((1.91,s*(w+.146),h+.154),(.086,.186,.279),2)
        m.box((1.863,s*(w+.146),h+.154),(.026,.167,.236),7)
        if m.team=='scu':
            m.bag(-l+.914,s*(w+.093),h-.383,.897,.283,.545,4)
        if m.team=='edp':
            m.basket(-l+.758,s*1.174,h-.062,1.338,.576,.46)
        if m.team=='iof':m.cloth(-l+.188,w+.044,h+.228,1.248,.863,s)


def road(row):
    mat=materials(row)
    layout=ROAD[row['id']]
    m=Panel(row,mat,layout)
    states={}
    axles=[(a-m.origin[0])/m.scale[0] for a in layout[7]]
    if m.src in ('carrier','wheels'):
        r=min(.579,min(b-a for a,b in zip(axles,axles[1:]))*.449)
        rolling(row,mat,layout,m,axles,r)
        boarding(row,layout,m,mat,states)
        m.finish('Personnel compartment' if row['role'] in ('ifv','apc') else 'Fixed | Lower hull')
    else:
        r=min(.511,m.l-axles[-1]-.144) if m.src in ('patrol','scout') else .601
        if m.src=='scout':r=.465
        if m.src in ('special','service'):axles[-1]=m.l-1.34
        r=min(r,min(b-a for a,b in zip(axles,axles[1:]))*.461)
        rolling(row,mat,layout,m,axles,r)
        body(row,mat,layout,m,axles,r)
        m.finish('Cab and chassis',.005)
    return states


def payload(m,row,limit=None):
    # Closed travel studies only. Keep overhead silhouettes clear of each other.
    l,w,h=m.l,m.w,m.h
    if row['role']=='hq':
        m.vent(-1.966,0,h,.857,1.768)
        m.basket(-.742,0,h,1.268,2,.394)
        for s in (-1,1):
            m.tube((-l+.22,.901*s,h-.168),(-l+.22,.901*s,h+.826),.013,2)
            x=.05
            m.sheet([(x+u,s*(w+.093),v) for u,v in ((-.452,.739),(.451,.739),(.451,h-.281),(-.452,h-.281))],
                    (0,-s*.128,0),1,False)
            m.box((x,s*(w+.184),.717),(.888,.266,.09),2)
            m.box((x-.325,s*(w+.154),1.482),(.071,.092,.31),6)
        return
    a,b=-l+.23,limit if limit is not None else l-1.352
    x=(a+b)/2
    span=b-a
    m.box((x,0,h+.106),(span,2*w-.305,.23),16)
    if row['role']=='ew':
        m.box((x,0,h+.934),(span,w*1.87,1.64),1)
        for s in (-1,1):
            y=s*(w-.039)
            m.sheet([(u,y,z) for u,z in [(a,h+.121),(b,h+.121),(b,h+1.729),(a,h+1.729)]],(0,-s*.102,0))
            for j in range(9):m.line([(a+1.48,y+s*.08,h+j*.207),(a+2.05,y+s*.08,h+j*.207)],.017)
            for u in (1.48,2.05):m.line([(a+u,y+s*.08,h),(a+u,y+s*.08,h+1.991)],.021)
            m.line([(a,s*.929,h+1.73),(a,s*.929,h+2.01),(b,s*.929,h+2.01),(b,s*.929,h+1.73)],.022)
        m.vent(x,.514,h+1.771,.912,.678)
        return
    if m.key in ('scu_artillery','dsa_artillery'):
        m.box((x-.295,0,h+.753),(span*.737,w*1.757,1.012),1)
        for s in (-1,1):
            pts=[(x+u*span,s*(w-.067),h+v) for u,v in [(-.461,.197),(.341,.197),(.342,1.16),(-.294,1.352),(-.443,.949)]]
            m.sheet(pts,(0,-s*.229,0))
            if m.team=='scu':
                m.bag(x-.613,s*.773,h+1.386,span*.471,.641,.524,0)
                m.cloth(a+.26,w-.026,h+1.493,span*.496,.918,s)
            else:
                for j in range(3):
                    u=x-.295*span+j*.303
                    m.line([(u,s*(w-.055),h+.436),(u+.071,s*(w-.055),h+1.144)],.023,16)
                m.vent(x-1.134,s*.58,h+1.264,.96,.716)
        m.tube((x,0,h+1.096),(l-.257,0,h+1.957),.119,2,n=32)
        return
    broad=m.key in ('edp_rocket_launcher','psa_artillery')
    slope={'adc':.089,'psa':.048,'edp':.019,'scu':.062,'iof':.128,'dsa':.013}[m.team]
    # Use different travelling outlines and exposed lengths per faction.
    n=2 if m.key in ('psa_artillery','iof_air_defence') else 1
    if m.key=='psa_loiter_launcher':
        m.basket(a+.598,0,h+.237,1.106,w*1.693,.654)
        a+=1.29
        # The concept's long enclosed crew cab and contrasting low tail
        # were lost in the common tray, making this look like the freight truck.
        old=b
        b-=1.419
        m.box((old-.679,0,h+.777),(1.333,w*1.826,1.176),1)
        for s in (-1,1):
            y=s*(w-.078)
            m.sheet([(u,y,h+v) for u,v in ((old-1.358,.215),(old,.215),(old,1.348),(old-1.112,1.348))],(0,-s*.097,0))
            for i in range(7):
                m.box((old-.72,y+s*.031,h+.727+.064*i),(.834,.062,.026),2)
        m.vent(old-.667,0,h+1.369,.738,1.671)
        span=b-a
        slope=.139
    if m.key in ('scu_air_defence','adc_air_defence','dsa_air_defence','psa_air_defence'):
        b-=1.25
        span=b-a
        slope={'adc':.12,'scu':.196,'dsa':.048,'psa':.168}[m.team]
        m.basket(b+.566,0,h+.214,1.081,1.737,.552)
        for s in (-1,1):m.bag(b+.556,s*.953,h+.497,.943,.457,.601,6)
    if m.key=='edp_air_defence':
        a+=.982
        m.vent(a-.522,0,h+.224,.936,1.589)
        span=b-a
        slope=.134
    if m.key=='edp_rocket_launcher':
        slope=.009
        m.vent(a+.493,0,h+.884,.671,1.741)
    for s in (-1,1):
        y=s*w*.381
        for j in range(n):
            def section(u):
                z=h+.304+u*span*slope+j*.599
                return [(a+u*span,y+w*t,z+v) for t,v in
                        ((-.366,.1),(-.315,0),(.315,0),(.366,.1),(.366,.497),(.296,.582),(-.296,.582),(-.366,.497))]
            start=.018+.08*j
            end=.964-.136*j
            c,d=section(start),section(end)
            for k in range(8):
                pts=[c[k-1],d[k-1],d[k],c[k]]
                if broad and k in (0,4):m.art(pts)
                else:m.poly(pts,kind=1)
            m.poly(c,kind=16)
            m.poly(d,kind=16)
            for i in range(8):
                path=section(start+.012+(end-start-.024)*i/7)
                m.line(path+[path[0]],.022,2)
            for u in (.19,.63):m.box((a+u*span,y,h+.251+u*span*slope*.5),(.312,.731,.237+u*span*slope),16)
    for s in (-1,1):
        y=s*(w-.086)
        z=h+.247
        if m.team in ('scu','edp','iof'):
            m.cloth(a+.083,w-.034,h+.962,span*.547,.926,s)
        for i in range(4):
            u=a+.106+i*span*.222
            m.box((u,y,z),(.117,.142,.372),16)
            m.line([(u,y,z+.037),(u+.127,y+s*.088,z+.218),(u+.288,y+s*.088,z+.218),(u+.377,y,z+.037)],.017)
            for t in (-.092,.091):m.tube((u,y,z+t),(u,y+s*.085,z+t),.021,6,n=6)
        for j in range(3):m.line([(a+.107,y+s*.07,z+.093*j),(b-.189,y+s*.07,z+.093*j)],.019,2)
        if m.key=='psa_artillery':
            m.sheet([(u,s*w,h+v) for u,v in ((a,.051),(b,.051),(b,.589),(a,.589))],(0,-s*.137,0))
            for i in range(6):
                u=a+(i+.5)*span/6
                m.box((u,s*(w+.023),h+.504),(.107,.054,.062),2)
        elif m.team in ('dsa','psa'):
            for j in range(5):
                u=a+span*(j+.44)/5
                m.box((u,y,z+.063),(span*.175,.227,.486),16 if j%3 else 1)
                m.box((u,y+s*.123,z+.104),(.154,.036,.071),2)
        if m.team=='edp':
            for j in range(11):
                u=a+span*(j+.5)/11
                m.box((u,s*w*.762,h+.573),(.057,.056,.595),2)
        if m.team=='scu':
            m.bag(a+.853,y,h+.689,1.428,.39,.469,7)
        if m.team=='iof':
            m.line([(a,y,h+.176),(a,y,h+.69),(a+.948,y,h+.69),(a+.948,y,h+.214)],.032,2)

def refinish(row):
    # Retain the crewed lead interiors, rear ramp and removable truck load.
    import bpy
    key=row['id']
    layout=ROAD[key]
    m=Panel(row,materials(row),layout)
    truck=key in TRUCKS
    for s in (-1,1):
        if truck:
            for j in range(4):
                x=-4.22+j*1.16
                y=s*1.26
                m.sheet([(x+u,y,z) for u,z in [(.01,1.43),(1.138,1.43),(1.138,1.886),(.01,1.886)]],
                        (0,-s*.049,0))
                m.box((x+.048,y+s*.022,1.664),(.062,.063,.485),2)
                m.box((x+.538,y+s*.029,1.614),(1.095,.039,.072),19)
            continue
        w=1.562
        for j in range(6):
            x=-3.298+j*.917
            a=[(x+u,s*w,h) for u,h in [(.031,1.424),(.867,1.424),(.881,1.903),(.781,1.986),(.031,1.986)]]
            m.sheet(a,(0,-.159*s,0))
            for u in (.104,.768):
                m.box((x+u,s*(w+.023),1.94),(.076,.063,.146),2)
                m.tube((x+u,s*w,1.913),(x+u,s*(w+.071),1.913),.021,6,n=6)
        m.bag(-2.291,s*1.257,2.23,1.527,.493,.427,2)
        if m.team=='edp':m.basket(-2.716,s*1.221,1.99,1.27,.621,.418)
        else:m.cloth(-3.05,1.587,2.414,1.13,.472,s)
    m.finish('Field finish')

def body(row,mat,layout,m,axles,r):
    from math import sin,pi
    l,w,h=m.l,m.w,m.h
    car=m.src in ('patrol','scout')
    utility=m.key in ('dsa_pickup','scu_technical')
    openframe=m.key=='scu_raid_group'
    pickup=m.key in ('edp_ltv','dsa_ltv','scu_technical','dsa_pickup','scu_raid_group')
    flip=m.key=='dsa_logistics'
    if flip:m.origin=(768-m.origin[0],m.origin[1])
    def cx(u):return (u-m.origin[0])/m.scale[0]
    cab,roof,bonnet=map(cx,layout[8:11])
    if m.src in ('special','service') and m.team in ('edp','psa','dsa','adc'):
        bonnet=l-.286
        roof=bonnet-(.434 if m.team=='psa' else .379)
        cab=roof-1.389
    # Keep a full-size cab behind the wheel arch. The plate's perspective
    # sometimes squeezes the sill on the side furthest from the artist.
    doors=2 if car and m.key not in ('scu_technical','scu_raid_group') else 1
    cab=min(cab,bonnet-doors*.985)
    sill=.59 if car else 1.071
    belt=max(2.26*r,h-(.664 if car else .863))
    if utility:
        belt-=.061
        roof+=.077
    deck=1.029 if car else 1.372
    floor=sill-.113
    back=cab if pickup or not car else -l+.069
    m.box((0,0,floor+.041),(2*l-(.624 if utility else .139),2*w-.919,.293),2)
    for s in (-1,1):
        m.box((0,s*(w-.539),floor-.094),(2*l-(.836 if utility else 0),.101,.168),2)
        # Shaped cheek and sill, following the arch cuts on the artwork.
        def mould(u,v,z,t,k=15):
            if v<=u:return
            m.sheet([(x,s*(w-.038),a) for x,a in [(u,z),(v,z),(v,t),(u,t)]],(0,-s*.117,0),k,k==15)
        top=belt+.038
        mould(back,bonnet,2.25*r,top,1)
        # Taper the wing with the bonnet. Keep the body colour over the arches.
        nose=l-.122
        m.sheet([(bonnet,s*(w-.038),2.25*r),(nose,s*(w-.085),2.25*r),
                 (nose,s*(w-.095),belt-.066),(bonnet,s*(w-.038),top)],(0,-s*.129,0),1,False)
        if car:
            mould(back,axles[0]-1.097*r,sill,2.25*r,16)
            mould(axles[-1]+1.105*r,l-.157,sill,2.25*r,16)
            m.line([(bonnet,s*(w-.013),belt-.113),(nose-.043,s*(w-.06),belt-.148)],.009,16)
        else:
            mould(axles[-1]+1.143*r,l-.158,sill,2.25*r,1)
        if car:
            mould(axles[0]+1.098*r,axles[-1]-1.105*r,sill,2.25*r,1)
        else:mould(cab,min(l-.158,axles[-1]-.94*r),sill,2.25*r)
        m.box(((cab+bonnet)/2,s*(w-.05),sill-.056),(bonnet-cab,.238,.114),16)
        for i in range(doors):
            x=cab+(bonnet-cab)*i/doors
            tip=x+(bonnet-cab)/doors
            z=top-.047
            a=max(x+.058,axles[-2]+r*.936 if car else x+.058)
            b=min(tip-.041,axles[-1]-.92*r) if car else tip-.041
            if not car and b>axles[-1]-r and a<axles[-1]+r:
                z0=2.207*r
            else:z0=sill
            panel=[(x+.025,s*w,z)]
            if car and x<axles[0]+r:
                panel.extend([(x+.025,s*w,2.23*r),(axles[0]+.68*r,s*w,2.23*r)])
                a=axles[0]+1.174*r
            panel.extend([(a,s*w,z0+.038),(max(a+.279,b),s*w,z0+.038)])
            if car and tip>axles[-1]-.94*r:panel.append((tip-.027,s*w,2.24*r))
            panel.append((tip-.027,s*w,z))
            m.sheet(panel,(0,-s*.087,0))
            m.line(panel+[panel[0]],.012,2)
            m.box((x+.182,s*(w+.014),z-.138),(.196,.031,.065),16)
            m.line([(x+.093,s*w,z-.138),(x+.116,s*(w+.066),z-.129),
                    (x+.243,s*(w+.066),z-.129),(x+.264,s*w,z-.138)],.014,2)
            for u in (x+.081,tip-.085):
                m.tube((u,s*w,z-.055),(u,s*(w+.016),z-.055),.012,6,n=6)
            if utility:
                for z1 in (.706,.747,z-.226):
                    m.line([(a,s*(w+.004),z1),(b,s*(w+.004),z1)],.009,16)
                continue
            for j in (0,1):m.box((tip-.048,s*(w+.024),z-.227-.253*j),(.075,.043,.101),16)
        for j in range(1 if car else 2):
            x=cab+.218
            u=bonnet-.141 if car else min(cab+.937,axles[-1]-.53)
            if u>x:
                v=sill-.122-.223*j
                m.line([(x,s*(w-.099),sill),(x,s*(w+.087),v),(u,s*(w+.087),v),(u,s*(w-.074),sill)],.026)
                m.box(((x+u)/2,s*w,v),(u-x,.201,.028),2)
        if utility:
            m.line([(bonnet-.232,s*(w-.04),belt+.026),(bonnet-.325,s*(w+.108),belt+.109)],.032,2)
            from fleet_cab import round_loop
            loop=list(round_loop([(bonnet-.346,(w+t)*s,belt+v) for t,v in
                ((.051,.072),(.284,.082),(.29,.229),(.071,.254))],.069))
            m.sheet(loop,(.094,0,-.008),2,False)
            m.poly([(a-.004,b,c) for a,b,c in loop],kind=7)
            continue
        m.line([(bonnet-.206,s*(w-.079),belt+.106),(bonnet-.218,s*(w+.218),belt+.209),
                (bonnet-.248,s*(w+.214),belt+.408)],.021,2)
        from fleet_cab import round_loop
        loop=list(round_loop([(bonnet-.304,(w+t)*s,belt+v) for t,v in
            ((.112,.158),(.309,.158),(.309,.446),(.112,.446))],.055))
        m.sheet(loop,(.084,0,0),2,False)
        for j in range(len(loop)):
            mid=Vector((bonnet-.178,(w+.21)*s,belt+.299))
            m.poly([loop[j]+Vector((.084,0,0)),loop[j-1]+Vector((.084,0,0)),mid],kind=16)
        m.box((bonnet-.314,s*(w+.212),belt+.297),(.024,.145,.23),7)
    p=back+.137
    if not openframe:
        from fleet_cab import cabin
        cabin(m,p,back,cab,roof,bonnet,belt,h,doors,car)
    else:
        m.box(((p+roof)/2,0,h-.061),(roof-p+.127,2*w-.144,.124),1)
        for s in (-1,1):
            m.line([(back,s*w,belt),(p,s*(w-.095),h-.067),(roof,s*(w-.109),h-.067),
                    (bonnet,s*(w-.035),belt)],.047,16)
            m.box((cab+.449,.516*s,belt-.037),(.196,.494,.718),4)
            m.box((cab+.689,.516*s,sill+.187),(.566,.504,.252),4)
            m.box((cab+.451,.516*s,belt+.352),(.168,.288,.217),3)
            m.line([(cab,s*w,sill),(cab+.362,s*w,belt+.636),(bonnet-.417,s*w,belt+.639),(bonnet,s*w,sill)],.042)
    nose=l-.109
    if utility:
        from fleet_cab import utility_front
        utility_front(m,bonnet,belt,floor)
    else:
        guarded_front(m,bonnet,belt,floor)
    m.box((-l,0,floor+.084),(.138,2*w,.151),2)
    for s in (-1,1):
        m.box((-l+.093,s*(w-.173),floor+.276),(.224,.269,.421),16)
        m.box((-l-.029,s*(w-.173),floor+.289),(.054,.211,.111),8)
        if utility:continue
        m.line([(nose+.112,s*.427,floor+.165),(nose+.214,s*.427,floor+.065),
                (nose+.214,s*.561,floor+.065),(nose+.112,s*.561,floor+.165)],.026)
        m.line([(nose-.106,s*.356,belt+.033),(bonnet-.043,s*.356,belt+.113)],.013,16)
        for j in range(8):m.box((nose-.182-j*.037,s*.584,belt+.03),(.023,.207,.033),2)
        for j in range(4):m.bolt(nose+.068,s*(.248+.107*j),floor+.184,.014)
        if not car:
            m.line([(cab-.047,s*(w-.193),deck),(cab-.047,s*(w-.193),h+.159),
                    (cab-.178,s*(w-.193),h+.233)],.059,2)
            m.tube((cab-.047,s*(w-.193),deck+.316),(cab-.047,s*(w-.193),h-.069),.103,16,n=14)
            m.line([(cab+.124,s*(w+.056),belt-.391),(cab+.076,s*(w+.068),belt-.156),
                    (cab+.086,s*(w+.068),belt+.241),(cab+.163,s*(w-.026),belt+.317)],.021)
    if not car and m.key not in ('scu_artillery','dsa_artillery'):
        m.tube((cab+.405,.414,h),(cab+.405,.414,h+.085),.276,2,n=32)
        m.handle(cab+.405,.414,h+.074)
        m.line([(cab+.09,-.774,h),(cab+.09,-.774,h+.143),(cab+.797,-.774,h+.143),
                (cab+.797,-.774,h)],.021)
        m.box((cab+.405,-.428,h+.084),(.461,.413,.179),16)
    # Different cab trim, roof loads and access hardware are visible in overhead shots.
    if m.team in ('edp','scu') and car:
        m.line([(bonnet+.15,w-.091,belt-.257),(bonnet+.15,w+.067,belt+.023),
                (roof+.034,w+.079,h+.115)],.081,2)
        m.tube((roof+.034,w+.079,h+.067),(roof+.034,w+.079,h+.181),.123,16,n=14)
    if m.key=='scu_raid_group':
        m.basket((p+roof)/2,0,h+.014,roof-p-.205,1.28,.242)
    if m.team in ('edp','scu','iof') and not car and m.key!='scu_artillery':
        m.bag((p+roof)/2,0,h+.239,.794*(roof-p),1.164,.373,7)
    # The crossbars and feet are part of the patrol rack and brush guard.
    for s in (-1,1):
        if utility:continue
        for i in range(4):
            m.line([(nose+.137,s*.661,floor+.324+i*.084),(nose+.135,s*.985,floor+.324+i*.084)],.012)
        if car:
            left,right=p+.342,roof-.282
            y=s*(w-.246)
            for x in (left,right):
                m.box((x,y,h+.013),(.152,.094,.073),16)
                m.bolt(x-.056,y,h+.049,.011)
            m.line([(left,y,h+.022),(left+.071,y,h+.092),
                    (right-.071,y,h+.092),(right,y,h+.022)],.017,2)
            if m.team in ('psa','iof','adc'):
                m.box((-l+.136,s*(w-.114),floor+.507),(.235,.212,.525),16)
                for j in range(3):
                    m.box((-l+.103,s*(w+.003),floor+.364+j*.144),(.141,.034,.119),8 if j!=1 else 6)
            if m.team in ('iof','scu'):
                m.line([(-l+.276,s*w,belt-.056),(bonnet,s*(w+.017),belt-.056)],.021,16)
                for j in range(3):
                    m.box((-l+.334,s*w,belt-.135-j*.058),(.287,.042,.034),2)
    if m.key in ('scu_ltv','adc_ltv','edp_ltv'):
        x=-l-.098
        z=1.187
        m.tube((x+.174,0,z),(x-.105,0,z),.413,3,n=44)
        m.tube((x-.106,0,z),(x-.117,0,z),.232,16,n=32)
        for j in range(36):
            t=j*tau/36
            m.tube((x+.144,.397*cos(t),z+.397*sin(t)),(x-.093,.397*cos(t+.06),z+.397*sin(t+.06)),.033,3,n=6)
    if car and not pickup:return
    limit=cab-.109
    if not car:
        for s in (-1,1):
            x=(axles[1]+axles[2])*.5
            span=(axles[2]-axles[1])-r*2.54
            m.box((x,s*(w-.276),.841),(span,.449,.563),16)
            for u in (-.32,.32):m.box((x+span*u,s*(w-.034),.842),(.061,.058,.589),2)
    m.h=deck
    if m.src in ('special','service'):
        payload(m,row,limit)
        return
    if m.key=='dsa_pickup':
        from fleet_cab import pickup_bed
        pickup_bed(m,deck,-l+.066,limit,axles[0])
        return
    freight(m,deck,-l+.066,limit,car)


def freight(m,h,a,b,car):
    x=(a+b)*.5
    w=m.w
    span=b-a
    dz=.41 if car else .574
    m.box((x,0,h-.083),(span,2*w-.045,.17),16)
    for s in (-1,1):
        for j in range(4):
            u=a+j*span*.25
            pts=[(u+c*span*.25,w*s,h+v*dz) for c,v in ((0,0),(.994,0),(.994,1),(0,1))]
            m.sheet(pts,(0,-s*.071,0),15,True)
            m.box((u,s*(w+.014),h+dz*.5),(.054,.049,dz+.038),2)
            for k in (0,1):m.box((u+.026,s*(w+.033),h+.103+.178*k),(.088,.063,.073),16)
        m.line([(a,s*w,h+dz),(b,s*w,h+dz)],.024)
        m.box((a-.041,s*(w-.175),h-.128),(.082,.244,.116),8)
    m.box((a,0,h+dz/2),(.052,2*w,dz),1)
    if m.key in ('edp_ltv','scu_raid_group'):
        m.basket(x,0,h+.19,span*.92,w*1.78,.715 if m.team=='edp' else .482)
        return
    if m.key=='scu_technical':
        for s in (-1,1):
            m.bag(x-.453,s*.427,h+.279,1.156,.706,.504,s)
            m.bag(x-.387,s*.478,h+.654,1.181,.718,.396,5+s)
            m.line([(b-.975,s*.86,h+.401),(b-.225,s*.845,h+.883),
                    (b-.141,s*.783,h+.966),(b-.14,0,h+.966)],.042,16)
            m.line([(b-.126,s*.855,h+.401),(b-.141,s*.783,h+.966)],.042,2)
            for u in (x-.847,x-.156):
                m.line([(u,w*s,h+.26),(u+.04,.537*s,h+.895),(u-.03,0,h+.843)],.014,13)
        m.box((b-.561,0,h+.304),(.807,1.737,.579),16)
        m.box((b-.561,0,h+.597),(.825,1.751,.044),1)
        return
    if m.key=='psa_logistics':
        # Keep a visible rear loading area behind the fitted canvas.
        m.basket(a+.597,0,h+.018,1.124,w*1.768,.586)
        a+=1.202
        span=b-a
    if m.team=='dsa' and not car:
        for i in range(4):
            for s in (-1,1):
                u=a+(i+.5)*span*.25
                v=s*w*.461
                size=.89+.143*sin(i+3*s)
                m.box((u,v,h+.088),(span*.234,w*.867,.149),4)
                m.box((u,v,h+.162+size*.5),(span*.224,w*.833,size),1 if i%2 else 4)
                for j in (-.247,.247):
                    m.box((u+j,v,h+.156+size*.5),(.047,w*.859,size+.037),2)
        return
    peak=.641 if car else 1.849
    for s in (-1,1):
        def edge(t,u):
            wave=sin(8*t*pi)
            y=w*sin(min(1,u*1.911)*pi/2)
            z=peak-(.67 if not car else .36)*u*u
            if u>.52:z=(peak-.18)*(1-u)/.48+.223
            y+=.041*sin(t*46+u*5)
            z+=.08*wave**2*sin(14*u+4*wave)-.067*wave**2
            return (a+span*t,y*s,h+z)
        for i in range(48):
            for j in range(16):
                pts=[edge((i+u)/48,(j+v)/16) for u,v in ((0,0),(1,0),(1,1),(0,1))]
                if j<9 or m.key=='psa_logistics':m.poly(pts,kind=4)
                else:m.art(pts)
        for i in range(9):
            m.line([(u,v*1.014,z+.008) for u,v,z in [edge(i/8,j/24) for j in range(25)]],.014,2)
            m.line([edge(i/8,1),(a+i*span/8,s*w,h+.056)],.015,2)
        for u in (0,1):m.poly([edge(u,j/24) for j in range(25)]+[(a+u*span,0,h+.117)],kind=4)

def guarded_front(m,bonnet,belt,floor):
    l,w=m.l,m.w
    # A crowned bonnet, grille, recessed lamps, bumper and brush guard.
    nose=l-.109
    a=bonnet-.106
    for s in (-1,1):
        pts=[(a,0,belt+.118),(nose,0,belt+.041),(nose,s*(w-.114),belt-.069),(a,s*(w-.038),belt+.016)]
        m.sheet(pts,(0,0,-.161),1,False)
        m.line([pts[3],pts[2]],.027,16)
        m.line([(nose+.169,s*.671,floor+.189),(nose+.169,s*.691,belt-.017),
                (nose+.124,s*w,belt-.042),(nose+.124,s*w,floor+.19)],.031,2)
        m.box((nose+.049,s*(w-.227),belt-.204),(.105,.314,.216),2)
        for j in (-1,1):
            m.tube((nose+.06,s*(w-.217)+j*.073,belt-.197),(nose+.116,s*(w-.217)+j*.073,belt-.197),.062,6,n=18)
    m.box((nose-.091,0,(floor+belt)*.5),(.239,2*w-.127,belt-floor),16)
    m.box((nose+.036,0,(floor+belt)*.5+.058),(.041,1.226,belt-floor-.183),3)
    for i in range(10):
        m.box((nose+.072,0,floor+.194+i*(belt-floor-.264)/10),(.042,1.179,.024),2 if i%3 else 16)
    for s in (-1,1):
        # Recessed lamp clusters wrap around the corner and a returns-fold bumper.
        x=nose+.112
        for j in (-1,1):
            y=s*(w-.236)+j*.077
            for d,rad,k in ((.012,.079,16),(.025,.066,6),(.034,.056,7),(.039,.036,6)):
                m.tube((x,y,belt-.199),(x+d,y,belt-.199),rad,k,n=18)
        y=s*(w-.069)
        m.box((nose-.048,y,belt-.202),(.172,.083,.195),16)
        m.box((nose-.048,y+.047*s,belt-.181),(.101,.018,.047),6)
        m.line([(l+.128,.583*s,floor+.002),(l+.131,.564*s,belt-.064),
                (l+.079,.491*s,belt+.018),(l+.079,0,belt+.018)],.028,2)
        loop=[(l+u,s*y,floor+.026) for u,y in [(-.168,0),(.122,0),(.129,w-.298),
              (-.052,w+.016),(-.331,w+.023),(-.288,w-.134),(-.163,w-.209)]]
        m.sheet(loop,(0,0,.185),16,False)
        for j in range(3):
            m.tube((l+.108,s*(.26+.153*j),floor+.119),(l+.153,s*(.26+.153*j),floor+.119),.019,6,n=6)
