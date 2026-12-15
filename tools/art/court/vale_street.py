"""Shared street furniture and church detail for the two private Vale renderers."""
import sys,json,math,hashlib
from functools import lru_cache
from pathlib import Path
from math import cos,sin,pi,tau,hypot
from random import Random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vale_plan import MAIN,OUT,MAP,height,checks,read,pairs
from vale_steeple import steeple,CAP,COPPER,GRIT,LEAD,STONE,INK
import bpy
from vale_surfaces import coat,finish
from vale_geometry import Batch
from vale_parish import parish

NAME='SM_ValeStreet'
ROOT=OUT/'Street'
CENTRE=(500,500,0)
PATH=[(x//2*2+1,y//2*2+1) for x,y in MAIN]
def centre(y):
    for (x1,y1),(x2,y2) in pairs(PATH):
        if y1<=y<=y2:return x1+(y-y1)*(x2-x1)/(y2-y1)
    raise ValueError(y)

def ground(world):
    # Match the game's two original height triangles in each 2 m square.
    terrain=checks.terrain_lookup(world)
    def noise(x,y,period,seed):
        def val(i,j):
            v=((i*0x8da6b343)^(j*0xd8163841)^(seed*0xcb1ab31f))&0xffffffff
            v=((v^(v>>13))*0x5bd1e995)&0xffffffff
            return ((v^(v>>15))&0xffffff)/0xffffff
        u=x/period
        v=y/period
        a,b=int(u),int(v)
        t,s=u-a,v-b
        t,s=t*t*(3-2*t),s*s*(3-2*s)
        return ((1-t)*val(a,b)+t*val(a+1,b))*(1-s)+((1-t)*val(a,b+1)+t*val(a+1,b+1))*s
    @lru_cache(None)
    def corner(i,j):
        cells=[(i+u,j+v) for u in (-1,0) for v in (-1,0)]
        z=.1+sum(height(2*a+1,2*b+1) for a,b in cells)/4
        if any(terrain(c) in ('road','urban','water') for c in cells):return z
        return z+.34*noise(2*i,2*j,45,1)+.16*noise(2*i,2*j,13,2)
    def sample(x,y):
        i,j=int(x//2),int(y//2)
        a,b=x/2-i,y/2-j
        mid=corner(i+1,j) if a>b else corner(i,j+1)
        return corner(i,j)*(1-max(a,b))+mid*abs(a-b)+corner(i+1,j+1)*min(a,b)
    return sample

def tint(c,r):return tuple(v*r for v in c)
PAVER=(.263,.221,.186)
KERB=(.335,.318,.283)
DRAIN=(.055,.051,.043)
PAINT=(.484,.451,.392)
IRON=(.061,.068,.061)
METAL=(.21,.219,.21)
WOOD=(.136,.089,.051)
BRICK=(.264,.106,.061)
BLUE=(.016,.082,.239)

def frontage(m,g,world,layout):
    rng=Random(105)
    buildings={b['id']:b for b in read(MAP/'dressing.json')['buildings']}
    strips={t['id']:t['line'] for t in world['terrain'] if 'line' in t}
    drives={1:[],-1:[]}
    for name,path in strips.items():
        if name=='main_road':continue
        for x,y in (path[0],path[-1]):
            if abs(x-centre(y))<6:
                s=1 if x>centre(y) else -1
                drives[s].append((y,3.65 if name.endswith('_lane') else 2.21))
    def ramp(y,s):
        return min(1.,max(0.,min(abs(y-d)-w for d,w in drives[s])/.9))
    def slab(y1,y2,a,b,h,c,thick=0):
        # Height follows both sides of the surface at each end.
        pp=[(centre(y)+u,y) for y,u in [(y1,a),(y1,b),(y2,b),(y2,a)]]
        p=[(x,y,g(x,y)+(h(y) if callable(h) else h)) for x,y in pp]
        if thick:m.prism([(x,y,z-thick) for x,y,z in p],(0,0,thick),c)
        else:m.face(p,c)
    # Uniformly spaced samples along the crown, with darker wheel paths,
    # aggregate in the worn margins and repair cuts that stop at the kerb.
    def asphalt(y,t,wear):
        x=centre(y)+t
        k=.89+.092*sin(y*.206+1.6*sin(t))+.056*sin(y*.771+t)+.044*sin(y*3.107+t)
        k*=wear
        return (x,y,g(x,y)+.056+.009*(1-abs(t)/3)),min(1,k)
    section=[(-3,.66),(-2.76,.61),(-2.33,.94),(-1.99,.756),(-1.51,1.),
             (-.85,.79),(-.39,.92),(0,.99),(.46,.91),(.91,.78),(1.51,1.),
             (2.11,.77),(2.49,.95),(2.83,.63),(3,.68)]
    def edge(y):
        row=[]
        for t,k in section:
            q=t+(.037*sin(y*3.41)+.026*sin(y*.852+t) if abs(t)>2.86 else .063*sin(.168*y+t))
            row.append(asphalt(y,q,k))
        return row
    a=edge(210)
    for y in range(210,775):
        b=edge(y+1)
        for i in range(1,len(a)):
            cells=[a[i-1],a[i],b[i],b[i-1]]
            tones=[(.954*k,.983*k,k) for pt,k in cells]
            m.face([pt for pt,k in cells],('Metalling',tones))
        a=b
        for s in (-1,1):
            if s==1 and 321<=y<658:continue
            def verge(t,w):
                d=3.571+.126*sin(t*2.646)+.103*sin(t*.493)
                u=(2.938 if not w else d)*s
                return (centre(t)+u,t,g(centre(t)+u,t)+(.059 if not w else -.045))
            m.face([verge(y,0),verge(y,1),verge(y+1,1),verge(y+1,0)],coat('Shoulder',(.76,.69,.555),rng.uniform(.743,1.014)))
    for j in range(34):
        y=rng.uniform(266,717)
        a=rng.choice([-1,1])*rng.uniform(.9,2.52)
        w=rng.uniform(.309,1.06)
        # Flush repair with broken margins. A raised box left a black line
        # round the edge and a hard right angle across each wheel path.
        count=rng.randint(3,10)
        prev=None
        for i in range(count+1):
            row=[]
            for sign in (-1,1):
                v=y+.5*i+.123*sin(5*j+i+sign)
                t=a+sign*w*(.32 if i in (0,count) else .53)+.044*sin(i*7.3+j+sign)
                (x,v,h),_=asphalt(v,t,1.)
                row.append((x,v,h+.007))
            if prev:m.face(prev+row[::-1],coat('Metalling',(.49,.507,.524),.84+(j%4)*.071))
            prev=row
    for y in range(321,658):
        def elev(v):return .104+.108*ramp(v,1)
        if ramp(y+.5,1)>0:
            shade=rng.uniform(.757,1.02)
            slab(y,y+.987,3.015,3.196,lambda v:elev(v)+.008,coat('Binder',(.734,.789,.848),shade),.317)
            slab(y,y+1,3.196,4.99,elev,coat('Setts',(.29,.28,.257),rng.uniform(.87,1.03)),.376)
            slab(y,y+.986,4.99,5.083,lambda v:elev(v)+.006,coat('Binder',(.572,.61,.64),shade),.267)
            slab(y,y+1,2.891,3.031,.085,coat('Binder',(.192,.199,.187),shade))
            if y%22==0:
                slab(y,y+.564,2.62,3.001,.106,INK)
                for i in range(7):slab(y+i*.082,y+i*.082+.032,2.61,3.008,.117,METAL)
    for s,entries in drives.items():
        for y,width in entries:
            # A single apron spans a lowered crossing, with a short fan of
            # darker repaired asphalt at its inside edge. No tiled wedges.
            for i in range(8):
                lo,hi=3.+i*.625,3.+(i+1)*.625
                def corner(a,j):
                    v=y+(width+max(0,4.4-a)*.789)*j/6
                    u=centre(v)+a*s
                    margin=.065+min(1.,(a-3)/.55)*.044-min(1,max(0,a-5.2)/2.8)*.074
                    return u,v,g(u,v)+margin
                for j in range(-6,6):
                    c=coat('Aggregate',(.065,.062,.058)) if i<2 or width>3 else coat('Shoulder',(.336,.314,.283))
                    if s==1 and width<3:c=coat('Setts',(.355,.342,.321))
                    pts=[corner(lo,j),corner(hi,j),corner(hi,j+1),corner(lo,j+1)]
                    m.face(pts,c)
                    for a,b,outer in [(0,1,j==-6),(1,2,i==7),(2,3,j==5),(3,0,i==0)]:
                        if outer:m.face([pts[a],pts[b]]+[(x,y,z-.309) for x,y,z in (pts[b],pts[a])],coat('Binder',(.369,.343,.284)))
    # The streets are unmarked at the centre. Worn lines end before the first houses.
    for y in list(range(215,317))+list(range(665,759)):
        if y%12<4:slab(y,y+1,-.064,.064,.113,tint(PAINT,rng.uniform(.66,.94)))
        for s in (-1,1):slab(y,y+1,s*2.62-.053,s*2.62+.053,.114,tint(PAINT,rng.uniform(.68,.97)))
        # Shallow grass margin with a stone-lined drain on the open stretch.
        for lo,hi,c in [(4.16,4.44,GRIT),(4.44,4.82,DRAIN),(4.82,5.08,GRIT)]:
            slab(y,y+1,lo,hi,.048 if c==DRAIN else .103,tint(c,rng.uniform(.57,1.07)),.17)
    for index,p in enumerate(layout['plots']):
        key=p['key']
        if key+'_drive' in strips:
            # A worn turning head ties the wheel marks to a court or parking bay.
            a,b=strips[key+'_drive'][-1]
            rim=[]
            wide=p['style'] in ('shop','farm','tall','gable')
            for i in range(21):
                u=tau*i/21
                r=1+.094*sin(5*u+index)+.041*cos(7*u)
                x=a+(4.35 if wide else 2.86)*r*cos(u)
                y=b+2.79*r*sin(u)
                rim.append((x,y,g(x,y)+.032))
            for i,v in enumerate(rim):
                m.face([(a,b,g(a,b)+.058),rim[i-1],v],('Shoulder',[(.327,.278,.208),(.555,.476,.348),(.555,.476,.348)]))
        if p['style'] in ('shop','church'):continue
        s=p['side']
        y=p['y']
        w=p['width']//2
        dy=strips[key+'_drive'][0][1]
        entry=buildings[key]
        cy=next(d['cell'][1]*2+1 for d in entry['entrances'] if d['side']==entry['front'])
        gate=(cy+y)*.5
        line=s*(6.85+.38*(index%3))
        def point(v,h):
            x=centre(v)+line
            return (x,v,g(x,v)+h)
        rail=index%3==0
        colour=rng.choice([WOOD,IRON,(.08,.103,.082),(.158,.123,.084)])
        def timber(k):return tint(colour,k) if rail else coat('Joinery',(.631,.567,.527),k)
        def post(v,pier):
            a,b,z=point(v,0)
            if pier:
                col=coat('Dress',(.968,.53,.361) if index%2 else (.639,.638,.65))
                m.box(a,b,z+.624,.418,.418,1.46,col)
                for k in (0.16,1.27,1.416):
                    m.box(a,b,z+k,.481,.481,.081,coat('Binder',(.444,.424,.381),.79+.14*sin(v)))
                m.box(a,b,z+1.355,.439,.439,.08,col)
            else:m.box(a,b,z+.505,.119,.119,1.323,colour)
        def fence(start,end):
            if end-start<1.05:return
            n=math.ceil((end-start)/2.54)
            for j in range(n+1):
                post(start+j*(end-start)/n,j in (0,n) or (j%3==0 and rail))
            for j in range(n):
                a=start+j*(end-start)/n
                b=start+(j+1)*(end-start)/n
                for h in (.271,.932):m.rod(point(a,h),point(b,h),.056,colour,sides=5)
                for i in range(1,11):
                    v=a+(b-a)*i/11
                    m.box(*point(v,.602),.051,.045 if rail else .166,1.028,timber(rng.uniform(.59,1.061)))
        if index%4==2:fence(y-w+.61,dy-2.74)
        fence(dy+2.69,gate-1.38)
        if key not in ('west_1','west_3','west_6','west_8','east_1','east_2','east_7'):
            fence(gate+1.38,y+w-1.56)
        post(dy-2.654,True)
        # Address plate on the road-facing side of the gate pier.
        a,b,z=point(dy-2.654,0)
        m.box(a-s*.222,b,z+.991,.028,.326,.221,BLUE)
    # Two gateposts frame the churchyard entrance.
    for y in (530.97,534.95):
        x=503
        z=g(x,y)
        m.box(x,y,z+.932,.736,.746,2.022,STONE)
        m.box(x,y,z+1.997,.897,.91,.17,GRIT)
        m.rod((x,y,z+2.055),(x,y,z+2.58),.689,COPPER,.036,4)
    # Single line of small concrete utility poles with curved service cable.
    last=None
    for y in (297,334,370,409,450,484,515,552,588,627,665,703):
        x=centre(y)-4.97
        z=g(x,y)
        m.rod((x,y,z-.4),(x,y,z+8.21),.169,GRIT,.094,9)
        m.box(x,y,z+7.875,1.86,.117,.127,IRON)
        for dx in (-.72,0,.72):
            m.rod((x+dx,y,z+7.879),(x+dx,y,z+8.223),.066,LEAD)
            if last:
                a,b,c=last
                def wire(t):return (a+dx+(x-a)*t,b+(y-b)*t,c+(z-c)*t+8.193-3.367*t*(1-t))
                for j in range(12):m.rod(wire(j/12),wire((j+1)/12),.023,LEAD,sides=4)
        if y in (334,409,450,484,515,552,627,665):
            m.rod((x,y,z+6.671),(x+1.178,y,z+7.246),.065,METAL)
            m.box(x+1.443,y,z+7.226,.724,.317,.144,IRON)
            m.box(x+1.5,y,z+7.142,.526,.278,.052,CAP)
        last=x,y,z

def signs(m,g):
    # Letter outlines are actual faces on a green panel. Keep their backs plain.
    for y,s in ((308,1),(670,-1)):
        x=centre(y)+s*5.81
        z=g(x,y)
        for dx in (-.86,.86):
            m.rod((x+dx,y,z-.2),(x+dx,y,z+2.996),.066,METAL)
        m.box(x,y,z+2.57,2.948,.116,.998,METAL)
        m.box(x,y-.069*s,z+2.57,2.934,.032,.964,PAINT)
        m.box(x,y-.091*s,z+2.57,2.842,.027,.871,(.018,.138,.069))
        curve=bpy.data.curves.new('Name','FONT')
        curve.body='Brodek'
        curve.align_x='CENTER'
        curve.align_y='CENTER'
        ob=bpy.data.objects.new('Letters',curve)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        data=ob.to_mesh()
        scale=2.29/max(v.co.x*2 for v in data.vertices)
        for poly in data.polygons:
            m.face([(x+s*data.vertices[i].co.x*scale,y-s*.124,z+2.57+data.vertices[i].co.y*scale)
                    for i in poly.vertices],(.87,.854,.764))
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob,do_unlink=True)
    for y,s in ((355,1),(476,1),(528,-1),(616,-1)):
        x=centre(y)+s*5.58
        z=g(x,y)
        m.rod((x,y,z-.2),(x,y,z+2.986),.048,METAL)
        for k,c in enumerate([(.484,.474,.41),(.738,.722,.646),(.758,.416,.026)]):
            d=.48-.064*k
            m.prism([(x+u,y-(.064+k*.03)*s,z+2.671+h) for u,h in
                     [(0,-d),(d,0),(0,d),(-d,0)]],(0,-s*.026,0),c)
    x,y=centre(505)+5.47,505
    z=g(x,y)
    m.rod((x,y,z-.15),(x,y,z+3.058),.055,METAL)
    m.box(x,y,z+2.713,.737,.112,.898,BLUE)
    m.box(x,y-.067,z+2.744,.598,.036,.544,PAINT)
    m.box(x,y-.091,z+2.753,.474,.033,.218,INK)
    for k in range(4):m.box(x-.162+.108*k,y-.115,z+2.795,.087,.025,.084,CAP)
    for k in (-1,1):m.rod((x+.152*k,y-.082,z+2.634),(x+.152*k,y-.119,z+2.634),.042,INK)
    # A few pairs of delineator posts outside the built-up street.
    for y in (218,251,284,699,733,767):
        for s in (-1,1):
            x=centre(y)+3.65*s
            z=g(x,y)
            m.box(x,y,z+.412,.171,.102,1.166,PAINT)
            m.box(x,y,z+.777,.176,.108,.174,INK)
            m.box(x,y-s*.061,z+.777,.125,.022,.087,(.556,.033,.009))

def churchyard(m,g):
    rng=Random(133)
    # A gently splayed pedestrian path, continuous through the gate.
    path=[(centre(533)-3.,533),(494.7,533),(493.46,531.44),(492.31,524.55),
          (491.28,523.12),(476.06,523.12),(475,524.52),(475,527.27)]
    # Round corners and share the cross section at a bend. Finish with
    # gravel feathered into the lawn, avoiding an exposed vertical skirt.
    for _ in range(2):
        path=[path[0]]+[(x+(u-x)*t,y+(v-y)*t) for (x,y),(u,v) in pairs(path)
                        for t in (.23,.77)]+[path[-1]]
    points=[]
    for (x,y),(u,v) in pairs(path):
        n=math.ceil(hypot(u-x,v-y)/.47)
        points.extend((x+(u-x)*j/n,y+(v-y)*j/n) for j in range(n))
    points.append(path[-1])
    left=None
    for j,(a,b) in enumerate(points):
        x,y=points[max(0,j-1)]
        u,v=points[min(j+1,len(points)-1)]
        d=hypot(u-x,v-y)
        w=.885+.037*sin(.7*j)
        side=[]
        for t in (-w-.233,-w,w,w+.233):
            i,k=a+(v-y)*t/d,b-(u-x)*t/d
            side.append((i,k,g(i,k)+(.042 if abs(t)<=w else -.008)))
        if left:
            for k in range(3):
                c=coat('Setts',(.257,.232,.19),rng.uniform(.81,1.08)) if k==1 else coat('Shoulder',(.381,.28,.188))
                m.face([left[k],left[k+1],side[k+1],side[k]],c)
        left=side
    # Weathered headstones share an orientation, with family groups, gaps,
    # rounded shoulders and a few older iron crosses.
    for x,y,count in [(441,518,8),(446,517,9),(451,517,7),(456,519,6),
                      (464,513,3),(482,513,3),(487,513,3),(497,518,3)]:
        for j in range(count):
            a=x+rng.uniform(-.413,.39)
            b=y+j*3.651+rng.uniform(-.227,.161)
            h=g(a,b)-.132
            w=rng.uniform(.279,.415)
            t=rng.uniform(.792,1.301)
            c=coat('Binder',rng.choice([(.363,.365,.287),(.677,.681,.653),(.303,.32,.288),(.546,.504,.446)]))
            m.box(a,b,h+.153,.548,w*2+.152,.306,c)
            if rng.random()<.217:
                m.box(a,b,h+.342,.339,.453,.301,c)
                m.box(a,b,h+.366+t*.516,.112,.107,t,IRON)
                m.box(a,b,h+.366+t*.769,.112,t*.523,.101,IRON)
                continue
            tilt=rng.uniform(-.097,.097)
            def pt(u,z):return (a-.114+z*tilt,b+u,h+z)
            outline=[pt(-w,.204),pt(w,.204)]+[pt(w*cos(pi*i/9),t+.295*sin(pi*i/9)) for i in range(10)]
            m.prism(outline,(.228,0,0),c)
            for z in (.562,.654,.746):m.box(a+tilt*z+.121,b,h+z,.021,w*rng.uniform(.748,1.38),.018,IRON)

def build(world,layout,game=False):
    street=Batch([])
    g=ground(world) if game else lambda x,y:height(x,y)+.106
    frontage(street,g,world,layout)
    signs(street,g)
    churchyard(street,g if game else lambda x,y:height(x,y)+.011)
    if '--clock' in sys.argv:steeple(street,world)
    return finish(street,NAME,CENTRE)

def export_mesh(ob):
    from court_fbx import write_fbx,save_json
    from vale_surfaces import SETS
    rec=write_fbx(ob,ROOT,**({'footprint_m':[30,10]} if ob.name=='SM_church' else {}))
    rec.update(file=rec['sha256'],surfaces={k:SETS[k] for k in rec['slots']})
    save_json(ROOT/(ob.name+'.json'),rec)
    return rec

def export():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    world=read(MAP/'map.json')
    ROOT.mkdir(parents=True,exist_ok=True)
    report=export_mesh(build(world,read(OUT/'layout.json'),True))
    if '--clock' not in sys.argv:report['parish']=export_mesh(parish(world))
    report.update(centre=CENTRE,plan=hashlib.sha256((MAP/'map.json').read_bytes()).hexdigest())
    print(report)
    (ROOT/'road.json').write_text(json.dumps(report,indent=1))
if __name__=='__main__':export()
