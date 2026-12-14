"""Tram street frontage. Local metres, south at y=0. Three parcels share a window workshop."""
from dataclasses import dataclass
from front_details import prints,drying,coolers,lettering
import math
from random import Random
from variation import seed
import lane


@dataclass(frozen=True)
class Plot:
    id:int
    left:float
    right:float
    setback:float
    depth:float
    floors:tuple
    roof:str
    tint:tuple
    drains:tuple
    age:float

    @property
    def half(self):
        return (self.right-self.left)/2

    @property
    def centre(self):
        return (self.left+self.half,self.setback+self.depth/2)

    def roll(self,channel):
        return Random(seed("works/id"+str(self.id),channel))


# The first pair meet at a fire wall. Exposed gables, entrances and spans
# are authored for the parcel. The end block has a split stair and recessed lodges.
PLOTS={
    21:Plot(21,-37.62,-18.98,.16,11.42,(.23,4.08,7.47,10.86,14.25,17.64),
            "hip",(.758,.632,.456),(-6.46,1.56,8.96),1.12),
    23:Plot(23,-18.98,-4.36,.98,9.28,(.15,4.13,7.57),
            "tile",(.51,.593,.516),(-7.07,6.97),1.17),
    37:Plot(37,21.32,36.68,.64,10.24,(.55,3.42,6.29,9.16,12.03,14.9,17.77),
            "parapet",(.549,.523,.396),(-7.39,-1.33,7.53),1.19)
}
CELLS={21:0,23:1,37:3}


class Face:
    """Facade coordinate system. s increases to the right and d points into the building."""
    def __init__(self,m,p,edge,tag):
        self.m,self.p,self.tag=m,p,tag
        a,b=edge
        self.length=math.dist(a,b)
        self.xy=a
        self.dx,self.dy=((y-x)/self.length for x,y in zip(a,b))
        self.group=tag

    @property
    def group(self):
        return self.m.group

    @group.setter
    def group(self,name):
        self.m.group=self.tag+"_"+name

    def point(self,q):
        x,y,z=q
        return (self.xy[0]+x*self.dx-y*self.dy,self.xy[1]+x*self.dy+y*self.dx,z)

    def rod(self,mat,start,end,r,n=8):
        self.m.rod(mat,self.point(start),self.point(end),r,n)

    def solid(self,mat,top,h,bev=0):
        self.m.solid(mat,[self.point(a) for a in top],h,bev)

    def box(self,mat,x,y,z,u,v,w,bev=0):
        if min(u-x,v-y,w-z)<=.00001:
            raise ValueError((self.tag,mat,x,y,z,u,v,w))
        self.solid(mat,[(x,y,w),(u,y,w),(u,v,w),(x,v,w)],w-z,bev)

    def opening(self,row,bay,x,z,w,h,depth):
        key=f"{self.tag}/{row}/{bay}"
        # The opening identity travels with the property. A glass polygon
        # never derives its ID from the nearest axis-aligned window.
        if hasattr(self.m,"register"):
            self.m.register(key,[self.point((x,depth,z)),w,h],self.tag)
        return self.p.roll(key)


