"""Canvas, padded luggage and an asymmetric sheet for the existing rack. All distances in mm."""
from math import sin,cos,exp,pi
from march_geometry import Bundle
from fleet_geometry import rack


def slope(t,x,w):
    return exp(-((t-x)/w)**2)


def shell(m,label,mat,cx,cz,w,d,h,phase,ties,shape=.56,bottom=2404,covered=False):
    """Round off both end gussets. Gather creases toward the compression strips."""
    start=len(m.points)
    count=(47,23,11)[m.level]
    n=(36,20,10)[m.level]
    def point(t,a,b):
        x=cx+t
        c=t/w
        end=abs(c)**10
        pinch=sum(slope(max(0.,abs(x-p)-28),0,33) for p in ties)
        u=phase+.019*t
        fold=sin(13*a+7*b+u)+.6*sin(5*a+14*b-.74*u)+.3*cos(24*b+27*a-.41*u)
        pull=sum(slope(x,p+(1.-b)*54*a,16) for p in ties)
        v=((.036 if covered else .023)*fold+.036*pull)*(1.-.91*pinch)
        depth=d*(1.-.18*end-.085*pinch+v)
        height=h*(1.+.047*sin(u*.43)+.014*cos(u+.8)-.078*pinch+v)
        if covered:
            height+=66*slope(x,267,205)-52*slope(x,-91,113)-46*slope(x,-543,163)
            depth+=11*sin(.011*x+.64*b)
        # Folds end where the sheet is tucked under the base.
        y=bottom+(.5+.5*b)*height-b*.166*h*end+4*sin(u+3*a)
        return (x+end*(1.3*sin(5*a-8*b)+1.2*b),y,cz-a*depth+.014*t+4*sin(.007*t+b))
    # Sample by direction. Preserve longitudinal rows across the crown and the side.
    rings=[]
    exponent=2./shape
    for j in range(count):
        row=[]
        t=-w+2*w*j/(count-1)
        for k in range(n):
            a,b=cos(k*2*pi/n),sin(k*2*pi/n)
            scale=(abs(a)**exponent+abs(b)**exponent)**(-1./exponent)
            row.append(m.vertex(point(t,a*scale,b*scale),label))
        rings.append(row)
    first=len(m.faces)
    m.connect(rings,mat,label)
    if covered and not m.level:
        # Dye the repair into a contiguous rectangle of the actual cover.
        for j in range(28,32):
            for k in range(7,11):
                pos=first+(j*n+k)*2
                m.swatches[pos:pos+2]=["liner","liner"]
    point.paths=[[m.points[row[i]] for row in rings] for i in range(n)]
    if m.level==0:
        for row in (rings[1],rings[-2]):
            path=[m.points[i] for i in row+row[:2]]
            m.rail("gusset piping",path,9,"drill" if mat!="drill" else "canvas",5)
    return start,point


