"""Fixed game-camera choreography of two outcomes in the Vale stage."""

from pathlib import Path
import sys
from math import cos, sin, exp, pi

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_stage import BASE, ROT  # noqa: E402
from cab_stage import rig  # noqa: E402
from exchange_timing import (  # noqa: E402
    CONTACTS,
    COUNT,
    FLIGHTS,
    FPS,
    REGION,
    DIVERGE,
    SOURCE,
    TAKES,
    frame,
    release,
    travel,
    path,
)
from game_camera import config, framing  # noqa: E402
from exchange_effects import rig_fx  # noqa: E402


class Drive:
    def __init__(self, take):
        if take not in TAKES:
            raise ValueError(take)
        self.broken = take == "stopped"
        self.axles = {}

    def x(self, f, start=None):
        if start is not None:
            return release(f, start, not self.broken)
        return travel(f, not self.broken)

    def pose(self, f):
        x, y, z, yaw, pitch = path(f, not self.broken)
        return (
            Matrix.Translation((x, y, z))
            @ Matrix.Rotation(yaw, 4, "Z")
            @ Matrix.Rotation(pitch, 4, "Y")
        )

    def roll(self, ob, f):
        if ob.name not in self.axles:
            self.axles[ob.name] = ob.location.copy()
        p = self.axles[ob.name]
        return (
            Matrix.Translation(p)
            @ Matrix.Rotation(self.x(f) / p.z, 4, "Y")
            @ Matrix.Translation(-p)
        )


def carrier(court, sc, departures=None):
    source = court / "Field/Motorpool/Yard/edp_ifv.blend"
    with bpy.data.libraries.load(str(source)) as (src, dest):
        keys = [
            key
            for key in src.objects
            if not key.startswith(
                ("Crew |", "Area", "Wayside", "Verge", "Camera", "Sun", "Light")
            )
        ]
        dest.objects = keys.copy()
    objects = []
    for ob in dest.objects:
        if ob.type in ("MESH", "EMPTY") and ob.get("motorpool") and not ob.hide_render:
            sc.collection.objects.link(ob)
            objects.append(ob)
    sc.view_layers[0].update()
    roots = {ob: ob.matrix_world.copy() for ob in objects if not ob.parent}
    if len(roots) < 6:
        raise ValueError("Missing carrier art")
    transform = BASE @ Matrix.Translation(SOURCE) @ Matrix.Rotation(pi - 0.062, 4, "Z")
    origin = transform @ Vector((1.89, 0, 2.56))

    if departures is None:
        departures = tuple(at - lag for at, lag in zip(CONTACTS, FLIGHTS, strict=True))

    def pose(f):
        sway = sum(
            sin(19 * t) * exp(-6.1 * t)
            for t in (max(0, f - at) / FPS for at in departures)
        )
        for ob, m in roots.items():
            fixed = ob.name.startswith(("Linked tread", "Recessed wheels"))
            kick = (
                Matrix.Identity(4)
                if fixed
                else Matrix.Translation((-0.087 * sway, 0, 0))
                @ Matrix.Rotation(-0.024 * sway, 4, "Y")
            )
            ob.matrix_world = transform @ kick @ m

    return origin, pose


def camera(sc, height):
    bands, _, fov = config()
    back, lens, _ = framing(height, bands, fov)
    cam = sc.camera
    cam.data.lens = lens
    focus = BASE @ Vector((5.78, 0.63, 0.17))
    cam.location = focus + ROT @ Vector((sin(0.12) * back, -cos(0.12) * back, height))
    cam.rotation_euler = (focus - cam.location).to_track_quat("-Z", "Y").to_euler()


