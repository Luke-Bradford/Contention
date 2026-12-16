"""Blender-only Vale engagement. Load the existing art releases without modifying them."""

from hashlib import sha256
import json
from math import atan2, cos, pi, sin
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from junction_clock import (
    COUNT,
    FPS,
    ARMOUR,
    HOUSE,
    CAB,
    TRUCK,
    STREET,
    VIEWS,
    SKIES,
    REGION,
    CENTRE,
    ANGLE,
    LENS,
    BACK,
    roll,
    released,
    beats,
    recoil,
)


def deps(vehicles, street):
    sys.path[:0] = [str(vehicles), str(street)]
    import armour_motion as plate
    from bodywork_stage import BEATS
    from street_timing import BEATS as damage, FPS as street_fps
    from bodywork_rules import HIT, FPS as cab_fps

    if (
        not FPS == plate.FPS == street_fps == cab_fps
        or plate.HITS != ARMOUR
        or tuple(damage[name] + STREET for name in ("road", "verge", "facade")) != HOUSE
        or tuple(t + TRUCK for t, _ in BEATS) != CAB
        or HIT["door"] + TRUCK != CAB[-1]
    ):
        raise ValueError("Release timing changed")


def base(x, y, z, angle):
    return (
        Matrix.Translation((x, y, z))
        @ Matrix.Rotation(angle, 4, "Z")
        @ Matrix.Rotation(0.012, 4, "X")
    )


LOADER = base(504.25, 564.1, 11.897, 1.769)
LEAD = base(501.62, 585.26, 11.925, 1.769)


class Drive:
    broken = True

    def __init__(self):
        self.axles = {}

    def x(self, f, start=None):
        return roll(f + TRUCK) if start is None else released(f + TRUCK, start + TRUCK)

    def pose(self, f):
        return Matrix.Translation((self.x(f), 0, 0))

    def roll(self, ob, f):
        from exchange import Drive as Original

        return Original.roll(self, ob, f)


def camera(sc, height):
    from game_camera import framing, config

    bands, _, fov = config()
    back, lens, _ = framing(height, bands, fov)
    if abs(back - BACK[height]) > 1e-5 or abs(lens - LENS) > 1e-5:
        raise ValueError("Game camera changed. Recheck the cue windows.")
    centre = Vector(CENTRE)
    angle = ANGLE
    cam = sc.camera
    cam.data.lens = lens
    cam.location = centre + Vector((cos(angle) * back, sin(angle) * back, height))
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()


def roller(ob):
    from armour_roll import link_path, spin
    import numpy as np

    m = ob.data
    pts = np.array([v.co[:] for v in m.vertices])
    xz = pts[:, [0, 2]].copy()
    moving = ob.name.startswith("Linked tread")
    if moving:
        if len(pts) != 83 * 60:
            raise ValueError("Carrier link count")
        conveyor = link_path(xz.reshape(83, 60, 2))
    elif len(pts) != 8 * 2266 + 8:
        raise ValueError("Carrier wheel groups")

    def update(travel):
        if moving:
            pts[:, [0, 2]] = conveyor(travel).reshape(-1, 2)
        else:
            for i in range(8):
                idx = slice(i * 2266, (i + 1) * 2266)
                q = xz[idx]
                centre = (q.max(0) + q.min(0)) / 2
                pts[idx, [0, 2]] = spin(q, centre, 2 * travel / np.ptp(q[:, 1]))
        m.vertices.foreach_set("co", pts.astype("f").ravel())
        m.update()

    return update


