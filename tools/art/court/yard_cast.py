"""Artwork for the two lead tracked models. UV units are pixels on the local sheets."""
from math import pi,tau,cos,sin,hypot,exp
from mathutils import Vector
from random import Random
import bpy
from haul import Body
from yard_data import OUT
from pool_mesh import multiply
from patrol_render import surface,texture


def finishes(adc):
    result=[]
    for i,(name,rough,metal,scale,bump) in enumerate([
        ('Livery',.645,.185,.82,.007),('Weathered paint',.592,.23,.774,.004),
        ('Steel',.551,.48,.41,.006),('Rubber',.842,.015,.213,.007),
        ('Washed canvas',.895,.012,.65,.018),('Rim',.61,.263,.931,.006),
        ('Trim',.48,.566,1.22,.003),('Smoked glass',.137,.484,.102,0)]):
        mat,t,p=surface(('ADC' if adc else 'EDP')+' | '+name,rough=rough)
        node=texture(t,OUT/('patina.png' if i in (0,4,5) else 'wear.png'))
        tint=(.925,.977,1.143) if adc else (.872,1.033,.958)
        if i in (2,3,6):tint=(.774,.832,.937)
        if i==7:tint=(.255,1.423,2.69)
        t.links.new(multiply(t,node.outputs[0],tuple(v*scale for v in tint)),p.inputs[0])
        p.inputs['Metallic'].default_value=metal
        if bump:
            relief=t.nodes.new('ShaderNodeBump')
            relief.inputs['Distance'].default_value=bump
            relief.inputs['Strength'].default_value=.571
            t.links.new(node.outputs[0],relief.inputs['Height'])
            t.links.new(relief.outputs[0],p.inputs['Normal'])
        result.append(mat)
    for name,col,glow in [('Garnet',(.074,.002,.001),.094),('Red glass',(.39,.006,.002),.473),
                          ('Reflected line',(.71,.047,.017),.763)]:
        mat,t,p=surface(name,col,.197)
        p.inputs['Emission Color'].default_value=(*col,1.)
        p.inputs['Emission Strength'].default_value=glow
        p.inputs['Coat Weight'].default_value=.51
        result.append(mat)
    fabric=[(.105,.071,.04),(.177,.15,.077),(.076,.061,.039),(.261,.218,.117)] if adc else [
        (.059,.074,.039),(.086,.109,.047),(.028,.038,.021),(.147,.128,.076)]
    for i,col in enumerate(fabric):
        result.append(surface('Scrim '+str(i),col,.908)[0])
    return result


class Cast(Body):
    def __init__(self,mat,adc):
        super().__init__(mat)
        self.adc=adc
        self.u=0 if adc else 627

    def poly(self,pts,mode='metal',kind=1,coords=None):
        self.f.append(list(range(len(self.p),len(self.p)+len(pts))))
        self.p.extend(pts)
        self.i.append(kind)
        if coords is None:
            # Choose two axes on the face. Keep the grain scale independent of face size.
            a,b,c=map(Vector,pts[:3])
            normal=(b-a).cross(c-a)
            omit=max(range(3),key=lambda i:abs(normal[i]))
            u,v=[j for j in range(3) if j!=omit]
            span=max(max(p[j] for p in pts)-min(p[j] for p in pts) for j in (u,v))
            scale=min(387,489/max(.001,span))
            ox,oy=[(max(p[j] for p in pts)+min(p[j] for p in pts))*.5 for j in (u,v)]
            seed=ox*5.21+oy*31
            x=self.u+313+52*sin(seed)
            y=313+52*cos(seed)
            coords=[(x+scale*(p[u]-ox),y-scale*(p[v]-oy)) for p in pts]
        self.uv.extend([(u/1254,1-v/1254) for u,v in coords])

    def patch(self,pts,uv,kind=0):
        self.poly(pts,kind=kind,coords=uv)

    def bolt(self,x,y,z,r=.021):
        self.tube((x,y,z-.009),(x,y,z+.018),r,6,n=6)

    def plate(self,pts,delta,uv,kind=0):
        bottom=[Vector(p)+Vector(delta) for p in pts]
        self.patch(pts,uv,kind)
        self.poly(bottom[::-1],kind=2)
        for i in range(len(pts)):
            self.poly([pts[i-1],bottom[i-1],bottom[i],pts[i]],kind=1)


