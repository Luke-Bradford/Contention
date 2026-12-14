"""Photographic livery and geometry share the same three orthographic elevations."""
from math import cos,sin,tau,pi
from mathutils import Vector
import bpy,bmesh
from patrol_render import surface,texture
from yard_data import OUT
from pool_mesh import multiply
from yard_parts import figure

K=.00661
R=105*K
AXLES=(191,414,1024)
W=1254


def world(x,y,z):
    return ((x-625)*K,y*K,(537-z)*K)


def mats():
    result=[]
    for i,(name,rough,metal,strength) in enumerate([
            ('Dust over paint',.657,.157,.0034),('Rubber',.771,.001,.007),
            ('Oil darkened steel',.473,.37,.004),('Tensioned canvas',.893,0,.024),
            ('Laminated glazing',.174,.235,0),('Underside',.789,.264,.009)]):
        m,t,b=surface('Hauler | '+name,rough=rough)
        tex=texture(t,OUT/'haul.png')
        factor=[.862,.697,.716,.831,.873,.284][i]
        t.links.new(multiply(t,tex.outputs[0],(factor,)*3),b.inputs[0])
        b.inputs['Metallic'].default_value=metal
        if strength:
            bump=t.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value=.597
            bump.inputs['Distance'].default_value=strength
            t.links.new(tex.outputs[0],bump.inputs['Height'])
            t.links.new(bump.outputs[0],b.inputs['Normal'])
        if i==4:
            b.inputs['Coat Weight'].default_value=.32
            pane=t.nodes.new('ShaderNodeBsdfTransparent')
            pane.inputs[0].default_value=(.793,.853,.842,1)
            mix=t.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value=.578
            output=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
            t.links.new(b.outputs[0],mix.inputs[1])
            t.links.new(pane.outputs[0],mix.inputs[2])
            t.links.new(mix.outputs[0],output.inputs[0])
        result.append(m)
    return result


def uv(p,mode):
    x,y,z=p
    if mode=='side':return x,z
    if mode=='front':
        # Fit the windscreen sill, lamps and bumper to corresponding mesh seams.
        if z<=174:v=625+(z-46)*1.209
        elif z<=251:v=780+(z-174)*1.818
        elif z<=318:v=920+(z-251)*.851
        else:v=977+(z-318)*2.54
        return 326+y*1.241,v
    if mode=='rear':return 942-y*1.291,585+(z-26)*1.269
    if mode=='hood':return 325+y*1.247,780+(x-1178)*.923
    if mode=='bonnet':return 1059+y*.399,232-(x-864)*.057
    if mode=='deck':return 32+x*.766,244+(y+185)*.031
    if mode=='wing':return 673+(x%75)*1.46,338+(abs(y)-103)*.778
    if mode=='tarp':return 86+(x%219),62+(y+216)*.214
    raise ValueError(mode)


