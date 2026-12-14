"""Hard surface fleet study. Lateral coordinates in sheet units. All outputs in metres."""
from math import tau,cos,sin,pi
from pathlib import Path
from hashlib import sha256
import json
from bisect import bisect_right
import sys

import bpy
import numpy as np
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from column_cast import OUT,view
from patrol_render import start,aim,texture,surface,light
from patrol_road import roadside

K = 3.22/794
AXLES = (283,1077)
R = 128*K
ORIGIN = (680,0,434)
SOURCES = json.loads(Path(__file__).with_name('column_sources.json').read_text())


def lerp(x,xs,ys):
    n = max(1,min(len(xs)-1,bisect_right(xs,x)))
    return ys[n-1]+(ys[n]-ys[n-1])*(x-xs[n-1])/(xs[n]-xs[n-1])


def materials(team):
    def mapped(name,path,rough,metal,strength):
        mat,tree,shader = surface(name,rough=rough)
        node = texture(tree,path)
        node.location=(-750,250)
        tree.links.new(node.outputs[0],shader.inputs[0])
        shader.inputs['Metallic'].default_value = metal
        if strength:
            bump = tree.nodes.new('ShaderNodeBump')
            bump.location=(-380,-110)
            tree.links.new(node.outputs[0],bump.inputs['Height'])
            bump.inputs['Distance'].default_value = strength
            bump.inputs['Strength'].default_value = .65
            tree.links.new(bump.outputs['Normal'],shader.inputs['Normal'])
        else:
            shader.inputs['Coat Weight'].default_value = .10
            shader.inputs['Specular IOR Level'].default_value = .27
            shader.inputs['Coat Roughness'].default_value = .12
        return mat
    sheet = OUT/(team+'-fleet.png')
    tops = OUT/'tops.png'
    for path in [sheet,tops]:
        if sha256(path.read_bytes()).hexdigest()!=SOURCES[path.stem]['sha256']:
            raise ValueError('Sheet changed '+path.stem)
    return [
        mapped(team+' paint',sheet,.62,.16,.004),
        mapped(team+' roof',tops,.73,.035,.004),
        mapped('Smoke glass',sheet,.23,.046,0),
        mapped('Rubber',sheet,.82,0.,.006),
        mapped('Cast steel',sheet,.45,.43,.005),
        surface('Wheel well',(.014,.013,.012),.9)[0],
        surface('Seal',(.022,.021,.018),.68)[0],
        surface('Pressed steel',(.064,.053,.042),.43)[0],
        mapped('Lens',sheet,.24,.44,0),
    ]


def front_y(v):
    return lerp(v,(30,164,195,219,322,395),(622,770,818,842,961,1069))


def width(v):
    return lerp(v,(34,187,415),(216,252,252))


def project(x,y,v,face):
    if face=='side':
        return x,v
    if face=='front':
        return 315+y*1.051,front_y(v)
    if face=='rear':
        return 945-y*1.068,lerp(v,(25,68,345,406),(611,657,973,1055))
    if face=='roof':
        return lerp(x,(71,103,848,942,1208,1225),(96,124,850,956,1181,1195)),310-y*(.963 if x<1197 else .716)
    return 885,155


