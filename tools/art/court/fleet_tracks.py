"""Turn concept silhouettes into separate shells, curved running gear and drapes."""
from math import pi,tau,sin,cos,hypot
from mathutils import Vector
import bpy
from fleet_design import TRACK
from fleet_surface import Panel,materials
from yard_parts import figure

def wheel(m,x,z,s,r,offset,width,uv,road=False):
    cx,cy,rr=uv
    def pt(a,q,d):
        return (x+q*r*cos(a),s*(offset+d*width),z+q*r*sin(a))
    profile=[(0,-1),(.75,-1),(.92,-.79),(.959,-.5),(.959,.5),(.919,.81),(.834,.985),
             (.625 if road else .80,1),(.58 if road else .75,.95),(.51,.63),(.365,.61),
             (.303,.73),(.21,.98),(.16,1.05),(0,1.05)]
    for i in range(48):
        a,b=tau*i/48,tau*(i+1)/48
        for k,((q,u),(p,v)) in enumerate(zip(profile,profile[1:])):
            edges=[(a,q,u),(b,q,u),(b,p,v),(a,p,v)]
            if q==0:edges.pop(0)
            if p==0:edges.pop()
            pts=[pt(*e) for e in edges]
            if k<4:m.poly(pts,kind=3)
            elif not road:m.poly(pts,kind=3 if k<7 else 16 if k in (9,10) else 1)
            else:m.art(pts,17 if k<8 else 15,[(cx+rr*q*cos(t),cy-rr*q*sin(t)) for t,q,d in edges])
        if road:
            for j in range(3):
                u=(j-1)*.537
                tilt=.041*(-1)**j
                pts=[pt(a+t,.9995,v) for t,v in [(0,u-.274),(.09,u-.274),(.09+tilt,u+.274),(tilt,u+.274)]]
                m.sheet(pts,(-.034*cos(a),0,-.034*sin(a)),3,False)
    for i in range(10):
        a=tau*i/10
        m.tube(pt(a,.30,.674),pt(a,.30,.94),.021,6,n=6)
        if not road:m.tube(pt(a+.21,.475,.681),pt(a+.21,.475,.711),.024,2,n=10)
        m.tube(pt(a+.21,.475,.612),pt(a+.21,.475,.69),.034,3,n=10)
    for q,d in ((.187,1.054),(.565 if road else .772,.969)):
        m.line([pt(tau*i/40,q,d) for i in range(41)],.009,2)

def tracks(row,mat,layout):
    a,b,f,d,length,width,h,n=layout[:8]
    for s in (-1,1):
        m=Panel(row,mat,layout)
        off=m.w-.344
        step=(length-2.31)/(n-1)
        r=min(.455,step*.485)
        x0=m.l-1.155
        z=r+.091
        for i in range(n):
            x=-x0+step*i
            wheel(m,x,z,s,r,off,.218,(a+(b-a)*(.173+.56*i/(n-1)),f-34,26))
        end=m.l-.491
        for sign in (-1,1):wheel(m,end*sign,.825,s,.322,off,.207,(a+145,f-34,26))
        m.box((0,s*(off-.238),.692),(length-1.11,.189,.486),3)
        m.finish('Recessed wheels',0)
        m=Panel(row,mat,layout)
        path=[(-x0,.051),(x0,.051)]
        for j in range(20):
            t=-.9+j*2.471/19
            path.append((end+.37*cos(t),.825+.37*sin(t)))
        path.extend([(-x,z) for x,z in reversed(path[2:])])
        path.append(path[0])
        dist=[0]
        for (x,z),(u,v) in zip(path,path[1:]):dist.append(dist[-1]+hypot(x-u,z-v))
        def sample(t):
            v=t*dist[-1]
            i=next(i for i in range(1,len(dist)) if dist[i]>=v)
            return Vector(path[i-1]).lerp(Vector(path[i]),(v-dist[i-1])/(dist[i]-dist[i-1]))
        count=round(dist[-1]/.171)
        for i in range(count):
            l,r=sample(i/count),sample((i+1)/count)
            dx,dz=(r-l).normalized()
            def pt(u,v,t):
                x,z=l.lerp(r,u)
                return (x+t*dz,s*(off+v),z-t*dx)
            for u,v,y,w,t,k in ((.007,.993,-.25,.25,.017,2),(.143,.887,-.215,.215,.05,3),
                               (.19,.67,.21,.314,.04,16),(.336,.556,-.28,.32,.049,2)):
                m.sheet([pt(j,c,t) for j,c in ((u,y),(v,y),(v,w),(u,w))],
                        (-dz*.057,0,dx*.057),k,False)
            m.tube(pt(0,.228,-.013),pt(0,.312,-.013),.039,2,n=8)
            m.tube(pt(0,.312,-.013),pt(0,.323,-.013),.022,6,n=6)
        m.finish('Linked tread',.0015)


