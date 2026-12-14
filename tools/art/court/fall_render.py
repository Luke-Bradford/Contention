"""Broken lime render in wall coordinates. Each panel encloses a solid wall."""
from math import ceil,hypot,sin,cos,floor

# first state, wall, centre along and above grade, radii, skew
# The openings dictate where render comes away. The underlying bond
# continues across neighbouring pieces of a wall, regardless of the loss.
FIELDS=(
 (1,3,.38,5.43,.70,.87,-.34),(1,3,1.32,5.21,.91,.388,.35),
 (1,3,2.01,4.96,.312,.55,.28),(1,3,.834,3.86,.263,.32,.44),
 (1,2,11.41,5.36,.88,.81,.32),(1,2,10.786,4.951,.345,.389,.09),
 (1,2,10.863,3.894,.41,.29,-.8),(1,2,9.77,4.663,.215,.27,-.15),
 (2,2,9.029,4.214,.946,.78,.69),(2,2,10.022,3.21,1.32,.534,-.76),
 (2,2,11.268,2.79,.825,.673,-.23),(2,3,.89,2.774,1.27,.76,.494),
 (2,3,2.03,3.4,.794,.967,.355),(2,3,2.93,5.068,.55,1.417,.294),
 (2,3,3.34,5.994,.581,.48,.93),(2,2,8.112,5.386,.356,.925,-.404),
 (3,0,1.31,3.052,1.45,.858,-.36),(3,2,6.371,2.788,.933,.58,.312),
 (3,2,7.883,1.881,.85,.542,-.37),(3,3,3.511,2.754,.941,.626,.82),
 (3,3,5.701,3.185,1.017,.721,-.036),(3,3,.79,1.006,.873,.851,.626),
 (3,2,9.158,1.152,1.91,.72,-.126),(3,2,3.928,4.588,.659,1.614,-.31),
 (4,1,4.268,3.174,1.641,.862,-.708),(4,5,1.89,2.191,1.08,.797,.481),
 (4,0,5.03,2.459,.78,.917,-.296),(4,3,6.57,1.143,1.261,.844,.416),
 (4,4,2.694,1.166,.62,.862,-.364),(4,6,3.881,.764,1.41,.867,.34))


def fields(stage,wall):
    return tuple(f[2:] for f in FIELDS if f[0]<=stage and wall==f[1])


def loss_at(active,i,u,z):
    # All layers share a single field so adding a new patch can only
    # uncover the undercoat. The distortion belongs to the original wall.
    v=min((hypot((u-x-skew*(z-y))/rx,(z-y)/ry)-1.)*min(rx,ry)
          for x,y,rx,ry,skew in active)
    if v>.42:
        return .5
    shift=i*2.721
    v+=.074*sin(9.17*u+shift+sin(z*17.39))+.051*cos(z*15.98+u*1.47+shift)
    v+=.028*cos(36.61*u-29.461*z)+.043*sin(48.21*z+21.724*u+shift)
    v+=.024*sin(151.9*u+49.35*z+shift)+.015*cos(72.12*z-63.37*u)
    return v


def clip(loop,threshold,low):
    """Cut a convex wall polygon. Each neighbouring triangle uses the same crossing."""
    result=[]
    for a,b in zip(loop,loop[1:]+loop[:1]):
        if (a[2]<threshold)==low:
            result.append(a)
        if (a[2]<threshold)!=(b[2]<threshold):
            p,q=sorted((a,b))
            f=(threshold-p[2])/(q[2]-p[2])
            result.append((p[0]+(q[0]-p[0])*f,p[1]+(q[1]-p[1])*f,threshold))
    return result


def relief(v):
    if v>=0:
        return 0.
    if v<=-.04:
        return -.032
    return v*.8


def fracture(m,i,a,b,bottom,left,right,thick,colour):
    # The back is a flat interior face, the front follows the exposed
    # masonry, angled mortar lip and surviving lime. Return False for
    # ordinary flat panels so the rest of the original shell stays simple.
    zones=fields(m.stage,i)
    if not zones:
        return False
    top=max(left,right)
    def touches(x,y,rx,ry,skew):
        width=rx+abs(skew)*ry+.37
        return x-width<b and x+width>a and y-ry-.34<top and y+ry+.34>bottom
    if not any(touches(*part) for part in zones):
        return False
    # Wall-aligned sampling keeps the same scar when a later state
    # removes the next bay. Outside each zone long spans stay planar.
    step=.066 if m.stage<4 else .089
    def cuts(lo,hi,axis):
        for j in range(floor(lo/step)+1,ceil(hi/step)):
            value=j*step
            if value-lo<.027 or hi-value<.027:
                continue
            if any(abs(value-p[axis])<p[axis+2]+.355+(abs(p[4])*p[3] if axis==0 else 0.)
                    and touches(*p) for p in zones):
                yield value
    xs=[a,*cuts(a,b,0),b]
    ys=[bottom,*cuts(bottom,min(left,right),1)]
    def sample(x,y):
        v=loss_at(zones,i,x,y)
        # A narrow exclusion around the two crossings avoids vanishing
        # tangent directions and half-precision UVs at sliced-off corners.
        for t in (-.04,0.):
            if abs(v-t)<.012:
                v=t+(.012 if v>=t else -.012)
        return x,y,v
    grid=[]
    for x in xs:
        h=left+(right-left)*(x-a)/(b-a)
        grid.append([sample(x,y) for y in (*ys,h)])
    if min(p[2] for row in grid for p in row)>=0.:
        return False

    m.begin(i,"fracture")
    ids={}
    boundary=set()
    rear={}
    def vertex(p):
        x,y,v=p
        d=relief(v)
        key=round(x,7),round(y,7),round(d,6)
        if key not in ids:
            ids[key]=len(m.points)
            m.points.append(m.p(x,y,d))
            rear[ids[key]]=len(m.points)
            m.points.append(m.p(x,y,-thick))
        return ids[key]
    def piece(poly,kind,tint):
        if not poly:
            return
        indices=[vertex(p) for p in poly]
        if len(indices)<3 or len(set(indices))!=len(indices):
            raise ValueError("Thin wall sliver")
        m.face(indices,kind,tint)
        # Close the inner surface on the same grid. A single fan to
        # mid-storey loses its tangent on long narrow wall returns.
        m.face([rear[v] for v in reversed(indices)],"Lime",(.361,.303,.235))
        for p,q in zip(indices,indices[1:]+indices[:1]):
            if (q,p) in boundary:
                boundary.remove((q,p))
            else:
                boundary.add((p,q))
        m.exposed[kind]+=abs(sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(poly,poly[1:]+poly[:1])))*.5

    for j,(l,r) in enumerate(zip(grid,grid[1:])):
        for k in range(len(l)-1):
            quad=[l[k],r[k],r[k+1],l[k+1]]
            if (j+k)%2:
                quad=quad[1:]+quad[:1]
            for tri in (quad[:3],[quad[0],quad[2],quad[3]]):
                mortar=clip(tri,0.,True)
                piece(clip(tri,0.,False),"Lime",colour)
                piece(clip(mortar,-.04,False),"Mineral",(.27,.201,.137))
                piece(clip(mortar,-.04,True),"Brick",(.455,.297,.219))
    # Side returns meet the exact contour vertices on the opening and
    # outer boundaries.
    for p,q in sorted(boundary):
        m.face((q,p,rear[p],rear[q]),"Mineral",(.331,.246,.187))
    m.begin(i,"render")
    return True
