"""Brodek demo ground review on the game's authored plan. Presentation only."""
import sys,math,json
from math import tau
from pathlib import Path
from random import Random
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from brodek_ground import ROOT,OUT,setup,asset,material,TILES,plant,surface,aim,config,framing
DATA=Path(__file__).resolve().parents[3]/'data/maps/greybox_01'
BUILD=ROOT.parent/'Build'
FRAMES={'open':(557,666),'garden':(537,487),'yard':(207,389),
        'verge':(436,507),'track':(383,501),'stubble':(314,521),
        'ploughed':(339,657),'wheat':(614,812),'fallow':(347,281)}
rng=Random(883)

def sample(key):
    m=material(key)
    tree=m.node_tree
    link=tree.links.new
    p=tree.nodes['Principled BSDF']
    previous=p.inputs[0].links[0].from_socket
    noise=tree.nodes.new('ShaderNodeTexNoise')
    pos=tree.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    link(pos,noise.inputs[0])
    noise.inputs['Scale'].default_value=.087
    noise.inputs['Detail'].default_value=5.
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    r=ramp.color_ramp
    r.elements[0].position=.267
    r.elements[0].color=(.327,.343,.273,1)
    r.elements[1].position=.693
    r.elements[1].color=(1.152,1.073,1.032,1)
    link(noise.outputs[0],ramp.inputs[0])
    mod=tree.nodes.new('ShaderNodeMixRGB')
    mod.blend_type='MULTIPLY'
    mod.inputs[0].default_value=.837
    link(previous,mod.inputs[1])
    link(ramp.outputs[0],mod.inputs[2])
    # A second level of variation breaks the regular tiled pieces at field scale.
    n=tree.nodes.new
    fine=n('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value=.648
    fine.inputs['Detail'].default_value=7
    fine.inputs['Roughness'].default_value=.774
    link(pos,fine.inputs[0])
    flecks=n('ShaderNodeValToRGB')
    for el,tone,posn in zip(flecks.color_ramp.elements,
         ((.187,.148,.086,1),(.991,1.046,1.12,1)),(.312,.649)):
        el.position=posn
        el.color=tone
    link(fine.outputs[0],flecks.inputs[0])
    grime=n('ShaderNodeMixRGB')
    grime.blend_type='MULTIPLY'
    grime.inputs[0].default_value=.681
    link(mod.outputs[0],grime.inputs[1])
    link(flecks.outputs[0],grime.inputs[2])
    mute=n('ShaderNodeHueSaturation')
    mute.inputs['Saturation'].default_value=.591 if key in ('garden','open','verge') else .849
    link(grime.outputs[0],mute.inputs['Color'])
    link(mute.outputs[0],p.inputs[0])
    if key in ('verge','track'):
        # Each strip carries its distance across the strip in the second UV set.
        coord=n('ShaderNodeUVMap')
        coord.uv_map='Margin'
        axis=n('ShaderNodeSeparateXYZ')
        link(coord.outputs['UV'],axis.inputs[0])
        width=n('ShaderNodeMath')
        width.operation='ABSOLUTE'
        link(axis.outputs[0],width.inputs[0])
        threshold=n('ShaderNodeMath')
        threshold.operation='MULTIPLY_ADD'
        link(fine.outputs[0],threshold.inputs[0])
        threshold.inputs[1].default_value=.745
        threshold.inputs[2].default_value=.465 if key=='verge' else .511
        op=n('ShaderNodeMath')
        op.operation='SUBTRACT'
        link(threshold.outputs[0],op.inputs[0])
        ends=n('ShaderNodeMath')
        ends.operation='MAXIMUM'
        link(width.outputs[0],ends.inputs[0])
        link(axis.outputs[1],ends.inputs[1])
        link(ends.outputs[0],op.inputs[1])
        strength=n('ShaderNodeMath')
        strength.operation='MULTIPLY'
        strength.use_clamp=True
        strength.inputs[1].default_value=6
        link(op.outputs[0],strength.inputs[0])
        link(strength.outputs[0],p.inputs['Alpha'])
    return m

def carpet(key,points,z):
    repeat=TILES[key][0] if key in TILES else 4.
    ob=asset(key,[(x,y,z) for x,y in points],[list(range(len(points)))],[(x/repeat,y/repeat) for x,y in points])
    ob.data.materials.append(mats[key])
    return ob

def ribbon(key,a,b,width,z,drift=.15,offset=0.):
    axis=b-a
    right=Vector((-axis.y,axis.x)).normalized()
    n=max(2,int(axis.length*1.27))
    vs,fs,uv=[],[],[]
    repeat=TILES[key][0] if key in TILES else 3.71
    jitter=0
    for j in range(n+1):
        jitter=.78*jitter+.22*rng.uniform(-drift,drift)
        for s in (-1,1):
            u=a.lerp(b,j/n)+right*(offset+s*(width+rng.uniform(-drift,drift))+jitter)
            vs.append((*u,z))
        if j:
            f=[2*j-2,2*j,2*j+1,2*j-1]
            fs.append(f)
            uv.extend([(vs[k][0]/repeat,vs[k][1]/repeat) for k in f])
    ob=asset(key,vs,fs,uv)
    if key in ('track','verge'):
        layer=ob.data.uv_layers.new(name='Margin')
        for i,loop in enumerate(ob.data.loops):
            pos=loop.vertex_index//2
            end=max(0.,1.21-min(pos,n-pos)*.246) if z>.049 or z==.037 else 0.
            layer.data[i].uv=(1 if loop.vertex_index%2 else -1,end)
        ob.data.uv_layers.active_index=0
        ob.data.uv_layers[0].active_render=True
    ob.visible_shadow=False
    ob.data.materials.append(mats[key])

def preview(name):
    from brodek_ground import texture,source
    key=name.split('.')[0]
    if key in palette:return palette[key]
    colors={'Render':(.376,.327,.248),'Glass':(.029,.042,.053),'Brick':(.212,.076,.038),
        'Paint':(.22,.26,.22),'Cement':(.218,.19,.168),'Wood':(.116,.071,.032),
        'Felt':(.056,.048,.044),'Cane':(.048,.029,.018),'Spray':(.066,.056,.021),
        'Needles':(.021,.039,.017),'Bole':(.042,.024,.017),'Gap':(.011,.009,.007),
        'Iron':(.079,.068,.053),'Sheet':(.108,.101,.096),'Tile':(.191,.055,.028),
        'Pantile':(.204,.068,.033),'Roof':(.112,.046,.021),'Rubber':(.013,.011,.012),
        'road':(.064,.062,.061),'rut':(.041,.027,.017)}
    paint=colors.get(key,(.122,.102,.081))
    mat,t,p=surface(key,paint,.187 if key=='Glass' else .739)
    if key=='Glass':p.inputs['Metallic'].default_value=.496
    n=t.nodes.new
    link=t.links.new
    point=n('ShaderNodeNewGeometry').outputs['Position']
    noise=n('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=3.1 if key!='Spray' else 6.1
    noise.inputs['Detail'].default_value=5
    link(point,noise.inputs[0])
    ramp=n('ShaderNodeValToRGB')
    spread=(.231,1.36) if key in ('Cane','Spray','Needles','rut') else (.768,1.034)
    for e,k,v in zip(ramp.color_ramp.elements,spread,(.287,.639)):
        e.position=v
        e.color=tuple(c*k for c in paint)+(1.,)
    link(noise.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs[0])
    if key in ('Spray','Needles'):
        a=n('ShaderNodeValToRGB')
        a.color_ramp.elements[0].position=.384
        a.color_ramp.elements[1].position=.519
        link(noise.outputs[0],a.inputs[0])
        link(a.outputs[0],p.inputs['Alpha'])
    if key in ('road','rut'):
        tex=texture(t,source('Asphalt031' if key=='road' else 'Ground110','Color'))
        combine=n('ShaderNodeMixRGB')
        combine.blend_type='MULTIPLY'
        combine.inputs[0].default_value=.743
        link(ramp.outputs[0],combine.inputs[1])
        link(tex.outputs[0],combine.inputs[2])
        link(combine.outputs[0],p.inputs[0])
    if key=='rut':
        ramp.color_ramp.elements[0].position=.328
        ramp.color_ramp.elements[1].position=.629
        link(ramp.outputs[0],p.inputs['Roughness'])
        cover=n('ShaderNodeValToRGB')
        cover.color_ramp.elements[0].position=.26
        cover.color_ramp.elements[1].position=.624
        link(noise.outputs[0],cover.inputs[0])
        link(cover.outputs[0],p.inputs['Alpha'])
    palette[key]=mat
    return mat

palette={}

def sources(file):
    with bpy.data.libraries.load(str(file),link=False) as (src,dst):
        dst.objects=[n for n in src.objects if n.startswith(('SM_','Granary','Loft'))]
    obj=max((o for o in dst.objects if o and o.type=='MESH'),key=lambda o:len(o.data.vertices))
    for i,mat in enumerate(obj.data.materials):
        obj.data.materials[i]=preview(mat.name)
    return obj

def place(src,point,z=0,angle=0,scale=1):
    ob=src.copy()
    ob.location=(*point,z)
    ob.rotation_euler.z=angle
    ob.scale=(scale,)*3
    bpy.context.scene.collection.objects.link(ob)
    return ob

def build():
    global mats
    sc=setup()
    sc.view_settings.exposure=.239
    bpy.ops.object.light_add(type='SUN',location=(460,546,203))
    sun=bpy.context.object
    sun.rotation_euler=(.48,-.37,-.41)
    sun.data.energy=1.27
    sun.data.angle=.134
    sun.data.color=(1,.914,.795)
    mats={key:sample(key) for key in TILES}
    mats['road']=surface('Old asphalt',(.072,.069,.066),.815)[0]
    mats['shadow']=surface('Dark hedge bottom',(.043,.031,.023),.84)[0]
    mats['rut']=surface('Wet soil',(.076,.061,.049),.365)[0]
    for key in ('road','rut'):mats[key]=preview(key)
    data=json.loads((DATA/'map.json').read_text())
    dress=json.loads((DATA/'dressing.json').read_text())
    fields={zone:area['items'][0]['asset'].replace('field_','').replace('winter_','')
            for area in dress['areas'] if area['id'] in ('field_sw_se','field_w','field_n','field_ne')
            for zone in area['where']['terrain_ids']}
    carpet('open',[(-81,-81),(1112,-81),(1112,1111),(-81,1111)],0)
    for row in data['terrain']:
        key=row['id']
        if 'polygon' in row:
            kind=fields.get(key,{'village':'garden','farmyard':'yard','marsh_e':'fallow'}.get(key))
            if key.startswith('garden_'):kind='ploughed'
            if kind:carpet(kind,row['polygon'],.018 if key.startswith('garden_') else .011)
        else:
            road=row['class']=='road'
            path=key.startswith('path')
            for p,q in zip(row['line'],row['line'][1:]):
                a,b=Vector(p),Vector(q)
                w=3.62 if road else .694 if path else 1.639
                ribbon('verge',a,b,w+(.586 if path else 1.568),.027,.303)
                ribbon('track',a,b,w+(.565 if road else 0),.034,.157)
                if road:ribbon('road',a,b,w,.057,.076)
                elif not path:
                    for d in (-.87,.87):ribbon('rut',a,b,.163,.046,.108,d)
    hedges=[sources(BUILD/f'SM_hedge_{n}.blend') for n in range(5)]
    shrubs=[sources(BUILD/f'SM_tree_pine_{n}.blend') for n in range(2)]
    for row in data['features']:
        if row['type']=='hedge':
            a,b=map(Vector,row['line'][:2])
            length=(b-a).length
            angle=math.atan2((b-a).y,(b-a).x)
            n=max(1,int(length/2.84))
            for j in range(n):
                centre=a.lerp(b,(j+.5)/n)
                if min((centre-Vector(p)).length for p in [(440,506),(289,440),(350,300),(505,300)])<5.817:continue
                centre.x+=rng.uniform(-.31,.31)
                centre.y+=rng.uniform(-.39,.39)
                ob=place(rng.choice(hedges),centre,-.108,angle+rng.uniform(-.298,.298),rng.uniform(.69,1.126))
                if j%14==6 and length>91 and (centre-Vector((440,506))).length>15:place(rng.choice(shrubs),centre,0,angle,rng.uniform(.411,.786))
                v=Vector((math.cos(angle),math.sin(angle)))
                ribbon('shadow',centre-1.668*v,centre+1.621*v,1.164,.029,.262)
        elif row['type']=='building':
            key=row['id']
            file=BUILD/('SM_'+key+'.blend')
            if key in ('village_house_4','village_house_5'):file=BUILD.parent/'Bevel'/'Build'/file.name
            if not file.exists():file=BUILD/('Granary.blend' if key in ('farm_barn','village_church') else 'Loft.blend' if key=='farm_shed' else 'SM_village_cottage.blend')
            x,y=zip(*row['polygon'])
            place(sources(file),((max(x)+min(x))/2,(max(y)+min(y))/2),.067,
                  math.pi/2 if max(y)-min(y)>max(x)-min(x) else 0)
    for i in range(25):
        place(rng.choice(shrubs),(rng.uniform(555,576),rng.uniform(527,565)),.02,rng.random()*tau,rng.uniform(.431,.953))
    for i in range(10):
        place(rng.choice(shrubs),(rng.uniform(167,171),rng.uniform(358,393)),.02,rng.random()*tau,rng.uniform(.562,.871))
    for x,y,w,h in [(536,486,21.6,4),(204,389,21,2.5),(210,397,5,13)]:
        ribbon('track',Vector((x-w,y)),Vector((x+w,y)),h,.052,.423)
    # Irregular surface and dormant grass at the gate and along the wall.
    for z,x,y in ((.037,440,505.54),(.037,289,439.48)):
        ribbon('track',Vector((x-5,y-.44)),Vector((x+5,y+.44)),3.21,z,.729)
    for name,x,y in [('SM_prop_garden_shed_1',544,508),('SM_prop_lean_to_0',194,406),('SM_prop_hen_house_0',213,406),
                      ('SM_saloon_parked',531,483),('SM_prop_privy_1',564,483)]:
        place(sources(BUILD/(name+'.blend')),(x,y),.063)
    from pool_review import append
    append(sc,'edp_ifv',389,501,5,0)
    append(sc,'adc_logistics',209,387,24,0)
    append(sc,'edp_mbt',546,661,34,0)
    append(sc,'adc_ltv',551,484,-36,0)
    # Break up runs of grass with clumps near the farm drive and the entry.
    for key in ('tuft','weed','stalk'):
        obj=plant(key)
        from brodek_ground import PLANTS
        blade=surface('Dried blade '+key,{'tuft':(.21,.161,.063),'weed':(.107,.105,.034),'stalk':(.37,.241,.083)}[key])[0]
        obj.data.materials.append(blade)
        for label,(x,y) in FRAMES.items():
            if key=='stalk' and label not in ('stubble','verge'):continue
            n=255 if key=='stalk' else 145
            for i in range(n):
                u=x+rng.uniform(-26,26)
                v=y+rng.uniform(-18,18)
                if label in ('yard','garden'):
                    u=x+(.476+(.524*rng.random()))*rng.choice([-19,19])
                    if label=='yard':u=167+rng.uniform(0,7)
                if label in ('track','verge'):
                    if abs(v-500-(u-380)*.092)<2.097:continue
                    if label=='verge':u=440+rng.uniform(-3,4)
                if label in ('ploughed','wheat','fallow'):v={'ploughed':640,'wheat':800,'fallow':300}[label]+rng.uniform(-2,2)
                if label=='open' and abs(v-640-.566*(u-514))<2.41:continue
                if label=='verge' and abs(v-506)<2.52:continue
                if label=='garden' and abs(v-486)<3.92:continue
                for j in range(rng.choice([1,1,2,3])):
                    place(obj,(u+rng.uniform(-.25,.25),v+rng.uniform(-.25,.25)),.024,rng.random()*tau,rng.uniform(.366,.948))
        if key!='stalk':
            for j in range(174):
                u=rng.uniform(178,237)
                v=rng.choice([371,382,400,411])+rng.gauss(0,.622)
                place(obj,(u,v),.022,rng.random()*tau,rng.uniform(.451,1.029))
        bpy.data.objects.remove(obj,do_unlink=True)
    return sc

if __name__=='__main__':
    sc=build()
    bands,_,fov=config()
    sc.camera.data.dof.use_dof=False
    sc.camera.data.sensor_fit='HORIZONTAL'
    sc.cycles.samples=9
    sc.render.use_persistent_data=True
    for key,(x,y) in FRAMES.items():
        for h in (40,150):
            dist,lens,_=framing(h,bands,fov)
            aim((x,y-dist,h),(x,y,0),lens)
            if key=='open' and h==40:
                bpy.context.preferences.filepaths.save_version=0
                bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Brodek.blend'),relative_remap=False)
            sc.render.filepath=str(ROOT/(key+'-'+str(h)+'.png'))
            bpy.ops.render.render(write_still=True)