class Body:
    def __init__(self,materials):
        self.mat=materials
        self.p=[]
        self.f=[]
        self.uv=[]
        self.i=[]

    def poly(self,pts,mode='side',kind=0,coords=None):
        self.f.append(list(range(len(self.p),len(self.p)+len(pts))))
        self.p.extend([world(*p) for p in pts])
        self.i.append(kind)
        if coords is None:
            if mode=='metal' or mode=='paint':
                x,y=(710,382) if mode=='metal' else (1011,194)
                coords=[(x+14*cos(tau*i/len(pts)),y+14*sin(tau*i/len(pts))) for i in range(len(pts))]
            else:coords=[uv(p,mode) for p in pts]
        self.uv.extend([(x/W,1-y/W) for x,y in coords])

    def box(self,p,d,kind=2,side='metal',front='metal',top='metal'):
        def pt(i,j,k):return tuple(u+.5*v*s for u,v,s in zip(p,d,(i,j,k)))
        for s in (-1,1):
            loop=[(-1,-1),(1,-1),(1,1),(-1,1)]
            self.poly([pt(s,-s*a,b) for a,b in loop],front,kind)
            self.poly([pt(s*a,s,b) for a,b in loop],side,kind)
            self.poly([pt(-s*a,b,s) for a,b in loop],top,kind)

    def tube(self,a,b,r,kind=2,mode='metal',n=10):
        a,b=Vector(a),Vector(b)
        axis=(b-a).normalized()
        u=axis.orthogonal().normalized()
        v=axis.cross(u)
        rad=[r*(cos(tau*i/n)*u+sin(tau*i/n)*v) for i in range(n)]
        for j,e in enumerate(rad):
            d=rad[j-1]
            self.poly([a+d,b+d,b+e,a+e],mode,kind)
        self.poly([a+d for d in rad],mode,kind)
        self.poly([b+d for d in reversed(rad)],mode,kind)

    def pipe(self,pts,r,kind=2,mode='metal'):
        for a,b in zip(pts,pts[1:]):self.tube(a,b,r,kind,mode)

    def finish(self,label,bevel=.003):
        mesh=bpy.data.meshes.new(label)
        mesh.from_pydata(self.p,[],self.f)
        for mat in self.mat:mesh.materials.append(mat)
        for f,i in zip(mesh.polygons,self.i):f.material_index=i
        layer=mesh.uv_layers.new()
        for loop,val in zip(layer.data,self.uv):loop.uv=val
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00006)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        ob=bpy.data.objects.new(label,mesh)
        bpy.context.scene.collection.objects.link(ob)
        if bevel:
            mod=ob.modifiers.new('Radiused seams','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.angle_limit=.785
            mod.harden_normals=True
        return ob


def tyre(m,x,s,spare=False):
    def pt(a,r,w):
        if spare:return (793+w*.92,-r*cos(a),183+r*sin(a))
        return (x+r*cos(a),s*(149+w),432+r*sin(a))
    def tc(a,r,w):return (414+r*.978*cos(a),432+r*.978*sin(a))
    def strip(corners,k):
        m.poly([pt(*p) for p in corners],kind=k,coords=[tc(*p) for p in corners])
    profile=[(0,-39),(59,-39),(87,-39),(97,-31),(101,-25),(101,25),(99,32),(88,39),(76,41),
             (58,39),(54,39),(51,41),(48,41),(47,35),(44,29),(38,25),(32,27),(23,27),(20,38),(18,39),(17,44),(0,44)]
    for i in range(80):
        a,b=tau*i/80,tau*(i+1)/80
        for j,((r,u),(q,v)) in enumerate(zip(profile,profile[1:])):
            corners=[(a,r,u),(a,q,v),(b,q,v),(b,r,u)]
            if r==0:corners.pop()
            if q==0:corners.pop(2)
            strip(corners,1 if j<10 else 2)
    for i in range(40):
        for j in range(3):
            a=tau*(i+.276*(j%2))/40
            w=-30+j*20
            angle=.057 if j!=1 else -.05
            corners=[(a-.058,w),(a+.057,w),(a+.057+angle,w+17),(a-.058+angle,w+17)]
            def patch(pts):
                m.poly([pt(*p) for p in pts],kind=1,coords=[(60,1089),(89,1096),(87,1124),(61,1116)])
            top=[(t,105,h) for t,h in corners]
            bot=[(t,98,h) for t,h in corners]
            patch(top)
            for u in range(4):patch([bot[u-1],bot[u],top[u],top[u-1]])
    for i in range(10):
        a=tau*i/10
        m.tube(pt(a,29,24),pt(a,29,32),3.2,2,'metal',6)


def axles(team,positions,centre,r):
    # Reuse the mud and sidewall atlas, keeping the fleet's own track and radius.
    m=Body(mats())
    for side in (-1,1):tyre(m,625,side)
    ob=m.finish('Axle 1',.00126)
    for v in ob.data.vertices:
        s=1 if v.co.y>0 else -1
        v.co=Vector((v.co.x,v.co.y-s*149*K,v.co.z-R))*(r/R)
        v.co.y+=centre*s
    for i,x in enumerate(positions):
        wheel=ob
        if i:
            wheel=ob.copy()
            wheel.name='Axle '+str(i+1)
            bpy.context.scene.collection.objects.link(wheel)
        wheel.location=(x,0,r)


def cab(m):
    # Sloping A pillar, narrowing roof, separate metal window reveals and glass.
    def depth(z):return min(189,165+.189*(z-47))
    for s in (-1,1):
        def plate(outline,d=0,kind=0):
            m.poly([(x,s*(depth(z)+d),z) for x,z in outline][::s],'side',kind)
        plate([(866,106),(902,49),(1058,49),(1092,78),(973,78),(973,231),(1017,270),(872,270)])
        plate([(1092,78),(1112,87),(1179,175),(1216,211),(1206,262),(1155,284),
               (1106,284),(1081,266),(1151,266),(1160,171)])
        outer=[(976,81),(1090,82),(1158,168),(1151,267),(1014,267),(976,228)]
        inside=[(1018,94),(1092,94),(1137,146),(1136,173),(1055,166),(1018,141)]
        for i in range(6):
            plate([outer[i-1],outer[i],inside[i],inside[i-1]],3)
            for loop,delta in ((outer,0),(inside,-3)):
                m.poly([(x,s*(depth(z)+d),z) for (x,z),d in [(loop[i-1],3),(loop[i],3),(loop[i],delta),(loop[i-1],delta)]],'metal',2)
        plate(inside,-3,4)
        for loop,r in ((outer,1.15),(inside,2.37)):
            m.pipe([(x,s*(depth(z)+3),z) for x,z in loop+[loop[0]]],r,2,'metal')
        m.box((1004,s*195,174),(19,9,6),2,'side')
        for z in (113,237):
            m.tube((977,s*(depth(z)+3),z-9),(977,s*(depth(z)+3),z+8),3,2)
        m.box((902,s*166,216),(87,71,125),0,'side','paint','paint')
        m.box((913,s*204,232),(63,7,92),2,'side')
        for i in range(16):
            m.box((914,s*209,192+i*5.42),(58,3,1.6),2,'side')
        m.tube((894,s*169,151),(894,s*169,58),18,2,'side',24)
        m.box((893,s*169,64),(51,49,37),2,'side')
        # Separate mirror, windshield supports and access steps.
        m.pipe([(1109,s*171,78),(1126,s*223,83),(1149,s*223,109),(1154,s*223,182),(1161,s*186,206)],2)
        m.box((1149,s*219,149),(27,33,73),1,'metal','front')
        m.box((1135,s*219,149),(3,28,64),4,'metal','metal')
        m.box((1127,s*184,279),(66,22,16),0,'side')
        for x in (852,894):m.tube((x,s*185,303),(x,s*185,428),2.64,2)
        for z in (342,386,427):m.box((873,s*171,z),(49,42,4),2,'side')
        m.pipe([(902,s*181,347),(902,s*181,469)],2.28,2)
        # Independently posed seated driver and passenger behind single-surface glazing.
        figure('adc',1 if s<0 else 2,world(1006,85*s,385),0,None,False,-17 if s<0 else 0)
        m.box((975,s*87,188),(22,76,129),5)
        m.box((1012,s*87,242),(74,75,13),5)
        u,v=sorted((s*6,s*159))
        def pane(x0,x1,z0,z1,y1,y2):
            return [(x0,y1,z0),(x0,y2,z0),(x1,y2,z1),(x1,y1,z1)]
        pts=pane(1112,1182,79,174,u,v)
        m.poly(pts,'front',4,[(326+1.245*y,668+(z-79)*1.073) for x,y,z in pts])
        m.pipe(pts+[pts[0]],4,0,'paint')
        # Close the transition between door frame and windscreen.
        m.poly([(1112,s*depth(87),87),(1179,s*depth(175),175),
                (1182,s*159,174),(1112,s*159,79)],'paint')
        m.poly([(1179,s*depth(175),175),(1216,s*189,211),
                (1221,s*176,207),(1181,s*172,174)],'paint')
        m.pipe([(1111,s*161,78),(1186,s*165,176)],7,0,'front')
        m.pipe([(1189,s*109,177),(1174,s*61,147),(1170,s*24,139)],1.7,2)
        m.box((1199,s*148,243),(44,72,82),0,'side','front','hood')
        m.tube((1211,s*131,251),(1227,s*131,251),16,2,'front',24)
        m.pipe([(1191,s*183,319),(1236,s*183,313),(1236,s*183,229),(1236,s*177,220),(1236,s*85,220),(1236,s*76,229),(1236,s*76,319)],4.6,2)
        for z in (227,247,268,289):m.tube((1238,s*186,z),(1238,s*76,z),1.61,2)
        m.pipe([(1170,s*147,317),(1170,s*147,382),(1205,s*147,382),(1205,s*147,317)],3.2)
    m.box((1106,0,75),(12,331,12),0,'paint','paint','paint')
    m.box((1108,0,284),(102,352,24),5)
    m.box((1195,0,289),(49,367,19),2,'metal','front')
    m.box((902,0,167),(56,317,186),5)
    m.box((1035,0,274),(226,353,18),5)
    m.box((1132,0,208),(89,349,61),5)
    for x1,x2,w1,w2,z1,z2 in [(872,932,141,167,68,46),(932,1042,167,157,46,46),
                               (1042,1112,157,156,46,77),(1181,1221,172,176,174,207)]:
        m.poly([(x1,-w1,z1),(x2,-w2,z2),(x2,w2,z2),(x1,w1,z1)],'bonnet' if x1<1170 else 'hood')
        for s in (-1,1):
            m.poly([(x1,s*w1,z1),(x2,s*w2,z2),(x2,s*depth(z2+14),z2+14),(x1,s*depth(z1+14),z1+14)],'side')
    # Raised pressed panels, rain channels and inspection lid.
    for y in (-134,-112,-90,90,112,134):
        m.pipe([(896,y,57),(931,y,44),(1042,y,44),(1071,y,58)],2.8,2)
    m.box((985,0,44),(105,145,6),2,'metal','paint','bonnet')
    m.box((985,0,39),(98,138,5),0,'metal','paint','bonnet')
    for y in (-53,53):
        m.tube((933,y-10,38),(933,y+10,38),3.4,2)
        m.pipe([(1012,y-9,37),(1012,y-9,32),(1012,y+9,32),(1012,y+9,37)],1.59)
    m.box((1103,0,72),(16,322,18),0,'side','front','bonnet')
    m.box((1207,0,249),(27,222,88),0,'metal','front','paint')
    for i in range(16):m.box((1221,0,216+4.8*i),(4,121,1.8),2,'metal','front')
    m.box((1192,0,323),(75,185,57),0,'side','front','paint')
    m.box((1203,0,307),(66,376,22),0,'metal','front','paint')
    m.tube((1114,0,79),(1186,0,175),5.1,0,'front')
    m.box((1091,-88,205),(28,86,38),5)
    m.pipe([(1073+10*sin(i*tau/24),-88+29*cos(i*tau/24),172+24*sin(i*tau/24)) for i in range(25)],2.24)


def chassis(m):
    for x in AXLES:
        m.tube((x,-149,432),(x,149,432),12,2,'metal',18)
        m.tube((x,-19,432),(x,19,432),31,2,'metal',18)
        for s in (-1,1):
            m.box((x,s*94,392),(98,35,49),5)
            for j in range(4):
                m.box((x,s*83,379+j*6),(147-j*15,14,4),2)
    for s in (-1,1):
        m.box((617,s*71,333),(1168,26,76),5)
        m.box((747,s*142,374),(151,81,91),2,'side')
        for x in (693,793):m.box((x,s*143,375),(6,84,95),2,'side')
        m.tube((592,s*133,371),(654,s*133,371),27,2,'side',24)
        m.box((559,s*137,352),(35,71,68),2,'side')
        m.box((66,s*146,380),(8,77,119),1,'metal','rear')
        m.box((899,s*146,406),(5,79,131),1)
        for pts in [[(71,374),(132,288),(155,283),(460,283),(481,289),(535,363)],
                    [(902,353),(953,280),(967,277),(1083,278),(1097,284),(1147,372)]]:
            for (a,h),(b,k) in zip(pts,pts[1:]):
                m.poly([(a,103*s,h),(b,103*s,k),(b,199*s,k),(a,199*s,h)],'wing',2)
                m.poly([(a,199*s,h-3),(b,199*s,k-3),(b,199*s,k+7),(a,199*s,h+7)],'side',0)
            m.pipe([(a,s*199,h+2) for a,h in pts],2.86,2,'side')
        m.box((42,s*137,319),(38,74,47),0,'side','rear')
        m.box((18,s*139,327),(13,56,21),2,'metal','rear')
        for x in (92,545,688):
            m.pipe([(x-8,s*184,289),(x-8,s*184,308),(x,s*184,316),(x+8,s*184,308),(x+8,s*184,289)],3)
        m.box((378,s*189,247),(719,9,76),0,'side')
        for x in (34,368,385,721):
            m.box((x,s*195,253),(13,7,69),0,'side')
        for z in (218,239,274):m.box((376,s*194,z),(678,4,3),0,'side')
    for i in range(17):
        m.box((378,(i-8)*21,271),(687,20,5),2,'metal','metal','deck')
    for x in (44,711):
        m.box((x,0,267),(13,358,5),2)
    m.box((377,0,281),(713,366,17),2,'side','rear','paint')
    m.box((22,0,244),(14,374,79),0,'side','rear','paint')
    m.box((730,0,219),(12,349,132),0,'side','rear')
    m.box((794,0,286),(95,258,22),2)
    tyre(m,0,0,True)
    for s in (-1,1):m.tube((791,s*62,191),(791,s*62,283),3,2)


def cover(m):
    # Each bow is a round-shouldered cross section, with a continuous tensioned skin.
    def ring(u,t):
        x=21+715*u
        sag=sin(pi*t)
        top=34+7*sag+2*cos(tau*u)
        outline=[(0,top),(65,top+2),(123,top+4),(147,top+8),(161,top+15),
                 (172,top+26),(178,top+39),(183,top+72),(187,154),(191,181),(192,206)]
        def p(y,z):
            i=abs(y)/192
            a=sin((u*13+i)*tau)
            return ((378+(x-378)*(.967+.033*(z-34)/172)),y*(1-.039*sag)+i*a*1.64,z+i*a*1.91)
        return [p(-y,z) for y,z in outline[1:][::-1]]+[p(y,z) for y,z in outline]
    for j in range(4):
        for i in range(28):
            t=i/28
            a=ring((j+t)/4,t)
            b=ring((j+t+1/28)/4,t+1/28)
            for k in range(len(a)-1):
                pts=[a[k],b[k],b[k+1],a[k+1]]
                coords=[(x,max(51,z)) if 5<=k<15 else (x,max(z,47)) for x,y,z in pts]
                if 5<=k<15:
                    # Use the larger rear fabric sample across the crown.
                    coords=[(740+(x-21)*.57,631+(y+172)*.474) for x,y,z in pts]
                m.poly(pts,kind=3,coords=coords)
        for t in ((0,1) if j==3 else (0,)):
            pts=ring((j+t)/4,t)
            m.pipe(pts,1.676,3,'tarp')
    for s in (-1,1):
        for x in (68,171,231,333,404,502,571,678):
            m.box((x,s*194,209),(6,6,36),0,'side')
            m.box((x,s*199,226),(9,5,8),2,'side')
        m.pipe([(23,190*s,204),(734,190*s,204)],1.471,3,'side')
    for t in (0,1):
        end=ring(t,t)
        m.poly(end,'rear',3)
        for y in (-192,-106,-16,74,165):
            x=17+718*t
            m.box((x,y,214),(4,8,32),2,'metal','rear')


def hauler():
    materials=mats()
    m=Body(materials)
    cab(m)
    chassis(m)
    m.finish('Hauler | Formed cab and ladder frame')
    for j,x in enumerate(AXLES):
        m=Body(materials)
        for s in (-1,1):tyre(m,x,s)
        ob=m.finish('Axle '+str(j+1),.00126)
        origin=Vector(world(x,0,432))
        for v in ob.data.vertices:v.co-=origin
        ob.location=origin
    m=Body(materials)
    cover(m)
    tilt=m.finish('Cargo cover',0)
    return {tilt:'load'}
