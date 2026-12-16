"""Render the contact and aftermath study in the existing Vale stage.

All events are art cues. The two views share the same world-space motion.
"""

import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from game_camera import framing, config  # noqa: E402
from street_timing import BEATS, FPS, FRAMES, REGION, plate  # noqa: E402
from street_damage import (  # noqa: E402
    Chips,
    BRICK,
    STONE,
    BOARD,
    TILE,
    TAR,
    LOAM,
    SOD,
    fracture,
    digest,
    original,
)

CENTRE = Vector((493, 574, 11.8))
SOURCE = (
    Vector((503.1, 572, 11.946)),
    Vector((495, 579.1, 11.866)),
    Vector((490.04, 574.5, 16.13)),
    Vector((489.82, 574.4, 17.87)),
)


def setup(root, height, width, samples):
    bpy.ops.wm.open_mainfile(
        filepath=str(root / "ValeOrganic.blend"), load_ui=False, use_scripts=False
    )
    sc = bpy.context.scene
    # Fixed view. Prune only small, distant dressing outside both the frame
    # and its near shadow casters. Leave large terrain and street meshes.
    far = [
        b
        for b in sc.objects
        if b.type == "MESH"
        and b.parent is None
        and (b.matrix_world.translation - CENTRE).length > 2 * height + 38
        and b.matrix_world.translation.length > 35
        and max(b.dimensions) < 40
    ]
    bpy.data.batch_remove(far)
    sc.render.engine = "CYCLES"
    sc.render.resolution_percentage = 100
    sc.render.resolution_x, sc.render.resolution_y = width, width * 9 // 16
    sc.render.use_persistent_data = True
    sc.render.use_compositing = False
    sc.cycles.use_denoising = True
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.max_bounces = 3
    sc.cycles.seed = 916
    sc.cycles.volume_step_rate = 3.1
    sc.cycles.volume_max_steps = 83
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if any(d.type == "OPTIX" for d in prefs.get_devices_for_type("OPTIX")):
        prefs.compute_device_type = "OPTIX"
        for dev in prefs.get_devices_for_type("OPTIX"):
            dev.use = dev.type == "OPTIX"
        sc.cycles.device = "GPU"
        sc.cycles.denoiser = "OPTIX"
    cam = sc.camera
    cam.data.dof.use_dof = False
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36
    cam.data.clip_end = 3000
    bands, _, fov = config()
    back, cam.data.lens, _ = framing(height, bands, fov)
    a = math.radians(-28)
    cam.location = CENTRE + Vector((math.cos(a) * back, math.sin(a) * back, height))
    cam.rotation_euler = (CENTRE - cam.location).to_track_quat("-Z", "Y").to_euler()
    return sc


def site(sc, root, distant=False):
    ref = sc.objects["west_6"]
    ref.hide_render = True
    for ch in ref.children:
        ch.hide_render = True
    mats = list(ref.data.materials) + [bpy.data.materials["Oxidised zinc"], fracture()]
    kit = root / "StreetDamage" / "Kit"
    bodies = [original(root)]
    near = json.loads((kit / "street.json").read_text())["meshes"]
    if distant:
        extra = json.loads((kit / "finish.json").read_text())
        if extra["street"] != digest(kit / "street.json"):
            raise ValueError("Rebuild the reduced states")
        by_parent = {s["near"]: s for s in extra["meshes"] if "near" in s}
        near = [by_parent[s["sha256"]] for s in near]
    for spec in near:
        f = kit / (spec["name"] + ".fbx")
        if digest(f) != spec["sha256"]:
            raise ValueError(f)
        bpy.ops.wm.fbx_import(filepath=str(f), import_colors="LINEAR", use_anim=False)
        (ob,) = bpy.context.selected_objects
        bodies.append(ob)
    for ob in bodies[:3]:
        ob.location = ref.location
        for key in ("Weather", "Ridge"):
            ob[key] = ref[key]
        for i in range(len(ob.data.materials)):
            ob.data.materials[i] = mats[i]
    for ob, p in zip(bodies[3:], SOURCE[:2], strict=True):
        ob.data.materials[0] = mats[-1]
        ob.location = p
        ob.rotation_euler.y = 0.012

    def state(f):
        for ob, visible in zip(
            bodies,
            [
                f < BEATS["facade"],
                BEATS["facade"] <= f < BEATS["fall"],
                f >= BEATS["fall"],
                f >= BEATS["road"],
                f >= BEATS["verge"],
            ],
            strict=True,
        ):
            ob.hide_render = not visible

    return state