def window(f,row,j,x,z,w,h,depth=.207,kind="flat"):
    r=f.opening(row,j,x,z,w,h,depth)
    a,b=x-w/2,x+w/2
    light=kind in ("stair","factory")
    frame=r.choice(["OldWood","DirtyWhite","Lime","DirtyWhite"]) if not light else "Iron"
    # Window in a deep return with the curtain inside the sash, in front of the glass.
    f.box("Void",a,depth+.138,z,b,depth+.159,z+h)
    n=4 if kind=="factory" else 3 if w>1.86 else 2
    glass=r.choice(("Smoke","Reflex","SootGlass","Pane","Reflex","WarmGlass"))
    drop=r.choice((.0,.0,.0,.19,.39,.67,.81))
    fabric=r.choice(("Linen","Linen","Sheer"))
    for i in range(n):
        u=a+i*w/n
        v=u+w/n
        f.box(glass,u,depth+.051,z+.028,v,depth+.07,z+h-.031)
        if drop and not light:
            s=z+h*(1-drop)+r.uniform(-.023,.023)
            for k in range(4):
                t=u+k*(v-u)/4
                f.box(fabric,t,depth+.024-(k%2)*.018,s,t+(v-u)/4,depth+.044,z+h-.04)
        if i:
            f.box(frame,u-.038,depth-.038,z,u+.038,depth+.009,z+h)
    for xx in (a,b-.068):
        f.box(frame,xx,depth-.061,z,xx+.068,depth+.022,z+h)
    for zz in (z,z+h-.061):
        f.box(frame,a,depth-.056,zz,b,depth+.018,zz+.061)
    for t in ((.25,.5,.75) if light else (.703,) if kind=="old" or r.random()<.42 else ()):
        f.box(frame,a,depth-.041,z+t*h-.028,b,depth+.003,z+t*h+.028)
    nose=depth-.238 if depth>.4 or depth<0 else -.116
    f.box("Sill",a-.075,nose,z-.074,b+.075,depth+.048,z+.006)
    f.box("Lip",a-.084,nose-.012,z-.033,b+.084,nose+.013,z-.002)
    if kind=="old":
        f.box("Sill",a-.14,-.092,z+h+.054,b+.14,.048,z+h+.189,.012)
        for xx in (a-.084,b):
            f.box("Sill",xx,-.034,z,xx+.084,.052,z+h+.075)
        if row in (1,2):
            f.box("Sill",a-.182,-.171,z+h+.181,b+.182,.03,z+h+.235)
            f.box("Sill",x-.086,-.129,z+h-.047,x+.086,.043,z+h+.243)


def course(f,row,bays,wall="OchreWash",kind="flat",start=0,end=None):
    """Split the masonry around clear openings. Keep the reveal and sill in real units."""
    z,top=f.p.floors[row:row+2]
    end=f.length if end is None else end
    for j,(x,w,sill,height) in enumerate(bays):
        a,b=x-w/2,x+w/2
        f.box(wall,start,0,z,a,.39,top)
        f.box(wall,a,0,z,b,.39,z+sill)
        f.box(wall,a,0,z+sill+height,b,.39,top)
        window(f,row,"stairs" if kind=="stair" else j,x,z+sill,w,height,kind=kind)
        start=b
    f.box(wall,start,0,z,end,.39,top)


def door(f,x,w,h,z,paint="Petrol",tag="entry"):
    a,b=x-w/2,x+w/2
    f.opening(0,tag,x,z,w,h,.218)
    f.box("Void",a,.29,z,b,.34,z+h)
    f.box(paint,a,.156,z,b,.236,z+h)
    for i in range(2):
        u=a+i*w/2
        f.box("Pane",u+.102,.126,z+.59,u+w/2-.102,.163,z+h-.13)
        f.box("Iron",u+.054,.102,z+.066,u+w/2-.059,.163,z+.15)
        t=x+(2*i-1)*.092
        f.rod("Tin",(t,.048,z+.781),(t,.048,z+1.293),.023)
        for zz in (.826,1.239):
            f.rod("Tin",(t,.048,z+zz),(t,.187,z+zz),.018)
    for t in (a,b-.084):
        f.box("Iron",t,.087,z,t+.084,.21,z+h)
    f.box("Concrete",a-.12,-.326,-.096,b+.12,.36,z+.019,.013)


