"""Window furnishings in metres at the wall face. East-west rotations follow the surveyed wall."""
from math import sin,cos,pi
from random import Random
from home_mesh import Mesh,add,mul,sub,cross,unit
from variation import seed
from sill_form import build,face,DIRT,pot,tuft

# Surveyed openings with original red boxes. Height is the top of the folded metal sill.
FITS={"village_house_4":{39:"ivy",40:"grass",50:"cut",51:"empty"},
      "village_house_5":{4:"glazed",67:"sedum",68:"empty"}}
TOP={"village_house_4":.0335,"village_house_5":.026}
FINISH={"Metal":"Zinc","Timber":"Oak","Pottery":"Clay"}
ZINC=(.184,.22,.21)
OXIDE=(.173,.075,.036)


def project_face(pts,surface):
    # Grain follows the planter, including on a rotated wall. Untextured blades can
    # each use a small local island, keeping the UV origin close to the blade tip.
    n=cross(sub(pts[1],pts[0]),sub(pts[2],pts[0]))
    skip=max(range(3),key=lambda i:abs(n[i]))
    i,j=[k for k in range(3) if k!=skip]
    x,y=(pts[0][i],pts[0][j]) if surface=="SillTint" else (0.,0.)
    span={"Oak":.88,"Zinc":.62,"Clay":.48,"SillTint":.1}[surface]
    return [((p[i]-x)/span,1.-(p[j]-y)/span) for p in pts]


def tray(m,r):
    """Folded ends, rolled lip, horizontal ribs, short feet and three drain streaks."""
    for s in (-1,1):
        m.box((s*.299,.042,.008),(.076,.196,.016),"Metal",(.06,.064,.054))
    x=.443
    profile=[(.388,.095,.013),(.399,.101,.028),(.417,.109,.138),(.439,.12,.151),
             (x,.122,.164),(.438,.12,.171),(.423,.111,.17),(.414,.105,.141)]
    def rim(a,b,h):
        return [(a,.037-b,h),(a,.037+b,h),(-a,.037+b,h),(-a,.037-b,h)]
    rings=[rim(*p) for p in profile]
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(4):
            c=mul(ZINC,(.46,.81,.671,.957,1.24,1.048,.504)[j]*r.uniform(.884,1.07))
            face(m,(a[i],a[(i+1)%4],b[(i+1)%4],b[i]),"Metal",c)
    for h in (.052,.113):
        m.tube((-.404,.138+.068*h,h),(.404,.138+.068*h,h),.00355,"Metal",mul(ZINC,.67),7)
    m.box((0,.037,.129),(.823,.21,.031),"Soil",DIRT)
    for i in range(58):
        a=(r.uniform(-.402,.402),r.uniform(-.059,.133),.141)
        m.tube(a,add(a,(.002,0,.009)),r.uniform(.004,.012),"Soil",mul(DIRT,r.uniform(.54,2.64)),5)
    for x in (-.363,-.237,.379):
        # The wash of oxide must sit outside the sloping outer skin all the way down.
        m.tube((x,.145,.124),(x,.148,.124),.0062,"Metal",OXIDE,9)
        bottom=r.uniform(.061,.093)
        def mark(dx,h):
            return x+dx,.139+.008*(h-.028)/.11,h
        a,b=mark(-.005,.124),mark(.005,.124)
        for i in range(1,6):
            t=i/5
            h=.124+t*(bottom-.124)
            dx=.0032*sin(17*x+4*t)
            width=.0058*(1.-.935*t)
            c,d=mark(dx-width,h),mark(dx+width,h)
            face(m,[a,b,d,c],"Metal",mul(OXIDE,.63+.42*t))
            a,b=c,d


