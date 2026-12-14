"""Brodek material and small vegetation handoff. Run inside Blender 5.3."""
import sys,json,hashlib,shutil
from pathlib import Path
from math import sin,cos,pi,tau
from random import Random
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_studio import surface,texture,CC0,start,aim
from depot_zoom import config,framing

ROOT=Path(__file__).resolve().parents[3]/'Saved/Court/Field/BrodekGround'
OUT=ROOT/'Import'
OUT.mkdir(exist_ok=True,parents=True)
# Repeat in metres, surface, second inclusion, tint, secondary amount, roughness, furrow count
TILES={
'open':(4,'Grass004','Ground109',(.63,.60,.415),.39,.82,0),
'garden':(3,'Grass005','Grass004',(.513,.614,.413),.296,.74,0),
'fallow':(5,'Ground109','Grass001',(.662,.592,.381),.363,.819,0),
'stubble':(4.2,'Ground054','Ground109',(.93,.757,.466),.31,.804,6),
'ploughed':(4.5,'Ground106','Ground110',(.458,.344,.282),.29,.621,5),
'wheat':(4.5,'Ground106','Grass004',(.638,.589,.381),.641,.728,10),
'yard':(4,'Ground110','Gravel043',(.52,.466,.413),.27,.649,0),
'verge':(3,'Grass001','Ground109',(.779,.693,.423),.47,.822,0),
'track':(3,'Ground112','Gravel043',(.628,.527,.432),.289,.68,0)}
PLANTS={'tuft':('open',43,.415,.019),'weed':('fallow',23,.32,.054),'stalk':('stubble',32,.198,.011)}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def source(k,channel):return CC0/'ambientcg'/k/(k+'_2K-JPG_'+channel+'.jpg')

def setup():
    sc=start(1440,810,6)
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.refresh_devices()
    if any(d.use and d.type=='OPTIX' for d in prefs.devices):sc.cycles.device='GPU'
    sc.view_settings.exposure=.41
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    return sc

def asset(key,vertices,faces,uv):
    mesh=bpy.data.meshes.new(key)
    mesh.from_pydata(vertices,[],faces)
    uvmap=mesh.uv_layers.new()
    for loop,value in zip(uvmap.data,uv):loop.uv=value
    mesh.update()
    ob=bpy.data.objects.new(key,mesh)
    bpy.context.scene.collection.objects.link(ob)
    if __name__=='__main__':
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
    return ob

def pad(key,l):
    a=l*.5
    return asset(key,[(-a,-a,0),(a,-a,0),(a,a,0),(-a,a,0)],[(0,1,2,3)],[(0,0),(1,0),(1,1),(0,1)])


def plant(key):
    tile,n,h,width=PLANTS[key]
    rng=Random(n)
    vs,fs,uv=[],[],[]
    for i in range(n):
        a=rng.uniform(0,tau)
        k=rng.random()**.67
        length=h*rng.uniform(.59,1.09)*(1-.41*k)
        x,y=(k*.208*cos(a),k*.208*sin(a))
        bow=(.097+.21*k)*(.28 if key=='stalk' else 1)
        u,v=rng.random()*.87,rng.random()*.762
        for j in range(3):
            t=j*.5
            b=a+1.57+.45*t
            d=width*(1.03-.973*t*t)
            for s in (-1,1):vs.append((x+cos(a)*bow*t*t+s*cos(b)*d,y+sin(a)*bow*t*t+s*sin(b)*d,t*length))
            if j:
                l=len(vs)-4
                f=(l,l+1,l+3,l+2)
                corners=[(u,v),(u+.04,v),(u+.04,v+.12),(u,v+.12)]
                fs.extend([f,f[::-1]])
                uv.extend(corners+corners[::-1])
                v+=.12
    return asset(key,vs,fs,uv)


