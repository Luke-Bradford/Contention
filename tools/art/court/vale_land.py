"""Brodek terrain tiles in Blender. Same crest profiles and ground coordinates as map.cpp."""
import math
import numpy as np
import bpy
from mathutils import Vector
from random import Random
from vale_plan import *
from brodek_ground import material,TILES,surface,source,texture
from brodek_views import preview
rng=Random(334)

def base_height(x,y,relief):
    z=np.zeros(np.shape(x),dtype=np.float32)
    for item in relief:
        w=item['half_width_m']
        for (a,b),(u,v) in pairs(item['crest']):
            dx,dy=u-a,v-b
            t=np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy),0,1)
            z=np.maximum(z,item['height_m']*(1-((x-a-t*dx)**2+(y-b-t*dy)**2)/w**2))
    return z

def paint(key,tint,shade,rows=False):
    m=material(key)
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    link=t.links.new
    new=t.nodes.new
    point=new('ShaderNodeNewGeometry').outputs['Position']
    def mix(a,b,weight,op='MULTIPLY'):
        r=new('ShaderNodeMixRGB')
        r.blend_type=op
        for i,v in enumerate((weight,a,b)):
            if isinstance(v,tuple):r.inputs[i].default_value=(*v,1)
            elif isinstance(v,(float,int)):r.inputs[i].default_value=v
            else:link(v,r.inputs[i])
        return r.outputs[0]
    def vary(vec,scale,lo,hi):
        noise=new('ShaderNodeTexNoise')
        link(vec,noise.inputs[0])
        noise.inputs['Scale'].default_value=scale
        noise.inputs['Detail'].default_value=7
        noise.inputs['Roughness'].default_value=.637
        ramp=new('ShaderNodeMapRange')
        link(noise.outputs[0],ramp.inputs[0])
        for i,v in enumerate((.275,.716,lo,hi),1):ramp.inputs[i].default_value=v
        return ramp.outputs[0]
    raw=p.inputs[0].links[0].from_socket
    fromuv=new('ShaderNodeUVMap')
    fromuv.uv_map='Parcel'
    uv=fromuv.outputs[0]
    base=mix(raw,tint,1.)
    base=mix(base,vary(point,.027,.38,1.49),.94)
    base=mix(base,vary(point,.37,.352,1.52),.815)
    if rows:
        axis=new('ShaderNodeVectorMath')
        axis.operation='MULTIPLY'
        link(uv,axis.inputs[0])
        axis.inputs[1].default_value=(.106,3.11,1.)
        base=mix(base,vary(axis.outputs[0],1.,.476,1.33),.762)
        split=new('ShaderNodeSeparateXYZ')
        link(uv,split.inputs[0])
        def calc(op,a,b):
            n=new('ShaderNodeMath')
            n.operation=op
            for i,v in enumerate((a,b)):
                if isinstance(v,(float,int)):n.inputs[i].default_value=v
                else:link(v,n.inputs[i])
            return n.outputs[0]
        y=calc('MULTIPLY',split.outputs[1],TILES[key][0])
        y=calc('ADD',y,vary(point,.019,-.27,.27))
        outer=calc('PINGPONG',y,8.5)
        tram=calc('ABSOLUTE',calc('SUBTRACT',outer,.921),0.)
        base=mix(base,(.18,.14,.103),calc('MULTIPLY',calc('LESS_THAN',tram,.181),.613))
    if key in ('garden','open','yard'):
        base=mix(base,vary(point,.122,.486,1.49),.69)
    p.inputs['Specular IOR Level'].default_value=.126
    sat=new('ShaderNodeHueSaturation')
    link(base,sat.inputs['Color'])
    sat.inputs['Saturation'].default_value=shade
    link(sat.outputs[0],p.inputs[0])
    for n in t.nodes:
        if n.type=='NORMAL_MAP':n.inputs[0].default_value=.43
    return m

def obj(name,v,f,materials,indices=None,uv=None):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(v,[],f)
    for m in materials:mesh.materials.append(m)
    if indices is not None:mesh.polygons.foreach_set('material_index',np.asarray(indices,dtype='i').reshape(-1))
    if uv is not None:
        layer=mesh.uv_layers.new(name='Parcel')
        layer.data.foreach_set('uv',np.asarray(uv,dtype='f').reshape(-1))
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob

