"""Fixed-camera art comparison. Only the empty landscape is a background plate."""
import math,sys
from pathlib import Path
from random import Random
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from yard_data import OUT
from pool_review import stage,append,save
from patrol_render import surface,texture,light,aim
from pool_mesh import multiply


def landscape(t):
    image=texture(t,OUT/'autumn.png')
    t.links.new(t.nodes.new('ShaderNodeTexCoord').outputs['Window'],image.inputs[0])
    return image.outputs[0]


def field(sc):
    # Project the foreground on a physical receiver to retain contact shadows.
    floor=sc.objects['Verge']
    mat,t,p=surface('Ploughed earth',rough=.782)
    floor.data.materials[0]=mat
    col=landscape(t)
    t.links.new(multiply(t,col,(1.12,1.033,.981)),p.inputs[0])
    p.inputs['Specular IOR Level'].default_value=.042
    bump=t.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.804
    bump.inputs['Distance'].default_value=.037
    t.links.new(col,bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])
    floor.scale=(1.14,1.45,1)
    floor.location=(0,0,.018)
    t=sc.world.node_tree
    sky=t.nodes['Background']
    sky.inputs[1].default_value=.477
    mix=t.nodes.new('ShaderNodeMixShader')
    plate=t.nodes.new('ShaderNodeBackground')
    t.links.new(landscape(t),plate.inputs[0])
    plate.inputs[1].default_value=1.14
    t.links.new(t.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
    t.links.new(sky.outputs[0],mix.inputs[1])
    t.links.new(plate.outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],next(n for n in t.nodes if n.type=='OUTPUT_WORLD').inputs[0])
    # Uneven clods at the two contact lines, catching the same sky and sunlight.
    rng=Random(81)
    vs,fs=[],[]
    for i in range(1481):
        x=rng.uniform(-3.74,4.28)
        y=rng.choice([-1,1])*rng.gauss(1.847,.169)
        radius=.014+.087*rng.random()**2
        if abs(x)>2.95:radius*=.633
        k=len(vs)
        for z in (.0,.68):
            for n in range(6):
                a=n*math.pi/3
                r=radius*rng.uniform(.57,1.31)*(1-.64*z)
                vs.append((x+r*math.cos(a),y+r*math.sin(a),.012+radius*z*rng.uniform(.42,1.81)))
        for j in range(6):fs.append((k+j,k+(j+1)%6,k+6+(j+1)%6,k+6+j))
        fs.append(tuple(range(k+6,k+12)))
    mesh=bpy.data.meshes.new('Churned ground')
    mesh.from_pydata(vs,[],fs)
    mesh.materials.append(mat)
    sc.collection.objects.link(bpy.data.objects.new('Mud',mesh))


def shoot():
    sc=stage(True)
    parts=append(sc,'edp_mbt',0,0,0,0,OUT)
    for ob in parts:
        if ob.get('state') in ('open','closed'):
            ob.hide_render=ob.hide_viewport=ob['state']=='open'
    field(sc)
    sun=sc.objects['Sun']
    sun.rotation_euler=Vector((.23,.616,-.931)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=1.257
    sun.data.angle=.628
    sun.data.color=(.917,.958,1)
    light((4.2,-5.6,5.6),(0,0,1.448),6.3,474,(.968,.96,.898))
    light((-1.3,3.4,6.1),(0,0,1.4),7.4,605,(.823,.92,1))
    light((5.87,-2.93,1.62),(0.,0.,1.62),4.7,226,(1,.941,.863))
    cam=aim((14.7,-10.71,1.652),(.817,0,1.364),68)
    cam.data.dof.use_dof=False
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.151
    sc.render.resolution_x=2104
    sc.render.resolution_y=1076
    test='--preview' in sys.argv
    sc.cycles.samples=5 if test else 22
    sc.render.resolution_percentage=50 if test else 100
    if not test:
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'edp63-scene.blend'),relative_remap=False)
    save(sc,'edp63-render'+('-test' if test else ''),OUT)


if __name__=='__main__':shoot()