def bake(sc,obj,key,path):
    # Bake the seamless, dual-source field shader and the packed occlusion /
    # roughness channel on the UV test pad. The tangent map stays at native 2K.
    repeat,base,detail,tint,weight,rough,count=TILES[key]
    mat,t,p=surface('Brodek '+key)
    obj.data.materials.append(mat)
    node=t.nodes.new
    link=t.links.new
    def calc(op,a,b):
        n=node('ShaderNodeMath')
        n.operation=op
        for socket,src in zip(n.inputs,(a,b)):
            if isinstance(src,(int,float)):socket.default_value=src
            else:link(src,socket)
        return n.outputs[0]
    def sample(k,name):
        return texture(t,source(k,name),name!='Color').outputs[0]
    def mix(a,b,w,method='MIX'):
        n=node('ShaderNodeMixRGB')
        n.blend_type=method
        for dst,src in zip(n.inputs,(w,a,b)):
            if isinstance(src,(float,tuple)):dst.default_value=src
            else:link(src,dst)
        return n.outputs[0]
    color=sample(base,'Color')
    other=sample(detail,'Color')
    height=sample(detail,'Displacement')
    mask=calc('MULTIPLY',calc('ADD',height,.29),weight)
    ao=sample(base,'AmbientOcclusion')
    if count:
        axis=node('ShaderNodeSeparateXYZ')
        link(node('ShaderNodeTexCoord').outputs['UV'],axis.inputs[0])
        phase=calc('MULTIPLY',axis.outputs[0 if key=='ploughed' else 1],count*tau)
        wave=calc('ADD',.5,calc('MULTIPLY',.5,calc('COSINE',calc('ADD',phase,calc('MULTIPLY',height,1.56)),0)))
        if key=='wheat':mask=calc('MULTIPLY',wave,mask)
        else:color=mix(color,(.459,.412,.336,1),calc('MULTIPLY',wave,.518),'MULTIPLY')
    basecolor=mix(mix(color,other,mask),(*tint,1),1.,'MULTIPLY')
    packed=node('ShaderNodeCombineColor')
    link(ao,packed.inputs[0])
    link(calc('ADD',rough-.204,calc('MULTIPLY',.298,sample(base,'Roughness'))),packed.inputs[1])
    packed.inputs[2].default_value=0
    shader=node('ShaderNodeEmission')
    link(shader.outputs[0],t.nodes['Material Output'].inputs[0])
    sc.cycles.samples=1
    sc.render.bake.margin=0
    for name,signal in [('base_color',basecolor),('orm',packed.outputs[0])]:
        link(signal,shader.inputs[0])
        tex=node('ShaderNodeTexImage')
        tex.image=bpy.data.images.new(key+' '+name,1024,1024,alpha=False)
        if name=='orm':tex.image.colorspace_settings.name='Non-Color'
        t.nodes.active=tex
        bpy.ops.object.bake(type='EMIT')
        tex.image.filepath_raw=str(path/(name+'.png'))
        tex.image.file_format='PNG'
        tex.image.save()
    shutil.copyfile(source(base,'NormalGL'),path/'normal.jpg')
    obj.data.materials.clear()


def material(key):
    root=OUT/key
    mat,t,p=surface('Field | '+key)
    link=t.links.new
    link(texture(t,root/'base_color.png').outputs[0],p.inputs[0])
    norm=t.nodes.new('ShaderNodeNormalMap')
    link(texture(t,root/'normal.jpg',True).outputs[0],norm.inputs[1])
    link(norm.outputs[0],p.inputs['Normal'])
    split=t.nodes.new('ShaderNodeSeparateColor')
    link(texture(t,root/'orm.png',True).outputs[0],split.inputs[0])
    link(split.outputs[1],p.inputs['Roughness'])
    return mat

def pack():
    entries=[]
    sources={}
    for key in [*TILES,*PLANTS]:
        sc=setup()
        tile=key if key in TILES else PLANTS[key][0]
        folder=OUT/key
        folder.mkdir(exist_ok=True)
        if key in TILES:
            obj=pad('brodek_'+key,TILES[key][0])
            bake(sc,obj,key,folder)
            for k in TILES[key][1:3]:
                sources[k]=dict(licence='CC0',url='https://ambientcg.com/view?id='+k,
                    files={p.name:sha(p) for p in source(k,'Color').parent.glob('*.jpg')})
        else:
            obj=plant(key)
        obj.name='brodek_'+key
        mesh=folder/(key+'.glb')
        bpy.ops.export_scene.gltf(filepath=str(mesh),use_selection=True,export_format='GLB',
                                  export_materials='NONE',export_yup=True,export_texcoords=True,export_normals=True)
        obj.data.materials.append(material(tile))
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/(key+'.blend')),relative_remap=False)
        textures={k:tile+'/'+k+('.jpg' if k=='normal' else '.png') for k in ('base_color','normal','orm')}
        path=mesh.relative_to(OUT).as_posix()
        entries.append(dict(id=obj.name,mesh=path,textures=textures,collision='none',place=[],
                            repeat_m=TILES[tile][0],sha256={f:sha(OUT/f) for f in [path,*textures.values()]}))
        print('Asset',key,flush=True)
    (OUT/'manifest.json').write_text(json.dumps(dict(version=1,assets=entries),indent=2))
    (OUT/'sources.json').write_text(json.dumps(sources,indent=2))

if __name__=='__main__':pack()