def weather(sc):
    # Low autumn sun. Separate the two parked cars visually and introduce
    # coherent weather streaks and broken aggregate across the street.
    sun = sc.objects["Sun"]
    sun.rotation_euler = (1.13, 0, -0.81)
    sun.data.color = (1.0, 0.856, 0.713)
    sun.data.energy = 3.94
    sun.data.angle = 0.031
    sc.view_settings.exposure = 0.52

    def variation(mat, scale, stretch, bias, width):
        nt = mat.node_tree
        shader = nt.nodes.get("Principled BSDF")
        if not shader:
            return
        coord = nt.nodes.new("ShaderNodeNewGeometry")
        vector = nt.nodes.new("ShaderNodeVectorMath")
        vector.operation = "MULTIPLY"
        nt.links.new(coord.outputs["Position"], vector.inputs[0])
        vector.inputs[1].default_value = stretch
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 5.6
        noise.inputs["Roughness"].default_value = 0.72
        nt.links.new(vector.outputs[0], noise.inputs["Vector"])
        fade = nt.nodes.new("ShaderNodeMapRange")
        fade.inputs[1].default_value = 0.31
        fade.inputs[2].default_value = 0.69
        fade.inputs[3].default_value = bias - width
        fade.inputs[4].default_value = bias + width
        nt.links.new(noise.outputs[0], fade.inputs[0])
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        paint = shader.inputs["Base Color"]
        if paint.is_linked:
            nt.links.new(paint.links[0].from_socket, mix.inputs[1])
        else:
            mix.inputs[1].default_value = paint.default_value
        nt.links.new(fade.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs["Color"], paint)

    shop = sc.objects["vale_shop"]
    for slot in shop.material_slots:
        slot.material = slot.material.copy()
        material = slot.material
        variation(material, 0.53, (1.0, 1.0, 0.19), 0.83, 0.226)
        variation(material, 12.0, (1.0, 1.0, 1.0), 0.93, 0.246)
    for name, paint in zip(
        ("SM_saloon_parked.001", "SM_saloon_parked.002"),
        ((0.081, 0.119, 0.119), (0.176, 0.094, 0.051)),
        strict=True,
    ):
        car = sc.objects[name]
        car.data = car.data.copy()
        for i, tint in enumerate((paint, (0.032, 0.026, 0.023), (0.027, 0.043, 0.054))):
            slot = car.material_slots[i]
            mat = slot.material.copy()
            slot.material = mat
            mat.use_nodes = True
            shader = mat.node_tree.nodes.get("Principled BSDF")
            if not shader:
                continue
            pin = shader.inputs["Base Color"]
            for link in list(pin.links):
                mat.node_tree.links.remove(link)
            pin.default_value = (*tint, 1)
            shader.inputs["Roughness"].default_value = 0.17 if i == 2 else 0.58
            shader.inputs["Metallic"].default_value = 0.34
            variation(mat, 2.0, (1.0, 1.0, 0.75), 1.0, 0.39)
    street = sc.objects["SM_ValeStreet"]
    for slot in street.material_slots[:4]:
        mat = slot.material
        variation(mat, 0.91, (1.0, 0.27, 1.0), 0.98, 0.335)
        variation(mat, 10.5, (1.0, 1.0, 1.0), 1.0, 0.484)


def render(court, take, height, name, selected):
    drive = Drive(take)
    root = court / "Organic"
    if height not in (40, 150) or not name.isidentifier():
        raise ValueError((height, name))
    folder = root / "Exchange" / name
    folder.mkdir(parents=True, exist_ok=False)
    sc, body = rig(court, root / "CabFire", height, height == 40, drive)
    origin, source = carrier(court, sc)
    weather(sc)
    fx = rig_fx(sc, origin, drive, height)
    sc.cycles.samples = 7
    sc.cycles.volume_step_rate = 2.0
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    # The second take shares the first 58 frames. Render all changing
    # elements in 3D, and reuse only the static outer village at 150 m.
    if height == 150 and not selected:
        if drive.broken:
            body(frame(0))
            source(frame(0))
            fx(frame(0))
            camera(sc, height)
            sc.render.filepath = str(folder / "wide.png")
            bpy.ops.render.render(write_still=True, scene=sc.name)
        distant = [
            o
            for o in sc.objects
            if o.type == "MESH"
            and o.parent is None
            and (o.matrix_world.translation - BASE.translation).length > 78
            and o.matrix_world.translation.length > 35
            and max(o.dimensions) < 40
        ]
        bpy.data.batch_remove(distant)
        x, y, w, h = REGION
        r = sc.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
        r.border_min_y, r.border_max_y = (
            (720 - y - h + 0.25) / 720,
            (720 - y + 0.25) / 720,
        )
    begin = 0 if drive.broken else DIVERGE
    for index in selected or range(begin, COUNT):
        f = frame(index)
        body(f, later=False)
        source(f)
        fx(f)
        camera(sc, height)
        sc.render.filepath = str(folder / f"{index:04}.png")
        bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == "__main__":
    folder, take, h, name, *frames = sys.argv[sys.argv.index("--") + 1 :]
    render(Path(folder).resolve(), take, int(h), name, [int(s) for s in frames])
