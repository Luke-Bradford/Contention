"""Photograph the original eight slice chassis with two optional cosmetic modules."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from depot_parts import ARMY,Parts,aim,photograph,scene,ROOT,DARK,STEEL,RUBBER
from depot_data import battle,CARS
from depot_gear import case,canvas

# Rear deck centres, in the original R13 hull coordinates.
DECK={'ltv':(-1.68,-.30,-1.16,.49),'apc':(-2.74,-.46,-1.47,.38),
      'ifv':(-2.78,-.39,-2.10,.66),'mbt':(-3.06,-.41,-2.74,.72)}


def feet(m,tree,x,y,dx,dy):
    anchors=[]
    for s in (-1,1):
        for t in (-1,1):
            a=x+s*dx*.41
            b=y+t*dy*.40
            hit=tree.ray_cast((a,b,4.1),(0,0,-1))[0]
            if hit is None or hit.z<1:raise ValueError((x,y,hit))
            anchors.append(hit)
    top=max(v.z for v in anchors)+.056
    for v in anchors:
        m.box((v.x,v.y,(top+v.z)/2),(.053,.053,top-v.z+.026),STEEL)
    m.box((x,y,top),(dx,dy,.045),DARK)
    return top+.022


def luggage(tree,team,role):
    m=Parts(team)
    x,y,_,_=DECK[role]
    z=feet(m,tree,x,y,.88,1.13)
    for side in (-1,1):
        for u in (-.40,.40):
            m.tube((x+u,y+.53*side,z),(x+u,y+.53*side,z+.25),.017,STEEL)
        m.tube((x-.40,y+.53*side,z+.25),(x+.40,y+.53*side,z+.25),.016,STEEL)
        m.tube((x+.40*side,y+.53,z+.25),(x+.40*side,y-.53,z+.25),.016,STEEL)
    case(m,(x,y-.23,z),1.18)
    case(m,(x,y+.23,z),1.09)
    canvas(m,(x,y-.15,z+.51),.78,.175)
    for s in (-1,1):
        m.box((x+.25*s,y-.22,z+.17),(.034,.48,.36),RUBBER)
    return m.finish('Optional | Stowage',.004)


def radio(tree,team,role):
    m=Parts(team)
    _,_,x,y=DECK[role]
    z=feet(m,tree,x,y,.60,.52)
    m.box((x,y,z+.18),(.53,.49,.34),0)
    m.box((x,y,z+.34),(.54,.50,.034),STEEL)
    for s in (-1,1):
        for j in range(6):
            m.box((x-.15+.06*j,y+s*.245,z+.17),(.028,.016,.18),DARK)
        m.box((x+s*.268,y,z+.17),(.021,.21,.094),m.id)
    for s,h in ((1,1.43),(-1,1.12)):
        a,b=x+.146*s,y+.11*s
        for u,v,r,k in ((.35,.42,.076,DARK),(.42,.54,.051,0),(.54,.64,.031,RUBBER),(.64,h,.012,STEEL)):
            m.tube((a,b,z+u),(a,b,z+v),r,k)
        m.tube((a,b,z+h),(a-.066,b,z+h+.39),.008,DARK)
        m.tube((a-.066,b,z+h+.38),(a-.066,b,z+h+.42),.016,RUBBER)
    return m.finish('Optional | Communications',.003)


def weather(material):
    tree=material.node_tree
    node=tree.nodes.new
    link=tree.links.new
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    base=bs.inputs[0]
    colour=base.links[0].from_socket
    coord=node('ShaderNodeNewGeometry')
    noise=node('ShaderNodeTexNoise')
    link(coord.outputs['Position'],noise.inputs[0])
    noise.inputs['Scale'].default_value=5
    noise.inputs['Detail'].default_value=8
    noise.inputs['Roughness'].default_value=.75
    ramp=node('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.36
    ramp.color_ramp.elements[0].color=(.12,.09,.07,1)
    ramp.color_ramp.elements[1].position=.61
    ramp.color_ramp.elements[1].color=(.92,.87,.83,1)
    link(noise.outputs[0],ramp.inputs[0])
    mix=node('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.83
    link(colour,mix.inputs[1])
    link(ramp.outputs[0],mix.inputs[2])
    link(mix.outputs[0],base)
    detail=node('ShaderNodeBump')
    detail.inputs['Strength'].default_value=.34
    detail.inputs['Distance'].default_value=.009
    link(noise.outputs[0],detail.inputs['Height'])
    if bs.inputs['Normal'].is_linked:
        link(bs.inputs['Normal'].links[0].from_socket,detail.inputs['Normal'])
    link(detail.outputs[0],bs.inputs['Normal'])


def fleet(row,test):
    role=row['role']
    key=row['id']
    team=key[:3]
    sc=scene(1050 if test else 1540,586 if test else 875,4 if test else 8,True)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(ARMY/'assets'/key/'intact_lod0.glb'))
    for m in {m for ob in bpy.context.selected_objects if ob.type=='MESH' for m in ob.data.materials}:
        weather(m)
    sc.view_settings.exposure=-.34
    bpy.data.objects['Verge'].scale.y=3.2
    bpy.data.objects['Verge'].scale.x=3.2
    for uv in bpy.data.objects['Verge'].data.uv_layers.active.data:
        uv.uv.x*=2
        uv.uv.y*=2.1
    hull=bpy.data.objects['hull']
    tree=BVHTree.FromPolygons([hull.matrix_world@v.co for v in hull.data.vertices],
                             [p.vertices[:] for p in hull.data.polygons])
    cargo=luggage(tree,team,role)
    aerial=radio(tree,team,role)
    length={'ltv':5.65,'apc':7.7,'ifv':7.9,'mbt':10.4}[role]
    focus={'ltv':0,'apc':0,'ifv':.42,'mbt':1.32}[role]
    target=Vector((focus,0,1.44 if role in ('ifv','mbt') else 1.85))
    eye=target+Vector((.93,-1.55,.58))*length
    cam=aim(eye,target,36 if role=='ltv' else 45)
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=(eye-target).length
    cam.data.dof.aperture_fstop=12
    for suffix,c,r in [('base',0,0),('cargo',1,0),('radio',0,1),('loaded',1,1)]:
        if test and suffix!='loaded':continue
        cargo.hide_render=cargo.hide_viewport=not c
        aerial.hide_render=aerial.hide_viewport=not r
        photograph(sc,key+'-'+('test' if test else suffix),suffix=='loaded' and not test)


if __name__=='__main__':
    for row in battle():
        if row['role'] in CARS and ('--only' not in sys.argv or row['id'] in sys.argv):
            fleet(row,'--test' in sys.argv)