def fragments(sc):
    rng = random.Random(965)
    r = rng.uniform
    # Reuse meshes for chips of the same material. Sharp, thin pavement
    # plates skip along the road, damp turf clumps drop close to the verge.
    library = {}
    for i, col in enumerate([TAR, LOAM, SOD, STONE, BRICK, BOARD, TILE]):
        mesh = Chips(991 + i)
        mesh.block((0, 0, 0), (1, 1, 1), col, rough=0.035 if col == BOARD else 0.168)
        sample = mesh.make("Debris")
        library[col] = sample.data
        bpy.data.objects.remove(sample, do_unlink=True)
    items = []
    for idx, (p, count) in enumerate(zip(SOURCE, [126, 183, 132, 154], strict=True)):
        for k in range(count):
            a = r(0, math.tau) if idx < 2 else r(-1.24, 1.24)
            start = p.copy()
            col = rng.choice(
                [
                    (TAR, TAR, TAR, STONE),
                    (SOD, LOAM, LOAM, LOAM),
                    (STONE, BRICK, BRICK, BOARD),
                    (TILE, TILE, BRICK, STONE),
                ][idx]
            )
            u = rng.random()
            delay = r(0, 0.084)
            speed = r(1.43, 7.13)
            rise = r(1.1, 8.3) * (1 - 0.48 * u)
            s = 0.023 + 0.227 * u**2
            size = (s, s * 0.81, s * (0.24 if idx == 0 else 0.69))
            if idx < 2:
                start += Vector((r(-0.53, 0.53), r(-0.6, 0.6), 0.13))
                if k % 9 == 0:
                    rise *= 1.47
                    speed *= 0.5
            else:
                start += Vector((0.17, r(-1.62, 1.62), r(-0.9, 0.81)))
                speed *= 0.77
                rise *= 0.47
                size = (s * 1.58, s, s * 0.51)
                if idx == 3:
                    delay *= 4
                    # Loose leaders followed by heavier lengths of gutter and lath.
                    speed *= 0.59
                    rise *= 0.41
                    if k < 9:
                        col = BOARD
                        size = (r(0.95, 2.51), 0.12, 0.105)
                        start.y += r(-0.87, 0.61)
                elif col == BOARD:
                    size = (r(0.21, 0.85), 0.052, 0.061)
            drift = Vector((math.cos(a), math.sin(a), 0)) * speed
            ob = bpy.data.objects.new("Chip", library[col])
            sc.collection.objects.link(ob)
            ob["event"] = idx
            ob.scale = size
            roll = Vector((r(-10, 10), r(-8, 8), r(-10, 10)))
            final = Vector((r(-0.08, 0.08), r(-0.039, 0.039), r(0, math.tau)))
            items.append(
                (
                    ob,
                    list(BEATS.values())[idx] / FPS + delay,
                    start,
                    drift,
                    rise,
                    roll,
                    final,
                    idx,
                )
            )

    def pose(f):
        for ob, begin, p, v, w, spin, rot, idx in items:
            t = f / FPS - begin
            ob.hide_render = t < 0
            if t < 0:
                continue
            # Solve first contact and one lower bounce, then damp the slide.
            floor = (11.94 if idx == 0 else 11.87) + ob.scale.z * 0.45
            speed = math.sqrt(w * w + 19.62 * (p.z - floor))
            hit = (w + speed) / 9.81
            bounce = speed * (0.19 if idx != 1 else 0.07)
            dt = max(0, t - hit)
            air = min(t, hit)
            hop = min(dt, bounce / 4.905)
            slide = min(0.45, max(0, dt - hop))
            pos = p + v * (air + 0.46 * hop + 0.25 * slide * (1 - slide / 0.9))
            if idx == 0:
                pavement = 11.948 - 0.012 * (pos.x - 502)
                floor = (
                    min(pavement, 11.87 + 0.14 * max(0, min(1, pos.x - 500)))
                    if pos.x < 501
                    else pavement
                )
            else:
                floor = 11.91 - 0.011 * (pos.x - 491)
                if abs(pos.y - 575.55) < 0.78:
                    floor = 11.94
            floor += ob.scale.z * 0.45
            pos.z = (
                p.z + w * air - 4.905 * air * air
                if t < hit
                else floor + bounce * hop - 4.905 * hop * hop
            )
            ob.location = pos
            ob.rotation_euler = rot + spin * (
                air - hit + 0.34 * (hop - 2 * bounce / 9.81)
            )

    return pose


