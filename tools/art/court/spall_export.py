"""Bake the recessed structure once for each intact roof. No per-hit meshes."""

from hashlib import sha256
import json
from math import atan, ceil, cos, hypot, pi, sin
from pathlib import Path
from random import Random
import sys

from course_mesh import BOARD, BRICK, TILE, Mesh, Plan, SOURCE, survey
from spall import GABLES, RISE, origin


class Attic(Plan):
    @property
    def asset(self):
        return "SM_" + self.name + "_attic"


def lining(mesh, rng, x, y, w, h, z):
    # Both slopes meet under the cap. Keep all outer edges behind
    # the fascias, including the short gable against the taller house.
    r = rng.uniform
    run = 0.5 * h
    slope = RISE / run
    stretch = hypot(1, slope)
    snap = Random(x * 123 + y)
    for sign in (-1, 1):

        def point(u, v, down):
            return (x + u, y + run + sign * (v - run), z + v * slope - down)

        # In shadow, set back well below the slates. Overlap behind the ridge.
        mesh.face(
            BOARD,
            [point(u, v, 0.79) for u, v in ((0.02, 0.02), (w - 0.02, 0.02),
                                           (w - 0.02, run + 0.01), (0.02, run + 0.01))][::sign],
            0.054,
        )
        # A broken roof exposes the wall plate and barge boards, not
        # a band of immaculate white wall tops behind the tiles.
        for a, b, lo, hi in ((0., w, 0., .397), (0., .397, .397, run), (w - .397, w, .397, run)):
            mesh.face(
                BOARD,
                [point(u, v, -.031) for u, v in ((a, lo), (b, lo), (b, hi), (a, hi))][::sign],
                0.14,
            )
        for v in (0.61, run - 0.69):
            mesh.block(BOARD, point(w / 2, v, 0.41), (w - 0.08, 0.19, 0.2), 0.125)
        count = ceil(w / 0.81)
        for i in range(count):
            u = (i + 0.5) * w / count + r(-0.065, 0.065)
            # Split ends run down the pitch. Both halves sit on purlins.
            seam = r(0.94, run - 0.94)
            lengths = [(0.12, run - 0.08)]
            if rng.random() < 0.73:
                lengths = [(0.12, seam - r(0.035, 0.21)), (seam + r(0.11, 0.26), run - 0.08)]
            for a, b in lengths:
                mesh.block(
                    BOARD, point(u, (a + b) / 2, 0.22), ((b - a) * stretch, r(0.09, 0.14), 0.15),
                    r(0.22, 0.58), sign * pi / 2, atan(slope), bite=r(0.21, 0.54),
                )
            # Short snapped laths, each still attached to a rafter.
            for k in range(1, int(run / 0.31)):
                if rng.random() < 0.38:
                    continue
                side = rng.choice((-1, 1))
                v = 0.31 * k
                length = min(r(0.22, 0.79), (u if side == -1 else w - u) - 0.01)
                if not any(a + .044 < v < b - .044 for a, b in lengths):
                    continue
                # Rotate about the attached end. Follow the roof plane
                # across the width and let the free end drop below it.
                angle = (0 if side == 1 else pi) + snap.uniform(-.48, .48)
                pitch = atan(slope * sign * sin(angle) - snap.uniform(.06, .39))
                u0, v0, z0 = point(u, v, .112)
                d = length * .36
                centre = (u0 + d * cos(pitch) * cos(angle), v0 + d * cos(pitch) * sin(angle), z0 + d * sin(pitch))
                mesh.block(
                    BOARD, centre, (length, r(.054, .133), .044),
                    r(.26, .65), angle, pitch, atan(slope * sign * cos(angle)), bite=r(.2, .59),
                )