def display(f,key,x,width,paint,bottom=.46,top=3.14):
    """Counters, varying window stock, jambs and transom. A recess sits behind the outer rail."""
    a,b=x-width/2,x+width/2
    r=f.opening(0,key,x,bottom,width,top-bottom,.49)
    f.box("Void",a,1.18,bottom,b,1.24,top)
    f.box("Smoke",a,.993,bottom,b,1.024,top)
    f.box("Plinth",a,-.061,-.068,b,1.15,bottom)
    f.box("OldWood",a,.21,bottom,b,1.12,bottom+.126)
    for t in (a,b-.088,x-.042):
        f.box(paint,t,.093,bottom,t+.088,.211,top)
    for zz in (bottom,top-.663,top-.082):
        f.box(paint,a,.091,zz,b,.211,zz+.082)
    f.box("Reflex",a,.24,top-.66,b,.283,top)
    for k in range(5):
        t=a+k*width/5
        f.box(paint,t,.149,top-.64,t+.039,.228,top-.03)
    if f.p.id==23:
        prints(f,r,x,width,bottom)
    for row in range(0 if f.p.id==23 else r.choice((2,3))):
        zz=bottom+.136+row*.473
        f.box("OldWood",a,.47,zz,b,.931,zz+.043)
        for side in (-1,1):
            t=x+side*width*.239
            # Book stacks of different sizes, faded spines and gaps for missing stock.
            for k in range(8):
                if r.random()<.13:
                    continue
                u=t+(k-3.9)*width*.047
                mat=r.choice(("Oxide","Lath","Sill","Petrol","Iron","OldWood","Faded"))
                h=zz+r.uniform(.19,.392)
                y=.49+r.random()*.096
                f.box(mat,u,y,zz+.04,u+width*.035,.817,h)
                f.box("Linen",u+.007,y+.015,h-.014,u+width*.035-.007,.801,h+.001)
                if r.random()>.37:
                    f.box("Sill",u+.012,y-.004,h-.061,u+width*.035-.012,y+.01,h-.047)
    f.box("Lip",a-.02,-.119,bottom-.037,b+.02,.31,bottom+.019)


def stack(m,x,y,z,top,w=.94):
    m.box("Kiln",x-w/2,y-.344,z,x+w/2,y+.344,top)
    m.box("Concrete",x-w/2-.07,y-.396,top,x+w/2+.07,y+.396,top+.137)
    for u in (-.22,.22):
        m.rod("Oxide",(x+u,y,top+.124),(x+u,y,top+.41),.152,10)


def court(m,p,wall):
    # Independent north facade and service entrance. Through walls for the
    # yard openings avoid window cards pasted onto the back of a solid box.
    w=p.half
    back=Face(m,p,((w,p.depth),(-w,p.depth)),"Court")
    n={21:6,23:4,37:5}[p.id]
    back.box("Plinth",0,0,-.19,2*w,.41,p.floors[0])
    for i,z in enumerate(p.floors[:-1]):
        if i:
            course(back,i,[(2*w*(j+.5)/n,1.49,.79,1.635) for j in range(n)],wall)
        else:
            back.box(wall,0,0,z,1.51,.42,p.floors[1])
            door(back,2.31,1.6,2.41,z,"OldWood")
            back.box(wall,1.51,0,z+2.41,3.11,.42,p.floors[1])
            course(back,0,[(2*w*(j+.5)/n,1.516,.82,1.66) for j in range(1,n)],wall,start=3.11)
            back.box("Concrete",1.236,-1.18,z+2.42,3.378,.08,z+2.551)
    for x in (.28,2*w-.26):
        lane.pipe(back,x,p.floors[-1])
    m.group="Floors"
    for z in p.floors:
        m.box("Pitch",-w+.33,2.64,z-.143,w-.33,p.depth-.2,z)
    m.box("Void",-w+.28,3,-.13,w-.28,3.13,p.floors[-1])


def books(f):
    # Built lettering and a small hanging sign at the corner shop.
    strokes=[[(0,0,0,1),(0,.43,.69,1),(.19,.57,.69,0)],
             [(0,0,0,1),(0,1,.72,0),(.72,0,.72,1)],
             [(.31,0,.31,1)],
             [(0,0,0,1),(.71,0,.71,1),(0,.53,.71,.53)],
             [(0,1,.38,.53),(.38,.53,.74,1),(.38,.53,.38,0)]]
    f.box("Petrol",.14,-.154,3.143,12.38,.02,3.918)
    for z in (3.17,3.878):
        f.box("Lip",.1,-.211,z,12.41,-.106,z+.046)
    for i,paths in enumerate(strokes):
        for x,y,u,v in paths:
            def at(a,b):
                return (3.29+i*1.341+a*.54,-.216,3.272+b*.49)
            f.rod("Sill",at(x,y),at(u,v),.036,8)
    for x in (.41,12.16):
        f.rod("Iron",(x,-.068,3.936),(x,-.723,4.04),.031)
        f.rod("Iron",(x,-.723,4.04),(x,-.761,3.87),.032)
        f.rod("Lip",(x,-.761,3.864),(x,-.736,3.78),.114,12)
    f.box("Iron",.28,-1.04,3.022,.346,.068,3.113)
    f.box("Petrol",.283,-1.003,2.097,.347,-.224,2.955)
    for x in (.26,.37):
        for t in (-.827,-.599):
            f.box("Sill",x-.021,t,2.367,x+.021,t+.193,2.643)
    for y in (-.957,-.291):
        f.rod("Iron",(.313,y,2.893),(.313,y,3.16),.018)


