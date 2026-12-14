"""Rebody the project's original R13 and Column models for private faction review."""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from depot_parts import ARMY
from depot_fleet import DECK,weather
from pool_data import TINT
from pool_mesh import Panels,badge,locker,multiply,wheels
from pool_truck import shelter,fairing


def finish_coat(mat,team,source,aged=True):
    if aged:
        weather(mat)
    tree=mat.node_tree
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    src=bs.inputs[0].links[0].from_socket
    tint=np.array(TINT[team]) / np.array(TINT[source])
    if aged:
        # Keep the grain in object space when moving the model.
        noise=next(n for n in tree.nodes if n.type=='TEX_NOISE')
        tree.links.new(tree.nodes.new('ShaderNodeTexCoord').outputs['Object'],noise.inputs[0])
        tint*=.78
    tree.links.new(multiply(tree,src,tint),bs.inputs[0])


def donor(source,kind,team):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(ARMY/'assets'/(source+'_'+kind)/'intact_lod0.glb'))
    parts={ob.name.split('.')[0]:ob for ob in bpy.context.selected_objects}
    mats=set()
    for ob in parts.values():
        if ob.type!='MESH':continue
        data=ob.data
        mats.update(data.materials)
        uv=data.uv_layers.active.data
        v=np.empty(len(uv)*2,dtype=np.float32)
        uv.foreach_get('uv',v)
        a=v.reshape(-1,2)
        cell=np.floor(a*4)
        # Return the donor insignia to plain paint on all hulls.
        for x,y in ((3,1),(0,0)):
            a[(cell[:,0]==x)&(cell[:,1]==y)]+=np.array([(source=='edp')-x,3-y])*.25
        uv.foreach_set('uv',v)
    for mat in mats:finish_coat(mat,team,source)
    return parts


def upper(source,role,team,x,z,scale):
    parts=donor(source,role,team)
    pivot=parts['turret_pivot']
    pivot.parent=None
    pivot.location=(x,0,z)
    pivot.scale=(scale,)*3
    for ob in set(parts.values())-{pivot,*pivot.children_recursive}:
        bpy.data.objects.remove(ob,do_unlink=True)


def deck(hull,kind):
    bpy.context.view_layer.update()
    tree=BVHTree.FromPolygons([hull.matrix_world@v.co for v in hull.data.vertices],
                              [p.vertices[:] for p in hull.data.polygons])
    def mount(x,y,w,d):
        samples=[tree.ray_cast((x+u*w,y+v*d,4.1),(0,0,-1))[0]
                 for u in (-1,0,1) for v in (-1,0,1)]
        if not all(samples):raise ValueError((kind,x,y,samples))
        return (x,y,max(p.z for p in samples)+.056),[tuple(samples[i]) for i in (0,2,6,8)]
    a,b,c,d=DECK[kind]
    return mount(a,b,.31,.265),mount(c,d,.21,.173)


def patrol(m,source):
    from column_fleet import build
    team=m.team
    hull,axles=build(source)
    for mat in list(hull.data.materials)[:2]:finish_coat(mat,team,source,False)
    upper(source,'ltv',team,-.115,2.147,.96)
    for s in (-1,1):
        if team not in ('adc','edp'):
            for x in (-.629,.347):
                m.box((x,1.044*s,1.113),(.673,.047,.384),12,edge=11)
                badge(m,x,1.072*s,1.121,.328)
        y=s*.796
        m.box((-1.655,y,2.19),(1.276,.048,.092),11)
        for x in (-2.22,-1.12):m.box((x,y,2.112),(.065,.054,.169),11)
        m.box((-1.805,y,2.177),(.336,.07,.194),0)
        badge(m,-1.805,y+s*.04,2.186,.271)
        if team in ('psa','iof','adc'):
            locker(m,-1.929,s*1.018,1.51,.752,.474)
        if team in ('scu','dsa','edp'):
            m.tube((-2.274,y,2.245),(-.923,y,2.245),.026)
            for j in range(4):
                u=-2.274+.45*j
                m.tube((u,-.806,2.245),(u,.806,2.245),.025)
    if team in ('dsa','scu'):
        m.tube((-1.815,0,2.26),(-1.815,0,2.607),.46,9,32,8)
    for x in (-1.522,-.974,-.659):
        m.box((x,0,2.171),(.066,1.59,.105),11)
    if team in ('adc','edp'):
        m.box((.435,0,2.158),(.334,.37 if team=='adc' else 1.01,.012),16)
    return hull,(-1.28 if team not in ('scu','dsa') else -.905,-.305,2.26),(-.805,.39,2.26)


