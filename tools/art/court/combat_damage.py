"""Original impact geometry. Metres, +Z up, visible face towards -Y."""
from pathlib import Path
import json
from math import cos, sin, pi, tau, hypot
from random import Random
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from combat_export import HERE, DEST, array_mesh, export
from combat_atlas import png, smooth

SOIL = (.106,.063,.032)
BRICK = (.28,.093,.041)
CLAY = (.302,.099,.049)
WOOD = (.201,.108,.048)
IRON = (.066,.062,.055)
STONE = (.254,.219,.182)
RC = (.236,.229,.21)
ASH = (.049,.038,.029)
WALL = dict(brick=BRICK,timber_boards=WOOD,fieldstone=STONE,concrete_block=RC,reinforced_concrete=RC)
ROOF = dict(clay_pantile=CLAY,steel_sheet=IRON,fibre_cement_sheet=RC,roofing_felt=ASH)
DEBRIS = {'clod': (SOIL,(.17,.13,.115)), 'brick': (BRICK,(.22,.096,.076)),
          'tile': (CLAY,(.21,.164,.017)), 'timber': (WOOD,(.52,.054,.032)),
          'panel': (IRON,(.385,.22,.014))}
SIZES = {'small':1.,'medium':2.5,'large':5.}


def tint(c,f):
    return tuple(k*f for k in c)


class Batch:
    def __init__(self,seed):
        self.r = Random(seed)
        self.v, self.f, self.c = [],[],[]

    def face(self,points,c,flat=False):
        first = len(self.v)
        for p in points:
            self.v.append(p)
            self.c.append(c if flat else tint(c,self.r.uniform(.84,1.13)))
        for i in range(1,len(points)-1):
            self.f.append((first,first+i,first+i+1))

    def slab(self, bottom, top, c):
        self.face(bottom[::-1],tint(c,.66))
        self.face(top,c)
        for i in range(len(top)):
            self.face([bottom[i-1],bottom[i],top[i],top[i-1]],tint(c,self.r.uniform(.57,.96)))

    def chip(self,centre,size,c,angle=0.,kind='clod'):
        # A flaked perimeter and two differently cut faces, pivot near centre of mass.
        dx,dy,dz = (s*.5 for s in size)
        x,y,z = centre
        r = self.r.uniform
        if kind=='clod':
            outline = [(cos(i*tau/7),sin(i*tau/7)) for i in range(7)]
        else:
            outline = [(-.96,-.7),(-.64,-1),(.81,-.91),(1,.38),(.47,1),(-.87,.84)]
        low, high = [], []
        for a,b in outline:
            u,v = dx*a*r(.74,1.07),dy*b*r(.78,1.09)
            warp = {'panel':.81,'tile':.14,'timber':.04}.get(kind,0.)*dy*(a*a+.45*a*b)
            for row,sign in ((low,-1),(high,1)):
                l = r(.58,.97) if kind=='clod' else r(.91,1)
                row.append((x+l*(u*cos(angle)-v*sin(angle)),y+l*(u*sin(angle)+v*cos(angle)),
                            z+warp+sign*dz*r(.54,1.1)))
        self.slab(low,high,c)

    def arrays(self):
        return np.asarray(self.v), np.asarray(self.f), np.asarray(self.c)

    def output(self,group,label,slot,**meta):
        ob = array_mesh('SM_'+label,[self.arrays()],slot)
        return export(ob,group,**meta)


