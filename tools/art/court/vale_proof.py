"""Fixed camera studies in the private BrodekVale Blender scene, on CPU."""
from pathlib import Path
import math
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from game_camera import config, framing
from vale_plan import height

# Focus XY in map metres, bearing from east towards north, height above focus.
SHOTS = {
    "cut": (286, 492, 158, 40),
    "basin": (750, 519, 164, 150),
    "plots": (500, 452, 116, 40),
    "village": (470, 460, 56, 150),
}


def render(folder, names):
    if not names or set(names) - SHOTS.keys():
        raise ValueError(f"Choose from {list(SHOTS)}")
    sc = bpy.context.scene
    cam = sc.camera
    bands, _, fov = config()
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 5
    sc.cycles.use_denoising = True
    sc.render.resolution_percentage = 100
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.image_settings.file_format = 'PNG'
    cam.data.type = 'PERSP'
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.clip_end = 4000
    cam.data.dof.use_dof = False
    sc.world.mist_settings.start = 100
    sc.world.mist_settings.depth = 2290
    for name in names:
        x, y, yaw, metres = SHOTS[name]
        distance, cam.data.lens, _ = framing(metres, bands, fov)
        a = math.radians(yaw)
        # Keep camera coordinates identical across versions, including the old grade.
        look = Vector((x, y, height(x, y)))
        cam.location = look + Vector((-distance*math.cos(a), -distance*math.sin(a), metres))
        cam.rotation_euler = (look-cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = str(folder / f"{name}-{metres}.png")
        bpy.ops.render.render(write_still=True)
