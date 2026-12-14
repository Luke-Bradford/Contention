"""Dress the existing Patrol rigs with independently reconstructed heads."""
from math import radians, sqrt
from pathlib import Path
import sys
import bmesh
import bpy
from mathutils import Matrix, Vector, Euler

sys.path.insert(0,str(Path(__file__).resolve().parent))
from patrol_render import start, stage, character, aim, place, ROOT, light, surface, texture, normal
from patrol_export import atlas, reproject, import_actor
from patrol_pose import pose
from patrol_road import roadside

OUT = ROOT.parent/'Column'
PROPS = Path('D:/Contention/work/assets-r15-soldiers')
LOOKS = ('Open','Scrim','Goggles')


def head_mesh(team,i):
    return character(team+str(i),OUT,OUT/(team+'-shell.png'))


def prepare(scene,ob,key):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    mod = ob.modifiers.new('Reduce helmet','DECIMATE')
    mod.ratio = 8400/len(ob.data.polygons)
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=.00007)
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode='OBJECT')
    reproject(ob.data,key,OUT)
    atlas(scene,ob,key,OUT,1024)
    print('Baked',key,len(ob.data.polygons),flush=True)


def attach(ob,fig,bone):
    ob.parent = fig
    ob.vertex_groups.new(name=bone).add(list(range(len(ob.data.vertices))),1.,'REPLACE')
    mod = ob.modifiers.new('Follow '+bone,'ARMATURE')
    mod.object = fig


def separate_cloth(body):
    """Treat UV splits as neighbours. Keep the glove influence off the thigh."""
    import numpy as np
    from patrol_pose import vectors
    from collections import defaultdict
    mesh = body.data
    points,idx = np.unique(vectors(mesh),axis=0,return_inverse=True)
    idx = idx.ravel()
    edges = idx[np.array([edge.vertices[:] for edge in mesh.edges])]
    edges = np.concatenate([edges,edges[:,::-1]])
    graph = defaultdict(list)
    for a,b in edges:
        if points[a,2]<1.16 and points[b,2]<1.16:
            graph[a].append(b)
    sleeves = set()
    queue = list(np.flatnonzero((abs(points[:,0])>.30)&(points[:,2]<1.13)))
    while queue:
        key = queue.pop()
        if key in sleeves:
            continue
        sleeves.add(key)
        queue.extend(graph[key])
    w = np.zeros((len(points),len(body.vertex_groups)))
    for vertex,k in zip(mesh.vertices,idx):
        for g in vertex.groups:
            w[k,g.group]=g.weight
    for k,(x,y,z) in enumerate(points):
        if z>=1.16 or k in sleeves:
            continue
        side = '.R' if x<0 else '.L'
        for key in ('Arm','Forearm','Glove'):
            src = body.vertex_groups[key+side].index
            dest = body.vertex_groups['Thigh'+side if z<.95 else 'Hips'].index
            w[k,dest] += w[k,src]
            w[k,src] = 0
    # Blend across the sewn shoulder seam without smearing over knee pads.
    select = (points[:,2]>1.16)&(points[:,2]<1.51)&(abs(points[:,0])>.115)
    a,b = edges.T
    degree = np.maximum(1,np.bincount(a,minlength=len(w)))[:,None]
    for _ in range(6):
        smoothed = np.zeros_like(w)
        np.add.at(smoothed,a,w[b])
        w[select] = (.33*w+.67*smoothed/degree)[select]
    w[w<.008] = 0.
    w /= w.sum(axis=1,keepdims=True)
    assert np.isfinite(w).all()
    for j,g in enumerate(body.vertex_groups):
        g.remove(list(range(len(idx))))
        values = np.rint(w[idx,j]*255).astype('i')
        for v in np.unique(values):
            if v>0:
                g.add(np.flatnonzero(values==v).tolist(),float(v)/255.,'REPLACE')


