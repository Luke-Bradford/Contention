"""Re-stage a single fictional vehicle on the Vale road. No changes to the input scenes."""

import json
from math import cos, sin, exp
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armour_motion import (
    HERE,
    SOURCE,
    COUNT,
    FPS,
    HITS,
    LEAD,
    REGION,
    travel,
    verify,
    digest,
)
from armour_bake import SHELL, split, ROT
from armour_roll import roller
from bodywork_stage import BASE
from exchange import weather, carrier
from game_camera import config, framing

BIND = BASE @ Matrix.Translation((-1.6, -1.82, -0.010))
CAMERAS = ("40", "150", "detail")


def decode(row):
    x, y, z, i, j, k, w = row
    return (
        ROT.inverted()
        @ Matrix.Translation((x, y, z))
        @ Quaternion((w, i, j, k)).to_matrix().to_4x4()
        @ ROT
    )


def ground(sc, parts, motion):
    # Level-road motion is portable. This particular gateway has a dipping shoulder.
    street = sc.objects["SM_ValeStreet"]
    matrix = street.matrix_world.inverted() @ BIND
    tree = BVHTree.FromObject(street, bpy.context.evaluated_depsgraph_get())
    inv = matrix.inverted()

    def z(x, y):
        point, *_ = tree.ray_cast(
            matrix @ Vector((x, y, 0.45)), matrix.to_3x3() @ Vector((0, 0, -1)), 1.0
        )
        if point is not None:
            return (inv @ point).z
        # Landform at the edge of this gravel apron.
        return -0.176 + 0.003 * (y + 5.0)

    tracks = {}
    for key, record in motion["loose"].items():
        pts = [v.co.copy() for v in parts[key].data.vertices]
        result = []
        for row in record["poses"]:
            mat = decode(row)
            points = [mat @ p for p in pts]
            clear = min(v.z for v in points)
            if clear < 0.6:
                change = clear - min(v.z - z(v.x, v.y) for v in points)
                mix = max(0.0, min(1.0, (0.6 - clear) / 0.43))
                mat.translation.z += change * mix * mix * (3 - 2 * mix)
            result.append(BIND @ mat)
        tracks[key] = result
    return tracks


def stain(sc, objects):
    pivot = bpy.data.objects.new("Wear centre", None)
    sc.collection.objects.link(pivot)
    weight = []
    # Centre soot on the opened side, broken up by grain in panel space.
    materials = {
        m for ob in objects if ob.type == "MESH" for m in ob.data.materials if m
    }
    for mat in materials:
        if not mat.use_nodes:
            continue
        tree = mat.node_tree
        shader = tree.nodes.get("Principled BSDF")
        if not shader:
            continue
        base = shader.inputs["Base Color"]
        loc = tree.nodes.new("ShaderNodeTexCoord")
        loc.object = pivot
        distance = tree.nodes.new("ShaderNodeVectorMath")
        distance.operation = "LENGTH"
        tree.links.new(loc.outputs["Object"], distance.inputs[0])
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 4.68
        noise.inputs["Detail"].default_value = 6.3
        noise.inputs["Roughness"].default_value = 0.66
        tree.links.new(loc.outputs["Object"], noise.inputs[0])
        vary = tree.nodes.new("ShaderNodeMath")
        vary.operation = "MULTIPLY_ADD"
        vary.inputs[1].default_value = 2.21
        tree.links.new(noise.outputs[0], vary.inputs[0])
        tree.links.new(distance.outputs["Value"], vary.inputs[2])
        mask = tree.nodes.new("ShaderNodeMapRange")
        mask.inputs[1].default_value = 2.72
        mask.inputs[2].default_value = 1.83
        tree.links.new(vary.outputs[0], mask.inputs[0])
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[2].default_value = (0.09, 0.074, 0.06, 1)
        if base.is_linked:
            tree.links.new(base.links[0].from_socket, mix.inputs[1])
        else:
            mix.inputs[1].default_value = base.default_value
        tree.links.new(mask.outputs[0], mix.inputs[0])
        tree.links.new(mix.outputs[0], base)
        weight.append(mask.inputs[4])

    def pose(sprung, f):
        pivot.matrix_world = sprung @ Matrix.Translation((1.42, -1.69, 1.48))
        for p in weight:
            p.default_value = max(0.0, min(1.0, (f - HITS[-1] + 1) / 5))

    return pose