def wheel(m,x,z,s,r,end,j):
    # Turn a dished section, with an independent UV island for each face.
    adc=m.adc
    if end:
        cx,cy,rr=((1164,412,60) if adc else (102,1041,64))
    else:
        cx=[225,361,498,633,770,904,1038][j] if adc else [235,384,522,657,787,917,1056][j]
        cy,rr=(489,63) if adc else (1106,69)
    if not adc and not end:cx,cy,rr=[203,341,470,599,726,848,974][j],499,57
    def point(a,q,d):
        return (x+q*r*cos(a),s*(1.508+d),z+q*r*sin(a))
    def shade(a,q,d):
        return (cx+q*rr*cos(a),cy-min(q*rr*sin(a),54 if adc else 66))
    section=[(0,-.224),(.88,-.224),(1,-.19),(1,.15),(.957,.208),(.866,.214),(.844,.23),
             (.79,.23),(.733,.162),(.649,.119),(.486,.124),(.347,.19),(.283,.195),
             (.258,.232),(.235,.253),(.113,.254),(0,.265)]
    for i in range(48):
        a,b=tau*i/48,tau*(i+1)/48
        for k,((q,u),(p,v)) in enumerate(zip(section,section[1:])):
            corners=[(a,q,u),(b,q,u),(b,p,v),(a,p,v)]
            if q==0:corners.pop(0)
            if p==0:corners.pop()
            pts=[point(*c) for c in corners]
            if k<=3:m.poly(pts,kind=2 if end else 3)
            else:m.patch(pts,[shade(*c) for c in corners],5 if adc or end else 18)
    # Rolled lip, dark gasket, inner recess and a broken band of highlights.
    for rr,dd,t,kind in ((.781,.228,.012,6),(.727,.171,.009,2),(.319,.21,.014,2),(.232,.254,.009,6)):
        for k in range(40):
            for i in range(5):
                m.poly([point(u*tau/40,rr+t/r*cos(v*tau/5),dd+t*sin(v*tau/5))
                        for u,v in ((k,i),(k+1,i),(k+1,i+1),(k,i+1))],kind=kind)
    for k in range(9):
        a=tau*k/9
        m.tube(point(a,.144,.253),point(a,.144,.276),.011,6,n=6)
        if not end:
            m.tube(point(a+.24,.605,.116),point(a+.24,.605,.134),.038,2,n=12)
            m.tube(point(a+.24,.605,.129),point(a+.24,.605,.136),.028,3,n=12)
        m.tube(point(a,.425,.124),point(a,.425,.161),.037,6,n=10)
    for i in range(9):
        a=tau*i/9
        m.tube(point(a,.423,.143),point(a,.423,.197),.024,2,n=6)
        if end:m.tube(point(a,.62,.121),point(a,.62,.153),.054,3,n=12)


def undercarriage(mat,adc):
    # Resample the outline at equal arc length to keep spacing around curves.
    for s in (-1,1):
        m=Cast(mat,adc)
        z=.475 if adc else .51
        step=.818 if adc else .855
        for j in range(7):
            wheel(m,(j-3)*step,z,s,z-.09,False,j)
        for d in (-1,1):wheel(m,3.263*d,.916,s,.353,True,0)
        m.box((0,1.324*s,.811),(6.289,.181,.674),3)
        m.finish('Recessed wheels',.0019)
        m=Cast(mat,adc)
        path=[(-2.62,.051),(2.62,.051)]
        for k in range(19):
            a=-.872+2.443*k/18
            path.append((3.263+.401*cos(a),.916+.401*sin(a)))
        path.extend([(-x,z) for x,z in reversed(path[2:])])
        path.append(path[0])
        lengths=[0.]
        for (x,z),(u,v) in zip(path,path[1:]):lengths.append(lengths[-1]+hypot(x-u,z-v))
        def sample(t):
            t=(t%1)*lengths[-1]
            i=next(j for j,d in enumerate(lengths) if d>t)
            u=(t-lengths[i-1])/(lengths[i]-lengths[i-1])
            return Vector(path[i-1]).lerp(Vector(path[i]),u)
        n=94
        for i in range(n):
            a,b=sample(i/n),sample((i+1)/n)
            dx,dz=(b-a).normalized()
            def loc(u,y,h):
                x,z=a.lerp(b,u)
                return (x+dz*h,s*(1.51+y),z-dx*h)
            for u,v,y,w,h,l in [(.012,.988,-.264,.264,-.052,.016),(.08,.944,-.246,.246,.011,.051),
                                (.13,.832,.237,.343,-.065,.037),(.394,.572,-.312,.357,-.023,.051)]:
                base=[loc(u,y,h),loc(v,y,h),loc(v,w,h),loc(u,w,h)]
                m.plate(base,(dz*(l-h),0,-dx*(l-h)),[(68,219),(153,220),(153,328),(68,327)],2)
            if not adc:
                # Embed broken earth along the outer edges, using the muddy swatch.
                jitter=Random(631*i+s)
                for j in range(jitter.randrange(7,18)):
                    u,y=jitter.uniform(.04,.97),jitter.uniform(-.271,.29)
                    rad=jitter.uniform(.014,.065)
                    q=jitter.uniform(791,989)
                    z=jitter.uniform(685,771)
                    rim=[loc(u+rad*5*cos(a),y+rad*sin(a),.041+jitter.uniform(-.011,.013)) for a in [k*tau/6 for k in range(6)]]
                    tip=loc(u,y,.044+rad*jitter.uniform(.289,.891))
                    if tip[2]<.022:continue
                    for k in range(6):
                        m.patch([rim[k-1],rim[k],tip],[(q*.715,z*1.398),((q+21)*.715,(z+2)*1.398),
                                                      ((q+10)*.715,(z+24)*1.398)],17)
            m.tube(loc(0,.24,-.012),loc(0,.331,-.012),.043,2,n=8)
            m.tube(loc(0,.331,-.012),loc(0,.348,-.012),.026,6,n=6)
        m.finish('Linked tread',.0021)