def blade(m,r,base,axis,length,tone):
    # Broad, fleshy, opposite leaves curl down around a narrow central rib.
    across=unit(cross(axis,(0,0,1)))
    col=mul(tone,r.uniform(.52,1.27))
    last=None
    for v,width in ((0,.033),(.32,.16),(.72,.245),(.924,.15),(1,.028)):
        mid=add(base,mul(add(mul(axis,v),(0,0,.25*v-.49*v*v)),length))
        sec=[add(mid,mul(add(mul(across,k),(0,0,.26*abs(k))),length)) for k in (-width,0,width)]
        if last:
            for j in range(2):
                face(m,[last[j],last[j+1],sec[j+1],sec[j]],"Leaf",mul(col,(.55+.54*v)*(.87+.12*j)))
        last=sec


def umbrella(m,r,tip,tone,scale):
    # Uneven clusters on a branched crown. Small folded sepals survive through winter.
    for k in range(9):
        a=k*2.4
        d=scale*(.009+.041*(k/8)**.65)
        centre=add(tip,(d*cos(a),d*sin(a),(.047-.017*k/8)*scale))
        m.tube(tip,centre,.0017*scale,"Stem",mul(tone,.62),4)
        for j in range(7):
            theta=2.4*j+r.uniform(-.24,.24)
            end=add(centre,mul((.016*cos(theta),.016*sin(theta),r.uniform(.009,.024)),scale))
            col=mul(tone,r.uniform(.57,1.24))
            rad=r.uniform(.004,.01)*scale
            pts=[add(end,(rad*cos(s+theta),rad*sin(s+theta),r.uniform(-.004,.005))) for s in (0,1.46,3.16,4.78)]
            for k0 in range(4):
                face(m,(centre,pts[k0],pts[(k0+1)%4]),"Dry",mul(col,r.uniform(.73,1.36)))


def sedum(site):
    m=Mesh(None)
    m.section("sedum")
    r=Random(seed(site,"zinc-sedum/67"))
    tray(m,r)
    for x,scale,lean in ((-.313,.86,-.083),(-.226,.67,.006),(-.118,.97,-.026),(.063,.59,-.034),
                          (.181,.89,-.011),(.26,1.07,.045),(.31,.697,.085)):
        base=(x,r.uniform(-.018,.107),.14)
        height=r.uniform(.229,.334)*scale
        bend=r.uniform(-.08,.108)
        stem=r.choice(((.133,.059,.026),(.124,.079,.026),(.122,.067,.041)))
        last=base
        for j in range(1,7):
            t=j/6
            p=add(base,(lean*t+.016*sin(t*pi),bend*t*t,height*t))
            m.tube(last,p,(1.04-.63*t)*.00484,"Stem",stem,5)
            if j<6:
                for sign in (-1,1):
                    theta=j*2.091+x*7.73
                    tone=r.choice(((.063,.091,.047),(.084,.088,.024),(.142,.078,.046),(.053,.081,.059)))
                    axis=unit((sign*cos(theta),sign*sin(theta),r.uniform(-.41,.51)))
                    blade(m,r,p,axis,r.uniform(.064,.121)*(1-.46*t),tone)
            last=p
        umbrella(m,r,last,r.choice(((.237,.095,.073),(.163,.064,.044),(.253,.151,.073))),scale)
    return m


def plant(site,code):
    key=site.rsplit("/",1)[-1]
    style=FITS[key][code]
    if style=="sedum":
        local=sedum(site)
        lift=TOP[key]
    elif style=="glazed":
        local=Mesh(None)
        local.section(style)
        rng=Random(seed(site,"green-pot/"+str(code)))
        tuft(local,rng,pot(local,rng,-.131,.178,.112,"glazed"),.941)
        pot(local,rng,.142,.088,.059)
        lift=TOP[key]-.034
    else:
        template={"ivy":39,"grass":40,"cut":50,"empty":51}[style]
        local=build(site,template)
        lift=0 if style=="ivy" else TOP[key]-.034
    local.points=[(x,y,z+lift) for x,y,z in local.points]
    return local


def transform(anchor,normal,point):
    x,y,z=point
    a,b=normal
    return add(anchor,(b*x+a*y,-a*x+b*y,z))