def spillage(mesh, rng):
    """Resting fragments on surviving edges, keyed to the contributing cell in UV1."""
    r = rng.uniform

    def chip(i, j, threshold, pos, width, pitch, roll, turn, thickness=.036):
        batch = mesh.rows.setdefault(TILE, [])
        start = len(batch)
        mesh.block(TILE, pos, (width, width * r(.59, 1.18), thickness),
                   r(.46, 1.25), turn, pitch, roll, bite=r(.21, .76))
        # UV1 on the originals is the 0..1 grime atlas. Integer codes
        # above one survive the half precision import exactly.
        for row in batch[start:]:
            row[8:10] = (2 + i + 10 * j, threshold)

    for x, y, w, h, z in GABLES[mesh.plan.name]:
        for sign in (1, -1):
            south = sign == 1
            j = (y if south else y + h - 2) // 2
            edge = y if south else y + h
            pitch = 2 * RISE / h
            for i in range(x // 2, (x + w) // 2):
                u = 2 * i + r(.59, 1.41)
                for k in range(5):
                    dx = u + r(-.44, .44)
                    dy = r(.046, .34)
                    # Tilted on the wall plate. The lower corner catches
                    # on the wood even when all neighbouring tiles go.
                    chip(i, j, 1 if k < 2 else 2, (dx, edge + sign * dy, z + pitch * dy + .088),
                         r(.136, .265), r(-.39, .32), sign * (atan(pitch) + r(.19, .6)), r(-.58, .48))
                # The farm's main south pitch is flush at the return.
                # Only the village house has a front gutter here.
                if mesh.plan.name == "village_house_1" and south and x == 8:
                    for k in range(5):
                        chip(i, j, 1 if k == 0 else 2, (u + r(-.38, .38), r(-.455, -.38), r(5.77, 5.816)),
                             r(.114, .238), r(-.22, .23), r(.35, 1.01), r(-.48, .56))
    if mesh.plan.name == "farmhouse":
        # Two adjacent cells drain to the small gabled entrance canopy.
        # Its slopes run east-west unlike the roofs above.
        for sign in (1, -1):
            for k in range(11):
                offset = r(.10, .91)
                chip(5 if sign > 0 else 4, 3, 1 if k < 3 else 2,
                     (11 + sign * offset, r(5.01, 5.88), 3.103 - .37 / .99 * offset),
                     r(.089, .242), -sign * r(.21, .54), r(-.38, .38), r(-.67, .67))


def build(name):
    p = survey(name, "low")
    if hypot(p.cx - origin(name)[0], p.cy - origin(name)[1]) > 0.0001:
        raise ValueError("Footprint pivot drift")
    mesh = Mesh(Attic(**vars(p)))
    rng = Random(81 if name == "village_house_1" else 47)
    for part in GABLES[name]:
        lining(mesh, rng, *part)
    # The original stack starts at the roof surface. When the deck
    # goes, carry it below the exposed rafters to the dark attic floor.
    x, y, z = (16.905, 2.252, 7.583) if name == "village_house_1" else (3.313, 8.371, 7.667)
    rim = ((0, 0), (.70, 0), (.70, .458), (0, .458))
    for (u, v), (a, b) in zip(rim, rim[1:] + rim[:1]):
        mesh.face(BRICK, [(x + dx, y + dy, z + .703 * dy - depth)
                          for dx, dy, depth in ((u, v, .82), (a, b, .82), (a, b, 0), (u, v, 0))], .32)
    spillage(mesh, Random(709))
    return mesh


def export(dest):
    dest.mkdir()
    rows = []
    for name in SOURCE:
        mesh = build(name)
        binary = mesh.encode()
        (dest / (mesh.plan.asset + ".glb")).write_bytes(binary)
        rows.append(dict(
            asset=mesh.plan.asset, source=name, sockets_cm=mesh.plan.sockets(), windows=[],
            slots=list(mesh.rows), triangles=sum(len(row) // 3 for row in mesh.rows.values()), sha256=sha256(binary).hexdigest(),
        ))
    (dest / "attics.json").write_bytes((json.dumps(rows, indent=2) + "\n").encode("ascii"))


if __name__ == "__main__":
    export(Path(sys.argv[1]))