def carrier(sc, model, marks):
    with bpy.data.libraries.load(str(model)) as (src, dest):
        dest.objects = [
            o
            for o in src.objects
            if not o.startswith(
                ("Area", "Light", "Crew |", "Wayside", "Sun", "Verge", "Camera")
            )
        ]
    roots = {}
    for ob in dest.objects:
        if ob.type in ("MESH", "EMPTY") and ob.get("motorpool") and not ob.hide_render:
            sc.collection.objects.link(ob)
            if not ob.parent:
                roots[ob] = ob.matrix_basis.copy()
    if len(roots) < 6:
        raise ValueError("Missing carrier body")
    (pivot,) = [ob for ob in roots if ob.name.startswith("turret_pivot")]
    drive = {
        ob: roller(ob)
        for ob in roots
        if ob.name.startswith(("Recessed wheels", "Linked tread"))
    }

    def advance(f):
        return 4.3 * (1 - min(1, max(0, f / 85))) ** 2

    def body(f):
        t = advance(f)
        return Matrix.Translation(
            (510.54 + t, 581.32 - 0.083 * t, 11.76 - 0.036 * t)
        ) @ Matrix.Rotation(pi - 0.083, 4, "Z")

    keys = []
    for key, begin, end in beats():
        local = body(begin).inverted() @ marks[end] - roots[pivot].translation
        yaw = atan2(local.y, local.x)
        keys.append((begin, yaw))

    def rotation(f):
        a, u = keys[0]
        for b, v in keys[1:]:
            if f < b:
                dt = max(0, min(1, (f - a - 1) / (b - a - 1)))
                return u + (v - u) * dt**2 * (3 - 2 * dt)
            a, u = b, v
        return u

    def turn(f):
        return roots[pivot] @ Matrix.Rotation(rotation(f), 4, "Z")

    def kick(f):
        t = recoil(f)
        return Matrix.Translation((-0.08 * t, 0, 0)) @ Matrix.Rotation(
            -0.022 * t, 4, "Y"
        )

    def port(f):
        return body(f) @ kick(f) @ turn(f) @ Vector((2.153, 0, 0.189))

    def pose(f):
        for ob, rest in roots.items():
            if ob in drive:
                drive[ob](advance(0) - advance(f))
                ob.matrix_world = body(f) @ rest
            else:
                ob.matrix_world = body(f) @ kick(f) @ (turn(f) if ob == pivot else rest)

    return port, pose


def sun(sc, sky):
    lamp = sc.objects["Sun"]
    lamp.rotation_euler = (1.14, 0, -0.87)
    lamp.data.color = (1, 0.849, 0.704)
    lamp.data.energy = 3.42 if sky == "sun" else 0.68
    lamp.data.angle = 0.064 if sky == "sun" else 0.52
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[1].default_value = 0.67 if sky == "sun" else 1.01
    sc.view_settings.exposure = 0.42 if sky == "sun" else 0.49


def prune(sc, distance):
    ref = Vector((500, 574, 12))
    bpy.data.batch_remove(
        [
            o
            for o in sc.objects
            if o.type == "MESH"
            and o.parent is None
            and o.matrix_world.translation.length > 35
            and (o.matrix_world.translation - ref).length > distance
            and max(o.dimensions) < 40
        ]
    )


