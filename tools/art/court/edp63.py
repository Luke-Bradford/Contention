"""EDP 63 art study, based on original three-quarter, side and plan artwork."""
from math import cos,sin,pi,tau
from random import Random
from mathutils import Vector
from patrol_render import surface,texture
from pool_mesh import multiply
from yard_data import OUT
from yard_cast import Cast
from yard_relief import cable,hoop

K=.00608
KY=.00636


def atlas(mat):
    # A shaded reflection inside the recess, with the brightness of the film still.
    for i,rgb in ((8,(.042,.002,.003)),(9,(.141,.007,.006))):
        shader=next(n for n in mat[i].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        shader.inputs[0].default_value=(*rgb,1)
        shader.inputs['Emission Color'].default_value=(*rgb,1)
        shader.inputs['Emission Strength'].default_value=.118
    for label,rough,metal,tint in [('Body',.578,.221,(.734,.814,.684)),
                                   ('Drape',.864,.012,(.412,.493,.359)),
                                   ('Reference inset',.572,.253,(.89,.889,.871)),
                                   ('Earth',.86,.034,(.783,.719,.654))]:
        m,t,p=surface('63 | '+label,rough=rough)
        node=texture(t,OUT/('edp63.png' if label=='Reference inset' else 'edp63_sheet.png'))
        t.links.new(multiply(t,node.outputs[0],tint),p.inputs[0])
        p.inputs['Metallic'].default_value=metal
        b=t.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value=.524
        b.inputs['Distance'].default_value=.026 if label=='Drape' else .0086
        t.links.new(node.outputs[0],b.inputs['Height'])
        t.links.new(b.outputs[0],p.inputs['Normal'])
        mat.append(m)


class Skin(Cast):
    def __init__(self,mat,moving=False):
        super().__init__(mat,False)
        self.cx,self.cz=(653,289) if moving else (627,575)

    def pos(self,x,y,z):
        return ((x-self.cx)*K,y*KY,(self.cz-z)*K)

    def surface(self,pts,mode='top',uv=None,k=15):
        if uv is None:
            uv=[(x,z) if mode=='side' else (x,942-y) for x,y,z in pts]
        if k==17:uv=[(x*1254/1754,z*1254/897) for x,z in uv]
        self.patch([self.pos(*p) for p in pts],uv,k)

    def trim(self,path,r=1.94,k=2):
        cable(self,[self.pos(*p) for p in path],r*K,k)

    def block(self,x,y,z,dx,dy,dz,k=2):
        self.box(self.pos(x,y,z),(dx*K,dy*KY,dz*K),k)

    def stud(self,x,y,z,r=2.8):
        self.bolt(*self.pos(x,y,z),r*K)

    def band(self,a,b,mode='top',k=15):
        for i in range(1,len(a)):
            self.surface([a[i-1],b[i-1],b[i],a[i]],mode,k=k)


def hull(m):
    for s in (-1,1):
        sections=[]
        for x,w,z,b in [(14,237,312,425),(53,264,302,466),(159,264,301,504),
                        (615,267,296,507),(735,262,294,508),(957,257,313,507),
                        (1123,246,337,472),(1184,207,371,434)]:
            ring=[(x,s*y,v) for y,v in [(0,z),(w-58,z+1),(w,z+12),(w,z+76),
                                         (179,z+91),(171,b),(0,b)]]
            sections.append(ring)
        for a,b in zip(sections,sections[1:]):
            for j in range(6):
                pts=[a[j],b[j],b[j+1],a[j+1]]
                if j<2:
                    m.surface(pts,uv=[(min(x,1161),942-y if x<=954 or abs(y)>68 else 942-abs(y)-93)
                                       for x,y,z in pts])
                else:m.poly([m.pos(*p) for p in pts],kind=2)
        for end in (sections[0],sections[-1]):
            m.surface(end,uv=[(894+abs(y)*.711,718+(z-294)*.699) for x,y,z in end])
        # Side returns, overlapping rubber valance and the narrow hinge line.
        cuts=[16,138,202,321,437,568,650,737,794,870,951,1038,1119,1192]
        for i,(u,v) in enumerate(zip(cuts,cuts[1:])):
            def section(x,t):
                z=300-11*sin(pi*(x-14)/1180)+max(0,x-740)*.112
                lip=332+max(0,x-951)*.183
                end=420 if i else 383
                d=294+1.49*cos(3*i)
                return [(x,s*y,h) for y,h in [(194,z),(253,z),(d,lip),(d+1,end),
                        (d-3,end+5),(d-11,end+(36+6*sin(i+2*t) if 0<i<12 else 12))]]
            a=section(u+1,0)
            b=section(v-1,1)
            for j in range(5):
                pts=[a[j],b[j],b[j+1],a[j+1]]
                if j==0:m.surface(pts)
                elif j==4 and i==0:pass
                elif i>=11 and j>=2:
                    m.surface(pts,uv=[(869+(x-1038)*.47,min(451,z)) for x,y,z in pts])
                else:m.surface(pts,'side')
            for ring in (a,b):
                for j in range(2,5):
                    p,q=ring[j:j+2]
                    m.poly([m.pos(*p),m.pos(*q),m.pos(q[0],q[1]-s*13,q[2]),
                            m.pos(p[0],p[1]-s*13,p[2])],kind=2)
            m.trim([a[2],b[2]],1.61)
            if i<12:
                for x,y,z in (a[2],b[2]):
                    m.tube(m.pos(x,y,z+9),m.pos(x,y+s*5,z+9),.012,6,n=6)
                m.block(a[2][0],s*297,399 if i else 365,8,7,19,2)
                if i:m.trim([(u+4,s*297,394),(u+4,s*297,409)],1.48,6)
                for x,y,z in (a[1],b[1]):m.stud(x,s*251,z-1)
        # Front corners project past the main lower body.
        for y in (177,292):
            outline=[(1083,s*y,331),(1163,s*y,326),(1223,s*y,345),(1236,s*y,408),
                     (1206,s*y,418),(1091,s*y,423)]
            m.surface(outline,'side')
        outline=[(1083,331),(1163,326),(1223,345),(1236,408),(1206,418),(1091,423)]
        for j in range(1,len(outline)):
            a,b=outline[j-1:j+1]
            pts=[(x,y*s,z) for (x,z),y in ((a,177),(a,292),(b,292),(b,177))]
            if j<=2:m.surface(pts,uv=[(min(1222,x),942-y) for x,y,z in pts])
            else:m.surface(pts,uv=[(1204,543),(952,554),(956,605),(1200,591)],k=17)
        m.block(1222,s*239,366,13,86,38,3)
        for y in (217,254):
            m.tube(m.pos(1226,s*y,367),m.pos(1233,s*y,367),.087,2,n=24)
            m.tube(m.pos(1231,s*y,367),m.pos(1235,s*y,367),.065,7,n=24)
        for v in (344,352,362,372,382,388):m.trim([(1239,195*s,v),(1239,283*s,v)],1.03)
        for j in range(10):m.trim([(1239,(195+j*9.7)*s,344),(1239,(195+j*9.7)*s,388)],1.05)
        for y in (195,283):m.trim([(1205,y*s,329),(1234,y*s,338),(1240,y*s,347),
                                   (1240,y*s,391),(1209,y*s,398)],2.4)
        # Faceted nose and underside. The front grain comes from the three-quarter art.
        def nose(y):
            return [(964,s*y,311),(1119,s*y,334),(1185,s*y,372),(1196,s*y,399),(1113,s*y,469),(897,s*y,508)]
        for a,b in ((0,99),(102,178)):
            l,r=nose(a),nose(b)
            for j in range(2):
                pts=[l[j],l[j+1],r[j+1],r[j]]
                m.surface(pts,uv=[(min(x-37,1154),734+abs(y)*.517) for x,y,z in pts])
            for j in (2,3,4):
                pts=[l[j],l[j+1],r[j+1],r[j]]
                m.surface(pts,uv=[(1380-y*.765,512+(z-372)*.997) for x,y,z in pts],k=17)
            m.trim(l[:3],1.51,2)
            for x,y,z in r[:3]:m.stud(x,y,z-2)
        for x,y,z in [(1098,154*s,335),(1067,161*s,329),(106,136*s,302)]:
            m.trim([(x-17,y,z),(x-14,y,z-8),(x+14,y,z-8),(x+17,y,z)],2.31)
        for j in range(2):
            m.trim([(742+i*28,s*(244-j*9-23*sin(pi*i/13)),285+3.51*i-3.8*sin(pi*i/13))
                    for i in range(14)],2.24,2)
        for x in (760,866,939):
            m.block(x,230*s,284+.117*(x-740),13,22,9,2)
        m.block(1185,128*s,394,41,24,21)
        hoop(m,m.pos(1204,128*s,416),.099,.025,1)
        for j in range(2):
            m.block(92+125*j,s*102,297,119,161,11,3)
            for i in range(16):m.block(37+j*125+i*7.39,s*102,289,2.84,154,4,2)
        for y in (37,109,179):
            m.trim([(12,s*y,321),(-3,s*y,328),(-3,s*y,356),(12,s*y,365)],3.29)
        m.block(16,147*s,389,19,183,51)
        for i in range(7):m.block(5,147*s,368+i*6,6,164,2)
    m.tube((0,0,1.63),(0,0,1.742),1.212,2,n=64)
    return 1.707

def canopy(m):
    # Side and top islands share borders along the sharp change in slope.
    for s in (-1,1):
        cuts=[66,214,376,522,611,714,796,867,932]
        roof=[172,164,158,161,162,171,178,184,203]
        width=[153,191,217,226,225,217,168,119,77]
        loops=[]
        for i,(x,a,w) in enumerate(zip(cuts,roof,width)):
            belt=194 if i<5 else [201,212,217,234][i-5]
            outer=w+(15 if i>=5 else 0)
            pts=[(x,0,a),(x,s*(w*.76),a+6),(x,s*w,belt),(x,s*outer,belt+25),
                 (x,s*(outer-9),max(263,belt+27)),(x,s*(w-42),278),(x,0,279)]
            loops.append(pts)
        for i,(a,b) in enumerate(zip(loops,loops[1:])):
            for j in range(6):
                pts=[a[j],b[j],b[j+1],a[j+1]]
                if j<=1:
                    m.surface(pts,uv=[(min(816,x*.896),844-abs(y)*.626) for x,y,z in pts])
                elif j<=3 and i<7:
                    if s>0 and i==3:m.surface(pts,uv=[(235+(x-522),713+(z-203)) for x,y,z in pts])
                    else:m.surface(pts,'side',[(x,min(z,277)) for x,y,z in pts])
                else:m.poly([m.pos(*p) for p in pts],kind=2)
        for end in (loops[0],loops[-1]):m.poly([m.pos(*p) for p in end],kind=2)
        # Two swept side planes and a notched front edge.
        for j in range(3):
            a,b=[[(612,228,201),(716,233,215),(805,211,221),(889,161,229)][k] for k in (j,j+1)]
            def lines(u):
                x,y,v=[p+(q-p)*u for p,q in zip(a,b)]
                shift=(j+u)*.333
                return [(x-18,s*(y-83),v-35),(x+29*shift,s*y,v-18),
                        (x+47*shift,s*(y+8),v+18),(x+32*shift,s*(y-17),v+42),
                        (x,s*(y-44),278)]
            l,r=lines(.012),lines(.984)
            for k in range(4):
                pts=[l[k],r[k],r[k+1],l[k+1]]
                if k==0:m.surface(pts,uv=[(min(x*.866,832),801-abs(y)*.488) for x,y,z in pts])
                else:m.surface(pts,uv=[(min(x,926),min(271,z)) for x,y,z in pts])
            for line in (l,r):
                m.poly([m.pos(*p) for p in line],kind=2)
                m.trim(line[:3],1.28)
                for x,y,z in line[1:3]:
                    m.tube(m.pos(x,y-s*3,z),m.pos(x,y+s*3,z),.014,2,n=6)
        # Slender, dark ruby rectangles inset below the overhang.
        for d in (0,1):
            y=(67+31*d)*s
            m.block(946,y,258,23,34,24,2)
            m.block(958,y,258,3,29,17,3)
            m.block(960,y,258,1,25,12,8)
            m.block(961,y,257,1,19,3,9)
        a=[(779,23*s,188),(867,21*s,206),(978,27*s,236),(969,28*s,244),
           (934,28*s,257),(917,26*s,278)]
        b=[(763,131*s,208),(851,141*s,223),(961,133*s,236),(954,133*s,244),
           (903,123*s,266),(887,121*s,278)]
        for j in (0,1,2):
            pts=[a[j],b[j],b[j+1],a[j+1]]
            m.surface(pts,uv=[(x-163,829-.69*abs(y)) for x,y,z in pts])
        m.poly([m.pos(*p) for p in b],kind=2)
        m.poly([m.pos(*p) for p in a],kind=2)
        m.trim([a[2],b[2]],2.11,1)
        m.trim([(965,42*s,271),(965,124*s,271),(925,141*s,258)],3.18,2)
        for y in (39,87,114):m.stud(952,y*s,233,1.88)
        for x,y,z in [(542,213*s,199),(616,216*s,201),(786,127*s,203),(732,104*s,195)]:
            m.trim([(x-8,y,z),(x-7,y,z-9),(x+8,y,z-9),(x+9,y,z)],1.89)
        for j in range(6):
            m.tube(m.pos(265+j*62,s*218,221),m.pos(265+j*62,s*226,221),.015,6,n=6)
        # Narrow roof boxes have pitched shoulders with glazed inset faces.
        x,y,z=(626,-133,179) if s<0 else (709,109,188)
        ring=[(x+u,s*v+y,z+w) for u,v,w in [(-75,-41,14),(-38,-37,-20),
              (38,-36,-18),(63,-45,14)]]
        far=[(a,b+s*71,c) for a,b,c in ring]
        m.band(ring,far)
        for pts in [ring,far]:m.poly([m.pos(*p) for p in pts],kind=1)
        m.block(x+45,y,z-3,14,54,16,2)
        m.block(x+53,y,z-3,4,46,11,7)
        m.block(x+48,y,z-13,25,61,4,1)
        for u in (-24,24):m.stud(x+17,y+u,z-20)
    for u in (-29,27):
        for v in (-25,25):
            m.trim([(621+u,-132+v,161),(621+u,-132+v,107),
                    (621-u,-132+v,107)],2.39,2)
        m.trim([(621+u,-157,107),(621+u,-107,107)],2.28)
    m.block(621,-132,136,41,37,25)
    for v in (-9,9):
        m.tube(m.pos(638,-132+v,136),m.pos(647,-132+v,136),.052,7,n=12)
    m.tube(m.pos(568,-133,167),m.pos(568,-133,127),.042,2,n=16)
    m.tube(m.pos(568,-133,133),m.pos(568,-133,109),.062,1,n=16)
    for x,y,z in ((444,27,24),(489,43,73)):
        m.tube(m.pos(x,y,195),m.pos(x,y,142),.046,2,n=12)
        m.tube(m.pos(x,y,146),m.pos(x-4,y,z),.007,2,n=6)
    m.tube((-.138,0,-.0207),(-.138,0,.154),1.159,2,n=64)
    return (289-162)*K


def baggage(m):
    for i in range(4):
        y=-151+101*i
        for j in range(2):
            def knot(u,a):
                def curve(v):return abs(v)**.511*(1 if v>0 else -1)
                size=1.029-.18*(2*u-1)**6-.156*(abs(u-.482)<.043)+.049*sin(9*a+u*14+i)
                return (31+11*sin(7*i+4*j)+183*u,y+49*curve(cos(a))*size,242-j*51+30*curve(sin(a))*size+5*cos(11*u+i+j)+6*sin(i*j+u*4))
            for k in range(20):
                for l in range(20):
                    pts=[knot((k+u)/20,tau*(l+v)/20) for u,v in ((0,0),(1,0),(1,1),(0,1))]
                    m.surface(pts,uv=[(x,961+(a-y)*1.372) for x,a,z in pts],k=16)
            for u in (0,1):
                m.surface([knot(u,tau*j/20) for j in range(20)],uv=[
                    (72+34*cos(tau*j/20),841+39*sin(tau*j/20)) for j in range(20)],k=16)
            for u in (.124,.749):
                pts=[(x,y+1.039*(v-y),242-j*51+1.048*(z-242+j*51)) for x,v,z
                     in [knot(u,tau*l/30) for l in range(32)]]
                m.trim(pts,3.01,2)

def fabric(m,front=False):
    rng=Random(63)
    for s in ([-1] if front else [-1,1]):
        n=22 if front else 40
        def knot(u,t):
            wave=sin(21*u+2.6*t)+.39*sin(51*u+17*t)
            lip=sin(16*u+3*t+.42)+.26*cos(43*u-11*t)
            if front:
                x=964+139*u+21*sin(t*3.16+4*u)+4*wave
                y=194+110*sin(min(1,t*1.94)*pi/2)+5*lip
                z=316+7*wave+19*u+min(.51,t)*33+max(0,t-.51)*(133+116*(1-u)+42*lip)
            else:
                x=197+323*u+13*sin(19*u+2*t)+4*lip
                y=19+216*sin(min(1,t*1.78)*pi/2)+8*wave
                z=148+6*wave+8*lip+48*t**2+max(0,t-.56)*(153+59*lip)-.47*max(0,u-.86)*220
                if s>0:z-=6*t
                if t<.18:z+=max(0,.18-t)*164
            return (x,y*s,z if front else min(z,268))
        def tex(u,t):
            if front:return (985+109*u,331+87*t)
            return (226+279*u,161+101*t)
        for i in range(n):
            for j in range(26):
                u=i/n
                t=j/26
                if t>.88 and rng.random()<.196:continue
                params=[((i+a)/n,(j+b)/26) for a,b in ((0,0),(1,0),(1,1),(0,1))]
                pts=[knot(a,b) for a,b in params]
                m.surface(pts,uv=[tex(*p) for p in params],k=16)
                if rng.random()<(.582 if front else .116):continue
                x,y,z=pts[0]
                offset=2+6*t
                dx=rng.uniform(-8,9)
                l=rng.uniform(7,28)
                b=rng.uniform(3,10)
                r=[(x,y,z),(x+b,y,z),(x+b+dx,s*offset+y,z+l*.439),
                   (x+dx,y+s*offset,z+l*.532),(x+dx+3,y+s*offset*.64,z+l)]
                if not front:r=[(u,v,min(267,w)) for u,v,w in r]
                col=rng.choice([11,12,13,14,16,16])
                for row in ((0,1,2,3),(3,2,4)):
                    m.surface([r[k] for k in row],uv=[tex(u+.017*(k%2),min(1,t+.032*k)) for k in row],k=col)
        if not front:
            for u in (.187,.56,.911):
                for i in range(12):
                    x,y,z=knot(u,1.)
                    a=i/12
                    b=(i+1)/12
                    def p(v,w):
                        return (x+11*sin(4*v)+w*(15-v*9),y+s*9*sin(v*9),min(z,236)+(28 if u>.5 else 22)*v+5*w)
                    m.surface([p(a,0),p(a,1),p(b,1),p(b,0)],uv=[
                        (231,211+52*a),(257,211+52*a),(257,211+52*b),(231,211+52*b)],k=16)


def foreground(mat,pivot):
    # Trace the visible silhouette in the concept. Wrap the painted highlights
    # continuously along it so the rings do not read as soft inflated shapes.
    mesh=Skin(mat,True)
    profile=[(972,35),(1011,35),(1022,35),(1028,32),(1035,31),
             (1039,31),(1040,28),(1112,28),(1116,32),(1122,32),
             (1124,30),(1142,30),(1144,32),(1150,32),(1152,30),
             (1220,30),(1224,28),(1228,23),(1233,22),(1445,22),
             (1446,23),(1454,23),(1455,22),(1607,22),(1609,23),
             (1616,23),(1617,22),(1670,22),(1673,24),(1688,24),
             (1690,25),(1703,25),(1707,24),(1707,20),(1700,19)]
    def ring(x,r):
        u=(x-1020)/687
        return [(1.798+u*3.89,r*.00548*cos(a),.402+r*.00548*sin(a)) for a in (tau*j/48 for j in range(48))]
    def coords(x,r,j):
        col=max(1038,x)
        return (col,301-(col-1020)*.097-.82*r*sin(tau*j/48))
    for i,(a,b) in enumerate(zip(profile,profile[1:])):
        l,r=ring(*a),ring(*b)
        for j in range(48):
            pts=[l[j-1],l[j],r[j],r[j-1]]
            if a[0]<1035 or i>=len(profile)-3:mesh.poly(pts,kind=2 if i<len(profile)-2 else 3)
            else:
                uv=[coords(*p,k) for p,k in ((a,j-1),(a,j),(b,j),(b,j-1))]
                mesh.patch(pts,[(x*1254/1754,y*1254/897) for x,y in uv],17)
    mesh.poly(ring(*profile[-1]),kind=3)
    obj=mesh.finish('weapon',0)
    for face in obj.data.polygons:
        face.use_smooth=abs(face.normal.x)<.25
    obj.parent=pivot
    obj['artwork']='edp63.png'


def model(mat,pivot):
    body=Skin(mat)
    height=hull(body)
    hardware(body)
    fabric(body,True)
    apron(body)
    body.finish('Fixed | Lower hull',.003)
    top=Skin(mat,True)
    h=canopy(top)
    foreground(mat,pivot)
    baggage(top)
    fittings(top)
    top.finish('Moving | Upper shell',.003).parent=pivot
    net=Skin(mat,True)
    fabric(net)
    net.finish('Draped open mesh',0).parent=pivot
    return height,h

def hardware(m):
    for s in (-1,1):
        for u,v in zip([135,207,323,438,565,648,738,792,867,950],
                       [207,323,438,565,648,738,792,867,950,1038]):
            for x in (u+7,v-7):
                for z in (342,407,428):
                    m.tube(m.pos(x,s*293,z),m.pos(x,s*299,z),.013,2,n=6)
            for z in (347,397):
                m.trim([(u-2,299*s,z),(u+6,299*s,z)],2.04,6)
            m.trim([(u+5,296*s,416),(v-4,296*s,416)],1.49)
        for i in range(6):
            x=769+i*48
            y=(105+13*sin(i))*s
            z=296+max(0,x-743)*.094
            m.trim([(x,y,z),(x+2,y,z-7),(x+14,y,z-7),(x+16,y,z)],1.76)
        for y in (72,141):
            m.trim([(961,s*y,306),(1113,s*y,329),(1184,s*y,369)],1.37)
        for i in range(4):
            x=979+i*48
            z=308+i*8
            for y in (64,148):m.stud(x,s*y,z)
        m.trim([(1031,s*178,316),(1149,s*173,321),(1182,s*179,352),(1191,s*182,393)],3.12)
        for j in range(3):
            m.block(1142+j*14,s*145,343+j*8,8,27,7,2)
        for v in (11,111):
            m.trim([(1170,s*v,373),(1173,s*v,359),(1176,s*(v+17),361),(1179,s*(v+17),374)],1.79,2)
        for j in range(6):
            m.block(1015+j*32,258*s,322+2*j,17,12,6,1)
            m.stud(1015+j*32,258*s,319+2*j,1.84)
        m.block(1183,136*s,390,24,19,28,1)
        for j in range(6):
            x=1053+19*j
            m.stud(x,224*s,332+.422*j)
        for k in range(16):
            x=26+k*58
            m.stud(x,s*233,298-9*sin(pi*x/925)+.1*max(0,x-741),1.93)
        m.trim([(14,s*216,309),(36,s*246,304),(238,s*238,293),(532,s*229,286)],2.21)
        for i in range(9):
            m.trim([(17,s*(24+i*19),311),(7,s*(24+i*19),336),(8,s*(24+i*19),362)],2.2)


def fittings(m):
    for s in (-1,1):
        for i in range(6):
            x=618+48*i
            z=165+5*i
            m.stud(x,77*s,z)
            m.stud(x,112*s,z+2,1.74)
        for x in (527,610):
            m.trim([(x,s*226,196),(x,s*226,257)],1.92,2)
            for z in (208,248):
                m.tube(m.pos(x,224*s,z),m.pos(x,231*s,z),.013,6,n=6)
        for x,y,z in ((728,126,181),(858,41,199),(805,152,183)):
            m.trim([(x-9,y*s,z),(x-7,y*s,z-10),(x+6,y*s,z-10),(x+8,y*s,z)],2.07)
        for i in range(5):
            m.block(676+12*i,s*147,173+i*1.15,6,37,6,2)
        for j in range(8):
            y=j*24
            m.trim([(212,y*s,268),(39,y*s,269),(24,y*s,244)],2.11,2)
        for u in (578,707,814):
            m.stud(u,s*58,161+.109*(u-614),2.13)
    for x,y,r in ((612,-55,68),(679,58,51)):
        hoop(m,m.pos(x,y,162),r*K,.011,2,2,40)
        for k in range(16):
            a=tau*k/16
            m.stud(x+r*cos(a),y+r*sin(a),161,1.98)

def apron(m):
    # Frayed front hem with long, uneven tears and soft doubled edges.
    for i,(x,span,drop) in enumerate(((984,22,78),(1002,18,53),(1024,24,28),(1061,9,36))):
        def point(u,t):
            return (x+span*u-19*t+3.2*sin(11*t+i),
                    -308-5*sin(t*9+3*u)-9*sin(pi*t)-4.7*cos(u*6+i),
                    377+t*(drop+10*sin(5*u+i))+2*cos(7*t+u))
        for j in range(11):
            for k in range(4):
                params=[((k+a)/4,(j+b)/11) for a,b in ((0,0),(1,0),(1,1),(0,1))]
                m.surface([point(u,t) for u,t in params],uv=[(1004+22*u,336+86*t) for u,t in params],k=16)
        m.trim([point(.032,t/15) for t in range(16)],.74,11)
