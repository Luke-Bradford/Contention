"""Bake two scales of the same illustrative house fire. Isolated private cache only."""

from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_clock import ROOM, PLUME, HEARTHS, VENTS, COUNT, FPS, WALLS


def cube(pos, size, angle=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos, rotation=angle)
    part = bpy.context.object
    part.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return part


def fluid(part, kind):
    m = part.modifiers.new(kind, "FLUID")
    m.fluid_type = kind
    bpy.context.view_layer.update()
    return m


def bake(root, side):
    column = side == "Plume"
    if side not in ("Plume", "Room"):
        raise ValueError(side)
    origin, span, step, start = PLUME if column else ROOM
    path = root / side
    path.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_end = COUNT - start
    domain = cube(tuple(a + b / 2 for a, b in zip(origin, span, strict=True)), span)
    gas = fluid(domain, "DOMAIN").domain_settings
    gas.domain_type = "GAS"
    gas.resolution_max = round(max(span) / step)
    gas.time_scale = 1.12 if column else 1.0
    gas.timesteps_max = 4
    gas.vorticity = 0.69
    gas.alpha = -0.006
    gas.beta = 2.1 if column else 1.19
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 73 if column else 54
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.burning_rate = 0.83
    gas.flame_vorticity = 0.82
    gas.flame_smoke = 0.73
    gas.cache_type = "MODULAR"
    gas.cache_directory = str(path)
    gas.cache_data_format = "OPENVDB"
    gas.cache_frame_start, gas.cache_frame_end = 1, sc.frame_end
    if not column:
        for p in WALLS:
            part = cube(*p)
            part.hide_render = True
            fluid(part, "EFFECTOR").effector_settings.surface_distance = 0.015
    for position, radius, velocity, fuel, intervals in VENTS if column else HEARTHS:
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=2, radius=radius, location=position
        )
        flow = fluid(bpy.context.object, "FLOW").flow_settings
        flow.flow_type = "BOTH" if fuel else "SMOKE"
        flow.flow_behavior = "INFLOW"
        flow.surface_distance = 0.51
        flow.volume_density = 1.0
        flow.density = 0.82 if column else (0.37 if fuel else 0.49)
        flow.temperature = 1.69 if column else 1.21
        flow.fuel_amount = fuel
        flow.use_initial_velocity = True
        flow.velocity_normal = 0.39
        flow.velocity_coord = velocity
        flow.use_inflow = False
        flow.keyframe_insert(data_path="use_inflow", frame=1)
        for lo, hi in intervals:
            for f, enabled in ((lo, True), (hi + 1, False)):
                flow.use_inflow = enabled
                flow.keyframe_insert(data_path="use_inflow", frame=f - start + 1)
    sc.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(path / (side + ".blend")))
    if bpy.ops.fluid.bake_data() != {"FINISHED"}:
        raise RuntimeError(side)


if __name__ == "__main__":
    root, side = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(root).resolve(), side)