def lower(m):
    adc=m.adc
    deck=1.748 if adc else 1.639
    # Shoulder, folded nose and recessed lower apron in transverse sections.
    rings=[]
    for x,w,z,b in [(-3.65,1.52,deck-.133,.956),(-3.464,1.838,deck-.036,.61),
                     (-2.8,1.839,deck,.447),(1.554,1.835,deck,.45),(2.754,1.81,deck-.235,.508),
                     (3.43,1.769,1.329,.824),(3.723,1.49,1.14,.968)]:
        half=[(0,b),(1.128,b),(1.206,b+.057),(1.206,max(1.08,z-.286)),(w-.084,z-.238),
              (w,z-.168),(w,z-.082),(w-.071,z-.018),(w-.472,z),(0,z)]
        rings.append([(x,y,h) for y,h in half]+[(x,-y,h) for y,h in half[-2:0:-1]])
    for a,b in zip(rings,rings[1:]):
        for k in range(len(a)):
            pts=[a[k-1],a[k],b[k],b[k-1]]
            if k in (9,10):
                m.patch(pts,[(m.u+313+157*y,109+153*(4-x) if x>1.5 else 645+73*(1.55-x)) for x,y,z in pts],1)
            else:m.poly(pts,kind=2 if k in (0,1,2,3,16,17) else 1)
    for end in (rings[0],rings[-1]):m.poly(end)
    for s in (-1,1):
        # Split the UVs at the actual seams. Scallops and drift on the soft skirt.
        cuts=[54,267,373,488,639,787,905,1036,1206] if adc else [66,325,485,644,837,1006,1171]
        for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
            def pt(u,t):
                k=a+1.2+u*(b-a-2.4)
                x=(k-626)*.006
                end=max(0,abs(x)-2.43)
                dip=sin(pi*u)
                top=deck-.104-.22*max(0,x-1.655)-.078*max(0,-x-2.73)
                bottom=(.669 if adc else .932)+.44*end+.029*cos(j*3)
                y=1.914+.009*cos(j*7)
                if not adc:
                    y+=t*(.035*sin(7*u+j)+.027*dip+.018*sin(14*u+4*t))
                    bottom-=.072*dip
                z=top+(bottom-top)*t
                v= (308+125*t) if adc else (932+91*t)
                if adc and x>2.4:v-=end*(17+84*t)
                if not adc and end>0:v-=end*39*t
                return (x,s*y,z),(k,v)
            n=2 if adc else 16
            for i in range(n):
                for k in range(3):
                    pts,uv=zip(*(pt((i+u)/n,(k+t)/3) for u,t in [(0,0),(1,0),(1,1),(0,1)]))
                    m.plate(list(pts),(0,-s*(.105 if adc else .039),0),uv)
            p,_=pt(0,0)
            q,_=pt(1,0)
            m.pipe([p,q],.018,2)
            for u in (.073,.924):
                x,y,z=pt(u,.06)[0]
                m.tube((x,y-.016*s,z),(x,y+.026*s,z),.021,6,n=6)
            if not adc:
                x,y,z=p
                m.box((x,y,z-.095),(.042,.038,.196),2)
            else:
                for f in (.28,.74):
                    x,y,z=pt(0,f)[0]
                    m.box((x,y,z),(.145,.062,.04),2)
                    for d in (-.051,.051):m.tube((x+d,y,z),(x+d,y+s*.041,z),.014,6,n=6)
        # The broad painted rail ties the shoulders and side panels together.
        for k in range(5):
            x=-3.565+1.05*k
            z=deck-.025
            m.box((x+.513,1.643*s,z-.037),(1.021,.481,.12),1)
            for d in (.084,.929):m.bolt(x+d,1.767*s,z+.024)
            m.pipe([(x+.31,s*1.744,z+.013),(x+.323,s*1.744,z+.064),
                    (x+.511,s*1.744,z+.064),(x+.524,s*1.744,z+.013)],.015)
        for j in range(2):
            x=-3.091+.841*j
            m.box((x,s*.656,deck+.013),(.827,1.203,.055),3)
            for k in range(12):
                m.box((x-.374+.068*k,s*.656,deck+.046),(.031,1.16,.035),2)
            for dy in (-.412,.412):m.box((x,s*.656+dy,deck+.062),(.821,.024,.028),1)
        # Wrapped front mudguards and separate trailing flaps.
        for d in (-1,1):
            x=3.398*d
            if adc or d<0:m.box((x,1.541*s,1.345),(.593,.678,.096),1)
            if d>0 and not adc:
                profile=[(3.067,1.413),(3.37,1.407),(3.53,1.329),(3.644,1.214),(3.717,1.052),(3.749,.893)]
                for (a,b),(c,e) in zip(profile,profile[1:]):
                    pts=[(a,s*1.22,b),(a,s*1.888,b),(c,s*1.888,e),(c,s*1.22,e)]
                    m.plate(pts,(-.032,0,-.048),[(941+353*(abs(y)-1.5),710+334*(x-3.04)+165*(1.53-z)) for x,y,z in pts],1)
                m.pipe([(a,1.889*s,b) for a,b in profile],.023,2)
                continue
            m.plate([(x+d*.25,s*y,z) for y,z in [(1.214,1.39),(1.88,1.39),(1.86,.911),(1.264,.828)]],
                    (.068*d,0,0),[(m.u+57,722),(m.u+317,722),(m.u+317,901),(m.u+57,901)],1)
            m.box((x+d*.254,1.55*s,.802),(.073,.624,.299),3)
        for y in (1.246,1.596):
            m.pipe([(2.839,y*s,1.405),(2.915,y*s,1.594),(3.256,y*s,1.548),(3.314,y*s,1.361)],.022)
        m.box((3.074,1.42*s,1.413),(.289,.314,.195),2)
        for d in (-.072,.072):
            m.tube((3.181,s*1.418+d,1.452),(3.233,s*1.418+d,1.452),.076,1,n=20)
            m.tube((3.23,s*1.418+d,1.452),(3.244,s*1.418+d,1.452),.06,7,n=20)
        # Lights and cable shadows at the squared return.
        for d in (-.081,.081):
            y=1.417*s+d
            m.tube((3.234,y,1.477),(3.309,y,1.477),.074,6,n=24)
            m.tube((3.305,y,1.477),(3.314,y,1.477),.059,7,n=24)
        for i in range(3):
            m.tube((3.331,s*1.248,1.405+.062*i),(3.331,s*1.595,1.405+.062*i),.011)
        # Rear face, vertically folded edges and a slatted recess.
        m.plate([(-3.675,s*y,z) for y,z in [(.022,.88),(1.175,.88),(1.175,1.448),(.022,1.448)]],
                (.091,0,0),[(m.u+24,941),(m.u+581,941),(m.u+581,657),(m.u+24,657)],1)
        m.box((-3.681,.588*s,1.27),(.041,1.01,.233),3)
        for i in range(5):m.box((-3.717,.588*s,1.171+.046*i),(.06,.979,.019),2)
        for k in (-1,1):
            m.pipe([(-3.651,(.611+k*.23)*s,1.062),(-3.765,(.611+k*.23)*s,1.061),
                    (-3.758,(.718+k*.23)*s,1.061),(-3.658,(.718+k*.23)*s,1.061)],.022)
        for u in (.864,):
            m.pipe([(3.592,s*u,.986),(3.831,s*u,.824),(3.837,s*(u+.124),.824),
                    (3.59,s*(u+.145),1.04)],.034)
        for k in range(6):
            m.bolt(3.425,s*(.111+k*.182),1.331)
        for x,z in ([(2.731,deck-.212)] if adc else [(2.68,deck-.201)]):
            m.box((x,s*.668,z),(.046,1.311,.036),1)
        for i in range(3 if adc else 2):
            u=.215+i*.421
            def p(x,y,lift):return (x,y*s,deck-.194*(x-1.554)+lift)
            p0=[p(x,y,.029) for x,y in [(1.682,u-.184),(2.72,u-.184),(2.72,u+.184),(1.682,u+.184)]]
            if adc:
                m.plate(p0,(0,0,-.043),[(m.u+316+189*y,181+175*(x-1.56)) for x,y,z in p0],1)
                for a in (1.933,2.281):
                    m.pipe([p(a,u-.069,.034),p(a,u-.06,.067),p(a,u+.06,.067),p(a,u+.069,.034)],.012,2)
            else:
                m.plate(p0,(0,0,-.041),[(m.u+313+189*y,184+168*(x-1.56)) for x,y,z in p0],1)
            for x in (1.807,2.601):
                m.bolt(*p(x,u,.037))
        if not adc:
            for j in range(4):
                x=2.935+j*.089
                m.pipe([(x,s*.969,1.372),(x,s*1.23,1.395)],.013,2)
            m.pipe([(3.585,.224*s,1.246),(3.461,.437*s,1.337),(3.113,1.265*s,1.471)],.033,1)
        for u in (1.37,1.53):
            m.pipe([(-1.914+.324*i,s*(u+.03*sin(i)),deck+.038) for i in range(12)],.019,2)
        for x in (-1.56,-.064,1.17):
            m.box((x,1.45*s,deck+.041),(.095,.234,.058),1)
    m.tube((0,0,deck-.062),(0,0,deck+.074),1.19,2,n=64)
    return deck


