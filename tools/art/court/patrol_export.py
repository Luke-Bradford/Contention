"""Make a smaller, portable rig and bind the material to one atlas per figure."""
from pathlib import Path
import json
import subprocess
import sys
from math import radians
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from patrol_render import start, character, ROOT, surface, stage, aim, place, output
from patrol_pose import bind, pose, vectors, portrait_camera


def reproject(mesh,team,root=ROOT):
    """Resample the four projections at the reduced surface.

    Collapse can extrapolate a seam past its source chart, especially on
    gloved fingers. Interpolate all four UVs from one source triangle.
    """
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc
    from mathutils import Vector
    with np.load(root/f'{team}-patrol.npz') as data:
        coords, triangles = data['verts'],data['faces']
        tree = BVHTree.FromPolygons(coords.tolist(),triangles.tolist(),all_triangles=True)
        ids,weights = [],[]
        for vertex in mesh.vertices:
            point,_,idx,_ = tree.find_nearest(vertex.co)
            face = triangles[idx]
            ids.append(face)
            weights.append(poly_3d_calc([Vector(v) for v in coords[face]],point))
        ids = np.array(ids)
        weights = np.array(weights,dtype='f')
        if not np.isfinite(weights).all() or np.max(abs(weights.sum(axis=1)-1))>.001:
            raise ValueError('Projection outside source triangle')
        loops = np.empty(len(mesh.loops),'i')
        mesh.loops.foreach_get('vertex_index',loops)
        for name in ('front','back','side','weave'):
            uv = np.einsum('nij,ni->nj',data[name][ids],weights)
            mesh.uv_layers[name].data.foreach_set('uv',uv[loops].astype('f').ravel())
        w = np.einsum('nij,ni->nj',data['weights'][ids],weights)
        mesh.color_attributes['Visibility'].data.foreach_set('color',w.astype('f').ravel())
        arm = np.sum(data['arms'][ids]*weights,axis=1)
        mesh.attributes['Sleeves'].data.foreach_set('value',arm.astype('f'))
    mesh.update()


def atlas(scene,ob,team,root=ROOT,size=2048):
    # Bake after reduction. All four source coordinates and the projection
    # weights remain on the reduced surface until both passes finish.
    mesh = ob.data
    uv = mesh.uv_layers.new(name='Atlas',do_init=False)
    mesh.uv_layers.active = uv
    uv.active_render = True
    loops = np.empty(len(mesh.loops),dtype='i')
    mesh.loops.foreach_get('vertex_index',loops)
    path = root/(team+'-atlas.npz')
    np.savez(path,verts=vectors(mesh),faces=loops.reshape(-1,3))
    python = 'D:/Contention/tools/img3d/trellis/code/venv/Scripts/python.exe'
    subprocess.run([python,str(Path(__file__).with_name('patrol_atlas.py')),str(path)],check=True)
    uv.data.foreach_set('uv',np.load(path.with_suffix('.npy')).astype('f').ravel())
    mesh.update()
    src = mesh.materials[0].node_tree
    sink = src.nodes['Material Output'].inputs['Surface']
    shader = src.nodes['Principled BSDF']
    emit = src.nodes.new('ShaderNodeEmission')
    src.links.new(shader.inputs[0].links[0].from_socket,emit.inputs[0])
    dest = src.nodes.new('ShaderNodeTexImage')
    src.nodes.active = dest
    scene.cycles.samples = 1
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = 'EXTEND'
    mat,tree,bsdf = surface(team.upper()+' | Baked uniform',rough=.82)
    for channel in ('color','normal'):
        pic = bpy.data.images.new(team+'-'+channel,width=size,height=size,alpha=False)
        if channel=='normal':
            pic.colorspace_settings.name = 'Non-Color'
        dest.image = pic
        src.links.new((emit if channel=='color' else shader).outputs[0],sink)
        bpy.ops.object.bake(type='EMIT' if channel=='color' else 'NORMAL',uv_layer='Atlas')
        pic.filepath_raw = str(root/(team+'-'+channel+'.png'))
        pic.file_format = 'PNG'
        pic.save()
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = pic
        tex.location = -710,350 if channel=='color' else -40
        if channel=='color':
            tree.links.new(tex.outputs[0],bsdf.inputs[0])
        else:
            bump = tree.nodes.new('ShaderNodeNormalMap')
            bump.location = -350,-100
            tree.links.new(tex.outputs[0],bump.inputs['Color'])
            tree.links.new(bump.outputs[0],bsdf.inputs['Normal'])
    mesh.materials[0] = mat
    while len(mesh.uv_layers)>1:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    mesh.color_attributes.remove(mesh.color_attributes['Visibility'])


