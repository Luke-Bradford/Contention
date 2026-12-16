"""Separate, non-uniform Mantaflow motion for two cosmetic hot-gas sources."""

from math import sin
from pathlib import Path
import sys

# Local space. X runs across the source, Y is downwind. The first eight
# layers are clearance under the opening. Grade and silhouette are applied
# in world space, after the bake.
SETS = {
    "crown": (
        (112, 96, 136),
        0.034,
        [
            (-0.46, 0.02, 0.143),
            (-0.30, -0.21, 0.122),
            (-0.12, -0.11, 0.205),
            (0.07, 0.10, 0.186),
            (0.16, -0.23, 0.093),
            (0.31, 0.00, 0.140),
            (0.51, 0.18, 0.081),
            (-0.41, 0.25, 0.107),
            (0.08, 0.32, 0.11),
        ],
    ),
    "skirt": (
        (112, 96, 88),
        0.026,
        [
            (-0.71, 0.15, 0.094),
            (-0.48, 0.19, 0.113),
            (-0.25, 0.14, 0.132),
            (-0.06, 0.04, 0.147),
            (0.12, -0.04, 0.094),
            (0.26, -0.12, 0.1),
            (0.42, -0.15, 0.147),
            (0.56, 0.06, 0.075),
            (0.64, 0.17, 0.098),
            (-0.32, -0.14, 0.10),
            (0.13, 0.21, 0.089),
            (-0.09, 0.28, 0.079),
        ],
    ),
}
NFRAME = 112


def bake(root, kind):
    import bpy

    shape, step, mouths = SETS[kind]
    path = root / kind
    path.mkdir(exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 26
    sc.frame_end = NFRAME
    dx, dy, dz = [n * step for n in shape]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, dz * 0.5 - 8 * step))
    domain = bpy.context.object
    domain.scale = (dx, dy, dz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    def fluid(ob, role):
        m = ob.modifiers.new(role, "FLUID")
        m.fluid_type = role
        bpy.context.view_layer.update()
        return m

    gas = fluid(domain, "DOMAIN").domain_settings
    gas.domain_type = "GAS"
    gas.resolution_max = max(shape)
    gas.time_scale = 1.14
    gas.timesteps_max = 6
    gas.vorticity = 0.89
    gas.beta = 1.37
    gas.alpha = -0.003
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 38
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.cache_type = "MODULAR"
    gas.cache_directory = str(path)
    gas.cache_data_format = "OPENVDB"
    gas.cache_frame_start, gas.cache_frame_end = 1, NFRAME
    tall = kind == "crown"
    for i, (x, y, r) in enumerate(mouths):
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=2, radius=r, location=(x, y - 0.31, 0.015)
        )
        ob = bpy.context.object
        ob.scale = (1.1, 1.0, 0.71)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        flow = fluid(ob, "FLOW").flow_settings
        flow.flow_type = "SMOKE"
        flow.flow_behavior = "INFLOW"
        flow.surface_distance = 0.52
        flow.volume_density = 1.0
        flow.use_initial_velocity = True
        flow.velocity_normal = 0.25
        for f in range(1, NFRAME + 4, 3):
            # Expanding and collapsing pockets sweep across an uneven lip.
            t = f * (0.145 if tall else 0.204)
            beat = (
                0.35
                + 0.31 * sin(t + 5 * x)
                + 0.24 * sin(0.47 * t + 3 * y)
                + 0.31 * sin(t * 1.71 + 4.3 * i)
            )
            beat = max(0.015, min(1.0, beat))
            flow.density = 0.06 + 0.91 * beat
            flow.temperature = 0.44 + 1.39 * beat
            flow.velocity_coord = (
                0.68 * sin(t * 0.63 + 2 * y) + 0.47 * sin(i * 2.54 - t),
                (0.67 if tall else 0.56)
                + 0.49 * sin(t * 0.71 - 2.1 * x)
                + 0.29 * sin(2 * i - t),
                (0.83 + 2.85 * beat) * (1.0 if tall else 0.63),
            )
            for attr in ("density", "temperature", "velocity_coord"):
                flow.keyframe_insert(data_path=attr, frame=f)
    sc.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(path / (kind + ".blend")))
    if bpy.ops.fluid.bake_data() != {"FINISHED"}:
        raise RuntimeError("Gas bake failed")


if __name__ == "__main__":
    folder, kind = sys.argv[sys.argv.index("--") + 1 :]
    if kind not in SETS:
        raise ValueError(kind)
    bake(Path(folder).resolve(strict=True), kind)
