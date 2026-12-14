"""Generate the house's replaceable glazing batch separately from all fixed masonry."""
from math import dist,hypot,cos,sin,tau
from random import Random
from variation import seed
from rose_house import BASE
from rose_glass import pieces,silhouette,area,register,update

# Map E, N, height above the building pivot. These are art test contacts,
# independent of gameplay. The two lower samples are on different sides.
LOW=(530.83,475.777,1.485)
UPPER=(533.341,475.778,4.493)
WEST=(526.222,474.997,1.499)
LIGHT=(531.14,475.777,1.589)
STATES={"Clear":(),"Star":((LOW,1),),"Lost":((LOW,3),),
        "High":((UPPER,2),),"Two":((LOW,1),(LOW,3),(UPPER,2)),
        "Corner":((WEST,3),),"Pair":((LOW,3),(LIGHT,2))}


def layout(model,contacts):
    panes=register(model)
    changes={}
    for point,stage in contacts:
        newer=update(changes,panes,BASE,point,stage)
        if newer==changes:
            raise ValueError("Recheck measurement "+str(point))
        changes=newer
    return changes


def sheet(model,pane,loss):
    """One sheet. Keep the original room UV across shards and give the edge a physical return."""
    rec=model.panes[pane.opening]
    w=model.rows[rec["wall"]]
    p=model.faces[pane.index]
    rgba=(*p[2],rec["rough"])
    result=[]
    def add(material,tri,col):
        face=[]
        for u,v,d in tri:
            pt=pane.at(u,v,d)
            xy=(pt[0]-model.shift[0],pt[1]-model.shift[1],pt[2])
            x=sum((xy[k]-w["origin"][k])*w["axis"][k] for k in (0,1))
            tex=(.5+(x-rec["x"])/rec["width"],(pt[2]-rec["sill"])/(rec["head"]-rec["sill"]))
            a,b=model.weather(pt,w["index"])
            code=((pane.opening+.5)/256,1-rec["seed"])
            face.append((*xy,*tex,a,1-b,*code,*col))
        if material!="Glass":
            # Returns are nearly edge-on to the window. Use each polygon's
            # own dominant plane for relief on the edges and loose fragments.
            from home_mesh import sub,cross
            n=cross(sub(face[1][:3],face[0][:3]),sub(face[2][:3],face[0][:3]))
            i,j=((1,2),(0,2),(0,1))[max(range(3),key=lambda d:abs(n[d]))]
            face=[(*v[:3],v[i]-face[0][i],1+v[j]-face[0][j],*v[5:]) for v in face]
        result.append((material,face))
    if loss is None:
        add("Glass",[(0,0,0),(1,0,0),(1,1,0),(0,1,0)],rgba)
        return result,1.
    u,v=loss["uv"]
    stage=loss["stage"]
    ring=silhouette(model.doc["address"],pane,u,v,stage)
    intact=0.
    for tri in pieces(ring):
        add("Glass",[(x,y,0) for x,y in tri],rgba)
        intact+=area(tri)
    rng=Random(seed(model.doc["address"],f"edge/{pane.opening}/{pane.light}"))
    sx=dist(pane.vertices[0],pane.vertices[1])
    sy=dist(pane.vertices[0],pane.vertices[3])
    def line(a,b,r,c):
        dx,dy=(b[0]-a[0])*sx,(b[1]-a[1])*sy
        norm=hypot(dx,dy)
        if norm<.003:
            return
        m,n=-dy*r/norm/sx,dx*r/norm/sy
        add("Zinc",[(a[0]-m,a[1]-n,.0013),(b[0]-m,b[1]-n,.0013),
                    (b[0]+m,b[1]+n,.0013),(a[0]+m,a[1]+n,.0013)],c)
    for k,((outside,a),(_,b)) in enumerate(zip(ring,ring[1:]+ring[:1])):
        # Glass edge catches the sky. Give it a slight bevel and a dark underside.
        lum=rng.uniform(.255,.91)
        edge=(lum*.682,lum*.901,lum,1)
        a1=(a[0]+(u-a[0])*.014,a[1]+(v-a[1])*.014,-.0038)
        b1=(b[0]+(u-b[0])*.014,b[1]+(v-b[1])*.014,-.0038)
        add("Zinc",[(*a,0.),(*b,0.),b1,a1],edge)
        line(a,b,rng.uniform(.00073,.00193),edge)
        if k%3!=1:
            continue
        # Only a few cracks reach the putty. Others fade to a tapered split.
        q=1. if k%3==0 else rng.uniform(.38,.796)
        elbow=tuple(a[i]+.46*q*(outside[i]-a[i])+rng.uniform(-.009,.009) for i in (0,1))
        end=tuple(a[i]+q*(outside[i]-a[i]) for i in (0,1))
        line(a,elbow,.00124,edge)
        line(elbow,end,.00064,edge)
        if k%3 or stage==1:
            tail=tuple(elbow[i]+.21*(ring[(k+2)%len(ring)][0][i]-elbow[i]) for i in (0,1))
            line(elbow,tail,.00058,edge)
    # The former opaque approximation includes room furnishings. Rebuild
    # that part of the room physically when daylight can reach it.
    furnish(pane,rec,sx,sy,stage,add)
    return result,intact