def roll(m,s,x,y,z,length,r,seed):
    # Layered irregular canvas with tight compression under the two straps.
    def surface_point(t,a,d=0):
        c=cos(a)
        h=sin(a)
        pinch=sum(exp(-((t-u)/.041)**2) for u in (.22,.787))
        b=(1-.123*pinch-.159*abs(2*t-1)**8+.051*sin(8*a+seed+t*7)+.026*sin(13*a-7*t))
        def corner(v):return (r*b+d)*abs(v)**.66*(1 if v>=0 else -1)
        return (x+length*(t-.5),s*(y+corner(c)),z+.029*sin(t*7+seed)+corner(h))
    for j in range(26):
        for k in range(24):
            params=[((j+a)/26,tau*(k+b)/24) for a,b in ((0,0),(1,0),(1,1),(0,1))]
            m.patch([surface_point(t,a) for t,a in params],
                    [(218+166*t,119-22*sin(a)) if m.adc else (192+147*t,739-24*sin(a)) for t,a in params],4)
    for t in (0,1):
        m.poly([surface_point(t,tau*k/24) for k in range(24)],kind=2)
        for i in range(2):
            m.pipe([(x+(length+.008)*(t-.5),s*(y+r*(.278+i*.283)*cos(tau*k/18)),
                     z+r*(.257+i*.303)*sin(tau*k/18)) for k in range(19)],.011,2)
    for u in (.22,.787):
        for k in range(24):
            m.poly([surface_point(u+a*.019,tau*(k+b)/24,.016) for a,b in [(-1,0),(1,0),(1,1),(-1,1)]],kind=2)
        m.box(surface_point(u,0,.022),(.078,.025,.056),6)

