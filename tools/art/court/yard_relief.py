"""Finer exterior modelling for the two close-up studies."""
from math import sin,cos,tau,pi
from mathutils import Vector


def hoop(m,o,r,wire,axis=2,kind=2,n=32):
    def point(i,j):
        t=i*tau/n
        a=j*tau/6
        u,v=(r+wire*cos(a))*cos(t),(r+wire*cos(a))*sin(t)
        w=wire*sin(a)
        return Vector(o)+Vector([(w,u,v),(u,w,v),(u,v,w)][axis])
    for i in range(n):
        for j in range(6):
            m.poly([point(i+a,j+b) for a,b in ((0,0),(1,0),(1,1),(0,1))],kind=kind)


def cable(m,path,r,kind=2,n=8):
    # Connected rings around a curved centreline avoid the kinks of cylinder chains.
    pts=list(map(Vector,path))
    old=[]
    for i,p in enumerate(pts):
        axis=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        v=axis.orthogonal().normalized() if i==0 else (v-axis*axis.dot(v)).normalized()
        w=axis.cross(v)
        loop=[p+r*(cos(j*tau/n)*v+sin(j*tau/n)*w) for j in range(n)]
        if i:
            for j in range(n):m.poly([old[j-1],loop[j-1],loop[j],old[j]],kind=kind)
        old=loop


def castings(m,deck):
    # Shadow gaps and folded seams on the nose, with intermediate bevels.
    for s in (-1,1):
        for i in range(2):
            y=s*(.321+.565*i)
            m.plate([(3.733,y+dy,z) for dy,z in ((-.265,.982),(.265,.982),(.26,1.129),(-.265,1.129))],
                    (-.036,0,0),[(m.u+51,1041),(m.u+357,1041),(m.u+357,1157),(m.u+51,1157)],1)
            for u in (-.198,.207):
                m.tube((3.718,y+u,1.079),(3.767,y+u,1.079),.021,2,n=6)
        for j in range(3):
            y=s*(.257+.362*j)
            m.box((3.568,y,1.219),(.108,.227,.127),2)
            for k in (-1,0,1):
                m.tube((3.572,y+.07*k-.031,1.289),(3.572,y+.07*k+.031,1.289),.026,1,n=12)
            for u in (-.077,.077):m.bolt(3.539,y+u,1.272,.012)
        # Ribbed returns and irregular, bevelled fronts for the outer mudguards.
        for d in (-1,1):
            x=d*(3.722 if d>0 else 3.732)
            y=s*1.546
            if d<0 or m.adc:
                edge=[(-.307,.976),(-.247,.889),(.238,.901),(.303,.98),(.303,1.278),
                      (.239,1.342),(-.229,1.342),(-.307,1.258)]
                pts=[(x,y+s*a,z) for a,z in edge]
                m.plate(pts,(-d*.065,0,0),[(m.u+316+724*a,774+(1.33-z)*712) for a,z in edge],1)
                cable(m,pts+pts[:2],.013,2)
                for j in range(3):
                    z=1.058+.064*j
                    cable(m,[(x+d*.002,y+u,z+v) for u,v in ((-.21,-.017),(-.164,0),(.171,0),(.21,-.017))],.014,1)
                for u in (-.225,.225):
                    for z in (.966,1.261):m.tube((x,y+u,z),(x+.033*d,y+u,z),.015,6,n=6)
            for j in range(6):
                y=s*(1.268+.101*j)
                m.tube((d*3.539,y-.041,1.401),(d*3.539,y+.041,1.401),.028,2 if j%2 else 1,n=12)
        # Lamp guards, ribbed faces and small castings give a scale cue in front view.
        for j in (-1,1):
            y=1.417*s+j*.081
            hoop(m,(3.317,y,1.477),.062,.008,0,6,18)
            for k in range(-2,3):
                m.tube((3.315,y-.043,1.477+k*.015),(3.315,y+.043,1.477+k*.015),.003,6,n=6)
        for u in (1.28,1.554):
            m.box((3.31,s*u,1.378),(.106,.082,.056),1)
            m.bolt(3.307,s*u,1.402,.014)
        for j in range(3):
            y=s*(.218+.427*j)
            # Small recessed pressings on the slope, oriented to the surface.
            def point(t,u,h):
                x=2.767+t*.626
                return (x,y+u,deck-.236-t*(deck-1.573)+h)
            border=[(.08,-.161),(.899,-.161),(.952,-.109),(.952,.109),(.899,.161),
                    (.08,.161),(.032,.111),(.032,-.111)]
            if m.adc or j<2:
                m.plate([point(t,u,.018) for t,u in border],(0,0,-.025),
                        [(m.u+113+289*t,211+739*u) for t,u in border],2)
                m.plate([point(.052+.897*t,.867*u,.03) for t,u in border],(0,0,-.017),
                        [(m.u+141+246*t,821+681*u) for t,u in border],1)
                for t in (.18,.802):
                    for u in (-.114,.114):m.bolt(*point(t,u,.028),.012)
        # Paired runs of old braided cable clipped to the side and hanging under gravity.
        y=1.961*s
        start=-2.953 if m.adc else -3.087
        length=2.977 if m.adc else 2.329
        height=deck-.221 if m.adc else deck-.108
        def wire(t,lane):
            return (start+length*t,y+s*.009*sin(17*t),height-.137*sin(pi*t)+.059*lane)
        for lane in (0,1):
            cable(m,[wire(i/40,lane) for i in range(41)],.021,2)
            for a in (0,1):
                x,p,z=wire(a,lane)
                m.tube((x-.076,p,z),(x+.076,p,z),.029,6,n=10)
                if lane==0:hoop(m,(x+(.14 if a else -.14),p,z+.03),.073,.016,1,2,20)
        for i in range(4):
            x,p,z=wire(.059+.291*i,0)
            m.box((x,p-s*.037,z+.025),(.053,.079,.209),2)
            m.box((x,p+s*.018,z+.028),(.061,.029,.18),1)
            for d in (-.044,.108):m.tube((x,p,z+d),(x,p+s*.059,z+d),.011,6,n=6)
        for i in range(15):
            x=-3.212+i*.344
            m.box((x,s*1.867,deck-.052),(.107,.035,.081),2)
            m.tube((x-.072,s*1.89,deck-.042),(x+.072,s*1.89,deck-.042),.018,1)
            for dx in (-.049,.049):m.bolt(x+dx,s*1.834,deck-.003,.012)
        for i in range(3):
            x=-3.352+i*.594
            m.box((x,s*1.411,deck+.037),(.422,.184,.029),2)
            for k in range(5):m.box((x+.067*(k-2),s*1.411,deck+.056),(.024,.167,.025),1)