def hull(m,carrier=False,road=False):
    l,w,h=m.l,m.w,m.h
    tank=m.src=='armour'
    front={'adc':.43,'edp':.11,'iof':.00,'psa':.27,'scu':.16,'dsa':.05}[m.team]
    belt=1.294 if road else 1.024
    bend=.93 if tank else .57+front
    for s in (-1,1):
        # The troop bay has an open end, hollow centre and a continuous roof.
        rings=[]
        for x,width,top,bottom in [(-l,w-.066,h-.046,.501 if carrier else .68),(-l+.28,w,h,.49),
                                   (bend,w,h,.49),(l*.68,w-.074,h*.90,.59),
                                   (l-.31,w-.156,max(belt,h*.724),.868),
                                   (l,w-.301,max(belt-.069,h*.64),1.02)]:
            z=min(top-.074,belt)
            row=[(0,top),(width-.26,top),(width,top-.193),(width,z),
                 (width-.619,z),(width-.68,bottom),(0,bottom)]
            rings.append([(x,s*y,v) for y,v in row])
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            for j in range(6):
                pts=[a[j],b[j],b[j+1],a[j+1]]
                if j==2 and i==1 and not tank:m.art(pts)
                else:m.poly(pts,kind=1 if j<=2 else 2)
        m.poly(rings[-1],kind=16)
        if not carrier:m.poly(rings[0],kind=16)
        else:
            m.box((-l,s*(w+.965)*.5,h*.5+.25),(.174,w-.965,h-.52),16)
            m.box((-l,0,h-.096),(.116,2.047,.112),16)
        start=-l+.05
        stop=l-.49
        count=8 if tank else 6
        for i in range(count):
            x=start+(stop-start)*i/count
            y=start+(stop-start)*(i+1)/count
            def edge(u):
                drop=max(0,(u-bend)/(l-bend))
                top=h-min(.253,(h-belt)*.49)-drop*(h-belt)*.69
                width=w+.027-.19*drop**2
                skirt={'scu':1.119,'psa':.636,'dsa':.488,'edp':.497,'iof':.546}.get(m.team,.697)
                bottom=skirt if tank else (.919 if not road else belt)
                bottom+=.017*sin(4*i)+.27*max(0,i-count+2)
                return [(u,s*(width-.202),top+.117),(u,s*width,top),(u,s*(width+.017),max(.39,min(top-.05,bottom)))]
            a,b=edge(x+.008),edge(y-.008)
            for j in [0,1]:
                painted=j==1 and 0<i<count-1
                m.sheet([a[j],b[j],b[j+1],a[j+1]],(0,-s*.047,-.015),15 if painted else 1,painted)
            m.line([a[1],b[1]],.014,2)
            for u,v,z in (a[1],b[1]):
                m.box((u+.018,v,z-.054),(.083,.046,.117),16)
                m.tube((u,v,z-.064),(u,v+s*.047,z-.064),.016,6,n=6)
            if i in (1,3) and road:
                m.handle(x+.24,s*(w-.207),h,.092)
        if tank:
            m.vent(-l+.567,.617*s,h, .803,.917)
        elif carrier:
            m.box((-l+.94,s*.512,h+.018),(1.48,.913,.047),2)
            for j in range(2):
                x=-l+.577+.731*j
                m.box((x,s*.513,h+.044),(.699,.869,.048),1)
                m.handle(x,s*.74,h+.068)
                for v in (-.226,.226):m.box((x+v,s*.114,h+.073),(.14,.055,.056),16)
            m.vent(-l+.766,s*1.158,h+.008,1.126,.327)
            for j in range(3):
                m.box((-l-.091,s*1.086,1.061+j*.202),(.073,.19,.151),2)
                m.tube((-l-.123,s*1.086,1.061+j*.202),(-l-.148,s*1.086,1.061+j*.202),.067,8,n=12)
        # Raised seams break highlights across the sloped deck.
        def slope(u):
            mid=l*.68
            last=l-.31
            if u<mid:return h-.10*h*(u-bend)/(mid-bend)
            if u<last:return .9*h+(max(belt,h*.724)-.9*h)*(u-mid)/(last-mid)
            return max(belt,h*.724)+(max(belt-.069,h*.64)-max(belt,h*.724))*(u-last)/.31
        for j in range(2):
            y=s*(.424+j*.567)
            xs=[bend+.05,l*.68,l-.31,l-.018]
            m.line([(x,y,slope(x)+.005) for x in xs],.008,2)
            for x in (l*.68-.09,l*.68+.1,l-.337):m.bolt(x,y,slope(x)+.013,.02)
        for x in (l*.68,l-.347):
            m.line([(x,0,slope(x)+.006),(x,s*(w-.435),slope(x)+.006)],.009,16)
        for j in range(7):
            x=l*.68+.17+j*.072
            m.box((x,s*(w-.66),slope(x)+.006),(.041,.352,.035),16)
        m.handle(l*.61,.683*s,slope(l*.61)+.011)
        m.line([(l-.293,s*(w-.239),slope(l-.293)),(l*.68,s*(w-.191),slope(l*.68)+.021),
                (bend,s*(w-.211),h+.017)],.024,2)
        if m.src=='dismount' and m.team=='adc':
            for k in range(2):
                x=-2.18+1.45*k
                path=[(x+u,s*(w+.236),1.568+v) for u,v in
                   [(-.644,-.129),(-.547,-.233),(.555,-.233),(.643,-.142),
                    (.643,.139),(.561,.228),(-.574,.228),(-.644,.177)]]
                m.sheet(path,(0,-s*.234,0),16,False)
                m.line(path+[path[0]],.016,2)
                for u in [-.435,.438]:
                    m.line([(x+u,v*s,z) for v,z in [(w+.023,1.328),(w+.221,1.328),(w+.257,1.417),
                            (w+.257,1.753),(w+.209,1.826),(w+.02,1.826)]],.023,2)
                    m.box((x+u,s*(w+.277),1.639),(.078,.037,.087),6)
                m.handle(x,s*(w+.167),1.797,.149)
        from fleet_deck import detail
        detail(m,s,bend,belt,slope,road)
        if m.src=='dismount' and m.team=='iof':
            for i in range(6):
                x=-l+.26+i*.503
                m.sheet([(x+u,s*(w+.118),h-v) for u,v in
                    [(-.232,.14),(.232,.14),(.235,.518),(.104,.63),(-.112,.63),(-.234,.518)]],(0,-s*.07,0))
        for i in range(3):
            x=l-.42-i*.398
            t=(x-l*.68)/(.32*l)
            z=h*.90+max(-.1,t)*(max(belt-.069,h*.64)-h*.90)
            m.line([(x-.28,s*(w-.47),z+.078),(x,s*(w-.47),z+.035)],.018,2)
        # Grilles, recessed headlamps, lifting loops and worn folded mud flaps.
        x=l-.102
        y=s*(w-.412)
        z=max(1.291 if not road else belt,h*.707)+.047
        m.box((x,y,z),(.252,.393,.179),2)
        for j in (-1,1):
            m.tube((x+.103,y+j*.086,z),(x+.148,y+j*.086,z),.072,6,n=16)
            m.tube((x+.146,y+j*.086,z),(x+.15,y+j*.086,z),.054,7,n=16)
        for j in range(7):m.line([(x+.164,y+(j-3)*.058,z+v) for v in (-.098,.098)],.008,2)
        m.line([(x-.154,y-.206,z+.026),(x+.163,y-.208,z+.109),(x+.163,y+.208,z+.109),(x-.154,y+.206,z+.026)],.019)
        m.line([(l-.221,s*.659,1.068),(l+.071,s*.659,.973),(l+.071,s*.78,.973),(l-.221,s*.78,1.068)],.036,2)
        if not road:m.box((-l+.03,s*(w-.344),.897),(.097,.55,.69),3)
        if not carrier:m.box((-l-.05,s*.7,.916),(.117,.336,.139),8)
        if road and not carrier:
            m.box((-l+.048,s*(w-.318),1.103),(.111,.419,.732),16)
        for j in range(4):
            m.line([(-l-.021,s*(w-.46),.83+.149*j),(-l-.125,s*(w-.46),.83+.149*j),
                    (-l-.125,s*(w-.153),.83+.149*j),(-l-.021,s*(w-.153),.83+.149*j)])
    for k in range(9):
        m.line([(l-.113,-.77,1.038+.019*k),(l-.113,.77,1.038+.019*k)],.009,16)