def upper(m):
    adc=m.adc
    # Independent outlines for the angular and rounded cast studies.
    if adc:
        profile=[(-2.788,1.037,64),(-2.56,1.174,114),(-1.669,1.244,254),(-1.03,1.324,392),
                 (-.974,1.504,441),(-.205,1.531,728),(.482,1.463,901),(1.223,1.03,901),
                 (1.835,.49,1051),(1.963,.301,1080)]
        rings=[(.038,.965,.95,245),(.089,.999,.987,232),(.197,1.,1.,213),
               (.571,.988,.997,146),(.78,.973,.959,115),(.842,.938,.904,94),(.86,.925,.892,85)]
    else:
        profile=[]
        for i in range(29):
            a=pi-i*pi/28
            x=1.867*cos(a)-.113
            profile.append((x,1.521*sin(a)*(1-.122*cos(a)),384+507*i/28))
        rings=[(.041,.945,.931,836),(.092,.976,.98,828),(.181,.997,.998,808),
               (.387,1,1,783),(.483,.982,.962,752),(.59,.917,.901,729),
               (.674,.864,.795,713),(.717,.809,.704,702),(.737,.785,.688,698)]
    h=rings[-1][0]
    for s in (-1,1):
        def pt(i,j):
            x,y,u=profile[i]
            z,fx,fy,v=rings[j]
            return (x*fx,y*fy*s,z),(u,v)
        for i in range(len(profile)-1):
            for j in range(len(rings)-1):
                pts,uv=zip(*(pt(i+a,j+b) for a,b in ((0,0),(1,0),(1,1),(0,1))))
                if adc and i<3:m.poly(pts,kind=2)
                elif (adc and (j>=5 or (j>=4 and i>=6))) or (not adc and (j>=6 or (j>=4 and (i<5 or i>24)))):
                    m.patch(pts,[(m.u+326+109*x,302+146*y) for x,y,z in pts],1)
                else:
                    # The far side gets its own paint instead of mirrored lettering.
                    if (adc and (i==6 or (s>0 and i==5))) or (not adc and 17<=i<=24):
                        m.patch(pts,[(m.u+313+124*x,428-254*z) for x,y,z in pts],1)
                    else:
                        def inset(u,v):
                            if adc:return (u,max(v,110+max(0,u-810)*.135) if u>860 else v)
                            return (u,max(v,709+max(0,u-796)*.38))
                        m.patch(pts,[inset(u,v) for u,v in uv])
        if adc:
            for i in (4,5,6,7,8):
                points=[pt(i,j)[0] for j in range(1,6)]
                m.pipe(points,.013,2)
                for x,y,z in points[1::2]:m.tube((x,y-s*.018,z),(x,y+s*.023,z),.019,6,n=6)
            for z in (.174,.429,.727):
                m.pipe([(-2.88,0,z),(-2.88,s*1.07,z),(-2.245,s*1.473,z),
                        (-1.118,s*1.523,z),(-.855,s*1.377,z)],.024)
            for i in range(10):
                x=-2.247+.146*i
                m.tube((x,s*1.487,.244),(x,s*1.487,.735),.009 if i%3 else .019)
            for j in range(6):
                z=.287+.073*j
                m.tube((-2.267,s*1.495,z),(-1.041,s*1.495,z),.007)
            roll(m,s,-1.64,1.354,.466,1.119,.239,2)
            if s<0:roll(m,s,-1.79,1.25,.848,1.176,.197,4)
            else:roll(m,s,-1.506,1.208,.779,.837,.141,6)
            m.box((-1.497,s*.612,h+.013),(.712,.506,.105),2)
            for i in range(8):
                m.box((-1.811+.09*i,s*.613,h+.078),(.038,.478,.034),1)
            for k in range(11):m.tube((-2.88,s*.089*k,.259),(-2.88,s*.089*k,.721),.009)
            m.box((-2.324,s*.437,.498),(.321,.815,.428),2)
        else:
            for z in (.237,.441):
                m.pipe([(-.97,s*1.027,z),(-1.626,s*1.173,z),(-1.965,s*.844,z),(-1.965,0,z)],.024)
            for x,y in ((-1.142,1.064),(-1.609,1.153),(-1.965,.835)):
                m.tube((x,s*y,.224),(x,s*y,.49),.024)
            roll(m,s,-1.363,1.229,.488,1.061,.217,3)
            if s<0:roll(m,s,-1.448,1.073,.799,.983,.171,4)
            for i in range(4):
                x,y,z=pt(11+4*i,6)[0]
                m.pipe([(x-.094,y,z-.079),(x-.081,y,z+.068),(x+.077,y,z+.068),
                         (x+.101,y,z-.069)],.017)
        # Staggered joints and pressed lids break up highlights across the crown.
        for u,v in ((.677,.284),(.822,.127)):
            m.box((u,v*s,h+.016),(.119,.244,.056),2)
            m.box((u,v*s,h+.052),(.13,.255,.033),1)
            m.box((u+.065,v*s,h+.035),(.012,.193,.035),7)
        for x,y in ((-.928,.518),(.669,.457)):
            m.pipe([(x-.122,s*y,h-.039),(x-.112,s*y,h+.063),
                    (x+.108,s*y,h+.063),(x+.128,s*y,h-.039)],.017)
        for i in range(6):
            m.box((-.958+i*.058,.328*s,h+.016),(.038,.413,.047),2)
        for k in range(5):
            m.bolt(.784,s*(.051+.121*k),h+.003,.014)
    for j in (0,len(rings)-1):
        edge=[pt(i,j)[0] for i in range(len(profile))]
        if not adc:edge[0]=(edge[0][0],0.,edge[0][2])
        across=edge if adc else edge[1:-1]
        pts=edge+[(x,-y,z) for x,y,z in reversed(across)]
        m.patch(pts,[(m.u+347+112*x,322+165*y) for x,y,z in pts],1)
    if adc:
        for i in (0,-1):
            for j in range(len(rings)-1):
                a,b=pt(i,j)[0],pt(i,j+1)[0]
                m.poly([a,b,(b[0],-b[1],b[2]),(a[0],-a[1],a[2])],kind=1)
    for k in range(9):
        a=tau*k/9
        x,y=.162+.332*cos(a),.372+.332*sin(a)
        m.bolt(x,y,h+.014,.014)
    for s in (-1,1):
        if adc:
            m.pipe([(-.71,.961*s,h-.034),(-.609,1.128*s,h+.078),(.273,1.153*s,h+.078),
                    (.448,.951*s,h-.034)],.019)
            for u in (-.57,.037,.239):
                m.tube((u,s*1.118,h-.042),(u,s*1.118,h+.078),.018,2)
        else:
            for i in range(4):
                a=(i+1)*.441
                m.bolt(.98*cos(a),.849*s*sin(a),h-.046,.017)
    facets(m,h)
    m.tube((0,0,.023),(0,0,.216),1.124,2,n=64)
    return h