def corner(m,p):
    a,b,d,h=-p.half,p.half,p.depth,p.floors[-1]
    cut=2.56
    edge=[(a,cut),(a+cut,0),(b,0),(b,d),(a,d)]
    f=Face(m,p,edge[1:3],"Books")
    w=Face(m,p,edge[:2],"Angle")
    west=Face(m,p,(edge[4],edge[0]),"West")
    s=w.length/2
    m.group="Party"
    m.box("OchreWash",b-.329,.015,-.181,b,d,h+.37)
    m.box("Lip",b-.393,-.078,h+.37,b+.033,d+.097,h+.462)
    for face in (f,w,west):
        face.box("Plinth",0,0,-.176,face.length,.43,.23)
    for i in range(1,5):
        # The brick returns at the corners break up the repair plaster.
        course(f,i,[(x,1.52 if j!=4 else 1.246,.78,1.961)
                    for j,x in enumerate((1.398,4.18,6.623,9.4,12.369,14.712))],"Kiln","old")
        course(w,i,[(s,1.99,.101,2.71) if i<4 else (s,1.99,.73,2.081)],"OchreWash","old")
        course(west,i,[(1.83,1.625,.844,1.833),(5.86,1.542,.844,1.833)],"Kiln","old")
        z=p.floors[i]
        if i<4:
            # Short stone balconies fan round the diagonal opening.
            w.box("Concrete",.23,-.867,z-.174,w.length-.23,.05,z+.027,.016)
            for x in (.313,w.length-.313):
                w.rod("Iron",(x,.02,z+1.117),(x,-.782,z+1.117),.032)
                for j in range(6):
                    w.rod("Iron",(x,-.125*j,z),(x,-.125*j,z+1.117),.014,6)
            for j in range(22):
                u=.313+(w.length-.626)*j/21
                w.rod("Iron",(u,-.782,z),(u,-.782,z+1.116),.014,6)
            for k in (.141,.846,1.114):
                w.rod("Iron",(.313,-.782,z+k),(w.length-.313,-.782,z+k),.028)
            if i==2:
                w.box("Faded",.38,-.82,z+.119,2.33,-.797,z+1.072)
            if i==1:
                for t in (.57,2.08):
                    w.box("Petrol",t,-.983,z+.914,t+.91,-.739,z+1.157)
                    w.box("Earth",t+.02,-.959,z+1.149,t+.89,-.747,z+1.186)
    # A corner entrance faces the tram stop. The last bay serves the flats.
    for x,y in ((0,s-.933),(s+.933,w.length)):
        w.box("Sill",x,0,.228,y,.462,4.08)
        for j in range(9):
            w.box("Plinth",x,-.069,.242+j*.344,y,.04,.556+j*.344)
    w.box("Sill",s-.934,0,3.07,s+.934,.464,4.08)
    door(w,s,1.866,2.844,.23)
    w.box("Petrol",.119,-.883,3.205,w.length-.119,.12,3.38,.021)
    for x in (.372,w.length-.372):
        w.rod("Iron",(x,.012,3.89),(x,-.797,3.343),.027)
    course(west,0,[(2.04,1.644,.723,2.43),(5.317,1.731,.723,2.43)],"Plinth")
    low=0
    for j,(x,width) in enumerate(((2.22,3.414),(6.331,3.523),(10.311,3.362),(14.201,1.841))):
        u,v=x-width/2,x+width/2
        f.box("Plinth",low,0,.23,u,.48,4.08)
        if j<3:
            display(f,j,x,width,"Petrol")
        else:
            door(f,x,width,2.91,.23,"OldWood")
        f.box("Sill",u,0,3.14,v,.411,4.08)
        low=v
    f.box("Plinth",low,0,.23,f.length,.48,4.08)
    books(f)
    for face in (f,w,west):
        for z,width in ((4,.171),(h-.488,.1),(h-.279,.262),(h-.126,.363)):
            face.box("Sill",-.084,-width,z,face.length+.081,.181,z+.131)
        for x in (.035,face.length-.188):
            face.box("Sill",x,-.112,4.09,x+.151,.056,h-.412)
    # Hip over the splayed corner, continuing to a fire wall above the lower neighbour.
    m.group="Slates"
    outer=[(x+dx,y+dy,h+.084) for (x,y),(dx,dy) in zip(edge,(
        (-.34,-.14),(-.14,-.34),(-.043,-.34),(-.043,.299),(-.34,.299)))]
    l=(a+5.56,d*.5,h+3.481)
    r=(b-.043,d*.5,h+3.481)
    for face in ([outer[0],outer[1],l],[outer[1],outer[2],r,l],
                 [outer[3],outer[4],l,r],[outer[4],outer[0],l]):
        m.solid("Slate",face,.193)
    m.prism("Kiln",[(b-.391,0,h),(b-.391,d,h),(b-.391,d*.5,r[2])],
            [(b,0,h),(b,d,h),(b,d*.5,r[2])])
    for t in (outer[0],outer[1],outer[4],r):
        m.rod("Lip",t,l,.093,10)
    for j in (0,1,3,4):
        m.rod("Oxide",outer[j],outer[(j+1)%5],.095,10)
    for x,y,t in ((-4.28,5.147,21.89),(1.9,7.492,21.23),(7.7,3.842,20.87)):
        stack(m,x,y,h-.151,t)
    court(m,p,"Kiln")
    return f


