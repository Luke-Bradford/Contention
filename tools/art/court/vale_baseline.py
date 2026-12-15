"""Render the #915 focus points, yaw and pitches in the private Blender scene."""
import math

import bpy
from mathutils import Vector

from game_camera import config
from vale_plan import height

# CameraLook points, height and downward pitch from the five #915 shots.
POSES = {
    'vale_01_village_40': (510, 500, 40, 52),
    'vale_02_street_5m': (515, 440, 5, 8),
    'vale_03_churchyard_5m': (500, 560, 5, 8),
    'vale_04_churchyard_40': (475, 531, 40, 52),
    'vale_05_lowsun_150': (510, 510, 150, 52),
}


def render(folder):
    folder.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    cam = scene.camera
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.image_settings.file_format = 'PNG'
    scene.world.mist_settings.start = 100
    scene.world.mist_settings.depth = 2290
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.type = 'PERSP'
    cam.data.clip_end = 4000
    cam.data.dof.use_dof = False
    bands, _, fov = config()
    cam.data.lens = 18/math.tan(math.radians(fov/2))
    for key, (x, y, requested, pitch) in POSES.items():
        # CameraHeight passes through ZoomHeight, even under a pitch override.
        metres = max(bands[0][0], min(bands[-1][0], requested))
        focus = Vector((x, y, height(x, y)))
        cam.location = focus + Vector((0, -metres/math.tan(math.radians(pitch)), metres))
        cam.rotation_euler = (focus-cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(folder/(key+'.png'))
        bpy.ops.render.render(write_still=True)