def mask(poly,x,y):
    inside=np.zeros_like(x,dtype=bool)
    for (i,j),(k,l) in pairs(poly+[poly[0]]):
        if j!=l:inside^=((j>y)!=(l>y))&(x<i+(k-i)*(y-j)/(l-j))
    return inside

def earth(world,layout):
    global ground
    ground={
       'open':paint('open',(.84,.899,.775),.698),
       'meadow':paint('open',(.706,.803,.647),.81),
       'garden':paint('garden',(.726,.746,.687),.509),
       'yard':paint('yard',(.92,.872,.787),.84),
       'forest':paint('open',(.217,.214,.148),.49),
       'marsh':paint('open',(.489,.529,.433),.73),
       'water':surface('Pond',(.044,.081,.071),.206)[0],
       'ploughed':paint('ploughed',(.773,.723,.711),.75,True),
       'stubble':paint('stubble',(.871,.889,.767),.722,True),
       'wheat':paint('wheat',(.612,.972,.785),.822,True),
       'fallow':paint('fallow',(.771,.777,.676),.79,True),
       'road':preview('road'),'track':paint('track',(1.19,1.156,1.034),.68),
       'edge':paint('verge',(.812,.812,.716),.71),
       'bed':paint('ploughed',(.601,.579,.512),.84,True),
       'dirt':paint('yard',(.63,.61,.567),.792),
       'rut':paint('yard',(.44,.419,.376),.696),'shadow':surface('Earth under trees',(.047,.046,.021),.97)[0],
       'stripe':surface('Worn paint',(.47,.45,.39),.87)[0]}
    # Faded asphalt has broad repairs that read at game zoom.
    for key,a,b in [('road',(.038,.034,.031),(.161,.147,.129)),('stripe',(.087,.082,.072),(.476,.45,.37))]:
        tree=ground[key].node_tree
        n=tree.nodes.new
        link=tree.links.new
        noise=n('ShaderNodeTexNoise')
        link(n('ShaderNodeNewGeometry').outputs['Position'],noise.inputs[0])
        noise.inputs['Scale'].default_value=.327 if key=='road' else 1.38
        noise.inputs['Detail'].default_value=7
        v=n('ShaderNodeValToRGB')
        for e,c,f in zip(v.color_ramp.elements,(a,b),(.32,.725)):e.position=f;e.color=(*c,1)
        link(noise.outputs[0],v.inputs[0])
        p=tree.nodes['Principled BSDF']
        base=p.inputs[0]
        if base.is_linked:
            fine=n('ShaderNodeMixRGB')
            fine.inputs[0].default_value=.713
            link(base.links[0].from_socket,fine.inputs[1])
            link(v.outputs[0],fine.inputs[2])
            link(fine.outputs[0],base)
        else:link(v.outputs[0],base)
    for key in ('road','rut'):
        p=ground[key].node_tree.nodes['Principled BSDF']
        p.inputs['Specular IOR Level'].default_value=.185
    # One regularly sampled surface with oriented UVs; sown rows follow each
    # individual field's long axis, including the smaller kitchen gardens.
    materials=list(ground.values())[:11]
    idx={key:i for i,key in enumerate(ground)}
    axis=np.arange(-96,1121,dtype='f')
    X,Y=np.meshgrid(axis,axis)
    H=base_height(X,Y,world['relief'])
    nx=X[:-1,:-1]+.5
    ny=Y[:-1,:-1]+.5
    fx=nx+.64*np.sin(.44*ny+.7*np.sin(.95*nx))+.42*np.sin(ny*.157+nx*.17)
    fy=ny+.85*np.sin(.37*nx+.49*np.cos(.73*ny))+.38*np.sin(.34*ny-.24*nx)
    key=np.zeros(nx.shape,'i')
    orient=np.zeros(nx.shape,'f')
    for part in world['terrain']:
        if 'polygon' not in part:continue
        poly=part['polygon']
        c=part['class']
        k=layout['crops'].get(part['id'],c)
        if part['id'].endswith('_plot'):k='garden'
        elif c=='urban':k='yard'
        xs,ys=zip(*poly)
        pad=3
        block=np.s_[min(ys)+96-pad:max(ys)+96+pad,min(xs)+96-pad:max(xs)+96+pad]
        area=mask(poly,fx[block],fy[block])
        key[block][area]=idx[k]
        a,b=max(pairs(poly+[poly[0]]),key=lambda p:math.dist(*p))
        if c=='field':orient[block][area]=math.atan2(b[1]-a[1],b[0]-a[0])
    # Preserve the forest beyond the square in perspective views.
    key[(nx<0)|(ny>1024)&(nx>830)|(nx>1024)&(ny<311)]=idx['forest']
    scale=np.array([TILES.get(k,[4])[0] for k in list(ground)[:11]],dtype='f')[key]
    cs=np.cos(orient)/scale
    sn=np.sin(orient)/scale
    # Split tiles for economical viewport editing and fast array transfer to Blender.
    for j in range(0,len(axis)-1,152):
        for i in range(0,len(axis)-1,152):
            corner=np.s_[j:j+153,i:i+153]
            cells=np.s_[j:j+152,i:i+152]
            vs=np.stack((X[corner],Y[corner],H[corner]),axis=-1).reshape(-1,3)
            base=np.arange(153*153,dtype='i').reshape(153,153)[:-1,:-1]
            ids=(base[...,None]+np.array([0,1,154,153],dtype='i')).reshape(-1)
            x,y=vs[ids,0],vs[ids,1]
            a,b=cs[cells].repeat(4),sn[cells].repeat(4)
            uv=np.column_stack((x*a+y*b,y*a-x*b)).astype('f')
            mesh=bpy.data.meshes.new('Cadastral ground')
            mesh.vertices.add(len(vs))
            mesh.vertices.foreach_set('co',vs.reshape(-1))
            mesh.loops.add(len(ids))
            mesh.loops.foreach_set('vertex_index',ids)
            mesh.polygons.add(base.size)
            mesh.polygons.foreach_set('loop_start',np.arange(0,len(ids),4,dtype='i'))
            for m in materials:mesh.materials.append(m)
            mesh.polygons.foreach_set('material_index',key[cells].reshape(-1))
            mesh.update()
            mesh.uv_layers.new(name='Parcel').data.foreach_set('uv',uv.reshape(-1))
            mesh.polygons.foreach_set('use_smooth',np.ones(base.size,dtype=bool))
            ob=bpy.data.objects.new(f'Land {i-96} {j-96}',mesh)
            bpy.context.scene.collection.objects.link(ob)