def crater(index,diameter):
    m = Batch(380+index)
    r = m.r.uniform
    count = 79
    radial = []
    for i in range(count):
        a = (i+r(-.28,.28))*tau/count
        radial.append((a,1+.064*sin(5*a)+.044*cos(11*a)+r(-.057,.062),
                       r(.68,1.21)*(.34 if i%13 in (5,6) else 1)))
    prev = None
    # The inner basin extends below grade. The dark core decal remains visible
    # when the runtime terrain is intact. Spoil spreads beyond the named rim.
    for radius,z,gain in [(.075,-.13,.23),(.24,-.097,.33),(.355,-.021,.48),
                          (.409,.032,.65),(.48,.069,1.18),(.546,.045,1.03),
                          (.62,.017,1.03),(.74,-.009,.78)]:
        row = []
        for a,l,h in radial:
            u = radius*l*diameter
            row.append((u*cos(a),u*sin(a),diameter*(z*h+r(-.008,.008))))
        if prev:
            for i in range(count):
                m.face([prev[i-1],row[i-1],row[i],prev[i]],tint(SOIL,gain*r(.62,1.25)))
        else:
            for i in range(count):
                m.face([(0,0,-.145*diameter),row[i-1],row[i]],tint(SOIL,.23))
        prev = row
    for i in range(104+index*39):
        a = r(0,tau)
        d = .5+.44*m.r.random()**2.1
        s = diameter*r(.013,.09)*(.96-(d-.5))
        h = diameter*max(-.002,.051-(d-.50)*.4)
        m.chip((d*diameter*cos(a),d*diameter*sin(a),h),(s,s*r(.5,1.1),s*r(.55,1.16)),
               tint(SOIL,r(.52,1.81)),a)
    return m


def decals(index):
    # Analytic material masks. Use matching polar coordinates for scorch and spoil.
    size = 1024
    y,x = (np.indices((size,size),dtype='f')-(size-1)*.5)/size*2
    az = np.arctan2(y,x)
    radius = np.hypot(x,y)
    rng = np.random.default_rng(921+index)
    noise = np.zeros_like(x)
    for k in (6,15,33,94,269,643):
        q = rng.random((k+1,k+1),dtype=np.float32)-.5
        from combat_atlas import bilinear
        noise += bilinear(q,(x+1)*k/2,(y+1)*k/2)*(.77 if k<35 else .41)
    rad = radius/(1+.064*np.sin(5*az)+.044*np.cos(11*az)+noise*.12)
    fan = np.maximum(0,np.sin(37*az+3*np.cos(17*az)+2*noise))**8
    for label in ('scorch','soil'):
        if label=='scorch':
            a = (1-smooth(.376 if index==0 else .295,.66+fan*.19 if index==0 else .57+fan*.19,rad))*(.92+noise*.2)
            col = (.073,.058,.048)
        else:
            a = smooth(.313,.458,rad)*(1-smooth(.465,.83+fan*.127,rad))*(.67+.73*noise)
            col = (.36,.256,.175)
        rgb = (1+.56*noise[...,None])*np.array(col)
        pixels = np.dstack((rgb,a*(1-smooth(.87,.99,radius))))
        yield label,np.rint(255*np.clip(pixels,0,1)).astype(np.uint8)


def slab_piece(m,x,z,w,h,d,colour,roof,cracked, inset=0.):
    r = m.r.uniform
    cut = min(w,h)*(.31 if cracked else .018)
    points = [(x,z+cut),(x+cut,z),(x+w-.62*cut,z),(x+w,z+cut),
              (x+w,z+h-cut),(x+w-.5*cut,z+h),(x+.41*cut,z+h),(x,z+h-.41*cut)]
    def edge(t):
        pts = []
        for u,v in points:
            shift = r(-cut*.34,cut*.34)
            a,b = max(x,min(x+w,u+shift)),max(z,min(z+h,v+shift))
            e = t + r(-.17,.19)*cut
            pts.append((a,b,e) if roof else (a,inset-e,b))
        return pts
    m.slab(edge(-d),edge(0),colour)