def proportions(head,team,i,size):
    """Preserve the scarf socket while bringing the jaw clear of the collar."""
    from patrol_pose import vectors,ramp
    import numpy as np
    xyz = vectors(head.data)
    top = 1.835 if team=='adc' else 1.826
    z = xyz[:,2]
    neck = ramp(z,top-.300,top-.246)
    gap = (1-size)
    # Shorter masked chins, slightly narrower jaw than crown. Preserve the
    # original width at the scarf to avoid opening a hole into the jacket.
    jaw = ramp(z,top-.138,top-.238)*neck
    # Tuck the underside of the cloth into the scarf. On the goggled
    # profiles the original mask carried the nose plane down to the chest.
    under = ramp(z,top-.162,top-.282)*ramp(xyz[:,1],-.04,-.123)
    tuck = (0,.008,.014 if team=='adc' else .019)[i]
    xyz[:,0] *= 1-gap*neck-.036*jaw
    xyz[:,1] = (xyz[:,1]+.017)*(1-gap*neck)-.017+.004*jaw
    z += (top-.086-z)*gap*neck
    xyz[:,1] += tuck*under
    z += (.006 if i else 0)*jaw+tuck*under
    z -= (.005 if team=="adc" else .002)*neck
    head.data.vertices.foreach_set('co',xyz.astype('f').ravel())
    head.data.update()


def compare(team):
    scene = start(1800,900,6)
    stage(scene,True)
    for i,v in enumerate((1.,.90,.83)):
        fig,_,head = costume(team,1,False,v)
        accessory = prop(team)
        accessory.data.transform(carry(team,1) @ accessory.matrix_world)
        accessory.matrix_world = Matrix.Identity(4)
        attach(accessory,fig,'Spine')
        place(fig,(i-1)*1.165-.106,0,8)
        bearing(fig,team,1,'stand')
    cam = aim((0,-7,1.35),(0,0,.9),78)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 3.92
    view(scene,team+'-compare')


def costume(team,i,bake=False,size=.90):
    fig,body = import_actor(team)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    # End the previous skin inside the new scarf. Keep the shoulder and
    # upper rim of the existing collar, including the rear rucksack straps.
    cutoff = 1.595 if team=='adc' else 1.568
    # Slice across triangle interiors. UV splits also create boundary
    # edges so using boundary status alone leaves spikes on the collar.
    bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],
                           plane_co=(0,0,cutoff),plane_no=(0,0,1),clear_outer=True)
    for v in bm.verts:
        if v.co.z>cutoff-.019:
            band = min(1.,(v.co.z-cutoff+.019)/.019)
            v.co.x *= 1-.54*band
            v.co.y *= 1-.55*band
            v.co.z -= .008*band
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    separate_cloth(body)
    head = head_mesh(team,i)
    if bake:
        prepare(bpy.context.scene,head,team+str(i))
    proportions(head,team,i,size)
    attach(head,fig,'Head')
    head.name = team.upper()+' | '+LOOKS[i]
    return fig,body,head


def view(scene,key,save=False):
    scene.render.filepath = str(OUT/(key+'.png'))
    if save:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),relative_remap=False)
    bpy.ops.render.render(write_still=True)


def imported(team,i):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(OUT/(team+str(i)+'.glb')))
    fig, = [ob for ob in bpy.context.selected_objects if ob.type=='ARMATURE']
    meshes = [ob for ob in bpy.context.selected_objects if ob.type=='MESH']
    if len(meshes)!=3 or len(fig.pose.bones)!=15:
        raise ValueError('Bad variant')
    return fig


def portraits(team,test):
    scene = start(1488 if test else 2240,740 if test else 1120,4 if test else 12)
    stage(scene,True)
    for i in range(3):
        fig,body,head = costume(team,i)
        place(fig,(i-1)*.55,0,(12,-22,51)[i])
    cam = aim((0,-3.2,1.675),(0,0,1.49),69)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.12
    cam.data.dof.aperture_fstop = 14.
    view(scene,team+('-fit' if test else '-faces'),not test)


def prop(team):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.fbx_import(filepath=str(PROPS/('rifle_'+team+'.fbx')))
    ob, = bpy.context.selected_objects
    mat,t,shader = surface('Carried prop',rough=.6)
    path = PROPS/'textures'
    tone = t.nodes.new('ShaderNodeMixRGB')
    tone.blend_type = 'MULTIPLY'
    tone.inputs[0].default_value = 1
    tone.inputs[2].default_value = (.34,.33,.30,1.)
    t.links.new(texture(t,path/(team+'_kit_BaseColor.png')).outputs[0],tone.inputs[1])
    t.links.new(tone.outputs[0],shader.inputs[0])
    shader.inputs['Metallic'].default_value = .33
    normal(t,shader,path/(team+'_kit_Normal.png'),.55)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def carry(team,i):
    # Chest-local art poses, rest coordinates in metres.
    p = ((-.113,-.261,1.223),(-.095,-.265,1.204),(-.109,-.255,1.259))[i]
    return Matrix.Translation(Vector(p)) @ Euler((0,radians((26,15,39)[i]),radians((4,1,-1)[i]))).to_matrix().to_4x4()


