"""Read one unmodified west-lane engagement. All distances in map metres."""

from hashlib import sha256
from math import cos, isfinite, radians, sin
from typing import NamedTuple

from tread_grade import pressure

MASK = "d33f010d57cd9819b0b6ae2bbc680bad39711d873a77724cb0a57a51253e0935"
TEXTURE = "d9b1e927648ee8dc9f791c956dd48699c8a3638b401341a692c7960f2a78db92"
TRACE = "f4422e7333c87cc336acb7c3bb2ebad5bd6059a3cd3c2bd1379c558df5aa79a3"


class Pose(NamedTuple):
    x: float
    y: float
    heading: float
    aim: float
    alive: int
    disarmed: int


def read(text):
    """Fail closed if the track and combat timeline no longer belong together."""
    poses, launches, hits, damage = {}, {}, [], []
    checks = []
    for row in text.splitlines():
        key, t, *values = row.split()
        tick = int(t)
        if key == "pose":
            x, y, yaw, aim, alive, lost = map(float, values)
            if not (tick == len(poses) + 600 and 345 < x < 391 and 765 < y < 800
                    and abs(yaw) <= 180 and abs(aim) <= 180 and alive == (tick < 1216)
                    and lost == (tick >= 617)):
                raise ValueError("Changed tank motion or fate")
            poses[tick] = Pose(x, y, radians(-yaw), aim, int(alive), int(lost))
        elif key == "hash":
            checks.append((tick, *values))
        elif key == "launch":
            shooter, weapon, x, y, impact = values
            missile = (int(impact), int(shooter), int(weapon))
            if missile in launches or not all(isfinite(float(v)) for v in (x, y)) or missile[0] <= tick:
                raise ValueError("Invalid missile")
            launches[missile] = tick, float(x), float(y)
        elif key == "pierce":
            hits.append((tick, *map(int, values)))
        elif key == "damage":
            damage.append((tick, int(values[0])))
        elif key == "bounce":
            # Keep the camera comparison free of VFX. verify() pins all bounce
            # records, including the order of simultaneous incoming rounds.
            shooter, weapon, hit, facing, side = map(int, values)
            if (tick not in poses or min(shooter, weapon) < 0 or hit != 1
                    or (facing, side) not in ((0, 0), (1, -1), (1, 1))):
                raise ValueError("Unexpected ricochet contact")
        else:
            raise ValueError("Unknown observation")
    if (len(poses) != 721 or checks != [(1200, "5138713ac28a86d2")]
            or damage != [(600, 1), (617, 3), (618, 1), (1216, 4)]
            or hits != [(617, 108, 9, 1, 0, 0), (1216, 108, 9, 1, 1, 1), (1216, 111, 9, 1, 1, 1)]
            or any(launches.get(hit[:3], (None,))[0] != (600 if hit[0] == 617 else 1200) for hit in hits)):
        raise ValueError("Recheck against the #1235 battle")
    return poses, launches


def verify(folder):
    text = (folder / "take.txt").read_text(encoding="utf8")
    mask = (folder / "mask.rgba").read_bytes()
    texture = folder / "Tread.png"
    for raw, expected in ((text.encode(), TRACE), (mask, MASK), (texture.read_bytes(), TEXTURE)):
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Changed west-lane trace or pressure")
    poses, launches = read(text)
    return poses, launches, mask, (texture, "T_Passage_" + TEXTURE[:16])


def bend(mask, route, x, y, width, woody):
    """A hanging run can brush tall stems even where it spans a hollow."""
    from reed_contact import crush
    load, angle = crush(mask, route, x, y, width, woody)
    if not (344 < x < 390 and 766 < y < 800) or load >= .99:
        return load, angle
    reach = .12 + min(.89, .54 * width)
    for east, north, a in route:
        dx, dy = x - east, y - north
        if abs(dx) > 5 or abs(dy) > 5:
            continue
        c, s = cos(a), sin(a)
        along, across = dx*c + dy*s, abs(dy*c - dx*s)
        # The Run 13 shoe is 56.4 cm across. Trim the spray, not the soil.
        outside = max(-2.98 - along, along - 2.79, abs(across - 1.49) - .282, 0.)
        brush = 1. - outside / reach
        if brush > load:
            load, angle = brush, a
    return load, angle


def shoulder(grade, plants):
    """Denser growth breaks along existing verge clumps, outside the farm wheel paths."""
    from random import Random
    rng = Random(4412)
    for kind, x, y, angle, width, h in plants:
        if kind >= 4 or not (324 < x < 416 and 762 < y < 805) or width < .55:
            continue
        # Follow the local direction of the cut. Wider patches only near the lane.
        if not any(grade.node(round(x * 8), round(y * 8) + dy)[1] for dy in (-64, -48, -32, -16, 0, 16, 32, 48, 64)):
            continue
        size = rng.uniform(.6, 1.3)
        if size < .84:
            continue
        for k in range(rng.randrange(2, 7)):
            u, v = rng.gauss(0., 1.18), rng.gauss(0., .34)
            east, north = x + u, y + v + .29*u
            mm, road, _, _ = grade.node(round(8*east), round(8*north))
            if road or mm < -8:
                continue
            scale = .74 * size / (1. + abs(u) * .55)
            key = "Straw" if kind >= 2 and k % 3 else "Bent"
            yield (key + "_" + str(k % 2), east, north, angle + rng.uniform(-.63, .63),
                   width * rng.uniform(.72, 1.18), h * scale * rng.uniform(.44, .98))


def compression(mask, x, y):
    # The mesh carries the broad bed, the 16 px/m shader resolves individual shoes.
    # The 12.5 cm nodes sit between four samples, never on just one tread edge.
    if x < 345 or x > 390 or y < 765 or y > 800:
        return 0.
    return sum(pressure(mask, x + dx, y + dy)
               for dx in (-.03125, .03125) for dy in (-.03125, .03125)) / 4.
