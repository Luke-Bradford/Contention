"""Private Blender crew and vehicle dressing. Project-owned atlas and meshes only."""
from pathlib import Path
from math import pi,tau,cos,sin,radians,sqrt
import sys
import bpy,bmesh
import numpy as np
from mathutils import Vector,Matrix,Euler
sys.path.insert(0,str(Path(__file__).resolve().parent))
from column_cast import OUT as COLUMN,attach
from patrol_render import surface,texture,normal,aim,start,light
from patrol_road import roadside

ROOT=COLUMN.parent/'Depot'
ROOT.mkdir(exist_ok=True)
ARMY=Path('D:/Contention/work/assets-r13-army')
RUBBER,STEEL,FABRIC,DARK=6,7,9,14


def scene(width,height,samples,fleet=False):
    sc=start(width,height,samples)
    device=bpy.context.preferences.addons['cycles'].preferences
    device.compute_device_type='OPTIX'
    device.refresh_devices()
    if any(d.use and d.type=='OPTIX' for d in device.devices):
        sc.cycles.device='GPU'
    roadside(sc,fleet)
    sc.view_settings.exposure=.2
    return sc


def photograph(sc,key,save=False):
    sc.render.filepath=str(ROOT/(key+'.png'))
    if save:
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/(key+'.blend')),relative_remap=False)
    bpy.ops.render.render(write_still=True)


def paint(team):
    key=team.upper()+' | Depot paint'
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    mat,tree,shader=surface(key)
    root=ARMY/'textures'/team
    tree.links.new(texture(tree,root/'basecolor.png').outputs[0],shader.inputs[0])
    split=tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(texture(tree,root/'orm.png',True).outputs[0],split.inputs[0])
    for i,k in ((1,'Roughness'),(2,'Metallic')):
        tree.links.new(split.outputs[i],shader.inputs[k])
    normal(tree,shader,root/'normal.png',.25)
    return mat