def upper_group(row,mat,layout,m,states):
    tank=row['role']=='mbt'
    large=row['role']=='artillery'
    p=bpy.data.objects.new('turret_pivot',None)
    bpy.context.scene.collection.objects.link(p)
    x=-1.274 if large else -.166 if tank else -.263 if row['id']=='edp_ifv' else .274
    p.location=(x,0,m.h+.151)
    p.rotation_mode='XYZ'
    radius=1.112 if tank or large else .656
    m.tube((x,0,m.h-.037),(x,0,m.h+.143),radius,2,n=48)
    # A flared, segmented shoulder fills the old pedestal silhouette.
    outer=1.512 if tank else 1.394 if large else .814
    for i in range(24):
        def rim(t,r,z):return (x+r*cos(t),r*sin(t),m.h+z)
        a=tau*(i+.014)/24
        b=tau*(i+.986)/24
        band=[(outer,-.061),(outer,.043),(outer*.948,.088),(radius+.032,.125),(radius-.036,.125)]
        for j,((r,z),(q,v)) in enumerate(zip(band,band[1:])):
            m.poly([rim(a,r,z),rim(b,r,z),rim(b,q,v),rim(a,q,v)],kind=16 if j==0 else 1)
        m.bolt(*rim((a+b)/2,outer*.929,.085),.015)
    cap=Panel(row,mat,layout)
    cap.shift=p.location[:]
    cap.tube((0,0,-.007),(0,0,.146),radius*.96,16,n=48)
    cap.tube((0,0,-.006),(0,0,.041),radius*1.065,1,n=56)
    for j in range(26):
        a=tau*j/26
        cap.bolt(radius*1.022*cos(a),radius*1.022*sin(a),.043,.014)
    from fleet_crown import raised
    from fleet_profile import painted_profile
    h,half=raised(cap,layout,tank,large)
    cap.finish('Moving | Upper shell',.004).parent=p
    medium=row['id'] in ('scu_tank_destroyer','psa_assault_gun')
    style='high' if large else ('heavy' if m.team=='edp' else 'low') if tank else 'medium' if medium else 'small'
    end=5.487 if large else 5.468 if tank else 4.258 if medium else 2.152
    painted_profile(row,mat,layout,p,half*.828,end,h*(.438 if not large else .503),style)
    x,y=-.385,-.403 if tank or large else -.218
    lid=Panel(row,mat,layout)
    if tank:
        from yard_detail import Sheet
        from yard_heavy import hatch
        from yard_parts import finish
        surround=Sheet(m.team)
        hatch(surround,x,y,h)
        finish(surround,'Hatch surround',p,.006)
        lid.tube((x,y,h+.041),(x,y,h+.107),.309,1,n=32)
        lid.handle(x,y,h+.112)
        ob=lid.finish('Hatch | Shut')
        ob.parent=p
        states[ob]='closed'
        raised_lid=Panel(row,mat,layout)
        raised_lid.tube((x-.455,y,h+.223),(x-.391,y,h+.223),.326,16,n=32)
        ob=raised_lid.finish('Hatch | Raised')
        ob.parent=p
        states[ob]='open'
        for ob in figure(m.team,1,(x,y,h-1.206),-22,p,True,-13):states[ob]='open'
    else:
        lid.tube((x,y,h-.026),(x,y,h+.046),.246,1,n=28)
        lid.handle(x,y,h+.048)
        lid.finish('Closed roof',.003).parent=p