def studio(team,parts,pivot):
    adc=team=='adc'
    for ob in set(parts.values())-{pivot,parts['weapon']}:
        if ob.name in bpy.data.objects:bpy.data.objects.remove(ob,do_unlink=True)
    mat=finishes(adc)
    if not adc:
        from edp63 import model,atlas
        atlas(mat)
        undercarriage(mat,False)
        return model(mat,pivot)
    undercarriage(mat,adc)
    body=Cast(mat,adc)
    from yard_relief import castings,crown
    height=lower(body)
    castings(body,height)
    body.finish('Fixed | Lower hull',.004)
    moving=Cast(mat,adc)
    h=upper(moving)
    crown(moving,h)
    shell=moving.finish('Moving | Upper shell',.003)
    shell.parent=pivot
    scrim(mat,adc,pivot)
    return height,h

def facets(m,h):
    # Hand-cut ridges and individual panels on the two silhouette studies.
    def band(edge,lower,upper,s,count):
        for i in range(count):
            gap=.014 if m.adc else .043
            a,b=(i+gap)/count,(i+1-gap)/count
            outer=[edge(t,z) for t,z in ((a,lower),(b,lower),(b,upper),(a,upper))]
            inside=[(x-.16,s*(abs(y)-.191),z) for x,y,z in outer]
            m.patch(outer,[(m.u+73+421*t,492-379*z) for t,z in
                           ((a,lower),(b,lower),(b,upper),(a,upper))],1)
            for j in range(4):
                m.poly([outer[j-1],inside[j-1],inside[j],outer[j]],kind=2 if j==1 else 1)
            m.poly(inside[::-1],kind=2)
            for t in (a+.023,b-.023):
                x,y,z=edge(t,upper-.052)
                m.tube((x-.007,y-.012*s,z),(x+.016,y+.012*s,z),.014,6,n=6)
    for s in (-1,1):
        if m.adc:
            def edge(t,z):
                ridge=1-abs(z-.294)*(.92 if z>.294 else 1.49)
                return (.421+1.62*t+.591*ridge*t, s*(1.559-1.37*t+.207*ridge-.022*z),z)
            band(edge,.046,.294,s,3)
            band(edge,.302,.77,s,3)
            for i in range(3):
                a,b=(i+.013)/3,(i+.987)/3
                p,q=edge(a,.77),edge(b,.77)
                u,v=[(x-.498,y*.86,h+.008) for x,y,z in (p,q)]
                m.plate([p,q,v,u],(0,0,-.107),[(m.u+311+117*y,372-142*x) for x,y,z in (p,q,v,u)],1)
                m.poly([edge(a,.046),edge(b,.046),(q[0]-.573,q[1]*.878,.053),
                        (p[0]-.573,p[1]*.878,.053)],kind=2)
            for u in (-.932,-.407,.294):
                m.tube((u,s*1.397,.749),(u,s*1.487,.785),.026,2,n=6)
            for z in (.119,.663):
                m.pipe([(-2.795,s*1.119,z),(-2.572,s*1.481,z),(-1.067,s*1.527,z)],.026,2)
        else:
            def edge(t,z):
                a=.575+t*1.592
                k=1.-abs(z-.214)*(.371 if z>.214 else .253)
                return (1.968*cos(a)*k-.038,s*1.794*sin(a)*k,z)
            band(edge,.047,.207,s,7)
            band(edge,.237,.561,s,7)
            for i in range(7):
                for u in (.183,.82):
                    x,y,z=edge((i+u)/7,.546)
                    m.bolt(x-.021,y*.982,z+.017,.018)
                a,b=(i+.036)/7,(i+.964)/7
                p,q=edge(a,.553),edge(b,.553)
                u,v=[(x*.784,y*.774,.724) for x,y,z in (p,q)]
                m.plate([p,q,v,u],(0,0,-.044),[(m.u+55+i*71,417),(m.u+114+i*71,417),
                                               (m.u+114+i*71,314),(m.u+55+i*71,314)],1)
            jewel(m,s)
        # Offset the raised roof outline from the symmetric hull.
        x=-.627 if s>0 else .316
        y=s*(.817 if m.adc else .641)
        m.box((x,y,h+.068),(.361,.304,.149),2)
        m.box((x+.15,y,h+.077),(.089,.281,.103),7)
        m.box((x+.018,y,h+.161),(.413,.351,.036),1)
        for u in (-.11,.11):m.bolt(x-.142,y+u,h+.184,.012)


