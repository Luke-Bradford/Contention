"""Blender 5.3. Bake the moving column above a breached roof, with no horizontal weather wind."""
from math import sin
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_clock import VENTS

SHAPE = (96, 96, 192)
STEP = .16
LAST = 184


def bake(path):
    path.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 12
    scene.frame_end = LAST

    def fluid(obj, kind):
        mod = obj.modifiers.new(kind, "FLUID")
        mod.fluid_type = kind
        bpy.context.view_layer.update()
        return mod

    centre = (0., 0., (SHAPE[2]/2-5)*STEP)
    bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
    domain = bpy.context.object
    domain.scale = tuple(n*STEP for n in SHAPE)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    gas = fluid(domain, "DOMAIN").domain_settings
    gas.domain_type = "GAS"
    gas.resolution_max = max(SHAPE)
    gas.time_scale = 1.15
    gas.timesteps_max = 5
    gas.vorticity = .43
    gas.alpha = -.002
    gas.beta = 1.75
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 130
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.cache_type = "MODULAR"
    gas.cache_directory = str(path)
    gas.cache_data_format = "OPENVDB"
    gas.cache_frame_start, gas.cache_frame_end = 1, LAST

    # Preserve the spacing and source sizes at west_6. Let the engine supply wind shear.
    for i, (pos, radius, velocity, _, _) in enumerate(VENTS):
        xyz = (pos[0]-6.03, pos[1]+3.06, pos[2]-7.56+.4)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius*.82, location=xyz)
        flow = fluid(bpy.context.object, "FLOW").flow_settings
        flow.flow_type = "SMOKE"
        flow.flow_behavior = "INFLOW"
        flow.surface_distance = .35
        flow.volume_density = 1.
        flow.density = .93
        flow.temperature = 2.05
        flow.use_initial_velocity = True
        flow.velocity_normal = .12
        for frame in range(1, LAST+5, 4):
            pulse = 1.27+.36*sin(.33*frame+2.1*i)+.3*sin(.18*frame-1.4*i)
            flow.velocity_coord = (.34*sin(frame*.18-i), .48*sin(frame*.15+i), velocity[2]*pulse)
            flow.keyframe_insert(data_path="velocity_coord", frame=frame)
    scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(path/"column.blend"))
    if bpy.ops.fluid.bake_data() != {"FINISHED"}:
        raise RuntimeError("Roof smoke bake failed")


if __name__ == "__main__":
    bake(Path(sys.argv[sys.argv.index("--")+1]).resolve())