def fractured_skin(m, depth, roof, large, colour, backing=False, plaster=False):
    # Connected perimeter with a jagged reveal. A breached wall is open
    # through the sill. The width at ground level stays finite.
    r = m.r.uniform
    h = 2 if roof else 3.5
    cx, cy = 1., (1. if roof else (0. if large else 1.63))
    rx, ry = ((.73,.71) if roof else (.67,2.27)) if large else (.39,.47)
    if plaster:
        rx,ry = (.9,2.72) if large else (.67,.78)
    perimeter = [(2,0),(2,h),(0,h),(0,0)]
    if roof or not large:
        perimeter.append((2,0))
    start = len(m.v)
    last = first = None
    for a,b in zip(perimeter,perimeter[1:]):
        n = 24
        for j in range(n+1):
            if last and j==0:
                continue
            x,y = (a[k]+(b[k]-a[k])*j/n for k in (0,1))
            u,v = x-cx,y-cy
            mag = hypot(u/rx,v/ry)
            cut = min(.89,r(.84,1.11)/mag)
            rings = []
            for t,z in [(1,0),(min(.96,cut*1.13),0),(cut,depth*.27),
                        (cut*r(.86,1.04),depth*.78),(min(.98,cut*1.11),depth),(1,depth)]:
                xx,yy = cx+u*t,cy+v*t
                if plaster:
                    z -= depth
                rings.append((xx,yy,-z) if roof else (xx,z,yy))
            if x==2 and y==0 and first:
                rings=first
            if last:
                for k,shade in enumerate((1,.56,.29,.44,.76,.81)):
                    c = tint(colour,shade*(r(.66,1.21) if 1<=k<=3 else 1))
                    q = (k+1)%6
                    m.face([last[k],rings[k],rings[q],last[q]],c,flat=k in (0,4,5))
                if backing and j%6==1:
                    # Bent, exposed ends in the fracture plane.
                    x1,y1,z1 = rings[2]
                    m.chip((x1,y1,z1),(.168,.016,.016),IRON,r(-.2,.2),'timber')
            else:
                first = rings
            last = rings
    if not roof:
        # Grade the foot of intact render continuously across triangle seams.
        for i,(_,_,z) in enumerate(m.v[start:],start):
            m.c[i] = tint(m.c[i],.72+.28*min(1,max(0,z/.49)))
    if last is not first:
        m.face(first,colour)
        m.face(last[::-1],colour)


def broken_boards(m,depth,large,fence):
    # Keep the end posts, rail ends and splinters inside their own bay.
    r = m.r.uniform
    height = 1.2 if fence else 3.5
    count = 15 if fence else 13
    width = 1.84/count
    for j in range(count):
        x = .08+j*width
        top = height-r(0,.08) if fence else height
        offset = (x+width/2-1)/(.62 if large else .427)
        centre = 0 if large else height*.48
        gap = (.67 if large else .22)*height*max(0.,1-offset**2)**.5
        if fence and large and gap:
            continue
        spans = [(0,top)]
        if gap:
            spans = [(centre+gap,top)]
            if not large:
                spans.append((0,centre-gap))
        for bottom,end in spans:
            colour = tint(WOOD,r(.44,1.2))
            tips = [r(-.108,.089) if gap else 0 for _ in range(6)]
            for i in range(5):
                def strip(y):
                    def point(k,z,broken):
                        return (x+width*(.71 if fence else .986)*k/5,y,z+tips[k]*broken)
                    return [point(i,bottom,bottom>0),point(i+1,bottom,bottom>0),
                            point(i+1,end,end<top),point(i,end,end<top)]
                m.slab(strip(depth),strip(0),colour)
    for x in (0.,1.92):
        slab_piece(m,x,0,.08,height,.127,tint(WOOD,.62),False,False)
    for z in (.18,height-.22):
        for a,b in ([(0,.34),(1.66,2)] if large and (fence or z<1) else [(0,2)]):
            slab_piece(m,a,z,b-a,.084,.055,tint(WOOD,.64),False,False,inset=depth)