def reduce(team):
    scene = start(800,800,1)
    ob = character(team)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    mod = ob.modifiers.new('Edge collapse','DECIMATE')
    mod.ratio = 24000/len(ob.data.polygons)
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    # Collapse leaves a few micron-wide edges around pack seams. Merge
    # them before charting so that every face has a finite UV footprint.
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=.00003)
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode='OBJECT')
    print('Reduced',team,len(ob.data.polygons),flush=True)
    reproject(ob.data,team)
    atlas(scene,ob,team)
    fig = bind(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.export_scene.gltf(filepath=str(ROOT/f'{team}.glb'),export_format='GLB',use_selection=True,
                              export_animations=False,export_tangents=True,export_extras=False)
    print('Exported',team,flush=True)


def import_actor(team):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(ROOT/f'{team}.glb'))
    fig, = [ob for ob in bpy.context.selected_objects if ob.type=='ARMATURE']
    ob, = [ob for ob in bpy.context.selected_objects if ob.type=='MESH']
    return fig,ob


def field_edges(ground):
    from field_studio import texture,CC0
    tree = ground.data.materials[0].node_tree
    node,link = tree.nodes.new,tree.links.new
    position = node('ShaderNodeNewGeometry').outputs['Position']
    split = node('ShaderNodeSeparateXYZ')
    link(position,split.inputs[0])
    def op(mode,a,b):
        m = node('ShaderNodeMath')
        m.operation = mode
        for i,s in enumerate((a,b)):
            if isinstance(s,float):
                m.inputs[i].default_value = s
            else:
                link(s,m.inputs[i])
        return m.outputs[0]
    rough = node('ShaderNodeTexNoise')
    link(position,rough.inputs[0])
    rough.inputs['Scale'].default_value = .35
    rough.inputs['Detail'].default_value = 5
    road = op('ABSOLUTE',op('SUBTRACT',split.outputs[1],1.4),0.)
    edge = op('ADD',road,op('MULTIPLY',rough.outputs[0],3.5))
    mix = node('ShaderNodeMixRGB')
    link(op('SUBTRACT',edge,5.2),mix.inputs[0])
    albedo = tree.nodes['Principled BSDF'].inputs[0]
    link(albedo.links[0].from_socket,mix.inputs[1])
    grass = texture(tree,next((CC0/'ambientcg/Grass004').glob('*_Color.jpg')))
    leaves = node('ShaderNodeMixRGB')
    leaves.blend_type = 'MULTIPLY'
    link(grass.outputs[0],leaves.inputs[1])
    link(rough.outputs[0],leaves.inputs[2])
    leaves.inputs[0].default_value = 1
    link(leaves.outputs[0],mix.inputs[2])
    link(mix.outputs[0],albedo)


def distance_trial():
    from math import tan
    from patrol_road import roadside, weather, parts
    scene = start(1920,1080,6)
    roadside(scene,True)
    ground = bpy.data.objects['Verge']
    ground.scale = (3,3,1)
    field_edges(ground)
    for obj in bpy.context.scene.objects:
        if obj.type=='LIGHT' and obj.data.type=='AREA':
            obj.hide_render = True
    for c in ground.data.uv_layers[0].data:
        c.uv *= 3
    for team,s in [('adc',-1),('edp',1)]:
        body, wheels, base = parts(team)
        weather(team,body,wheels)
        for ob in [body]+[w[0] for w in wheels]:
            ob.location.x += s*5.8
            ob.location.y += 2.4
        for i,style in enumerate(('stand','step','watch','stride','step','stand')):
            fig, _ = import_actor(team)
            place(fig,s*(2.4+i*1.36),(-1.54,-.52,-2.2,.17,-1.3,-.28)[i],(34,63,151,194,-19,98)[i]*s)
            pose(fig,style)
            if abs(fig.matrix_world.to_euler().z)<.1:
                raise ValueError('Check bearing after GLB import')
    for height,pitch in ((40,42.18),(90,50)):
        cam = aim((0,-height/tan(radians(pitch)),height),(0,0,0),36/(2*tan(radians(25))))
        cam.data.sensor_width = 36
        output(scene,'range'+str(height),height==40)


def check():
    from patrol_road import roadside
    scene = start(2048,1568,10)
    roadside(scene,False)
    stats = {}
    for i,team in enumerate(('adc','edp')):
        fig,ob = import_actor(team)
        mesh = ob.data
        count = len(mesh.polygons)
        xyz = vectors(mesh)
        mat = mesh.materials[0]
        images = [node.image for node in mat.node_tree.nodes if node.type=='TEX_IMAGE']
        if not (23000<=count<=24100 and len(mesh.uv_layers)==1 and len(images)==2
                and all(tuple(pic.size)==(2048,2048) for pic in images)
                and len(fig.pose.bones)==15 and all(v.groups for v in mesh.vertices)
                and np.isfinite(xyz).all() and 1.8<np.ptp(xyz[:,2])<1.91):
            raise ValueError('Reimport mismatch '+team)
        stats[team] = dict(triangles=count,vertices=len(mesh.vertices),bones=len(fig.pose.bones),
                           height=float(np.ptp(xyz[:,2])),bytes=(ROOT/f'{team}.glb').stat().st_size)
        place(fig,.48 if i else -.47,.09 if i else -.02,-14 if i else 14)
        pose(fig,'step' if not i else 'stand')
    portrait_camera()
    output(scene,'portable')
    (ROOT/'portable.json').write_text(json.dumps(stats,indent=2))
    print(stats,flush=True)


if __name__=='__main__':
    if '--check' not in sys.argv:
        for team in ('adc','edp'):
            reduce(team)
    check()
    distance_trial()