class Lanes:
    def __init__(self):
        self.v,self.f,self.k=[],[],[]
        self.names=list(ground)

    def ribbon(self,path,k,width,h,rough=.05,off=0):
        points=[]
        for (a,b),(c,d) in pairs(path):
            n=max(1,math.ceil(math.hypot(c-a,d-b)/1.85))
            points.extend([(a+(c-a)*j/n,b+(d-b)*j/n) for j in range(n)])
        points.append(path[-1])
        n=max(1,int(width/1.8))
        for j,(x,y) in enumerate(points):
            ax,ay=points[max(0,j-1)]
            bx,by=points[min(j+1,len(points)-1)]
            length=max(.001,math.hypot(bx-ax,by-ay))
            for q in range(n+1):
                w=off+(.5-q/n)*width+rng.uniform(-rough,rough)
                xx=x+(ay-by)/length*w
                yy=y+(bx-ax)/length*w
                m=len(self.v)
                self.v.append((xx,yy,height(xx,yy)+h))
                if q and j:
                    self.f.append((m-n-2,m-n-1,m,m-1))
                    self.k.append(self.names.index(k))
    def finish(self):
        verts=np.asarray(self.v,'f')
        uv=verts[np.asarray(self.f).ravel(),:2]/3.6
        ob=obj('Headlands and lanes',self.v,self.f,list(ground.values()),self.k,uv)
        ob.visible_shadow=False