def section(key, spec, state, seed, roof=False):
    m = Batch(seed)
    r = m.r.uniform
    colour = ROOF[spec['covering']] if roof else WALL[spec['structure']]
    timber = spec['structure']=='timber_boards'
    depth = (.165 if spec['structure']=='reinforced_concrete' else .044) if roof else spec['thickness_cm']/100
    height = 2 if roof else 3.5
    large = state in ('open','breached')
    if state=='collapse':
        if timber:
            for i in range(39):
                size = r(.19,.72)
                m.chip((r(.42,1.58),r(.42,1.58),r(.011,.16)),
                       (size,r(.062,.156),depth),tint(WOOD,r(.37,1.22)),r(0,pi),'timber')
            return m
        for i in range(74):
            x,y = r(.13,1.87),r(.13,1.87)
            z = max(0.,.46-.44*hypot(x-.94,y-1.11))*r(.3,1)
            m.chip((x,y,z),(.275,.209,.116),tint(colour,r(.55,1.25)),r(0,pi),'brick')
        for i in range(7):
            x = r(.43,1.57)
            m.chip((x,r(.4,1.6),r(.088,.228)),(.74,.113,.067),WOOD,r(-1,1),'timber')
        return m
    if timber:
        broken_boards(m,depth,large,key=='timber_pickets')
        return m
    if spec['structure']=='reinforced_concrete' or (roof and key!='pantile_on_timber'):
        fractured_skin(m,depth,roof,large,colour,spec['structure']=='reinforced_concrete')
        if spec['structure']=='reinforced_concrete':
            return m
    cx,cz = r(.94,1.06), (1. if roof else (.26 if large else 1.62))
    rows = 12 if roof else 29 if 'brick' in key else 19
    if roof and key!='pantile_on_timber':
        rows = 0
    for j in range(rows):
        z,h = height*j/rows,height/rows
        x = 0.
        while x < 1.999:
            w = r(.205,.319) if 'brick' in key or roof else r(.28,.47)
            if j%2 and x==0:
                w *= .53
            if 2-x-w<.068:
                w = 2-x
            u,v = x+w*.5-cx,z+h*.5-cz
            rx,rz = ((.73,.79) if roof else (.65,1.84)) if large else (.379,.465)
            d = hypot(u/rx,v/rz)+r(-.175,.166)
            if d>=1 or x==0 or x+w>1.999:
                edge = d<1.52
                shade = (.39 if edge else 1)*r(.77,1.19)
                slab_piece(m,x,z,w,h,depth,tint(colour,shade),roof,edge)
            x += w
    if key in ('brick_380','brick_600'):
        # The lime skin peels back further than the underlying courses.
        fractured_skin(m,.023,False,large,(.505,.453,.368),plaster=True)
    if roof and spec['structure']=='timber_frame':
        for x in (.18,.69,1.29,1.79):
            end = .21 if large else .46
            if abs(x-1)>.7:
                end = 1.
            for a,b in [(0,end),(2-end,2)] if end<1 else [(0,2)]:
                m.chip((x,(a+b)/2,-.094),(b-a,.104,.119),WOOD,pi/2,'timber')
    return m


def build():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    out = DEST/'Textures'
    out.mkdir(parents=True,exist_ok=True)
    for i,(label,d) in enumerate(SIZES.items()):
        for kind,values in decals(i):
            png(out/f'{kind}_{label}.png',values)
        crater(i,d).output('Craters','crater_'+label,'Loam',diameter_m=d,decal_size_m=2*d,
                           textures=[f'{kind}_{label}.png' for kind in ('scorch','soil')])
    for i,(kind,(col,size)) in enumerate(DEBRIS.items()):
        for j,s in enumerate((.56,1.,1.41)):
            m = Batch(102+i*11+j)
            m.chip((0,0,0),tuple(k*s for k in size),col,kind=kind)
            m.output('Debris',f'fragment_{kind}_{j+1}','Fragments',family=kind)
    data = json.loads((HERE.parents[2]/'data/constructions.json').read_bytes())
    for family,states in [('walls',['holed','breached','collapse']),('roofs',['holed','open','collapse'])]:
        for i,(key,spec) in enumerate(data[family].items()):
            for j,state in enumerate(states):
                m = section(key,spec,state,i*41+j+911,family=='roofs')
                frame = 'roof_cell' if family=='roofs' or state=='collapse' else 'bay_start'
                m.output('Sections',f'{key}_{state}','Break',construction=key,state=state,frame=frame)
    print('Finished impact art', flush=True)


if __name__=='__main__':
    build()