def tiles(sc):
    # Slopes follow the original roof. Break the pitch into short sections
    # which sag, hinge and disappear inside the exposed room.
    patches = []
    for row in range(3):
        for j in range(5):
            c = Chips(450 + row * 5 + j)
            rng = c.rng.uniform
            for i in range(5):
                for k in range(5):
                    c.block(
                        ((i - 2) * 0.348, (k - 2) * 0.246, 0.016),
                        (0.383, 0.268, 0.079),
                        c.rng.choice((TILE, TILE, BOARD)),
                        (0, -0.061, 0),
                        0.045,
                    )
            c.block((0, 0, -0.078), (1.86, 0.157, 0.132), BOARD, rough=0.025)
            ob = c.make("Slipping tiles")
            x = 4.74 + 1.51 * row
            p = Vector((x, -4.47 + 1.18 * j, 8.82 - 0.566 * (x - 3.33)))
            patches.append(
                (ob, p, rng(-0.42, 0.42), rng(-0.8, 0.8), rng(0, 0.102), rng(0.7, 1.52))
            )

    def pose(f):
        for ob, p, skew, roll, delay, rate in patches:
            t = max(0, (f - BEATS["fall"]) / FPS - delay)
            ob.hide_render = f < BEATS["fall"] or t > 1.02
            ob.location = p + Vector((-0.96 * t, skew * t, -4.905 * t * t - rate * t))
            ob.rotation_euler = (roll * t, 0.52 + t * rate, t * skew)

    return pose


def cloud_material(rgb):
    mat = bpy.data.materials.new("Suspension")
    mat.use_nodes = True
    tree = mat.node_tree

    def node(t):
        return tree.nodes.new("ShaderNode" + t)

    def link(a, b):
        tree.links.new(a, b)

    def op(key, a, b):
        calc = node("Math")
        calc.operation = key
        for slot, item in enumerate([a, b]):
            if isinstance(item, float):
                calc.inputs[slot].default_value = item
            else:
                link(item, calc.inputs[slot])
        return calc.outputs[0]

    obj = node("ObjectInfo")
    uv = node("TexCoord").outputs["Generated"]
    dist = node("VectorMath")
    dist.operation = "DISTANCE"
    link(uv, dist.inputs[0])
    dist.inputs[1].default_value = (0.5, 0.5, 0.5)
    noise = node("TexNoise")
    noise.noise_dimensions = "4D"
    link(uv, noise.inputs[0])
    link(
        op("ADD", obj.outputs["Random"], op("MULTIPLY", obj.outputs["Alpha"], 0.31)),
        noise.inputs["W"],
    )
    noise.inputs["Scale"].default_value = 4.6
    noise.inputs["Detail"].default_value = 3.2
    noise.inputs["Roughness"].default_value = 0.71
    # A hard zero before the edge of each domain avoids visible box faces.
    mask = op("SUBTRACT", 0.44, dist.outputs["Value"])
    billow = op(
        "ADD", mask, op("MULTIPLY", op("SUBTRACT", noise.outputs["Fac"], 0.62), 0.82)
    )
    density = op("MULTIPLY", op("MAXIMUM", 0.0, billow), op("MAXIMUM", 0.0, mask))
    vol = node("VolumePrincipled")
    vol.inputs["Color"].default_value = (*rgb, 1)
    link(
        op("MULTIPLY", op("MULTIPLY", density, 57.0), obj.outputs["Alpha"]),
        vol.inputs["Density"],
    )
    link(vol.outputs[0], tree.nodes["Material Output"].inputs["Volume"])
    tree.links.remove(tree.nodes["Material Output"].inputs["Surface"].links[0])
    return mat


