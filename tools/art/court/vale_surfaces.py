"""One set of metre-scaled UVs and material names in Blender and Battle."""
from pathlib import Path
import os,math
from functools import lru_cache

# material, source, repeat width / height in metres
SETS={
    'Metalling':('Road013A',6.8,7.8),
    'Aggregate':('Asphalt031',2.4,2.4),
    'Shoulder':('Gravel043',2.5,2.5),
    'Binder':('Concrete049',1.9,1.9),
    'Setts':('PavingStones151',2.46,2.46),
    'RubbleStone':('Rock064',1.87,1.32),
    'Dress':('Bricks108A',2.73,2.38),
    'RoofSlate':('RoofingTiles013A',4.67,4.19),
    'LeadedGlass':(None,1.,1.),
    'Joinery':('Wood098',1.8,2.5),
    'Fittings':(None,1.,1.)}

def file_for(name,kind):
    key=SETS[name][0]
    library=os.environ.get('CONTENTION_CC0')
    if not library:
        raise RuntimeError('Set CONTENTION_CC0 to the ambientCG library described in VALE.md')
    return Path(library)/key/f'{key}_2K-JPG_{kind}.jpg'

def coat(name,rgb,k=1.):
    return (name,*(min(1.,x*k) for x in rgb))

@lru_cache(None)
def paint(name):
    import bpy
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    t=mat.node_tree
    node=t.nodes.new
    link=t.links.new
    vc=node('ShaderNodeVertexColor')
    vc.layer_name='Paint'
    p=t.nodes['Principled BSDF']
    colour=vc.outputs['Color']
    p.inputs['Roughness'].default_value=.21 if name=='LeadedGlass' else .768
    if SETS[name][0]:
        def texture(kind):
            n=node('ShaderNodeTexImage')
            n.image=bpy.data.images.load(str(file_for(name,kind)),check_existing=True)
            if kind!='Color':n.image.colorspace_settings.name='Non-Color'
            return n.outputs[0]
        mix=node('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        link(colour,mix.inputs[1])
        link(texture('Color'),mix.inputs[2])
        colour=mix.outputs[0]
        link(texture('Roughness'),p.inputs['Roughness'])
        bump=node('ShaderNodeNormalMap')
        link(texture('NormalGL'),bump.inputs['Color'])
        link(bump.outputs[0],p.inputs['Normal'])
    link(colour,p.inputs['Base Color'])
    return mat

def finish(batch,name,loc):
    from vale_geometry import obj
    import numpy as np
    from mathutils import Vector
    keys=[]
    ids=[]
    uv=[]
    values=[]
    for f,c in zip(batch.f,batch.k):
        key=c[0] if isinstance(c[0],str) else 'Fittings'
        if key not in keys:keys.append(key)
        ids.append(keys.index(key))
        _,w,h=SETS[key]
        pts=[batch.v[i] for i in f]
        a,b,d=map(Vector,pts[:3])
        normal=(b-a).cross(d-a)
        axis=max(range(3),key=lambda k:abs(normal[k]))
        for j,(x,y,z) in enumerate(pts):
            if key in ('Metalling','Aggregate','Shoulder','Setts') and axis==2:
                from vale_plan import centre
                u,v=x-centre(y),y
            elif axis==2:u,v=x,y
            else:u,v=(y if axis==0 else x),z
            if j==0:du,dv=math.floor(u/w),math.floor(v/h)
            uv.append((u/w-du,v/h-dv))
            values.append((*(c[1][j] if len(c)==2 else c[-3:]),1.))
    ob=obj(name,np.asarray(batch.v)-np.asarray(loc),batch.f,[paint(k) for k in keys],ids,uv)
    ob.location=loc
    mesh=ob.data
    colors=mesh.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='CORNER')
    colors.data.foreach_set('color',np.asarray(values,dtype='f').ravel())
    if mesh.validate():raise ValueError('Check '+name)
    return ob