def scrim(mat,adc,pivot):
    # A knotted open mesh and folded cut strips share the draped surface.
    m=Cast(mat,adc)
    rng=Random(417 if adc else 63)
    for s in (-1,1):
        span=(1.698 if s<0 else 1.519) if adc else (1.377 if s<0 else 1.19)
        start=-2.659 if adc else -1.886
        n=int(span/.062)
        def pt(u,t):
            x=start+u*span
            k=sin(pi*u)
            sag=.075*sin(7*u+2*s)+.058*sin(23*u)
            crown=(.956 if adc else .853)+.067*k-.163*(s>0)-.117*(1-u)**3
            width=(1.605 if adc else 1.493)+.053*sin(u*10+1)+.078*sin(5*u)
            if t<.51:
                y=.431+(width-.431)*sin(pi*t)
                z=crown-.134*(t/.51)**3+.036*sin(12*t)+sag*.36-.225*exp(-t*13)
            else:
                y=width+.071*sin(8*(t-.5))+.024*sin(55*u)
                z=crown-.134+sag-(t-.51)*(.85+.24*k-.193*(s>0))
            return Vector((x+.03*sin(18*t+14*u),s*y,z))
        for i in range(n):
            for j in range(22):
                u,t=i/n,j/22
                a=pt(u,t)
                b=pt((i+1)/n,t)
                c=pt(u,(j+1)/22)
                d=pt((i+1)/n,(j+1)/22)
                if j==21 and rng.random()<.38:continue
                m.poly([a,b,b.lerp(d,.129),a.lerp(c,.129)],kind=13)
                m.poly([a,c,c.lerp(d,.105),a.lerp(b,.105)],kind=13)
                if rng.random()<.17:continue
                normal=Vector((0,s*min(t*2,1),max(0,1-1.61*t)))
                centre=(a+b+c+d)*.25+normal*rng.uniform(.013,.045)
                colour=rng.choice([11,11,12,12,13,14])
                tail=Vector((rng.uniform(-.039,.039),s*.012,-rng.uniform(.009,.061)))
                m.poly([a,a.lerp(b,.784),centre+.019*Vector((1,0,0)),centre-.016*Vector((1,0,0))],kind=colour)
                m.poly([centre-.016*Vector((1,0,0)),centre+.019*Vector((1,0,0)),
                        c.lerp(d,.722)+tail,c+tail],kind=colour)
    net=m.finish('Draped open mesh',0)
    net.parent=pivot