def furnish(pane,rec,sx,sy,stage,add):
    rng=Random(seed("greybox_01/village_house_4",f"inside/{pane.opening}/{pane.light}"))
    draw=lambda k:(1-rec["seed"])*k%1.
    b=rec["sill"]
    width=rec["width"]
    height=rec["head"]-b
    roll=(pane.vertices[0][2]-b)/height
    base=(.5*width-sx-.09 if pane.light==0 else .5*width+.012)/width
    if sx>.68*width:
        base=.09/width
    if rec["wall"]==3 and rec["sill"]<2:
        offset=.14
    else:
        offset=0.
    if draw(17)>.208:
        for side,edge in ((-1,.036+.315*draw(13)),(1,.94-.453*draw(23))):
            x=(edge-base)*width/sx
            l,r=(.002,min(x,.998)) if side<0 else (max(.002,x),.998)
            if r-l<.035:
                continue
            n=max(6,round((r-l)*sx/.019))
            phase=rng.random()*tau
            linen=(.777,.667,.518) if draw(31)<.4 else (.482,.49,.431)
            def fold(k,j):
                q=k/n
                t=j/5
                drift=(sin(t*3.1)*.025+.042*(1-t)**3)*sin(q*3.8+phase)
                a=l+(r-l)*q+drift
                d=-.082+.024*sin(1.62*k+phase+t*.42)-.014*sin(.862*k+phase)
                # Fabric is held at the top, with a loose hem at the sill.
                v=.03+.965*t+.012*cos(1.494*k+phase)*(1-t)
                return a,v,d
            for i in range(n):
                for j in range(5):
                    col=tuple(a*(.86+.121*sin(i*1.614+phase)) for a in linen)+(1.,)
                    add("Enamel",[fold(i,j),fold(i+1,j),fold(i+1,j+1),fold(i,j+1)],col)
    if draw(5)>.711:
        bottom=max(.015,(.282+.594*draw(9)-roll)*height/sy)
        if bottom<.967:
            # Hung blind. The lower hem catches on one side.
            stops=[(.014,.997),(.183,.983),(.318,.935),(.473,.684),(.536,.893),(.727,.861),(.989,.985)]
            for (l,a),(r,c) in zip(stops,stops[1:]):
                h=bottom+.15*(1-a)
                k=bottom+.15*(1-c)
                add("Enamel",[(l,h,-.038),(r,k,-.038),(r,.999,-.058),(l,.999,-.058)],(.517,.431,.319,1))
                add("Enamel",[(l,h-.011,-.035),(r,k-.011,-.035),(r,k+.007,-.035),(l,h+.007,-.035)],(.224,.197,.146,1))
    # Triangular and uneven quadrilateral pieces rest on the external sill.
    z=(b+.0345-pane.vertices[0][2])/sy
    for i in range((9,25,39)[stage-1]):
        r=rng.uniform(.007,.027 if stage<3 else .049)
        x=rng.uniform(.047,.953)
        d=rng.uniform(.117,.197 if offset else .329)
        angles=[(j+rng.uniform(-.34,.34))*tau/3 for j in range(3)]
        pts=[(x+cos(a)*r/sx,z+(rng.uniform(.0003,.005) if j else .0001)/sy,
              d-sin(a)*r*.587) for j,a in enumerate(angles)]
        t=rng.choice((.196,.342,.632,.886))
        add("Zinc",pts,(t*.739,t*.953,t,1))


def batch(model,changes):
    result={}
    for opening,panes in register(model).items():
        for p in panes:
            key=f"{opening}.{p.light}"
            result[key]=sheet(model,p,changes.get(key))
    if changes.keys()-result.keys():
        raise ValueError("Unknown glass panel")
    return result