class Parts:
    """Assemble separate solids, retaining hard corners and shared atlas UVs."""
    def __init__(self,team):
        self.team=team
        self.v,self.f,self.uv,self.smooth=[],[],[],[]
        self.id=11 if team=='adc' else 12
        self.shift=Vector((0,0,0))

    def stack(self,rings,tiles=0,closed=True,caps=True,smooth=False):
        n=len(rings[0])
        offset=len(self.v)
        self.v.extend(tuple(Vector(p)+self.shift) for ring in rings for p in ring)
        def poly(face,uv,slot,soft):
            self.f.append(tuple(i+offset for i in face))
            self.uv.extend(((slot%4+.046+.908*u)/4,1-(slot//4+.046+.908*v)/4) for u,v in uv)
            self.smooth.append(soft)
        for j in range(len(rings)-1):
            for i in range(n if closed else n-1):
                k=(i+1)%n
                a=j*n
                if smooth:
                    u,v=i/n,(i+1)/n
                else:
                    u,v=.1,.89
                b,c=j/(len(rings)-1),(j+1)/(len(rings)-1)
                poly((a+i,a+k,a+k+n,a+i+n),[(u,b),(v,b),(v,c),(u,c)],
                     tiles if isinstance(tiles,int) else tiles[j],smooth)
        if caps:
            for j,rev in ((0,True),(len(rings)-1,False)):
                order=list(range(n))[::-1] if rev else list(range(n))
                poly([i+j*n for i in order],[(.5+.46*cos(tau*i/n),.5+.46*sin(tau*i/n)) for i in order],
                     tiles if isinstance(tiles,int) else tiles[-1 if j else 0],False)

    def box(self,pos,dims,slot=0,rot=(0,0,0)):
        r=Euler(tuple(map(radians,rot))).to_matrix()
        a,b,c=(d/2 for d in dims)
        self.stack([[Vector(pos)+r@Vector((x*a,y*b,z)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))] for z in (-c,c)],slot)

    def tube(self,start,end,r,slot=0,n=12):
        axis=(Vector(end)-Vector(start)).normalized()
        x=axis.orthogonal().normalized()
        y=axis.cross(x)
        self.stack([[Vector(p)+(x*cos(tau*j/n)+y*sin(tau*j/n))*r for j in range(n)]
                    for p in (start,end)],slot,smooth=n>8)

    def finish(self,label,bevel=0):
        mesh=bpy.data.meshes.new(label)
        mesh.from_pydata(self.v,[],self.f)
        mesh.update()
        layer=mesh.uv_layers.new(name='Surface')
        layer.data.foreach_set('uv',np.asarray(self.uv,'f').ravel())
        mesh.polygons.foreach_set('use_smooth',np.asarray(self.smooth,bool))
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(paint(self.team))
        ob=bpy.data.objects.new(label,mesh)
        bpy.context.collection.objects.link(ob)
        if bevel:
            mod=ob.modifiers.new('Rolled edges','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.angle_limit=.59
            mod.harden_normals=True
            mod.use_clamp_overlap=False
        return ob


def brow(t,team,i):
    # Raised ears, a low nape and an extended front peak, in head-local metres.
    c=cos(t)
    cut=.026 if team=='adc' else .014
    dip=max(0,-c)**.84
    front=(1.743,1.731,1.732)[i] if team=='adc' else (1.727,1.713,1.723)[i]
    return front-.023*(1-c*c)-.054*dip+cut*max(0,1-abs(c+.11)*2.85)**.8


def shape_face(mesh,team,i):
    """Refit the baked head in local millimetres, including split UV vertices."""
    from patrol_pose import vectors,ramp
    points=vectors(mesh).astype(float)*1000
    x,depth,z=points.T
    a=np.abs(x)
    front=-depth
    adc=team=='adc'
    # Face coordinates relative to the source eye line. The profile needs
    # separate planes for the jaw, cheek and ear even under a fabric mask.
    h=z-((1700,1696,1693) if adc else (1688,1678,1686))[i]
    def oval(u,v,w,b):
        return np.exp(-((a-u)/w)**2-((h-v)/b)**2)
    under=ramp(h,42,14)*ramp(h,-155,-106)
    arch=oval(35,-24,23,17)
    jaw=oval(43,-73,36,27)
    core=112+(0 if adc else 4)+np.interp(h,[-155,-124,-105,-91,-70,-55,-30,0,20,50],
                                         [-37,-20,-5,2,2,0,-1,-3,4,4])
    plane=core-.0055*a*a-.00000051*a**4
    plane+=6*arch-4*oval(32,0,21,11)+6*oval(32,14,26,9)-5*jaw
    if i==0:
        plane+=14*oval(0,-22,11,28)+14*oval(0,-39,15,10)+9*oval(14,-43,7,6)
        plane+=9*oval(0,-61,24,5)+8*oval(0,-70,19,5)+8*oval(0,-92,23,10)
    else:
        plane+=12*oval(0,-25,17,30)+8*oval(0,-39,22,18)+10*oval(0,-66,35,39)
        if i==2:
            lens=144-.004*a*a-8*oval(0,-23,16,10)
            f=ramp(h,-33,-17)*ramp(a,105,69)
            plane=plane*(1-f)+lens*f
    # The old envelope copied headset width down the whole cheek.
    # Draw the ear region back, preserving the cheek and central features.
    weight=under*ramp(a,93,62)*ramp(front,22,93)
    front+=weight*(plane-front)*(.83 if i else .78)
    front-=under*ramp(a,64,93)*ramp(front,8,106)*21
    front-=ramp(front,39,95)*oval(0,-124,65,15)*(18 if i else 10)
    x*=1-.172*ramp(a,51,104)*ramp(h,-108,-44)*ramp(h,41,16)
    x*=1+.065*jaw
    depth[:]=-front
    z+=ramp(front,45,105)*ramp(h,-140,-106)*ramp(h,-35,-100)*(11 if i else 4)
    # Retain a rounded occiput under the rear rim.
    depth-=ramp(depth,36,95)*ramp(h,25,-27)*ramp(h,-115,-53)*14
    # Relax the cheek transitions across UV island boundaries.
    uniq,idx=np.unique(points,axis=0,return_inverse=True)
    idx=idx.ravel()
    ab=idx[np.asarray([e.vertices[:] for e in mesh.edges])]
    a,b=np.concatenate([ab,ab[:,::-1]]).T
    strength=.52*ramp(np.abs(uniq[:,0]),22,62)[:,None]
    degree=np.maximum(1,np.bincount(a,minlength=len(uniq)))[:,None]
    for _ in range(4):
        smooth=np.zeros_like(uniq)
        np.add.at(smooth,a,uniq[b])
        uniq+=strength*(smooth/degree-uniq)
    points=uniq[idx]
    mesh.vertices.foreach_set('co',(points*.001).astype('f').ravel())
    mesh.update()


def earcups(m,team,i):
    for side in (-1,1):
        offset=len(m.v)
        z0=(1.673 if team=='adc' else 1.659)+(.0,.002,.006)[i]
        def ring(x,scale):
            return [(side*x,-.009+.045*cos(t)*scale,z0+.054*sin(t)*scale+.006*cos(t))
                    for t in np.arange(24)*tau/24]
        m.stack([ring(.067,.87),ring(.086,1),ring(.092,.985),ring(.094,.91),
                 ring(.102,.88),ring(.109,.68),ring(.111,.52)],
                [RUBBER,DARK,RUBBER,0,0,2],smooth=True)
        for k in (-1,1):
            m.tube((side*.109,k*.027-.009,z0),(side*.117,k*.027-.009,z0),.006,STEEL)
            m.tube((side*.115,k*.027-.009,z0),(side*.118,k*.014-.009,z0+.044),.0024,DARK)
            m.tube((side*.118,k*.014-.009,z0+.044),(side*.117,-.009,z0+.064),.0024,DARK)
        m.box((side*.112,-.01,z0+.003),(.005,.028,.024),DARK)
        m.box((side*.115,-.01,z0+.003),(.002,.021,.010),7)
        for j in range(offset,len(m.v)):
            x,y,z=m.v[j]
            m.v[j]=(x*.956,y*.915-.011,z0+(z-z0)*.90+.004)


def goggles(m,team):
    # Wrap the goggle frame around the temple. Leave the raised nose bridge
    # clear of the cheek rather than imprinting a lens onto the cloth.
    z0=1.691 if team=='adc' else 1.683
    def ring(w,d):
        pts=[]
        for j in range(48):
            u=cos(j*tau/48)
            v=sin(j*tau/48)
            x=.087*w*np.sign(u)*abs(u)**.72
            z=z0+.034*w*np.sign(v)*abs(v)**.62
            if v<0:z+=.018*w*np.exp(-(x/(.018*w))**2)*abs(v)
            pts.append((x,-.149-d+6*x*x,z))
        return pts
    m.stack([ring(1,-.025),ring(1.04,0),ring(1,.006),ring(.93,.008),ring(.88,.004)],
            [RUBBER,DARK,0,RUBBER],caps=False,smooth=True)
    for side in (-1,1):
        m.box((side*.083,-.086,z0+.005),(.011,.066,.025),RUBBER,(0,0,side*4))
        m.box((side*.089,-.092,z0+.005),(.006,.011,.028),STEEL)
    glass=Parts(team)
    glass.stack([ring(.90,.004),ring(.78,.007),ring(.51,.010),ring(.18,.012),ring(.015,.013)],
                8,caps=True,smooth=True)
    # Omit the broad rear cap, which would cross the curved lens.
    del glass.f[-2],glass.smooth[-2],glass.uv[-96:-48]
    ob=glass.finish('Smoked visor')
    mat,tree,shader=surface('Graphite lens',(.014,.018,.021),.19)
    shader.inputs['Metallic'].default_value=.34
    ob.data.materials[0]=mat
    return ob


def helmet(fig,head,team,i):
    # Pull all of the old soft crown under the new rim, retaining the original
    # brow and cheek detail. Fit in rest space, then inherit the Head weights.
    mesh=head.data
    if '--original' not in sys.argv:
        shape_face(mesh,team,i)
    for v in mesh.vertices:
        x,y,z=v.co
        a=np.arctan2(x/.11,-(y+.024)/.139)
        low=brow(a,team,i)
        fade=min(1,max(0,(z-low+.012)/.023))
        if fade:
            v.co.x*=1-.32*fade
            v.co.y=(y+.024)*(1-.32*fade)-.024
            v.co.z=low+(z-low)*(.98-.52*fade)
    mesh.update()
    m=Parts(team)
    adc=team=='adc'
    top=(1.828 if adc else 1.821)+(.0,.002,-.002)[i]
    def point(t,ratio,z,flare=0):
        peak=max(0,cos(t))**6
        return ((.115*ratio+flare)*sin(t),-.021-(.135*ratio+flare+(.014 if adc else .012)*peak*ratio**6)*cos(t),z)
    def loop(scale,height,offset=0,flare=0):
        return [point(t,scale,(1-height)*brow(t,team,i)+height*top+offset,flare) for t in np.arange(72)*tau/72]
    # Dark undercut, crisp rubber lip and the turned upper edge, then a
    # hard-sided shell with a shallow crown, not a hemisphere.
    m.stack([loop(.72,0,.003),loop(1,0,-.002,.003),loop(1,0,.001,.005),
             loop(1,0,.008,.005),loop(1,0,.010,.002)],
            [RUBBER,RUBBER,DARK,RUBBER],smooth=True)
    m.stack([loop(s,h) for s,h in [(1.008,.055),(1,.19),(.978,.34),(.938,.51),
           (.868,.66),(.735,.81),(.56,.915),(.35,.974),(.155,.998),(.06,1)]],(1,0,2)[i],smooth=True)
    # Contoured side panels. Each side returns behind the ear.
    z0=brow(0,team,i)
    for side in (-1,1):
        def sidep(deg,z,out):
            a=side*radians(deg)
            return point(a,1,brow(a,team,i)+z,out)
        def arc(lo,hi,z,d,slot,radius=.007):
            ts=np.linspace(lo,hi,max(3,round((hi-lo)/4)))
            m.stack([[sidep(a,h,r) for h,r in ((z,-.005),(z,radius),(z+d,radius),(z+d,-.005))]
                     for a in ts],slot)
        arc(45,138,.011,.018,0)
        arc(60,117,.014,.010,DARK,.008)
        for a in range(62,117,9):
            arc(a,a+3,.013,.012,STEEL,.010)
        for a in (49,124,134):
            m.tube(sidep(a,.02,.006),sidep(a,.02,.010),.0052,STEEL,8)
            m.tube(sidep(a,.02,.010),sidep(a,.02,.0107),.0021,RUBBER,6)
        # Curved, painted ID panel sits on the shell above the ear rail.
        def patch(a,b,low,high,slot,out):
            angles=np.linspace(a,b,32)
            def mark(a,h):
                t=radians(a)*side
                return point(t,np.interp(h,[.19,.34,.51,.66,.81,.915,.974,1],
                              [1,.978,.938,.868,.735,.56,.35,.08]),
                             (1-h)*brow(t,team,i)+h*top,out)
            m.stack([[mark(a,h) for a in angles] for h in np.linspace(low,high,9)],slot,False,False,True)
        if adc:
            patch(66,120,.355,.67,DARK,.002)
            patch(67,119,.37,.655,FABRIC,.003)
            patch(76,95,.385,.645,m.id,.004)
        else:
            patch(32 if i==2 else 63,146 if i==1 else 123,.36,.48 if i else .52,m.id,.001)
        patch(140,175,.27,.60,DARK,.001)
        if i!=1:
            patch(60,125,.71,.885,9 if adc else 2,.001)
        if i==1:
            # Two narrow black edge strips bracketing the worn crown pad.
            patch(38,48,.30,.895,14,.002)
            patch(40,46,.31,.89,9,.003)
        if i==2:
            m.box((side*.110,-.012,z0+.025),(.021,.072,.023),DARK,(0,side*-14,0))
            m.tube((side*.116,-.055,z0+.026),(side*.116,.023,z0+.026),.012,STEEL)
            m.tube((side*.116,-.059,z0+.026),(side*.116,-.054,z0+.026),.0135,RUBBER)
            m.tube((side*.116,-.060,z0+.026),(side*.116,-.059,z0+.026),.009,8)
    # Recessed, bevelled brow fitting with an exposed gasket and fasteners.
    y0=-.168 if adc else -.166
    if i!=1 or adc:
        def plate(w,h,offset,mat):
            m.stack([[(x*w,y0+z*h*.55+dy,z0+.033+z*h)
                       for x,z in [(-.87,-1),(.87,-1),(1,-.72),(.65,.91),(.52,1),(-.52,1),(-.65,.91),(-1,-.72)]]
                     for dy in (offset+.011,offset)],mat)
        plate(.033,.026,-.002,RUBBER)
        plate(.031,.025,-.005,7)
        plate(.019,.021,-.008,DARK)
        plate(.016,.016,-.009,RUBBER)
        m.box((0,y0-.007,z0+.048),(.036,.010,.005),STEEL,(-27,0,0))
        m.box((0,y0-.018,z0+.017),(.024,.008,.007),7,(-27,0,0))
        for side in (-1,1):
            m.tube((side*.022,y0-.008,z0+.022),(side*.022,y0-.014,z0+.022),.0031,STEEL,8)
            m.tube((side*.023,y0-.006,z0+.026),point(side*.785,1,brow(.785,team,i)+.023,.007),.0019,RUBBER)
    if '--original' not in sys.argv:
        earcups(m,team,i)
        if i==2:attach(goggles(m,team),fig,"Head")
    ob=m.finish(team.upper()+' | Rigid shell '+str(i),.00065)
    attach(ob,fig,'Head')
    return ob