def rollers(m,parts,big):
    lo,hi,n,r=(-2.98,2.79,7,.343) if big else (-2.71,2.61,6,.365)
    for s,label in [(-1,'l'),(1,'r')]:
        y=1.49 if big else 1.34
        for i in range(n):
            ob=parts['roadwheel_'+label+str(i+1)]
            t=i/(n-1)
            x=lo+.885+(hi-lo-1.753)*t
            z=r+.068
            ob.location.x=x
            ob.location.z=z
            ob.scale.x=ob.scale.z=r/(.459 if big else .422)
            v=s*(y+(.129 if big else .114))
            m.tube((x,v,z),(x,v+.036*s,z),r*.785,11,28,8)
        for x,z in [(lo,.577 if big else .535),(hi,.577 if big else .535)]:
            m.tube((x,s*(y+.113),z),(x,s*(y+.158),z),.352,11,28,8)


def skirts(m,big,heavy):
    team=m.team
    n={'adc':6,'edp':9,'dsa':5,'psa':7,'scu':4,'iof':8}[team]
    length=6.83 if big else 6.18
    pitch=length/n
    y=1.786 if big else 1.672
    z=1.173 if big else 1.294
    h=.816 if heavy else (.692 if team in ('adc','iof','psa') else .514)
    for s in (-1,1):
        for j in range(n):
            x=(j+.5-n*.5)*pitch-.092
            v=s*y
            u=z+(.067 if j in (0,n-1) else 0)
            m.box((x,v,u),(pitch-.016,.104,h),12 if j%3==0 else 1,edge=11)
            m.box((x,v+.042*s,u+h*.465),(pitch-.053,.057,.065),0)
            if team in ('edp','iof') or heavy:
                m.box((x,v+.069*s,u+.069),(pitch-.089,.079,h*.655),1,(s*12,0,0))
            if j==1:badge(m,x,v+s*(.13 if team in ('edp','iof') else .061),u+.048,.46)
        if team in ('adc','psa','dsa'):
            for k in range(2 if team=='adc' else 3):
                locker(m,-2.837+.726*k,s*(y-.114),z+.506,.697,.366)
        if team in ('scu','iof'):
            for k in range(4):
                v=(y+.087)*s
                m.tube((-3.026,v,z+.234+k*.117),(-.95,v,z+.234+k*.117),.028)
            for x in (-2.98,-2.03,-1.026):
                m.box((x,v,z+.408),(.06,.092,.573),11)
                m.box((x,v-s*.133,z+.2),(.081,.338,.063),11)
        m.box((-length*.5-.154,s*(y-.321),.819),(.054,.567,.823),9,(0,8,0))
        x=3.295 if big else 2.908
        m.box((x,s*(y-.205),z+.27),(.349,.422,.248),0)
        m.box((x+.179,s*(y-.205),z+.271),(.058,.319,.156),10,edge=11)
        for a in (-.145,.145):
            v=s*(y-.205)+a
            m.tube((x+.241,v,z+.139),(x+.212,v,z+.401),.014)
    for j in (-1,1):
        x,hgt,tilt=(2.532,1.663,17) if big else (2.462,1.786,21)
        m.box((x,.45*j,hgt),(.796,.835,.049),1,(0,tilt,0))



def carrier(m):
    team=m.team
    wheels(team,[2.52,1.10,-.56,-2.05],1.27,.581)
    n={'adc':5,'edp':7,'dsa':4,'psa':6,'scu':4,'iof':8}[team]
    for s in (-1,1):
        m.box((-.385,s*1.451,1.276),(6.32,.217,.129),12)
        for i in range(n):
            x=-3.39+(i+.5)*5.86/n
            if team in ('edp','psa','iof') or i in (0,1):
                m.box((x,s*1.472,1.664),(5.86/n-.04,.177,.586),1 if i%3 else 12,(-6*s,0,0))
                m.box((x,s*1.469,1.969),(5.86/n-.036,.198,.084),0)
                if i==1:badge(m,x,s*1.574,1.624,.44)
            elif i==2:
                m.box((x,s*1.47,1.67),(5.86/n-.043,.078,.465),2)
            if i<2 and team in ('adc','scu','dsa'):
                locker(m,x,s*1.416,2.234,5.86/n-.078,.46)
        if team in ('psa','iof'):
            m.tube((-3.361,1.314*s,2.227),(.728,1.314*s,2.227),.034)
            for x in (-3.36,-1.365,.706):m.tube((x,1.312*s,1.91),(x,1.312*s,2.228),.034)
        m.box((-2.763,s*1.261,.795),(.069,.49,.918),9,(0,9,0))
        m.box((3.092,1.19*s,1.639),(.354,.438,.277),1)
        m.box((3.274,1.19*s,1.652),(.047,.351,.162),10,edge=11)