def jewel(m,s):
    # A dark insert let into the existing silhouette, with a chipped, angled brow.
    y=.787*s
    z=.389
    outline=[(-.169,-.113),(-.124,-.16),(.094,-.16),(.183,-.094),
             (.189,.073),(.115,.174),(-.107,.174),(-.169,.107)]
    def ring(x,scale,skew,lift):
        return [(x-skew*v,y+s*u*scale,z+v*scale+lift) for u,v in outline]
    loops=[ring(1.334,1.56,.35,.034),ring(1.759,1.08,.136,.002),
           ring(1.806,.973,.093,.001),ring(1.788,.843,.071,0)]
    for j,(a,b) in enumerate(zip(loops,loops[1:])):
        for k in range(len(a)):
            m.poly([a[k-1],a[k],b[k],b[k-1]],kind=(1,2,3)[j])
    m.poly(loops[-1],kind=3)
    for x,r,k in [(1.813,.128,2),(1.816,.111,3),(1.818,.092,8),(1.819,.081,9),(1.821,.069,8)]:
        m.tube((x-.038,y,z),(x,y,z),r,k,n=32)
    for i in range(-4,5):
        w=.065*cos(i*.279)
        m.tube((1.823,y-w,z+.014*i),(1.823,y+w,z+.014*i),.004,9,n=6)
    m.tube((1.824,y-.048,z+.038),(1.824,y+.013,z+.038),.004,10,n=6)
    lip=[(1.609,y+s*.203,z+.181),(1.86,y+s*.151,z+.132),
         (1.86,y-s*.15,z+.132),(1.609,y-s*.207,z+.181)]
    m.plate(lip,(0,0,-.017),[(m.u+202,888),(m.u+292,888),(m.u+292,774),(m.u+202,774)],1)
    for u in (-.113,.117):
        m.tube((1.789,y+s*u,z-.097),(1.815,y+s*u,z-.097),.009,6,n=6)