def roadwork(world,layout):
    r=Lanes()
    for t in world['terrain']:
        if t['id'].startswith('strip_'):
            p=t['polygon']
            # Broken margins and harvested headlands at changes of crop.
            r.ribbon(p+[p[0]],'edge',2.62,.022,.53)
            r.ribbon(p+[p[0]],'meadow',1.33,.033,.394)
            x,y=np.mean(p,axis=0)
            inset=[(x+(u-x)*.941,y+(v-y)*.941) for u,v in p]
            for off in (-.74,.74):r.ribbon(inset+[inset[0]],'rut',.258,.038,.031,off)
        elif 'line' in t:
            p=t['line']
            if t['class']=='road':
                from vale_street import PATH
                p=PATH
                r.ribbon(p,'edge',10.3,.053,.431)
                r.ribbon(p,'dirt',7.14,.088,.153)
                r.ribbon(p,'road',6.06,.137,.027)
                for s in (-1,1):
                    r.ribbon(p,'rut',.434,.107,.145,s*3.313)
                for (a,b),(x,y) in pairs(p):
                    for i in range(5,y-b-3,13):
                        if 209<b+i<768:continue
                        r.ribbon([(a+(x-a)*j/(y-b),b+j) for j in (i,i+4)],'stripe',.123,.164,.014)
            else:
                lane=t['id'].endswith('_lane')
                w=3.64 if lane else 2.826
                r.ribbon(p,'edge',w+1.443,.043,.385)
                r.ribbon(p,'track',w,.091,.169)
                for v in (-.816,.816):r.ribbon(p,'rut',.436,.106,.058,v)
    for t in world['features']:
        if t['type'] in ('hedge','wall'):
            r.ribbon(t['line'],'shadow',1.853,.034,.427)
    homes=read(MAP/'dressing.json')['buildings']
    for p in layout['plots']:
        x,y,s=p['x'],p['y'],p['side']
        key=p['key']
        bid={'church':'church','shop':'vale_shop'}.get(p['style'],key)
        feature=next(t for t in world['features'] if t['id']==bid)
        u=max(x for x,y in feature['polygon']) if s==-1 else min(x for x,y in feature['polygon'])
        if p['style']!='church':
            plan=next(b for b in homes if b['id']==bid)
            gate=next(e for e in plan['entrances'] if e['side']==plan['front'])
            gx,gy=[2*k+1 for k in gate['cell']]
            r.ribbon([(road_x(y)+s*3,y),(x+s*8,y),(gx+s*.72,gy)],'track',1.42,.067,.114)
        if p['style']=='church':
            r.ribbon([(x-13,y+1),(x-16,y+9),(x-46,y+10),(x-55,y+6)],'track',1.971,.074,.163)
        elif p['style']!='barn':
            turn=(x+s*32,p['drive']+2)
            r.ribbon([turn,(turn[0]+s*3.1,y),(x+s*(p['depth']-17),y-4)],'track',1.361,.059,.229)
        if p['style'] in ('shop','farm','barn','tall'):
            r.ribbon([(x+s*11,p['drive']+2),(x+s*43,p['drive']+3)],'yard',8.172,.055,.631)
        if p['style']=='cottage':
            r.ribbon([(x+s*9,y-1),(x+s*10,y+5)],'dirt',6.778,.057,.261)
        if p['style'] in ('farm','tall','shop','gable'):
            r.ribbon([(x+s*34,p['drive']),(x+s*38,y+1)],'dirt',6.11,.043,.319)
        if p['style']=='shop':r.ribbon([(x+9,y-10),(x+9,y+10)],'yard',8.7,.055,.125)
    for p in layout['yards']:
        x,y,s=p['x'],p['y'],p['flip']
        turn=[(x+23*s,y+6),(x+9*s,y+8),(x-14*s,y+8),(x-20*s,y+3),
              (x-19*s,y-7),(x-11*s,y-11),(x+13*s,y-10),(x+22*s,y-6),(x+23*s,y+6)]
        r.ribbon(turn,'dirt',4.872,.039,.68)
        for off in (-.857,.857):r.ribbon(turn,'rut',.487,.068,.162,off)
    r.finish()
