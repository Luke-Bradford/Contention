"""Break and settle the corner window. Local poses for the preview and the cold debris."""

from math import cos, sin
from random import Random

import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

from street_damage import Chips, BOARD, BRICK, STONE
from house_clock import HIT, FPS, CONTACT, PIECES, ramp

GLASS = (0.32, 0.43, 0.48)
PAINT = (0.144, 0.072, 0.026)
IRON = (0.062, 0.058, 0.049)


def ground(sc):
    floor = sc.objects["Land 360 512"]
    house = sc.objects["west_6"]
    to_floor = floor.matrix_world.inverted() @ house.matrix_world
    back = to_floor.inverted()
    tree = BVHTree.FromObject(floor, bpy.context.evaluated_depsgraph_get())

    def height(v):
        p = to_floor @ Vector((v.x, v.y, 1.3))
        hit = tree.ray_cast(p, Vector((0, 0, -1)), 3.0)[0]
        if hit is None:
            raise ValueError("Missed the Vale lawn")
        return (back @ hit).z

    return height


def broken(sc):
    height = ground(sc)
    rng = Random(972)
    r = rng.uniform
    pieces = []
    origin = sc.objects["west_6"].location.copy()
    for i, kind in enumerate(PIECES):
        chip = Chips(i + 712)
        a = r(-1.15, 1.25)
        speed = r(1.23, 4.93)
        start = Vector(CONTACT) + Vector((0.03, r(-0.71, 0.73), r(-0.81, 0.78)))
        delay = r(0.0, 0.092)
        spin = Vector((r(-9, 9), r(-13, 13), r(-7, 7)))
        rise = r(-0.76, 3.12)
        if kind == "sash":
            # A fallen sash retains part of its lower rail.
            chip.block((0, 0, 0), (1.27, 0.084, 0.086), PAINT, rough=0.026)
            chip.block((-0.58, 0.197, 0), (0.077, 0.45, 0.076), PAINT, rough=0.03)
            chip.block((0.09, -0.114, 0), (0.052, 0.235, 0.051), BOARD, rough=0.04)
            chip.block((0.43, 0.036, 0.042), (0.071, 0.045, 0.035), IRON, rough=0.025)
            spin = Vector((-2.1, 4.7, 0.91))
            start = Vector((8.47, -5.45, 4.04))
            speed, a, rise, delay = 2.65, 0.15, 0.76, 0.089
        elif kind == "lath":
            chip.block(
                (0, 0, 0), (r(0.39, 1.07), 0.053, 0.068), rng.choice([PAINT, BOARD])
            )
            delay += 0.061
        elif kind == "glass":
            # Asymmetric glazing fragments. A few glints survive in the grass.
            w = r(0.061, 0.264)
            chip.point((w * 0.49, 0, 0.007))
            chip.point((-w * 0.35, w * 0.26, 0.004))
            chip.point((-w * 0.43, -w * r(0.13, 0.5), 0.001))
            chip.point((-w * 0.04, 0.002, -0.011))
            col = tuple(v * r(0.16, 1.67) for v in GLASS)
            for face in [(0, 1, 2), (1, 0, 3), (2, 1, 3), (0, 2, 3)]:
                chip.face(face, col)
            speed *= 1.1
        else:
            width = r(0.067, 0.39)
            chip.block(
                (0, 0, 0),
                (width, width * r(0.47, 0.85), width * r(0.21, 0.59)),
                rng.choice([BRICK, STONE, BRICK]),
                rough=0.126,
            )
            speed *= 0.85
        part = chip.make("West window debris")
        part["group"] = i
        vel = Vector((cos(a) * speed, sin(a) * speed, 0))
        roll = Vector((r(-0.06, 0.06), r(-0.052, 0.052), r(0, 6.28)))
        axis = Euler(roll).to_matrix()
        corners = [axis @ v.co for v in part.data.vertices]

        def contact(point):
            return max(height(point + k) - k.z for k in corners)

        z = contact(start + vel)
        for _ in range(3):
            gravity = (rise**2 + 19.62 * (start.z - z)) ** 0.5
            impact = (rise + gravity) / 9.81
            z = contact(start + vel * impact)
        bounce = gravity * (0.14 if kind == "masonry" else 0.19)
        duration = bounce / 4.905
        end = start + vel * (impact + 0.39 * duration + 0.036)
        end.z = contact(end)
        part["land_s"] = delay + impact
        pieces.append(
            (
                part,
                delay,
                start,
                vel,
                rise,
                spin,
                roll,
                impact,
                z,
                bounce,
                duration,
                end,
            )
        )

    def pose(frame):
        for (
            ob,
            delay,
            start,
            vel,
            rise,
            spin,
            roll,
            impact,
            z,
            bounce,
            duration,
            end,
        ) in pieces:
            t = (frame - HIT) / FPS - delay
            ob.hide_render = t < 0
            if t < 0:
                continue
            dt = max(0, t - impact)
            hop = min(dt, duration)
            slide = min(0.36, max(0, dt - duration))
            position = start + vel * (
                min(t, impact) + 0.39 * hop + 0.2 * slide * (1 - slide / 0.72)
            )
            position.z = (
                start.z + rise * t - 4.905 * t * t
                if t < impact
                else z
                + bounce * hop
                - 4.905 * hop * hop
                + (end.z - z) * ramp(dt, 0, duration + 0.36)
            )
            angle = roll + spin * (
                min(0, t - impact) - 0.19 * hop * (1 - hop / duration)
            )
            ob.rotation_euler = angle
            ob.location = origin + position

    return pose, [o[0] for o in pieces]