def rear(row,mat,layout,m,states):
    # Passengers face inwards, away from the open centre aisle.
    l,h=m.l,m.h
    floor=.571
    m.box((-l*.5,0,floor-.052),(l,1.98,.102),3)
    m.box((.08,0,(h+floor)/2),(.172,2.02,h-floor),16)
    for s in (-1,1):
        m.box((-l/2,s*1.017,h/2+.23),(l,.114,h-.45),16)
        m.box((-l/2,s*.762,.863),(l-.51,.477,.145),4)
        m.line([(-l+.116,.784*s,h-.145),(-.21,.784*s,h-.145)],.021)
        for j in (0,1):
            figure(row['team'],j,(-l+.826+1.269*j,.68*s,.224),-s*90,None,False,7*s,True)
    m.box((-l/2,0,h-.05),(l,2.081,.097),16)
    for down in (True,False):
        gate=Panel(row,mat,layout)
        d=h-floor-.122
        def point(t,y,z):
            return (-l-.106-(t*d if down else z),y,floor+(z-.49*t if down else t*d))
        gate.sheet([point(t,y,0) for t,y in [(0,-.94),(1,-.94),(1,.94),(0,.94)]],
                   (0,0,-.067) if down else (-.073,0,0),1,False)
        for s in (-1,1):
            for i in range(13):
                gate.line([point((i+.45)/13,s*y,.021 if down else .081) for y in (.25,.78)],.018)
        states[gate.finish('Ramp | '+('Open' if down else 'Shut'))]='down' if down else 'up'
    from patrol_render import light
    light((-l+.82,0,h-.179),(-l+.855,0,.77),.54,7,(1,.871,.767))


def tracked(row):
    mat=materials(row)
    layout=TRACK[row['id']]
    tracks(row,mat,layout)
    m=Panel(row,mat,layout)
    carrier=row['role']=='ifv'
    hull(m,carrier)
    states={}
    if carrier:rear(row,mat,layout,m,states)
    if row['role'] in ('mbt','ifv','artillery'):upper_group(row,mat,layout,m,states)
    else:
        from fleet_road import payload
        payload(m,row)
    m.finish('Personnel compartment' if carrier else 'Fixed | Lower hull',.003)
    return states
