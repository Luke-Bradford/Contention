"""Build and photograph the original faction figures, metres, upright +Z."""
from math import radians
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_studio import start, surface, light, aim, texture, normal, CC0, OUT

ROOT = OUT.parent/'Patrol'


def cloth(team, sheet=None):
    mat, tree, bsdf = surface(team.upper()+' | Field uniform',rough=.81)
    nodes, link = tree.nodes, tree.links.new
    bsdf.inputs['Specular IOR Level'].default_value = .13
    colours = []
    for i, view in enumerate(('front','back','side','weave')):
        layer = nodes.new('ShaderNodeUVMap')
        layer.uv_map = view
        layer.location = -1380, 600-i*360
        image = texture(tree, sheet or ROOT/('weave.png' if view=='weave' else team+'.png'))
        image.location = -1120,600-i*360
        link(layer.outputs[0],image.inputs[0])
        colours.append(image.outputs[0])
    weights = nodes.new('ShaderNodeVertexColor')
    weights.layer_name = 'Visibility'
    weights.location = -1160,930
    split = nodes.new('ShaderNodeSeparateXYZ')
    split.location = -870,930
    link(weights.outputs[0],split.inputs[0])
    detail = nodes.new('ShaderNodeMixRGB')
    detail.location = -860, 265
    link(split.outputs[2],detail.inputs[0])
    link(colours[0],detail.inputs[1])
    link(colours[3],detail.inputs[2])
    colour = detail.outputs[0]
    for i in range(2):
        mixer = nodes.new('ShaderNodeMixRGB')
        mixer.location = -730+i*205,440-i*120
        link(split.outputs[i],mixer.inputs[0])
        link(colour,mixer.inputs[1])
        link(colours[i+1],mixer.inputs[2])
        colour = mixer.outputs[0]
    # The source sheets are on white paper. Isolated samples of paper at
    # occlusion boundaries would otherwise light up in motion.
    bright = nodes.new('ShaderNodeMath')
    bright.operation = 'GREATER_THAN'
    bright.inputs[1].default_value = .72
    bright.location = -490, 710
    link(colour,bright.inputs[0])
    guard = nodes.new('ShaderNodeMixRGB')
    guard.location = -275,470
    guard.inputs[2].default_value = (.12,.105,.084,1)
    link(bright.outputs[0],guard.inputs[0])
    link(colour,guard.inputs[1])
    colour = guard.outputs[0]
    link(colour,bsdf.inputs[0])
    bump = nodes.new('ShaderNodeBump')
    bump.location = -250, -170
    bump.inputs['Distance'].default_value = .003
    bump.inputs['Strength'].default_value = .52
    link(colour,bump.inputs['Height'])
    link(bump.outputs[0],bsdf.inputs['Normal'])
    return mat


def character(team,root=ROOT,sheet=None):
    name = team.upper()+' | Patrol'
    with np.load(root/f'{team}-patrol.npz') as data:
        mesh = bpy.data.meshes.new(name)
        f = data['faces'].ravel()
        mesh.vertices.add(len(data['verts']))
        mesh.vertices.foreach_set('co',data['verts'].ravel())
        mesh.loops.add(len(f))
        mesh.loops.foreach_set('vertex_index',f)
        mesh.polygons.add(len(f)//3)
        mesh.polygons.foreach_set('loop_start',np.arange(0,len(f),3,dtype=np.int32))
        mesh.polygons.foreach_set('use_smooth',np.ones(len(f)//3,dtype=bool))
        mesh.update(calc_edges=True)
        for layer in ('front','back','side','weave'):
            uv = mesh.uv_layers.new(name=layer,do_init=False)
            uv.data.foreach_set('uv',data[layer][f].astype('f').ravel())
        arm = mesh.attributes.new(name='Sleeves',type='FLOAT',domain='POINT')
        arm.data.foreach_set('value',data['arms'].ravel())
        w = mesh.color_attributes.new(name='Visibility',domain='POINT',type='FLOAT_COLOR')
        w.data.foreach_set('color',data['weights'].ravel())
    mesh.materials.append(cloth(team,sheet))
    ob = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(ob)
    return ob


def place(ob,x=0,y=0,angle=0):
    ob.location = (x,y,0)
    ob.rotation_mode = "XYZ"
    ob.rotation_euler.z = radians(angle)
    return ob


def instance(ob,*args):
    copy = ob.copy()
    bpy.context.collection.objects.link(copy)
    return place(copy,*args)


def stage(scene, outdoor=False):
    tree = scene.world.node_tree
    if outdoor:
        env = next(n for n in tree.nodes if n.type=='TEX_ENVIRONMENT')
        env.image = bpy.data.images.load(str(CC0/'polyhaven/hdri/tiergarten/tiergarten_2k.hdr'))
        ground, t, bsdf = surface('Asphalt')
        path = CC0/'ambientcg/Gravel043'
        t.links.new(texture(t,next(path.glob('*_Color.jpg'))).outputs[0],bsdf.inputs[0])
        normal(t, bsdf, next(path.glob('*_NormalGL.jpg')), .44)
        tree.nodes['Background'].inputs[1].default_value = .68
    else:
        ground, _, _ = surface('Studio',(.18,.197,.2))
        tree.nodes['Background'].inputs[1].default_value = .81
    bpy.ops.mesh.primitive_plane_add(size=52 if outdoor else 300)
    floor = bpy.context.object
    floor.data.materials.append(ground)
    for corner in floor.data.uv_layers[0].data:
        corner.uv *= 16 if outdoor else 80
    if outdoor:
        floor.name = 'Verge'
    light((-3,-4,5),(0,0,1.1),4.5,360,(1.,.96,.86))
    light((3,2,4),(0,0,1.25),3,540,(.83,.92,1.))


def output(scene,key,save=False):
    scene.render.filepath = str(ROOT/(key+'.png'))
    if save:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/(key+'.blend')),relative_remap=False)
    bpy.ops.render.render(write_still=True)


def lineup(team, test=False):
    scene = start(1280 if test else 2160, 760 if test else 1280, 3 if test else 8)
    stage(scene)
    ob = character(team)
    place(ob,-1.28,0,0)
    instance(ob,-.41,0,39)
    instance(ob,.35,0,92)
    instance(ob,1.18,0,154)
    cam = aim((0,-8,1.16),(0,0,.93),82)
    cam.data.type='ORTHO'
    cam.data.ortho_scale = 3.45
    output(scene,team+('-check' if test else '-turn'),not test)



def study(test=False):
    scene = start(1344 if test else 2048,844 if test else 1300,4 if test else 12)
    stage(scene,True)
    place(character('adc'),-.35,.03,21)
    place(character('edp'),.37,0,-29)
    cam = aim((0,-3.6,1.64),(0,0,1.395),79)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.50
    cam.data.dof.aperture_fstop = 12.
    output(scene, 'detail-test' if test else 'detail',not test)

if __name__ == '__main__':
    if '--study' in sys.argv:
        study('--test' in sys.argv)
        sys.exit(0)
    for key in ['adc','edp']:
        if '--team' in sys.argv and sys.argv[sys.argv.index('--team')+1]!=key:
            continue
        lineup(key,'--test' in sys.argv)