def armour(row):
    team,family,role=row['team'],row['family'],row['design']
    source='edp' if team in ('edp','iof','psa') else 'adc'
    m=Panels(team)
    if family=='car':
        body,a,b=patrol(m,source)
    else:
        kind='ifv' if family=='short' else family
        parts=donor(source,kind,team)
        body=parts['hull']
        a,b=deck(body,kind)
        if role!=kind and role not in ('heavy','artillery'):
            pivot=parts['turret_pivot']
            for ob in [*pivot.children_recursive,pivot]:bpy.data.objects.remove(ob,do_unlink=True)
        if kind=='apc':
            for key,ob in parts.items():
                if key.startswith('wheel_'):bpy.data.objects.remove(ob,do_unlink=True)
            carrier(m)
            if role!='apc':
                upper(source,'ifv' if role=='ifv' else 'mbt',team,.238,2.45,.98 if role=='ifv' else .794)
        else:
            big=kind=='mbt'
            rollers(m,parts,big)
            skirts(m,big,role=='heavy')
            if role=='air_defence':fairing(m,.188,2.043,role,team)
            if role=='command':shelter(m,-1.623,1.592,1.153,2.016,.891)
            if role=='artillery':
                m.box((-.879,0,2.406),(2.411,2.534,1.104),0)
                m.box((-.89,0,2.961),(2.407,2.521,.055),1)
                m.box((-.666,0,3.01),(.885,.856,.049),14)
                m.box((.57,0,2.702),(.755,2.421,.219),0,(0,28,0))
                for s in (-1,1):
                    m.box((-.863,s*1.278,2.602),(2.439,.273,.737),1,(s*19,0,0))
                    locker(m,-1.534,s*1.491,2.282,1.035,.589)
                    m.box((-.275,s*1.467,2.336),(1.183,.09,.491),2)
                    badge(m,-1.58,s*1.56,2.375,.367)
            elif big and team in ('adc','dsa','scu'):
                for s in (-1,1):
                    for i in range(3):
                        m.box((-.876+.601*i,s*1.203,2.328),(.572,.289,.458),1,(s*17,0,0))
                    badge(m,-.862,s*1.362,2.315,.349)
            if role=='heavy':
                for s in (-1,1):
                    for j in range(5):
                        m.box((-.966+j*.456,1.263*s,2.287),(.445,.411,.737),1,(s*18,0,0))
        if team in ('adc','edp'):
            # Paint follows the sloping front planes. Keep it visible from above.
            if kind=='apc':
                for s in (-1,1):
                    m.box((-.164,s*1.309,2.198),(1.556,.066,.531),1,(s*27,0,0))
                    m.tube((-1.044,s*.967,2.575),(.577,s*.967,2.575),.027)
                    for x in (-1.044,.577):
                        m.tube((x,s*.967,2.418),(x,s*.967,2.575),.028)
                m.box((-1.397,-.427,2.464),(.828,.803,.051),14)
                m.box((-1.397,-.427,2.496),(.41,.428 if team=='adc' else .756,.012),16)
            elif kind=='ifv':
                m.box((2.477,-.45,1.822),(.356 if team=='adc' else .199,.381 if team=='adc' else .724,.01),16,(0,21,0))
            else:
                m.box((2.545,-.45,1.695),(.366 if team=='adc' else .202,.37 if team=='adc' else .712,.014),16,(0,17,0))
        if team=='adc':
            from pool_mesh import material
            paint=material('adc','paint')
            weather(paint)
            node=next(n for n in paint.node_tree.nodes if n.type=='TEX_NOISE')
            paint.node_tree.links.new(paint.node_tree.nodes.new('ShaderNodeTexCoord').outputs['Object'],node.inputs[0])
            mix=next(n for n in paint.node_tree.nodes if n.type=='MIX_RGB' and n.inputs[2].is_linked)
            mix.inputs[0].default_value=.632
    m.finish('Coachwork | '+row['name'])
    return body,a,b