def crown(m,h):
    adc=m.adc
    x,y=(-.366,-.394) if adc else (-.248,-.347)
    for a,b,r in ((x,y,.439),(.157,.366,.325)):
        hoop(m,(a,b,h+.041),r,.018,2,2,40)
        hoop(m,(a,b,h+.022),r+.026,.011,2,6,40)
        for i in range(16):
            v=tau*i/16
            m.bolt(a+(r+.023)*cos(v),b+(r+.023)*sin(v),h+.028,.012)
    for s in (-1,1):
        a=-.627 if s>0 else .316
        b=s*(.817 if adc else .641)
        m.box((a,b,h+.012),(.443,.383,.035),1)
        for k in (-1,1):
            m.tube((a-.195,b+k*.137,h+.043),(a-.195,b+k*.137,h+.161),.018,6)
            m.box((a+.118,b+k*.159,h+.09),(.147,.035,.142),1)
            for j in (-1,1):m.bolt(a+.196*j,b+.163*k,h+.033,.012)
        for j in range(5):
            u=a-.12+j*.041
            m.tube((u,b-.129,h+.185),(u,b+.129,h+.185),.007,2,n=6)
        for k in (0,1):
            u=-1.128+.56*k
            v=s*(1.037 if adc else .843)
            z=h-.008 if adc else h-.021
            m.box((u,v,z),(.494,.16,.037),2)
            for j in range(9):m.box((u+(j-4)*.049,v,z+.03),(.028,.134,.038),1)
        # Clips, edge rails and downturned lips give relief in the off-axis view.
        if adc:
            for k in range(3):
                for t in ((k+.087)/3,(k+.915)/3):
                    for z in (.245,.356,.671):
                        ridge=1-abs(z-.294)*(.92 if z>.294 else 1.49)
                        u=.421+1.62*t+.591*ridge*t
                        v=s*(1.559-1.37*t+.207*ridge-.022*z)
                        m.tube((u-.022,v-.031*s,z),(u+.007,v+.011*s,z),.019,2,n=6)
                        m.tube((u+.007,v+.011*s,z),(u+.011,v+.017*s,z),.012,6,n=6)
            for j in range(5):
                m.tube((-.963+j*.304,1.454*s,.192),(-.963+j*.304,1.523*s,.192),.023,2,n=6)
            for z in (.208,.308,.423):
                cable(m,[(-2.915,1.081*s,z),(-2.688,1.356*s,z),(-2.52,1.524*s,z),(-1.013,1.56*s,z)],.014)
        else:
            for j in range(7):
                a=.575+(j+.5)*1.592/7
                xy=Vector((1.968*cos(a),s*1.794*sin(a),0))
                edge=Vector((-.038,0,.322))+xy*.969
                m.tube(edge-xy*.018,edge+xy*.014,.027,2,n=8)
                m.tube(edge+xy*.012,edge+xy*.018,.016,6,n=6)
        for j in range(2):
            path=[(-1.225,.697*s,h+.115),(-1.108,.802*s,h+.118),
                  (-.937,.859*s,h+.091),(-.723,.93*s,h+.062),(-.608,.916*s,h+.054)]
            cable(m,[(x,y+.034*j,z) for x,y,z in path],.012,2)
        # Recessed service covers toward the front of the roof.
        u=.948 if adc else .748
        v=s*(.636 if adc else .489)
        for r,z,k in ((.179,.005,2),(.161,.021,1)):
            m.tube((u,v,h-.046),(u,v,h+z),r,k,n=24)
        for i in range(8):
            a=tau*i/8
            m.bolt(u+.135*cos(a),v+.135*sin(a),h+.019,.012)
        cable(m,[(u-.072,v,h+.016),(u-.062,v,h+.066),(u+.062,v,h+.066),(u+.072,v,h+.016)],.012)