def impacts(sc):
    rng = random.Random(916)
    r = rng.uniform
    effects = []
    lamps = []
    for i, (p, frame, col) in enumerate(
        zip(
            SOURCE,
            BEATS.values(),
            [
                (0.55, 0.51, 0.465),
                (0.46, 0.314, 0.178),
                (0.79, 0.659, 0.496),
                (0.7, 0.584, 0.486),
            ],
            strict=True,
        )
    ):
        mat = cloud_material(col)
        bpy.ops.mesh.primitive_cube_add()
        cube = bpy.context.object
        cube.data.materials.append(mat)
        for j in range(8):
            ob = cube if j == 0 else bpy.data.objects.new("Dust", cube.data)
            if ob != cube:
                sc.collection.objects.link(ob)
            ob.visible_shadow = True
            a = (j * math.tau / 7 + r(-0.18, 0.18)) if i < 2 else r(-1.54, 1.54)
            v = Vector((math.cos(a), math.sin(a), r(0.24, 1.38)))
            if j % 3 == 0:
                v.z *= 0.15
            if j == 0:
                v = Vector((0.13, 0.08, 1.04))
            v *= r(1.58, 4.46)
            span = r(1.04, 1.87)
            if j == 0:
                span = 2.94
            thick = r(0.63, 1.19)
            if i == 3:
                v.z *= 0.45
                span *= 1.46
            base = p.copy()
            if i == 3 and j >= 4:
                base.z = 12.12
                base.x += r(0.61, 2.68)
                base.y += r(-2.1, 2.2)
                frame_start = frame + r(15, 24)
            else:
                frame_start = frame + (r(0, 2.6) if j else 0)
            life = (1.78 if i < 2 else 2.32) * r(0.69, 1.08)
            effects.append((ob, base, v, frame_start, life, span, thick, a, i))
        if i < 3:
            data = bpy.data.lights.new("Contact", "POINT")
            data.color = (1, 0.474, 0.159)
            data.shadow_soft_size = 0.59
            light = bpy.data.objects.new("Contact", data)
            sc.collection.objects.link(light)
            light.location = p + Vector((0.58, 0, 0.61))
            lamps.append((data, frame))

    def pose(f):
        for bulb, start in lamps:
            age = f - start
            bulb.energy = [14800, 3300, 440][age] if 0 <= age < 3 else 0
        for ob, p, v, start, life, span, thick, a, i in effects:
            t = (f - start) / FPS
            ob.hide_render = not 0 <= t < life * 0.92
            if ob.hide_render:
                continue
            travel = 1 - math.exp(-4 * t)
            motion = v * travel
            wind = Vector((0.36, 0.91, 0.46)) * t
            if i == 3 and p.z > 15:
                motion.z -= min(4.81, 3.32 * t)
            ob.location = p + motion + wind
            ob.rotation_euler = (
                0,
                -math.atan2(v.z, max(0.001, v.xy.length)),
                a + 0.09 * t,
            )
            radius = span * (0.25 + travel + 0.32 * t)
            ob.scale = (
                radius * 1.24,
                radius * thick * (0.41 + 0.31 * travel),
                radius * thick * 0.82,
            )
            ob.color = (1, 1, 1, (1 - t / life) ** 2 / (1 + t * 0.96))

    return pose


def render(root, height, name, width, samples, selected):
    if height not in (40, 150) or width <= 0 or width % 16 or samples < 1:
        raise ValueError("Choose a game view at a multiple of 16 px")
    if not name.isidentifier():
        raise ValueError("Choose a simple output directory name")
    dest = root / "StreetDamage" / name
    dest.mkdir(exist_ok=False, parents=True)
    sc = setup(root, height, width, samples)
    actions = [site(sc, root, height == 150), fragments(sc), tiles(sc), impacts(sc)]
    # Share the exact same still during the quiet lead and the final hold.
    frames = selected or sorted({plate(i) for i in range(FRAMES)})
    # At the tactical height cache the static surroundings. The 3D scene,
    # foreground and shadows in the central region are rendered every frame.
    if height == 150 and width == 1280 and not selected:
        for action in actions:
            action(0)
        sc.render.filepath = str(dest / "wide.png")
        bpy.ops.render.render(write_still=True, scene=sc.name)
        x, y, w, h = REGION
        r = sc.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
        r.border_min_y, r.border_max_y = (
            (720 - y - h + 0.25) / 720,
            (720 - y + 0.25) / 720,
        )
        for ob in sc.objects:
            if ob.type == "LIGHT" and ob.name.startswith("Contact"):
                ob.data.use_custom_distance = True
                ob.data.cutoff_distance = 24
    for f in frames:
        if not 0 <= f < FRAMES:
            raise ValueError(f)
        for action in actions:
            action(f)
        sc.render.filepath = str(dest / f"{f:04}.png")
        bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == "__main__":
    folder, h, dest, w, s, *frames = sys.argv[sys.argv.index("--") + 1 :]
    render(
        Path(folder).resolve(), int(h), dest, int(w), int(s), [int(f) for f in frames]
    )