def strip(m,patch,a,b,x0,x1,width,tag,material):
    i=max(range(len(patch.paths)),key=lambda k:a*cos(2*pi*k/len(patch.paths))+b*sin(2*pi*k/len(patch.paths)))
    path=patch.paths[i]
    mid=path[len(path)//2][0]
    # Use the exact edge loop. Changes of bag shape and LOD now move this trim as well.
    edge=[(x,y+2*b,z-2*a) for x,y,z in path if x0<=x-mid<=x1]
    m.rail(tag,edge,min(width,11),material,5 if not m.level else 4)


def web(m,start,cx,width,mat,offset=0):
    # The hull is fitted through the two tape edges. Include the rack
    # in the lower support plane so the underside touches the slats.
    pts=m.points[start:]
    near=[(z,y) for x,y,z in pts if abs(cx-x)<width*.5+(6,30,70)[m.level]]
    if not near:raise ValueError("Unseated tie")
    n=(40,20,12)[m.level]
    planes=[]
    for j in range(n):
        theta=j*2*pi/n
        a,b=sin(theta),-cos(theta)
        planes.append((a,b,max(a*z+b*y for z,y in near)+1.2))
    path=[]
    for (a,b,c),(p,q,r) in zip(planes[-1:]+planes[:-1],planes):
        det=a*q-b*p
        path.append((cx,(a*r-p*c)/det,(c*q-r*b)/det))
    m.ribbon("webbing",path+path[:2],width,mat,7)
    if m.level:return
    def top(z):
        return min((c-a*z)/b for a,b,c in planes if b>.001)
    z=(min(v[0] for v in near)+max(v[0] for v in near))*.5+offset
    y=top(z)
    # Rectangular strap slide with the cloth doubled back under its centre.
    for s in (-1,1):
        x=cx+s*(width*.5+1)
        m.rail("slider",[(x,top(z+j)+4,z+j) for j in (-20,0,20)],9,"metal",6)
    for j in (-17,0,17):
        m.rail("bar",[(cx+s*(width*.5+2),top(z+j)+4,z+j) for s in (-1,1)],9,"metal",6)
    path=[(cx+j*.07,top(z+j)+v,z+j) for j,v in ((-4,5),(9,13),(24,11),(48,10),(74,17),(92,8))]
    m.ribbon("returned end",path,width-6,"canvas" if mat=="welt" else "tie",5)
    m.ribbon("keeper",[(cx+s*(width*.5+1),top(z+46)+v,z+46) for s,v in
                        ((-1,1),(-1,13),(-.8,16),(.8,16),(1,13),(1,1))],17,mat,4,(0,0,1))


def handle(m,point,t,rise):
    if m.level==2:return
    path=[]
    for off,lift in [(-103,-12),(-92,7),(-85,21),(-64,rise),(-21,rise+6),
                     (37,rise+2),(71,rise-2),(95,12),(108,-11)]:
        x,y,z=point(t+off,0,1)
        path.append((x,y+lift,z+lift*.32))
    m.ribbon("carry loop",path,31,"welt",10,(0,0,1))
    if not m.level:m.tape("folded grip",path[3:7],39,16,"drill",(0,0,1),8)


def case(m,x,z,w,d,h,mat,seed):
    straps=(x-.54*w,x+.54*w)
    start,point=shell(m,"holdall",mat,x,z,w,d,h,seed,straps,.455)
    if m.level!=2:
        strip(m,point,0,1,-w*.95,w*.95,24,"zip guard","tie")
        strip(m,point,-1,.16,-w*.91,w*.91,28,"edge tape","drill")
    # A shaped flap pocket on the outside face, with one lower bellows fold.
    if m.level==0 and w<400:
        length=min(142,w*.40)
        def pouch(a,b,t,u,v,j):
            q,r,s=point(t,-1,-.17)
            return (q,r+b,s+4-a-19*(t/length)**8+3*cos(8*v+u*2))
        m.pillow("bellows pocket",[(length*(i/6-1),0,0,32,72-14*(i/6-1)**4) for i in range(13)],
                 "canvas",14,pouch,.48)
        path=[]
        for i in range(15):
            t=length*(i/7-1)
            q,r,s=point(t,-1,-.17)
            path.append((q,r+43-10*sin(.013*t),s+34-19*(t/length)**8))
        m.tape("flap",path,58,12,mat,(0,1,0),8)
        q,r,s=path[7]
        m.ribbon("pocket pull",[(q,r+14,s+1),(q,r-28,s+12),(q+3,r-61,s+7)],26,"welt",7)
    for i,p in enumerate(straps):
        web(m,start,p,47,"liner" if mat=="oat" else "welt",-64+69*i)
    handle(m,point,0,44)


def bedroll(m):
    # Tucked ends expose the edge of a roll, set into a contrasting binding.
    cx=-26
    straps=(-332,296)
    start,point=shell(m,"wool roll","slate",cx,-166,522,130,259,1.13,straps,.93)
    if not m.level:
        for s in (-1,1):
            path=[]
            for i in range(72):
                angle=.231*i
                r=.072+.0094*i
                x,y,z=point(s*522,r*cos(angle),r*sin(angle))
                path.append((x+s*2,y,z))
            m.rail("spiral",path,9,"canvas",5)
    for p in straps:web(m,start,p,36,"drill",-28)


def storm(m):
    ties=(-441,-108,351)
    start,point=shell(m,"waxed cover","reed",0,-371,625,323,371,2.62,ties,.52,covered=True)
    if m.level!=2:
        strip(m,point,.17,1,-577,561,21,"lap seam","liner")
        for a in (-1,1):strip(m,point,a,-.36,-570,572,28,"skirt","liner")
    for j,p in enumerate(ties):web(m,start,p,49,"drill" if j==1 else "welt",[-108,84,4][j])


def build(name,lod):
    m=Bundle(lod)
    rack(m)
    if name=="Camp":
        case(m,-319,-411,273,239,306,"slate",.72)
        case(m,293,-349,289,279,389,"drill",2.4)
    elif name=="Canvas":
        case(m,8,-506,576,184,355,"oat",1.3)
        bedroll(m)
    elif name=="Storm":
        storm(m)
    else:raise ValueError(name)
    return m
