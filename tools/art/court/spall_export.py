"""Bake the recessed structure once for each intact roof. No per-hit meshes."""

from hashlib import sha256
import json
from math import atan, ceil, hypot, pi
from pathlib import Path
from random import Random
import sys

from course_mesh import BOARD, Mesh, Plan, SOURCE, survey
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
                    r(0.33, 0.92), sign * pi / 2, atan(slope), bite=r(0.21, 0.54),
                )
            # Short snapped laths, each still attached to a rafter.
            for k in range(1, int(run / 0.31)):
                if rng.random() < 0.51:
                    continue
                side = rng.choice((-1, 1))
                v = 0.31 * k
                length = min(r(0.21, 0.69), (u if side == -1 else w - u) - 0.01)
                mesh.block(
                    BOARD, point(u + side * length * 0.36, v, 0.068), (length, 0.069, 0.044),
                    r(0.32, 0.85), 0 if side == 1 else pi, r(-0.06, 0.0),
                    atan(slope) * sign * side, bite=r(0.2, 0.59),
                )


def build(name):
    p = survey(name, "low")
    if hypot(p.cx - origin(name)[0], p.cy - origin(name)[1]) > 0.0001:
        raise ValueError("Footprint pivot drift")
    mesh = Mesh(Attic(**vars(p)))
    rng = Random(81 if name == "village_house_1" else 47)
    for part in GABLES[name]:
        lining(mesh, rng, *part)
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
            slots=list(mesh.rows), triangles=len(mesh.rows[BOARD]) // 3, sha256=sha256(binary).hexdigest(),
        ))
    (dest / "attics.json").write_bytes((json.dumps(rows, indent=2) + "\n").encode("ascii"))


if __name__ == "__main__":
    export(Path(sys.argv[1]))
