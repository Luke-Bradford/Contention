"""Two Blender gas bakes for the fictional burnt vehicle. No game dependencies."""

from math import sin
from pathlib import Path
import sys

# World-space dimensions of the art domains, expressed as multiples of STEP.
SETUP = {
    "flame": ((132, 96, 144), 0.03125, 26, 120),
    "plume": ((128, 112, 144), 0.1, 13, 132),
}


def bake(directory, kind):
    import bpy

    if kind not in SETUP:
        raise ValueError(kind)
    shape, step, fps, frames = SETUP[kind]
    fire = kind == "flame"
    directory.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.frame_end = frames

    def box(xyz, dim, tilt=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=xyz, rotation=(0, tilt, 0))
        ob = bpy.context.object
        ob.scale = dim
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return ob

    def volume(ob, kind):
        mod = ob.modifiers.new(kind, "FLUID")
        mod.fluid_type = kind
        bpy.context.view_layer.update()
        return mod

    size = tuple(n * step for n in shape)
    domain = box((0, 0, size[2] * 0.5 - 12 * step), size)
    gas = volume(domain, "DOMAIN").domain_settings
    gas.domain_type = "GAS"
    gas.resolution_max = max(shape)
    gas.time_scale = 1.02 if fire else 1.36
    gas.timesteps_max = 5
    gas.vorticity = 0.86 if fire else 0.56
    gas.alpha = -0.003
    gas.beta = 1.13 if fire else 0.78
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 48 if fire else 78
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.burning_rate = 0.91
    gas.flame_vorticity = 0.81
    gas.flame_smoke = 0.67
    gas.cache_type = "MODULAR"
    gas.cache_directory = str(directory)
    gas.cache_data_format = "OPENVDB"
    gas.cache_frame_start, gas.cache_frame_end = 1, frames
    if fire:
        # An interrupted seam and a raised lip break the flow near its foot.
        for xyz, dim, tilt in (
            ((-0.8, 0.1, 0.03), (0.76, 1.1, 0.13), 0.16),
            ((0.08, 0.05, 0.10), (0.17, 1.2, 0.12), -0.20),
            ((0.86, -0.07, 0.02), (0.68, 0.93, 0.14), -0.13),
            ((-0.07, -0.42, 0.11), (1.59, 0.09, 0.22), 0.03),
        ):
            ob = box(xyz, dim, tilt)
            volume(ob, "EFFECTOR").effector_settings.surface_distance = 0.01
            ob.hide_render = True
    # Vary neighbouring inlets out of phase. Density and temperature are
    # artistic controls for the Mantaflow solve, independent of gameplay.
    for i, (x, y, r, amount) in enumerate(
        (
            (-0.29, 0.03, 0.145, 1.16),
            (0.31, -0.14, 0.158, 1.29),
            (0.37, 0.17, 0.105, 0.7),
            (-0.47, -0.29, 0.077, 0.58),
            (-0.18, 0.26, 0.093, 0.9),
        )
    ):
        pos = (x, y, 0.025) if fire else (x * 1.78, y * 1.9, 0.38)
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=2, radius=r * (1 if fire else 3.22), location=pos
        )
        ob = bpy.context.object
        ob.hide_render = True
        flow = volume(ob, "FLOW").flow_settings
        flow.flow_type = "BOTH" if fire else "SMOKE"
        flow.flow_behavior = "INFLOW"
        flow.surface_distance = 0.4
        flow.volume_density = 1.0
        flow.density = 0.51 if fire else 0.99
        flow.temperature = 1.03 if fire else 1.64
        flow.use_initial_velocity = True
        flow.velocity_normal = 0.18
        stride = 5 if fire else 4
        for frame in range(1, frames + stride, stride):
            pulse = (
                0.68
                + 0.29 * sin(frame * 0.24 + 2.18 * i)
                + 0.20 * sin(frame * 0.44 - 1.6 * i)
            )
            vx = 0.24 + 0.41 * sin(0.14 * frame + 1.29 * i)
            flow.velocity_coord = (
                vx,
                0.17 * sin(0.26 * frame + i),
                (0.66 + 1.24 * pulse) * (1 if fire else 2.2),
            )
            flow.keyframe_insert(data_path="velocity_coord", frame=frame)
            if fire:
                flow.fuel_amount = max(0.08, amount * pulse)
                flow.keyframe_insert(data_path="fuel_amount", frame=frame)
    sc.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(directory / (kind + ".blend")))
    if bpy.ops.fluid.bake_data() != {"FINISHED"}:
        raise RuntimeError(kind + " bake failed")


if __name__ == "__main__":
    output, layer = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(output).resolve() / layer, layer)