def vehicle(sc, scene, motion, far):
    with bpy.data.libraries.load(str(scene)) as (src, dst):
        dst.objects = [
            k
            for k in src.objects
            if k.startswith(
                (
                    "Recessed wheels",
                    "Linked tread",
                    "Fixed |",
                    "Moving |",
                    "Draped open mesh",
                    "Hatch | Shut",
                    "Hatch surround",
                    "turret_pivot",
                )
            )
            or k == "weapon"
        ]
    body = []
    for ob in dst.objects:
        if not ob.get("motorpool"):
            continue
        sc.collection.objects.link(ob)
        ob.hide_render = False
        body.append(ob)
    sc.view_layers[0].update()
    roots = {
        ob: ob.matrix_world.copy()
        for ob in body
        if ob.parent is None and ob.name != SHELL
    }
    drive = {
        ob: roller(ob)
        for ob in roots
        if ob.name.startswith(("Recessed wheels", "Linked tread"))
    }
    if len(drive) != 4 or len(roots) != 5:
        raise ValueError([ob.name for ob in roots])
    parts, marks = split(sc)
    bind = {key: ob.matrix_world.copy() for key, ob in parts.items()}
    tracks = ground(sc, parts, motion)
    darken = stain(sc, body)
    if far is not None:
        from armour_far import preview

        distant = preview(far, parts, marks)

    def pose(f):
        position = BIND @ Matrix.Translation((travel(f), 0, 0))
        kick = sum(
            amp * sin(16 * t) * exp(-4.2 * t)
            for hit, amp in zip(HITS, (0.035, 0.025, 0.026, 0.34, 1.0), strict=True)
            for t in (max(0.0, (f - hit) / FPS),)
        )
        # The running gear stays on the road while the body rocks and settles.
        sink = min(1.0, max(0.0, (f - HITS[-1]) / 23))
        sprung = (
            position
            @ Matrix.Translation((0, 0.048 * kick, -0.043 * kick - 0.102 * sink))
            @ Matrix.Rotation(-0.051 * kick + 0.041 * sink, 4, "X")
        )
        darken(sprung, f)
        for ob, rest in roots.items():
            if ob in drive:
                drive[ob](travel(f))
                ob.matrix_world = position @ rest
            else:
                ob.matrix_world = sprung @ rest
        for name, part in parts.items():
            if name in tracks and f >= motion["loose"][name]["release"]:
                part.matrix_world = tracks[name][f - motion["loose"][name]["release"]]
            else:
                part.matrix_world = sprung @ bind[name]
        for (mark, _), start in zip(marks, HITS[:3], strict=True):
            mark.hide_render = f < start
            mark.matrix_world = sprung
        if far is not None:
            distant(f)

    return pose


def camera(sc, view, f):
    cam = sc.camera
    bands, _, fov = config()
    if view == "detail":
        t = f / (COUNT - 1)
        angle = 0.287 - 0.36 * sin(t * 3.14) + 0.072 * t
        focus = BIND @ Vector((travel(f) + 0.46, -1.3, 1.19))
        delta = Vector((sin(angle) * 11.2, -cos(angle) * 11.2, 3.38 + 2.65 * t))
        cam.data.lens = 36.5
    else:
        height = int(view)
        back, cam.data.lens, _ = framing(height, bands, fov)
        focus = BASE @ Vector((4.74, -1.6, 0.18))
        delta = Vector((sin(0.255) * back, -cos(0.255) * back, height))
    cam.location = focus + ROT @ delta
    cam.rotation_euler = (focus - cam.location).to_track_quat("-Z", "Y").to_euler()


