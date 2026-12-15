"""Build the editable valley from the isolated map. Distances are in metres."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vale_plan import *
import bpy
from mathutils import Vector
from brodek_ground import setup,aim
import vale_land
from vale_views import VIEWS
def shoot(sc,name,quick=False):
    eye,look,lens=VIEWS[name]
    cam=aim(eye,look,lens or 50)
    cam.data.clip_end=4000
    cam.data.dof.use_dof=False
    cam.data.type='PERSP' if lens else 'ORTHO'
    cam.data.ortho_scale=1024
    sc.render.resolution_x,sc.render.resolution_y=(1920,1080) if lens else (2400,2400)
    if quick:sc.render.resolution_x//=2;sc.render.resolution_y//=2
    sc.cycles.samples=4 if quick else 16
    sc.world.mist_settings.start=100 if lens else 1800
    sc.world.mist_settings.depth=2290
    sc.render.filepath=str(OUT/(name+('-draft' if quick else '')+'.png'))
    bpy.ops.render.render(write_still=True)
def build():
    sc=setup()
    sc.cycles.device='CPU'
    sc.view_settings.exposure=.397
    sc.cycles.max_bounces=2
    sc.cycles.transparent_max_bounces=7
    bpy.ops.object.light_add(type='SUN',location=(380,200,230))
    sun=bpy.context.object
    sun.rotation_euler=Vector((1.154,.643,-.841)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.009
    sun.data.color=(1,.842,.628)
    sun.data.angle=.107
    sc.world.node_tree.nodes['Background'].inputs[1].default_value=.39
    from district import air
    air(sc)
    for node in sc.compositing_node_group.nodes:
        if node.type=='MIX':node.inputs[7].default_value=(.254,.292,.328,1)
    world=read(MAP/'map.json')
    layout=read(OUT/'layout.json')
    vale_land.earth(world,layout)
    vale_land.roadwork(world,layout)
    if '--bare' not in sys.argv:
        from vale_homes import village
        village(world,layout)
        if '--homes' not in sys.argv:
            from vale_woods import growth
            growth(world,layout)
    bpy.context.preferences.filepaths.save_version=0
    if '--quick' not in sys.argv:
        aim(*VIEWS['village'])
        sc.camera.data.clip_end=4000
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'BrodekVale.blend'),relative_remap=False)
    return sc

if __name__=='__main__':
    scene=build()
    for key in VIEWS:
        if '--only' not in sys.argv or key in sys.argv:shoot(scene,key,'--quick' in sys.argv)
