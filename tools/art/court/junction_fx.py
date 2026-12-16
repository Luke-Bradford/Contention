"""Short light, glints, drifting volumes and small falling pieces for the stage."""

from math import pi
from random import Random
from mathutils import Matrix, Vector
from junction_air import PIVOT, CORNER, FIRST, LAST, COOL, ENERGY
from junction_clock import FPS, trace
from armour_fx import smoke
from exchange_effects import lit, piece, lamp


def volumes(sc, folder, lead):
    smoke(sc, folder / "Air", lead)
    flow = folder.parent / "Junction/Flow"
    wake = sc.objects["Airborne origin"]
    wake.matrix_world = (
        Matrix.Translation(PIVOT)
        @ Matrix.Rotation(pi / 2, 4, "Z")
        @ Matrix.Translation(CORNER)
    )
    both = ((wake, "wake", LAST), (sc.objects["Airborne target"], "target", COOL))
    for ob, name, stop in both:
        grid = ob.data
        grid.filepath = str(flow / f"{name}_{FIRST:04}.vdb")
        grid.frame_start = FIRST
        grid.frame_offset = FIRST - 1
        grid.frame_duration = stop - FIRST + 1
        for f in range(FIRST, stop + 1):
            path = flow / f"{name}_{f:04}.vdb"
            if not path.is_file():
                raise FileNotFoundError(path)

    def pose(frame, cold):
        for ob, _, stop in both:
            ob.hide_render = cold or not FIRST <= frame <= stop

    return pose


def effects(sc, port, marks, h, folder, lead):
    air = volumes(sc, folder, lead)
    white = lit("Hot centre", (1, 0.73, 0.38), 68)
    tip = lit("Thin spill", (1, 0.295, 0.038), 16)
    brass = lit("Solid casings", (0.42, 0.225, 0.076), 0.07, 0.8)
    shale = lit("Solid fragments", (0.061, 0.044, 0.036), 0, 0.52)
    r = Random(9160).uniform
    lights = []
    glints = []
    debris = []

    def flash(p, t, power):
        lights.append((lamp(sc, "Bounce", p, (1, 0.56, 0.227), 0.49), t, power))

    def ray(mat, p, d, t, width, length):
        ob = piece(sc, mat)
        ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        ob.scale = (width, width, length)
        ob.location = p
        glints.append((ob, t))

    def chips(mat, p, v, t, w, length, ground, duration=0):
        if h == 40 or w > 0.023 or duration:
            debris.append(
                (piece(sc, mat), p, v, t, w, length, ground + w, duration, r(-13, 12))
            )
        else:
            r(-13, 12)

    for event, s in zip(trace(), ENERGY, strict=True):
        t, hit = event["departure"], event["contact"]
        a, b = port(t), marks[hit]
        for p, key in ((a, "from_m"), (b, "to_m")):
            if (p - Vector(event[key])).length > 0.001:
                raise ValueError(f"Staging drift at frame {t} in {key}")
        d = (b - a).normalized()
        flash(a + d * 0.24, t, 430 + 3020 * s * s)
        ray(white, a + d * 0.23 * s, d, t, 0.138 * s, 0.55 * s)
        for i in range(6):
            v = (d + Vector([r(-0.6, 0.6) for _ in range(3)])).normalized()
            ray(tip, a + v * 0.24 * s, v, t, 0.057 * s, r(0.24, 0.64) * s)
        for f in range(t + 1, hit):
            ray(
                white,
                a.lerp(b, (f - t) / (hit - t)),
                d,
                f,
                0.014 + 0.014 * s,
                0.27 + 0.68 * s,
            )
        sideways = Vector((d.y, -d.x, 0))
        ejection = a - d * 1.9 + sideways * 0.75
        chips(
            brass,
            ejection,
            sideways * r(2.3, 3.6) + Vector((r(-0.7, 0.4), -0.2, r(1.4, 2.2))),
            t + 1,
            0.019,
            0.063,
            11.76,
        )
        if event["group"] != "armour":
            continue
        flash(b - d * 0.14, hit, 315 + 2420 * s)
        ray(white, b - d * 0.11, -d, hit, 0.167 * s, 0.39 * s)
        if s < 0.4:
            skip = Vector((r(0.54, 0.83), -1, r(0.26, 0.4))).normalized()
            for i in (1, 2):
                ray(tip, b + skip * (2.17 * i), skip, hit + i, 0.028 / i, 0.87 / i)
        for j in range(int(11 + 28 * s)):
            v = Vector((r(0.57, 4.22), r(-3.54, 3.76), r(-1.2, 4.43)))
            if j % 3:
                chips(
                    white if j % 4 else tip,
                    b,
                    v * 2,
                    hit,
                    0.014,
                    r(0.07, 0.26),
                    11.91,
                    r(0.069, 0.23),
                )
            else:
                w = r(0.011, 0.048)
                chips(shale, b, v, hit, w, r(1.4, 2.35) * w, 11.91)

    def pose(f, cold):
        air(f, cold)
        for obj, t in glints:
            obj.hide_render = cold or t != f
        for light, t, power in lights:
            light.energy = (
                0 if cold else power * {0: 1, 1: 0.26, 2: 0.046}.get(f - t, 0)
            )
        for obj, p, v, t, w, length, z, life, spin in debris:
            age = (f - t) / FPS
            speed = (v.z * v.z + 19.62 * max(0, p.z - z)) ** 0.5
            end = (v.z + speed) / 9.81
            obj.hide_render = age < 0 or bool(life and (cold or age >= min(end, life)))
            if obj.hide_render:
                continue
            drop = min(age, end)
            hop = min(max(0, age - end), 0.22 * speed / 4.905)
            q = p + v * (drop + hop * 0.38)
            q.z = (
                p.z + v.z * age - 4.905 * age**2
                if age < end
                else z + 0.22 * speed * hop - 4.905 * hop**2
            )
            obj.location = q
            if life:
                obj.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
                obj.scale = (w, w, length * (1 - age / life))
            else:
                obj.rotation_euler = (
                    0,
                    pi / 2 + spin * (drop - end),
                    spin * (drop + hop),
                )
                obj.scale = (w, w, length)

    return pose