def display(sc, view):
    sc.render.use_compositing = False
    sc.render.engine = "CYCLES"
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.cycles.samples = 7
    sc.cycles.max_bounces = 3
    sc.cycles.volume_bounces = 0
    sc.cycles.volume_step_rate = 1.3
    sc.cycles.volume_max_steps = 96
    sc.cycles.seed = 916
    sc.cycles.use_animated_seed = False
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    devices = prefs.get_devices_for_type("OPTIX")
    if any(d.type == "OPTIX" for d in devices):
        prefs.compute_device_type = "OPTIX"
        for device in devices:
            device.use = device.type == "OPTIX"
        sc.cycles.device = "GPU"
        sc.cycles.denoiser = "OPTIX"
    cam = sc.camera
    cam.data.dof.use_dof = False
    cam.data.clip_end = 4000
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36
    cam.data.type = "PERSP"
    weather(sc)
    sun = sc.objects["Sun"]
    sun.rotation_euler = (1.3, 0.06, 0.88)
    sun.data.energy = 2.38
    sun.data.angle = 0.09
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.61
    sc.view_settings.exposure = 0.44
    if view == "150":
        return
    # Cull only small, distant props beyond the frame.
    bpy.data.batch_remove(
        [
            o
            for o in sc.objects
            if o.type == "MESH"
            and o.parent is None
            and 95 < (o.matrix_world.translation - BASE.translation).length
            and o.matrix_world.translation.length > 35
            and max(o.dimensions) < 40
        ]
    )


def stage(court, view, distant=False):
    from armour_fx import effects

    folder = court / "Organic/Armour/Bodywork"
    model = court / "Field/Motorpool/Yard/adc_mbt.blend"
    if digest(model) != SOURCE:
        raise ValueError("Vehicle art changed")
    pins = json.loads((HERE / "exchange_takes.json").read_bytes())["stage"]
    for key in ("Organic/ValeOrganic.blend", "Field/Motorpool/Yard/edp_ifv.blend"):
        if digest(court / key) != pins[key]:
            raise ValueError("Stage changed")
    motion = verify(folder)
    bpy.ops.wm.open_mainfile(
        filepath=str(court / "Organic/ValeOrganic.blend"),
        load_ui=False,
        use_scripts=False,
    )
    sc = bpy.context.scene
    display(sc, view)
    tank = vehicle(sc, model, motion, folder.parent / "Far" if distant else None)
    origin, source = carrier(
        court, sc, [end - lag for end, lag in zip(HITS, LEAD, strict=True)]
    )
    local = json.loads((folder / "armour_parts.json").read_bytes())["contacts"]
    contacts = [
        BIND @ (Vector((travel(f), 0, 0)) + ROT.inverted().to_3x3() @ Vector(p))
        for f, p in zip(HITS, local, strict=True)
    ]
    fx = effects(sc, origin, contacts, view, BIND, folder.parent / "Air")

    def pose(f):
        tank(f)
        source(f)
        fx(f)
        camera(sc, view, f)

    return sc, pose


def render(court, view, name, frames, distant=False):
    if (
        view not in CAMERAS
        or not name.isidentifier()
        or any(i < 0 or i >= COUNT for i in frames)
    ):
        raise ValueError("View or frame")
    dest = court / "Organic/Armour" / name
    dest.mkdir(exist_ok=False)
    sc, pose = stage(court, view, distant)

    def save(f, label):
        pose(f)
        sc.render.filepath = str(dest / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)

    if view == "150" and not frames:
        save(0, "wide")
        x, y, w, h = REGION
        r = sc.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
        r.border_min_y, r.border_max_y = (
            (720 - y - h + 0.25) / 720,
            (720 - y + 0.25) / 720,
        )
    for f in frames or range(COUNT):
        save(f, f"{f:04}")


if __name__ == "__main__":
    root, view, name, *selected = sys.argv[sys.argv.index("--") + 1 :]
    distant = selected[:1] == ["--far"]
    render(
        Path(root).resolve(),
        view,
        name,
        list(map(int, selected[1:] if distant else selected)),
        distant,
    )
