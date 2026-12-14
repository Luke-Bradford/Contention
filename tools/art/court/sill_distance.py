"""Coarse single-material plants derived from the same seeded source as each close view."""
from math import cos,sin,pi
from home_mesh import Mesh,add,mul,sub
from sill_form import build,face,PLACES,DIRT,IRON

# Ring heights follow the lip and foot, omit fine channels in the glaze and ribs in the tin.
RINGS={"Pottery":((.59,0),(.925,.76),(.96,1)),
       "Glaze":((.63,0),(.971,.58),(.943,1)),
       "Metal":((.91,0),(.932,1))}


def container(m,kind,x,rad,h,colour):
    def p(a,r,z):
        return x+cos(a)*r*rad,.065+sin(a)*r*rad,.034+h*z
    n=9
    for j in range(n):
        a,b=2*pi*j/n,2*pi*(j+1)/n
        profile=RINGS[kind]
        for (r,z),(s,t) in zip(profile,profile[1:]):
            face(m,[p(a,r,z),p(b,r,z),p(b,s,t),p(a,s,t)],"Tint",mul(colour,.72 if z==0 else 1.05))
        edge=profile[-1][0]
        face(m,[p(a,edge,1),p(b,edge,1),p(a,0,.899)],"Tint",DIRT)


def far(site,code):
    """Keep the leaf centres, tips, pot colours, anchors and hanging shapes at the switch."""
    src=build(site,code)
    m=Mesh(None)
    kind=PLACES[code]
    m.section(kind)
    if kind=="empty":
        return m
    def by(name):
        return [([src.points[j] for j in ids],col) for ids,slot,col,*_ in src.faces
                if src.slots[slot]==name]
    # Convert each thin closed length of stem to a single two-sided ribbon. Only the
    # main vines and stalks have two five-sided end caps in the detailed source.
    def centre(pts):
        return tuple(sum(axis)/len(axis) for axis in zip(*pts))
    stems=[(p,c) for p,c in by("Timber" if kind=="cut" else "Foliage") if len(p)==5]
    for (start,col),(end,_) in zip(stems[::2],stems[1::2],strict=True):
        a,b=centre(start),centre(end)
        w=max(abs(p[0]-a[0]) for p in start)
        off=(w,0,0)
        face(m,[sub(a,off),add(a,off),add(b,off),sub(b,off)],"Tint",col)
        if kind=="grass":
            face(m,[sub(b,off),add(b,(.012,0,.039)),add(b,off)],"Tint",col)
    if kind=="ivy":
        timber=by("Timber")[0][1]
        m.box((0,.122,.117),(.807,.2,.17),"Tint",timber)
        for x in (-.287,.287):
            m.box((x,.016,-.014),(.031,.036,.389),"Tint",IRON)
            m.box((x,.127,.042),(.027,.224,.021),"Tint",IRON)
    else:
        specs=([("Pottery",-.217,.088,.139),("Pottery",.141,.116,.197)] if kind=="grass" else
               [("Pottery",-.233,.065,.095),("Metal",-.065,.068,.167),("Glaze",.199,.102,.177)])
        for mat,x,r,h in specs:
            # The first course is in contact shadow on the detailed plant.
            colour=next(c for pts,c in by(mat) if abs(pts[0][0]-x)<r and pts[0][2]<.035)
            container(m,mat,x,r,h,mul(colour,1/.61))
    # Each source leaf is a fan with one shared centre. Retain the spread, remove the veins.
    fans={}
    for (mid,a,b),c in by("Blade"):
        fans.setdefault(mid,[]).append((a,c))
    for mid,fan in fans.items():
        if len(fan)!=24:
            raise ValueError("Ivy pattern changed")
        def at(j):
            return add(mid,mul(sub(fan[j][0],mid),1.025))
        face(m,[at(3),at(12),at(21)],"Tint",fan[0][1])
    if kind!="ivy":
        # Keep two bends in each seven-quad grass blade and taper the end to a point.
        strips=[(p,c) for p,c in by("Foliage") if len(p)==4]
        chain=[]
        for p,c in strips:
            if chain and (p[0]!=chain[-1][0][1] or p[3]!=chain[-1][0][2]):
                chain=[]
            chain.append((p,c))
            if len(chain)!=7:
                continue
            base=chain[0][0]
            low,shadow=chain[2]
            high,tint=chain[4]
            face(m,[base[0],low[1],low[2],base[3]],"Tint",shadow)
            face(m,[low[1],high[1],high[2],low[2]],"Tint",tint)
            face(m,[high[1],centre(p[1:3]),high[2]],"Tint",c)
            chain=[]
    return m