def dressed(team,i,bake):
    fig,body,head = costume(team,i,bake)
    ob = prop(team)
    ob.data.transform(carry(team,i) @ ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    attach(ob,fig,'Spine')
    if bake:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in (fig,body,head,ob):
            obj.select_set(True)
        bpy.context.view_layer.objects.active = fig
        bpy.ops.export_scene.gltf(filepath=str(OUT/(team+str(i)+'.glb')),export_format='GLB',
                                  use_selection=True,export_animations=False,export_tangents=True)
    return fig


def arm_pose(fig,suffix,elbow,wrist,glove):
    # A static two-link pose for each arm. Hand position remains relative
    # to the same local chest frame when the whole character changes pose.
    joints = fig.pose.bones
    chest = joints['Spine'].matrix @ joints['Spine'].bone.matrix_local.inverted()
    for name,root,end in [('Arm',None,elbow),('Forearm',elbow,wrist),('Glove',wrist,glove)]:
        p = joints[name+suffix]
        origin = p.bone.head_local
        pt = root or origin
        axis = p.bone.tail_local-origin
        transform = axis.rotation_difference(end-pt).to_matrix().to_4x4()
        p.matrix = chest @ Matrix.Translation(pt) @ transform @ Matrix.Translation(-origin) @ p.bone.matrix_local
        bpy.context.view_layer.update()


def bearing(fig,team,i,style):
    pose(fig,style)
    rest = carry(team,i)
    for s,side in ((-1,'.R'),(1,'.L')):
        arm = fig.pose.bones['Arm'+side].bone
        fore = fig.pose.bones['Forearm'+side].bone
        centre = rest @ Vector((.001,-.023,.026) if s<0 else ((.306,.297,.287)[i],-.022,.058))
        direction = Vector((.072,-.03,-.043) if s<0 else (-.028,-.045,.054)).normalized()
        wrist = centre-direction*.063
        shoulder = arm.head_local
        # Bend toward a pole outside the torso, preserving both lengths.
        rel = wrist-shoulder
        d = rel.length
        direction_axis = rel.normalized()
        pole = Vector((s*.68,.12,-1))
        pole = (pole-direction_axis*pole.dot(direction_axis)).normalized()
        alpha = (arm.length**2-fore.length**2+d*d)/(2*d)
        elbow = shoulder+direction_axis*alpha+pole*sqrt(max(0,arm.length**2-alpha**2))
        arm_pose(fig,side,elbow,wrist,centre)
    head = fig.pose.bones['Head']
    basis = head.bone.matrix_local.to_3x3()
    turn = (2,-3,-7)[i]
    head.rotation_quaternion = (basis.transposed() @ Euler(tuple(map(radians,(-1+i*2,1-i,turn)))).to_matrix() @ basis).to_quaternion()
    h = (1,.963,1.018)[i]
    fig.scale = ((1,1.045,.96)[i],(1.,1.025,.98)[i],h)
    fig.location.z *= h
    bpy.context.view_layer.update()


def cast(team,test,bake=False):
    scene = start(1420 if test else 2160,975 if test else 1480,4 if test else 10)
    roadside(scene,False)
    for i in range(3):
        fig = dressed(team,i,bake) if test or bake else imported(team,i)
        place(fig,(i-1)*.859,(.27,.02,.16)[i],(17,-20,24)[i])
        bearing(fig,team,i,('step','stand','stride')[i])
    cam = aim((0,-5.6,1.27),(0,0,.935),68)
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=5.53
    cam.data.dof.aperture_fstop=10
    view(scene,team+('-study' if test else '-stage' if bake else '-squad'),not test and not bake)


if __name__=='__main__':
    for team in ('adc','edp'):
        if '--team' in sys.argv and team!=sys.argv[sys.argv.index('--team')+1]:
            continue
        if '--compare' in sys.argv:
            compare(team)
        elif '--portraits' in sys.argv:
            portraits(team,'--test' in sys.argv)
        else:
            cast(team,'--test' in sys.argv,'--bake' in sys.argv)