def assemble(court, h, sky, samples):
    import armour_stage as armour
    import armour_motion as motion
    import bodywork_stage
    import cab_stage
    import street_stage as street
    from street_verify import verify
    from armour_bake import ROT

    root = court / "Organic"
    vehicle = court / "Field/Motorpool/Yard/adc_mbt.blend"
    carrier_file = vehicle.with_name("edp_ifv.blend")
    spec = json.loads((motion.HERE / "exchange_takes.json").read_bytes())
    for name, pin in spec["stage"].items():
        if sha256((court / name).read_bytes()).hexdigest() != pin:
            raise ValueError("Changed scene " + name)
    if motion.digest(vehicle) != motion.SOURCE:
        raise ValueError("Changed vehicle")
    folder = root / "Armour"
    tracks = motion.verify(folder / "Bodywork")
    verify(root / "StreetDamage")
    from bodywork_rules import validate
    from cab_fire import START, TAIL_START
    from junction_air import LAST, COOL

    validate(root / "Bodywork/Cab")
    for subdir, start in (("Solve", START), ("Tail", TAIL_START)):
        for tick in range(1, COUNT - TRUCK - start + 1):
            p = root / "CabFire" / subdir / "data" / f"fluid_data_{tick:04}.vdb"
            if not p.is_file():
                raise FileNotFoundError(p)
    if max(LAST, COOL) >= COUNT:
        raise ValueError("Smoke outlasts take")
    # Scene-local placements for the two reused rigs in this standalone Blender job.
    bodywork_stage.BASE = cab_stage.BASE = LOADER
    armour.BIND = LEAD
    sc, cab = cab_stage.rig(court, root / "CabFire", h, h == 40, Drive())
    if h == 150:
        prune(sc, 245)
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.frame_start = 0
    sc.frame_end = COUNT - 1
    sc.cycles.volume_step_rate = 2.13
    sc.cycles.volume_max_steps = 114
    for label in ("Cab flow", "Rising column"):
        bpy.data.volumes[label].frame_start += TRUCK
    from junction_verge import dress

    dress(sc)
    sun(sc, sky)
    tank = armour.vehicle(sc, vehicle, tracks, folder / "Far" if h == 150 else None)
    states = [
        street.site(sc, root, h == 150),
        street.tiles(sc),
        street.fragments(sc),
        street.impacts(sc),
    ]
    local = json.loads((folder / "Bodywork/armour_parts.json").read_bytes())["contacts"]
    marks = {
        t: LEAD
        @ (Vector((motion.travel(t), 0, 0)) + ROT.inverted().to_3x3() @ Vector(p))
        for t, p in zip(ARMOUR, local, strict=True)
    }
    marks.update(
        {
            t: LOADER @ (Vector((roll(t), 0, 0)) + Vector(p))
            for t, (_, p) in zip(CAB, bodywork_stage.BEATS, strict=True)
        }
    )
    marks.update(dict(zip(HOUSE, street.SOURCE[:3], strict=True)))
    port, answer = carrier(sc, carrier_file, marks)
    from junction_fx import effects

    fx = effects(sc, port, marks, h, folder, LEAD)

    def pose(frame, cold=False):
        cab(frame - TRUCK, cold)
        tank(min(frame, motion.COUNT - 1))
        for act in states:
            act(max(0, min(frame - STREET, 191)))
        answer(frame)
        fx(frame, cold)
        sc.frame_set(frame)
        camera(sc, h)

    return sc, pose, marks, port


def render(court, h, sky, directory, samples, frames):
    if (
        h not in VIEWS
        or sky not in SKIES
        or not directory.isidentifier()
        or samples < 1
    ):
        raise ValueError("Camera, sky or folder")
    if any(s != "cold" and not 0 <= int(s) < COUNT for s in frames):
        raise ValueError("Frame outside take")
    out = court / "Organic/Junction" / directory
    out.mkdir(exist_ok=False)
    sc, pose, _, _ = assemble(court, h, sky, samples)

    def shot(f, label, cold=False):
        if not 0 <= f < COUNT:
            raise ValueError(f)
        pose(f, cold)
        sc.render.filepath = str(out / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)

    if not frames:
        shot(COUNT - 1, "cold", True)
        if h == 150:
            shot(0, "base")
            prune(sc, 99)
            x, y, width, height = REGION
            r = sc.render
            r.use_border = r.use_crop_to_border = True
            r.border_min_x, r.border_max_x = (
                (x + 0.25) / 1280,
                (x + width + 0.25) / 1280,
            )
            r.border_min_y, r.border_max_y = (
                (720 - y - height + 0.25) / 720,
                (720 - y + 0.25) / 720,
            )
    for s in frames or range(COUNT):
        if s == "cold":
            shot(COUNT - 1, "cold", True)
        else:
            shot(int(s), f"{int(s):04}")


if __name__ == "__main__":
    root, vehicles, street, h, sky, name, n, *frames = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    deps(Path(vehicles).resolve(), Path(street).resolve())
    render(Path(root).resolve(), int(h), sky, name, int(n), frames)