def slab(m,p):
    a,b,d,h=-p.half,p.half,p.depth,p.floors[-1]
    f=Face(m,p,((a,0),(b,0)),"Panel")
    n=2*b
    f.box("Plinth",0,0,-.21,n,1,.55)
    for row,z in enumerate(p.floors[:-1]):
        end=p.floors[row+1]
        # Inserted local stair glazing with darker masonry jambs. Paired openings
        # either side match the apartments behind the stacked precast panels.
        course(f,row,[(1.96,2.438,.766,1.626),(5.01,1.84,.766,1.626)],end=6.526)
        if row:
            course(f,row,[(8.104,2.113,.273,2.32)],"Plinth","stair",6.526,9.748)
        else:
            f.box("Plinth",6.526,0,z,7.147,.53,end)
            f.box("Plinth",9.059,0,z,9.748,.53,end)
            f.box("Plinth",7.147,0,z+2.473,9.059,.53,end)
            door(f,8.103,1.912,2.473,z,"Iron")
            for j in range(4):
                f.box("Concrete",6.892,-1.936+.292*j,-.117,9.33,.116,(j+1)*.141)
            f.box("Concrete",6.615,-1.663,3.024,9.631,.21,3.194)
            for t in (6.94,9.27):
                f.rod("Iron",(t,-1.49,-.023),(t,-1.49,3.046),.05)
                f.rod("Iron",(t,-1.84,.993),(t,-.88,1.465),.033)
                f.rod("Iron",(t,-.88,1.465),(t,.048,1.465),.033)
                for y in (-1.83,-1.225,-.88):
                    f.rod("Iron",(t,y,.077),(t,y,.993+.492*(y+1.84)),.021)
        for x in (.255,3.517,6.512,9.734):
            f.box("Base",x,-.013,z,x+.022,.071,end)
        f.box("Base",0,-.014,z,9.792,.054,z+.027)
        # Loggia flanked by full-height returns. All share a deep back, then
        # some households fitted a timber or aluminium frame to the outer edge.
        f.box("Concrete",9.748,-.384,z-.096,n,.978,z+.068)
        for x in (9.748,n-.219):
            f.box("OchreWash",x,-.357,z,x+.219,.967,end)
        f.box("Plinth",9.943,.916,z,n,.99,end)
        window(f,row,3,11.077,z+.785,1.793,1.611,.697)
        window(f,row,4,13.611,z+.173,1.512,2.21,.696)
        paint=("OldWood","Faded","Petrol","Iron","DirtyWhite","Faded")[row]
        for i in range(4):
            x=9.986+i*1.281
            f.box("Sill" if row!=3 else "OldPatch",x,-.341,z+.093,x+1.268,-.249,z+.994)
            f.box(paint,x,-.38,z+.079,x+.047,-.26,z+1.087)
        f.box(paint,9.93,-.383,z+.973,n-.202,-.269,z+1.063)
        if row in (1,3,4):
            for k in range(5):
                x=9.985+k*1.024
                window(f,row,10+k,x+.502,z+1.087,1.016,1.692,-.226,"flat")
        elif row==2:
            drying(f,z)
        else:
            r=p.roll("balcony/"+str(row))
            for x in ((10.463,11.91) if row==0 else (13.637,)):
                f.box("Oxide",x,-.58,z+.781,x+.8,-.304,z+1.034)
                f.box("Earth",x+.015,-.566,z+1.021,x+.784,-.316,z+1.056)
                for k in range(7):
                    xx=x+.065+k*.102
                    f.rod("OldWood",(xx,-.454,z+1.041),(xx+r.uniform(-.11,.13),-.458,z+r.uniform(1.11,1.324)),.009,5)
    for side,edge in (("East",((b,0),(b,d))),("West",((a,d),(a,0)))):
        w=Face(m,p,edge,side)
        w.box("Plinth",0,0,-.19,d,.367,.55)
        for row,z in enumerate(p.floors[:-1]):
            for k in range(4):
                u=k*d/4
                w.box("OchreWash",u,0,z,u+d/4,.37,z+2.87)
                w.box("Base",u,-.01,z,u+d/4,.03,z+.024)
                w.box("Base",u,-.012,z,u+.023,.057,z+2.874)
    m.group="Lift"
    m.box("Pitch",a,-.39,h-.14,b,d,h)
    for y in (-.35,d-.24):
        m.box("OchreWash",a,y,h,b,y+.24,h+.537)
        m.box("Lip",a-.048,y-.04,h+.514,b+.048,y+.319,h+.606)
    for x in (a,b-.246):
        m.box("Plinth",x,-.35,h,x+.246,d,h+.52)
    m.box("Plinth",-1.61,2.81,h,2.476,6.317,h+2.131)
    m.box("Lip",-1.84,2.68,h+2.138,2.657,6.451,h+2.267)
    for i in range(7):
        m.box("Iron",-.93,2.75,h+.87+i*.092,.47,2.88,h+.919+i*.092)
    for x in (-6.011,-2.52,4.568):
        stack(m,x,6.319,h,h+1.08,1.019)
    court(m,p,"OchreWash")
    return f