class Panel:
    def __init__(self,team,mats):
        self.team,self.mats = team,mats
        self.pts,self.indices,self.faces,self.look,self.coords = [],{},[],[],[]

    def poly(self,points,face='side',material=0,uv=None):
        indices = []
        for p in points:
            key = tuple(round(a,5) for a in p)
            if key not in self.indices:
                self.indices[key] = len(self.pts)
                self.pts.append(p)
            indices.append(self.indices[key])
        if uv is None:
            uv = [project(*p,face) for p in points]
        if len(set(indices))!=len(indices):
            raise ValueError(points)
        self.faces.append(indices)
        self.look.append(material)
        shift = 627 if face=='roof' and self.team=='edp' else 0
        self.coords.extend([((u+.5)/1254,1-(v+.5+shift)/1254) for u,v in uv])

    def strip(self,a,b,face='side',material=0,closed=False):
        for i in range(0 if closed else 1,len(a)):
            self.poly([a[i-1],a[i],b[i],b[i-1]],face,material)

    def pad(self,outline,face='side',material=0,thick=3,edge=6):
        axes = {'front':(1,0,0),'rear':(-1,0,0),'roof':(0,0,-1),'side':(0,1 if outline[0][1]>0 else -1,0)}
        upper = [tuple(c+k*thick for c,k in zip(p,axes[face])) for p in outline]
        self.strip(outline,upper,face,edge,True)
        self.poly(upper,face,material)

    def box(self,centre,dims,material=7,face='side'):
        x,y,z=centre
        a,b,c=[dd/2 for dd in dims]
        p = [(x+s*a,y+t*b,z-c) for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        q = [(xx,yy,z+c) for xx,yy,_ in p]
        self.poly(p,face,material)
        self.strip(p,q,face,material,True)
        self.poly(q,face,material)

    def tube(self,a,b,r,material=7,count=10):
        axis = (Vector(b)-Vector(a)).normalized()
        h = axis.orthogonal().normalized()
        k = axis.cross(h)
        disk = [(h*cos(j*tau/count)+k*sin(j*tau/count))*r for j in range(count)]
        start = [tuple(Vector(a)+d) for d in disk]
        end = [tuple(Vector(b)+d) for d in disk]
        self.poly(start,material=material)
        self.strip(start,end,material=material,closed=True)
        self.poly(end,material=material)

    def finish(self,name):
        mesh = bpy.data.meshes.new(name)
        pts = (np.asarray(self.pts)-ORIGIN)*[K,K,-K]
        mesh.from_pydata(pts.tolist(),[],self.faces)
        mesh.update()
        for m in self.mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',np.asarray(self.look,'i'))
        layer = mesh.uv_layers.new(name='Paint')
        layer.data.foreach_set('uv',np.asarray(self.coords,'f').ravel())
        obj = bpy.data.objects.new(self.team.upper()+' | '+name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.location.z = R
        return obj


def sidewall(m,s):
    def profile(points,d=0):
        return [(x,s*(width(v)+d),v) for x,v in points]
    boundary = [(71,187),(925,187),(965,196),(1204,221),(1225,231),(1225,317),
                (1189,317),(1143,273),(1014,273),(960,332),(938,411),(438,411),
                (407,331),(352,269),(214,269),(139,344),(71,344)]
    m.poly([(x,s*252,v) for x,v in boundary])
    window = [(71,187),(71,77),(105,34),(846,34),(925,187)]
    m.poly(profile(window))
    doors = [[(395,232),(395,119),(419,54),(626,54),(626,360),(472,360)],
             [(648,54),(823,54),(906,161),(906,360),(648,360)]]
    for door in doors:
        # Split at the belt line to follow the change of slope in the cab.
        upper,lower = [],[]
        for (x0,y0),(x1,y1) in zip(door,door[1:]+door[:1]):
            (upper if y0<187 else lower).append((x0,y0))
            if (y0-187)*(y1-187)<0:
                cut = (x0+(x1-x0)*(187-y0)/(y1-y0),187)
                upper.append(cut)
                lower.append(cut)
        for section in (upper,lower):
            m.pad(profile(section),'side',0,3,6)
    for corners in [[(423,163),(423,110),(447,74),(599,74),(599,153),(575,178),(442,178)],
                    [(675,151),(675,75),(810,75),(857,129),(857,178),(701,178)]]:
        m.pad(profile(corners,2),'side',4,5,6)
        cx,cv = np.mean(corners,axis=0)
        inner = [(cx+.89*(x-cx),cv+.80*(v-cv)) for x,v in corners]
        m.pad(profile(inner,7),'side',2,1,6)
    # Projecting fenders and recessed returns. Leave real daylight below.
    for outer,inner in [
        ([(119,343),(198,235),(366,235),(430,313),(447,385)],
         [(139,344),(214,269),(352,269),(407,331),(427,385)]),
        ([(922,385),(939,313),(992,248),(1154,248),(1206,317)],
         [(939,385),(960,332),(1014,273),(1143,273),(1189,317)])]:
        ridge = [(x,s*283,v) for x,v in outer]
        edge = [(x,s*288,v) for x,v in inner]
        base = profile(outer)
        for k in range(1,len(ridge)):
            points = [base[k-1],base[k],ridge[k],ridge[k-1]]
            span = (Vector(base[k])-Vector(base[k-1])).length
            # Give each return real texture width across the top of the flare.
            m.poly(points,uv=[(114,88),(114+span,88),(114+span,123),(114,123)])
        m.strip(ridge,edge)
        m.strip(edge,[(x,s*137,v) for x,v in inner],material=5)
    for x,z,w,h in [(449,225,42,19),(699,225,42,19),(625,189,41,24),(625,312,41,24),
                    (901,311,41,24),(901,200,41,24),(146,155,47,53),(344,205,53,40)]:
        corners = [(x+t*w*.5,z+u*h*.5) for t,u in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        m.pad(profile(corners,3),'side',4,6,7)
    m.tube((445,s*265,423),(911,s*265,423),8.2,7,12)
    for x in [474,669,883]:
        m.box((x,s*242,424),(12,60,19),4)
    for x in [115,930]:
        m.pad([(x+22,s*180,342),(x+22,s*279,342),(x-5,s*279,463),(x-5,s*180,463)],'side',6,2)
    m.tube((893,s*251,203),(893,s*296,203),7,6)
    m.tube((893,s*296,203),(886,s*297,169),6,6)
    outline = [(-14,-35),(14,-35),(21,-29),(21,26),(15,34),(-15,34),(-20,26),(-20,-29)]
    def mirror(x,scale):
        return [(x,(297+p*scale)*s,153+v*scale) for p,v in outline]
    m.strip(mirror(866,1),mirror(885,1),material=6,closed=True)
    m.strip(mirror(885,1),mirror(892,.79),material=6,closed=True)
    m.poly(mirror(892,.79),material=7)
    m.strip(mirror(866,1),mirror(864,.83),material=6,closed=True)
    m.poly(mirror(864,.83),material=2,uv=[(502+x,120+y) for x,y in outline])
    # The front light only belongs on the nose. Wrap the corner in the
    # panel finish, and blank the painted mirror behind the projecting one.
    m.poly([(1200,s*253,223),(1225,s*253,231),(1225,s*253,318),(1200,s*253,317)],
           uv=[(91,205),(116,215),(116,302),(91,302)])
    m.poly(profile([(855,110),(894,149),(902,187),(855,187)],5),
           uv=[(390,112),(412,131),(412,184),(390,184)])
    m.box((1177,s*254,254),(31,7,10),8)
    for x in [121,146,204,279,344,407,484,530,618,666,724,775,819]:
        m.tube((x,s*width(43),43),(x,s*(width(43)+4),43),3.1,7,8)
    for x in [111,165,212,278,329]:
        m.tube((x,s*251,191),(x,s*256,191),2.4,7,7)

def coach(m):
    for side in (-1,1):
        sidewall(m,side)
    def cross(x,v,r=None):
        a = width(v) if r is None else r
        return [(x,-a,v),(x,a,v)]
    m.box((660,0,323),(1106,292,195),5)
    m.box((679,0,409),(523,395,83),5)
    m.box((680,0,436),(930,130,18),5)
    m.strip(cross(105,34),cross(846,34),'roof',1)
    for s in (-1,1):
        for x in (261,717):
            y = 186*s
            m.tube((x-79,y,18),(x+79,y,18),4.1,7)
            for q in [-1,1]:
                m.tube((x+q*79,y,18),(x+q*87,y,34),5,7)
                m.box((x+q*87,y,34),(21,18,5),7)
    m.pad([(146,-146,33),(175,-167,33),(789,-167,33),(814,-146,33),(814,146,33),
           (789,167,33),(175,167,33),(146,146,33)],'roof',1,2,7)
    m.pad([(318+65*cos(tau*i/36),65*sin(tau*i/36),31) for i in range(36)],'roof',1,6,7)
    for x in (277,359):
        m.box((x,53,26),(21,10,8),7)
    # Windscreen rake follows the roof and A pillars.
    def windshield(t,v,out):
        return (846+(v-34)*79/153+out,t,v)
    m.strip(cross(846,34),cross(925,187),'front')
    for s in (-1,1):
        seal = [(14,61),(196,61),(218,144),(199,153),(14,153)]
        glass = [(22,69),(188,69),(208,137),(190,145),(22,145)]
        m.pad([windshield(s*t,v,0) for t,v in seal],'front',4,4,6)
        m.pad([windshield(s*t,v,4) for t,v in glass],'front',2,1,6)
        m.tube(windshield(127*s,164,11),windshield(60*s,131,11),2.8,6)
        m.tube(windshield(12*s,132,12),windshield(115*s,132,12),2.5,6)
    # Separate sloping bonnet, raised spine and wing tops.
    stations = [(925,187,165,163,237),(965,196,166,162,248),
                (1159,216,188,142,250),(1204,221,213,137,244),(1225,231,220,135,239)]
    last=None
    for x,v,v0,w,w0 in stations:
        row = [(x,-252,v),(x,-w0,v-4),(x,-w,v0),(x,w,v0),(x,w0,v-4),(x,252,v)]
        if last:
            m.strip(last,row,'roof',1)
        last=row
    m.strip(last,[(x,y,317) for x,y,v in last],'front')
    for s in (-1,1):
        m.box((959,s*142,170),(24,11,7),4,'roof')
        m.pad([(1226,y*s,z) for y,z in [(135,223),(211,223),(219,238),(219,286),(194,309),(135,309)]],
              'front',4,6)
        m.pad([(1232,s*177+26*cos(j*tau/32),266+26*sin(j*tau/32)) for j in range(32)],'front',8,5,6)
    m.pad([(1225,-137,216),(1225,137,216),(1225,137,321),(1225,-137,321)],'front',4,9)
    for v in (236,253,271,289,307):
        m.box((1237,0,v),(9,243,6),4,'front')
    m.box((1238,0,265),(7,4,80),6)
    bumper = [(-264,333),(-246,322),(246,322),(264,333),(264,364),(146,398),(-146,398),(-264,364)]
    m.pad([(1199,t,v) for t,v in bumper],'front',4,46,7)
    for s in (-1,1):
        m.tube((1249,s*122,362),(1249,s*122,393),5,7)
        m.tube((1249,s*145,362),(1249,s*145,393),5,7)
        m.tube((1249,s*122,393),(1249,s*145,393),5,7)
    m.strip(cross(105,34),cross(71,77),'rear')
    m.strip(cross(71,77),cross(71,187),'rear')
    m.strip(cross(71,187),cross(71,344),'rear')
    m.pad([(96,y,v) for y,v in [(-253,349),(253,349),(253,388),(234,405),(-234,405),(-253,388)]],'rear',4,48,7)
    m.pad([(71,y,v) for y,v in [(-143,79),(143,79),(143,341),(-143,341)]],'rear',0,5,7)
    # The source rear view includes the spare. Cover that footprint with
    # a clean patch of paint behind the physical carrier.
    m.poly([(64,-133,69),(64,133,69),(64,133,322),(64,-133,322)],
           uv=[(170,82),(330,82),(330,185),(170,185)])
    m.poly([(86,-119,53),(86,119,53),(65,119,79),(65,-119,79)],
           uv=[(170,82),(330,82),(330,108),(170,108)])
    for s in (-1,1):
        m.pad([(70,s*y,v) for y,v in [(198,235),(233,235),(233,288),(198,288)]],'rear',8,6)
    for v in (98,206,311):
        m.box((64,146,v),(14,40,21),4,'rear')


def wheel(m,axle,s,spare=False):
    # Revolve the tyre and rim through a measured section and UV the radial
    # side from the matching wheel. Opposing rows of raised tread blocks
    # stop on a fixed envelope so the axle height never depends on rotation.
    def xyz(theta,r,y):
        p,q = r*cos(theta),r*sin(theta)
        return ((64-y*.72,p,185+q) if spare else (axle+p,s*(191+y),434+q))
    def paint(theta,r):
        return (1078+r*cos(theta)*.95,434+r*sin(theta)*.95)
    def patch(points,material):
        m.poly([xyz(*p) for p in points],material=material,uv=[paint(p[0],p[1]) for p in points])
    section = [(0,7),(66,7),(100,6),(116,9),(123,18),(124,30),(124,72),
               (122,86),(114,95),(98,101),(82,100),(72,96),(69,100),(64,101),
               (62,94),(58,85),(51,83),(42,88),(32,88),(28,102),(23,103),(21,108),(0,108)]
    count = 72
    for j in range(count):
        a,b = j*tau/count,(j+1)*tau/count
        for ix,((r1,y1),(r2,y2)) in enumerate(zip(section,section[1:])):
            pts = [(a,r1,y1),(a,r2,y2),(b,r2,y2),(b,r1,y1)]
            if not r1:
                pts.pop()
            if not r2:
                pts.pop(2)
            patch(pts,5 if ix<3 else 3 if ix<11 else 4)
    for j in range(34):
        for k in range(4):
            t = tau*(j+(k%2)*.39)/34
            c = 16+18*k
            corners = [(t-.07,c),(t+.048,c),(t+.086,c+16),(t-.035,c+16)]
            upper = [(a,128,y) for a,y in corners]
            base = [(a,119,y) for a,y in corners]
            # A repeating sample from the spare's tread avoids dragging
            # a radial sidewall line across the width of the tyre.
            m.poly([xyz(*p) for p in upper],material=3,
                   uv=[(13+k*10,147),(13+k*10,163),(25+k*10,163),(25+k*10,147)])
            for ix in range(4):
                patch([upper[ix-1],upper[ix],base[ix],base[ix-1]],3)
    for j in range(10):
        a = j*tau/10
        m.tube(xyz(a,38,88),xyz(a,38,96),3.6,7,6)
    for j in range(16):
        a = j*tau/16
        m.tube(xyz(a,66,99),xyz(a,66,103),1.6,7,6)


def build(team):
    mats = materials(team)
    shell = Panel(team,mats)
    coach(shell)
    wheel(shell,0,0,True)
    body = shell.finish('Chassis')
    axles = []
    for x in AXLES:
        rim = Panel(team,mats)
        for s in (-1,1):
            wheel(rim,x,s)
        rim.tube((x,217,434),(x,-217,434),19,5)
        ob = rim.finish('Front' if x>680 else 'Rear')
        pivot = (x-680)*K
        ob.data.transform(Matrix.Translation((-pivot,0,0)))
        ob.location.x = pivot
        axles.append((ob,pivot))
    return body,axles


def trial(team,test):
    scene = start(1280 if test else 2048,760 if test else 1220,4 if test else 12)
    roadside(scene,True)
    for obj in bpy.context.scene.objects:
        if obj.type=='LIGHT' and obj.data.type=='AREA':
            obj.hide_render=True
    body,wheels = build(team)
    cam=aim((5.6,-8.3,2.14),(0,0,1.06),61)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 9.2
    cam.data.dof.aperture_fstop = 12
    view(scene,team+('-truck-test' if test else '-truck'),not test)


if __name__=='__main__':
    for team in ['adc','edp']:
        if '--team' in sys.argv and team!=sys.argv[sys.argv.index('--team')+1]:
            continue
        trial(team,'--test' in sys.argv)