def build(m,p):
    f={21:corner,23:repair,37:slab}[p.id](m,p)
    for x in p.drains:
        if p.id==37 and x>6:
            lane.pipe(Face(m,p,((0,-.37),(p.half,-.37)),"Downpipe"),x,p.floors[-1])
        else:
            lane.pipe(f,x-f.xy[0],p.floors[-1])
    if p.id==37:
        coolers(f)
    lane.cable(f,(.032,-.19,4.121),(f.length-.039,-.183,4.408),.51,.017)
    m.group="Apron"
    # Join the property to the paving already in the tram map.
    a=-p.half
    for j in range(15):
        u=a+j*p.half*2/15
        m.box("Slab",u,-p.setback-.11,-.176,u+p.half*2/15-.01,.094,.017)
    return f


def repair(m,p):
    """Two-storey print shop. A patch of earlier render survives behind the projecting fascia."""
    a,b,d,h=-p.half,p.half,p.depth,p.floors[-1]
    f=Face(m,p,((a,0),(b,0)),"Print")
    m.group="Party"
    m.box("OldPatch",a+.011,0,-.08,a+.332,d,h)
    w=Face(m,p,((b,0),(b,d)),"Alley")
    w.box("Plinth",0,0,-.16,d,.41,.15)
    for i in (0,1):
        course(w,i,[(2.48,2.58,1.075,1.682),(6.99,2.526,1.075,1.682)],"Kiln","factory")
    course(f,1,[(1.797,1.41,.84,1.888),(4.516,1.43,.84,1.888),(8.018,2.068,.84,1.888),
                (11.574,2.012,.84,1.888)],kind="old")
    edge=0
    for j,(x,width) in enumerate(((2,2.77),(5.061,1.422),(8.007,3.112),(12,3.618))):
        u,v=x-width/2,x+width/2
        f.box("Kiln",edge,0,-.113,u,.491,4.13)
        f.box("OldPatch",u,0,3.14,v,.433,4.13)
        if j==1:
            door(f,x,width,2.99,.15,"OldWood")
        elif not j:
            f.opening(0,j,x,.15,width,2.99,.112)
            # Uneven roller shutter and two channel guides.
            f.box("Iron",u,.167,-.032,v,.236,3.144)
            for k in range(32):
                z=.1+k*.094
                f.box("Seam" if k not in (4,12,13,29) else "Zinc",u+.056,.06,z,v-.056,.199,z+.084)
            for t in (u,v-.093):
                f.box("Oxide",t,-.043,.027,t+.093,.176,3.194)
            f.box("Iron",u,-.034,.027,v,.123,.116)
        else:
            display(f,j,x,width,"OldWood")
        edge=v
    f.box("Kiln",edge,0,-.11,2*b,.491,4.13)
    f.box("Sill",0,-.156,4.066,2*b,.094,4.203)
    f.box("Petrol",4.04,-.141,3.245,13.94,.122,3.962)
    lettering(f)
    for x in (4.12,6.256,9.865,13.884):
        f.rod("Iron",(x,-1.289,2.792),(x,.014,3.647),.028)
    # The awning frays along its lower edge. The faded stripes follow the ribs.
    for i in range(42):
        u=4.007+i*.237
        v=u+.237
        z=2.775+math.sin(i*.72)*.019
        mat="Petrol" if i%6<4 else "Blind"
        f.solid(mat,[(u,-1.412,z),(v,-1.412,z),(v,-.128,3.236),(u,-.128,3.236)],.036)
        f.box(mat,u,-1.441,z-.19-(i%3)*.021,v,-1.405,z+.003)
    f.rod("Lip",(4,-1.365,2.706),(13.964,-1.365,2.706),.049)
    # Two rooflights in the tiled pitch and a replacement stack.
    m.group="Tiled roof"
    for x in (a+.012,b-.32):
        m.prism("Kiln",[(x,0,h),(x,d,h),(x,d/2,h+2.473)],
                [(x+.32,0,h),(x+.32,d,h),(x+.32,d/2,h+2.473)])
    for y,q,z,t in ((-.424,d/2,h,h+2.473),(d/2,d+.424,h+2.473,h)):
        m.solid("Tile",[(a+.009,y,z),(b+.169,y,z),(b+.169,q,t),(a+.009,q,t)],.166)
    for x in (-3.43,1.473):
        for mat,span,y,u,rise in (("Lip",.728,1.603,3.248,.033),("Smoke",.629,1.702,3.153,.079)):
            def top(t):
                return h+(t+.424)*2.473/(.424+d/2)+rise
            if mat=="Smoke":
                f.opening(2,str(x),x-a,top(y),span*2,top(u)-top(y),y)
            m.solid(mat,[(x-span,y,top(y)),(x+span,y,top(y)),(x+span,u,top(u)),(x-span,u,top(u))],.06)
    m.rod("Tile",(a+.004,d/2,h+2.47),(b+.19,d/2,h+2.47),.131,12)
    m.rod("Lip",(a+.013,-.429,h-.086),(b+.191,-.429,h-.086),.104,12)
    stack(m,-5.878,5.55,7.29,10.69)
    stack(m,4.276,3.377,7.29,10.51,1.217)
    f.box("OldPatch",.147,-.045,3.229,3.91,.081,4.04)
    # A rack of newly printed sheets in the sheltered gap near the door.
    for x in (5.91,6.726):
        f.rod("Iron",(x,-.87,-.031),(x,-.44,1.058),.019)
        f.rod("Iron",(x,-.118,-.031),(x,-.44,1.058),.019)
    for j in range(3):
        t=-.825+j*.113
        z=.111+j*.294
        f.box("OldWood",5.88,t,z,6.756,t+.212,z+.061)
        for k in range(4):
            x=5.915+.205*k
            f.box(("Sill","Faded","Sage","OldPatch")[(k+j)%4],x,t+.032,z+.053,x+.171,t+.116,z+.312)
    court(m,p,"OldPatch")
    return f
