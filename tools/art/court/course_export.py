"""The original ground floor, broken room partitions and material from the fallen side."""

from hashlib import sha256
import json
from math import atan2, ceil, cos, exp, hypot, pi, sin
from pathlib import Path
from random import Random
import sys

import numpy as np

from course_mesh import BOARD, BRICK, HEIGHT, LIME, Mesh, SOURCE, STONE, TILE, retain, survey


def wall(mesh, rng, start, end, standing):
    # Snap the brick steps into groups of one to four headers. Retain the
    # inside and outside skins below the fracture. No repeated crest mesh.
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    angle = atan2(dy, dx)
    length = hypot(dx, dy)
    ux, uy = dx / length, dy / length
    r = rng.uniform
    t, phase = 0.0, r(-pi, pi)
    while t < length - 0.001:
        step = min(length - t, r(0.32, 0.96))
        mid = t + step * 0.5
        a, b = x + mid * ux - 0.18 * uy, y + mid * uy + 0.18 * ux
        crest = 0.53 + 0.27 * sin(1.62 * t + phase) + 0.26 * sin(0.62 * t - phase)
        height = 0.09 * max(0, round(crest * r(1.3, 5.2)))
        if standing:
            base = HEIGHT - 0.035
            # A break that crosses several courses is visible at 40 m.
            height = min(0.54, height * (1.2 + 0.47 * cos(0.91 * t - phase)))
        else:
            base = 0.24
            mesh.block(STONE, (a, b, 0.095), (step, 0.36, 0.29), 0.54, angle)
            height += 0.28 * crest + 0.31 * max(0.0, sin(0.85 * t + phase))
        if height > 0.04:
            mesh.block(
                BRICK,
                (a, b, base + height * 0.5),
                (step + 0.005, 0.354, height),
                r(0.47, 0.85),
                angle,
                bite=r(0.01, 0.22),
            )
        if height > 0.12:
            scale = r(0.25, 0.94)
            mesh.block(
                LIME,
                (a + 0.176 * uy, b - 0.176 * ux, base + height * scale * 0.5),
                (step * 0.93, 0.018, height * scale),
                r(0.29, 0.67),
                angle,
                bite=0.31,
            )
        t += step


def shell(mesh, rng):
    plan = mesh.plan
    for p, q in plan.edges():
        if plan.kept(p[1]) * plan.kept(q[1]) < 0:
            cross = p[0], plan.split
            wall(mesh, rng, p, cross, plan.kept(p[1]) > 0)
            wall(mesh, rng, cross, q, plan.kept(q[1]) > 0)
            # The exposed end of the brick core closes the cross-cut.
            x = p[0] - 0.18 * (1 if q[1] > p[1] else -1)
            mesh.block(BRICK, (x, plan.split, 1.34), (0.365, 0.061, 2.68), 0.63)
            for j in range(19):
                mesh.block(
                    BRICK,
                    (x + rng.uniform(-0.045, 0.045), plan.split, 0.09 + j * 0.14),
                    (0.294, rng.uniform(0.1, 0.44), 0.133),
                    rng.uniform(0.49, 0.89),
                    bite=0.27,
                )
        else:
            wall(mesh, rng, p, q, plan.kept((p[1] + q[1]) * 0.5) > 0)


def rooms(mesh, rng, left, right, depth):
    p = mesh.plan
    r = rng.uniform

    # Partition lines divide the exposed rooms. One beam remains at the
    # tear, with floor joists projecting by different amounts beyond it.
    def at(x, v, z):
        return x, p.split + p.sign * v, z

    mesh.block(
        STONE,
        at((left + right) * 0.5, depth * 0.5, 0.067),
        (right - left - 0.28, depth - 0.25, 0.154),
        (0.21, 0.174, 0.142),
    )
    if depth < 1.45:  # The short return at the farmhouse door.
        return
    sections = max(2, round((right - left) / 3.7))
    edges = np.linspace(left + 0.25, right - 0.25, sections + 1)
    for x in edges[1:-1]:
        for k in range(2):
            a, b = ((0.06, depth * 0.48 - 0.41), (depth * 0.48 + 0.41, depth - 0.33))[k]
            if b - a < 0.12:
                continue
            h = r(1.2, 2.44)
            mesh.block(LIME, at(x, (a + b) * 0.5, h * 0.5), (b - a, 0.16, h), (0.36, 0.34, 0.28), pi / 2)
            mesh.block(BRICK, at(x, (a + b) * 0.5, h + 0.06), (b - a, 0.145, 0.13), 0.52, pi / 2, bite=0.26)
    deck = rng.randrange(sections)
    for i, (lo, hi) in enumerate(zip(edges, edges[1:])):
        # A solid bearing pier at the back of the opening.
        if i:
            mesh.block(BRICK, at(lo, 0.18, 1.30), (0.29, 0.34, 2.6), 0.52)
        mesh.block(BOARD, at((lo + hi) * 0.5, 0.18, 2.47), (hi - lo + 0.17, 0.23, 0.23), 0.53)
        bays = max(4, round((hi - lo) / 0.61))
        for j in range(bays):
            x = lo + (hi - lo) * (j + 0.5) / bays
            if i != deck and rng.random() < 0.24:
                continue
            start = -r(0.09, 0.69)
            stop = depth - 0.16
            # One end of a group has slipped off the split-side beam.
            # The other still bears on the far masonry.
            if i != deck and j in (1, 2) and depth > 1.8:
                start = 0.36
                drop = r(0.72, 1.65)
                mesh.block(
                    BOARD,
                    at(x, (start + stop) * 0.5, 2.67 - 0.5 * drop),
                    (hypot(stop - start, drop), 0.116, 0.21),
                    r(0.38, 0.63),
                    pi * 0.5 * p.sign,
                    atan2(drop, stop - start),
                    r(-0.42, 0.42),
                    bite=0.09,
                )
                continue
            mesh.block(
                BOARD,
                at(x, (start + stop) * 0.5, 2.67),
                (stop - start, 0.116, 0.21),
                r(0.42, 0.83),
                pi * 0.5 * p.sign,
                r(-0.023, 0.023),
                bite=0.045,
            )
        # Partial floor boards over one room only. Expose joist ends.
        if i == deck:
            for j in range(int((depth - 0.5) / 0.194)):
                offset = depth - 0.42 - 0.194 * j
                if offset < 0.49 or rng.random() < 0.09:
                    continue
                span = (hi - lo) * min(1.0, 0.19 + 0.27 * offset + r(-0.17, 0.19))
                mesh.block(
                    BOARD,
                    at(lo + span * 0.5, offset, 2.797),
                    (span, 0.186, 0.066),
                    r(0.19, 0.58),
                    pitch=r(-0.022, 0.022),
                    bite=r(0, 0.23),
                )
        else:
            # Furniture-sized debris sits in the rooms rather than a bare floor plane.
            for _ in range(13):
                mesh.block(
                    rng.choice((BOARD, STONE, BRICK)),
                    at(r(lo + 0.36, hi - 0.36), r(0.36, depth - 0.5), 0.182),
                    (r(0.14, 0.7), r(0.12, 0.29), r(0.13, 0.27)),
                    r(0.33, 0.76),
                    r(-pi, pi),
                    bite=0.45,
                )


class Heap:
    """Triangulated rubble bed. Sample the same triangles to seat loose material."""

    def __init__(self, mesh, rng, left, right, depth):
        self.p = mesh.plan
        self.x = np.linspace(left, right, ceil((right - left) / 0.47) + 1)
        self.v = np.linspace(-0.48, depth, ceil((depth + 0.48) / 0.45) + 1)
        self.z = np.empty((len(self.x), len(self.v)))
        seed = rng.uniform(-3.0, 3.0)
        for i, x in enumerate(self.x):
            for j, v in enumerate(self.v):
                zone = max(0.0, min(1.0, (v + 0.48) * 1.22, (depth + 0.24 - v) * 1.41))
                ridge = 0.42 + 0.19 * sin(0.92 * x + seed) + 0.12 * cos(1.45 * v - 0.48 * x)
                ridge += 0.54 * exp(-((v - 0.56 * depth - 0.64 * sin(0.7 * x)) ** 2) / 1.68)
                self.z[i, j] = 0.13 + zone * max(0.18, ridge + rng.uniform(-0.19, 0.24))
        # Share normals and metre UVs across the fine rubble. The large
        # individual pieces keep their broken faces and sharp arrises.
        dx, dv = np.gradient(self.z, self.x, self.v)
        vertices = {}
        for i, x in enumerate(self.x):
            for j, v in enumerate(self.v):
                n = np.array((-dx[i, j], 1.0, -self.p.sign * dv[i, j]))
                world = self.p.to_glb(self.corner(i, j))
                colour = np.array((0.31, 0.247, 0.194)) * (0.83 + 0.32 * self.z[i, j])
                vertices[i, j] = np.concatenate(
                    (world, n / np.linalg.norm(n), [x * 0.84, v * 0.84, 0.998, 0.998], colour)
                )
                if i and j:
                    a, b, c, d = [vertices[k, l] for k, l in ((i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j))]
                    for tri in ((a, b, c), (d, c, b)):
                        mesh.polygon(STONE, tri[::-1] if self.p.sign > 0 else tri)
        # Close all four edges down to below grade, including the short wing return.
        boundary = (
            [self.corner(i, 0) for i in range(len(self.x))]
            + [self.corner(-1, j) for j in range(1, len(self.v))]
            + [self.corner(i, -1) for i in reversed(range(len(self.x) - 1))]
            + [self.corner(0, j) for j in reversed(range(1, len(self.v) - 1))]
        )
        if self.p.sign > 0:
            boundary.reverse()
        for a, b in zip(boundary, boundary[1:] + boundary[:1]):
            mesh.face(STONE, [(a[0], a[1], -0.03), (b[0], b[1], -0.03), b, a], 0.37)

    def corner(self, i, j):
        return self.x[i], self.p.split - self.p.sign * self.v[j], self.z[i, j]

    def at(self, x, v):
        if not self.x[0] <= x <= self.x[-1] or not self.v[0] <= v <= self.v[-1]:
            raise ValueError("Rubble anchor off bed")
        i, j = (int(np.clip(a.searchsorted(b) - 1, 0, len(a) - 2)) for a, b in ((self.x, x), (self.v, v)))
        s, t = (x - self.x[i]) / (self.x[i + 1] - self.x[i]), (v - self.v[j]) / (self.v[j + 1] - self.v[j])
        a, b, c, d = self.z[i, j], self.z[i + 1, j], self.z[i, j + 1], self.z[i + 1, j + 1]
        z = a + s * (b - a) + t * (c - a) if s + t <= 1 else d + (1 - s) * (c - d) + (1 - t) * (b - d)
        return np.array((x, self.p.split - self.p.sign * v, z))


def scatter(mesh, rng, bed):
    r = rng.uniform
    left, right, depth = bed.x[0], bed.x[-1], bed.v[-1]
    # Blocks of bonded masonry break up into smaller chunks and individual tiles.
    area = (right - left) * depth
    for i in range(round(5.4 * area)):
        x, v = r(left + 0.14, right - 0.14), r(0.06, depth - 0.11)
        a = bed.at(x, v)
        mat = rng.choice((BRICK, BRICK, STONE, STONE, TILE, LIME, BOARD))
        scale = r(0.14, 0.46) if i % 6 else r(0.55, 1.13)
        dims = (scale, 0.57 * scale, 0.32 * scale + 0.034)
        if mat == TILE:
            dims = (0.32, 0.205, 0.067)
        elif mat == BOARD:
            dims = (scale * 1.83, 0.14, 0.108)
        mesh.block(
            mat,
            a,
            dims,
            r(0.19, 0.51) if mat == LIME else r(0.28, 0.72),
            r(-pi, pi),
            r(-0.66, 0.66),
            r(-0.72, 0.72),
            r(0.12, 0.89),
        )
    # Two contact points on the exact heap locate each slumped rafter.
    for j in range(round(0.22 * area)):
        x = r(left + 0.5, right - 0.5)
        v = r(0.11, depth - 0.13)
        u = np.clip(x + r(-2.7, 2.7), left + 0.18, right - 0.18)
        w = np.clip(v + r(-2.0, 2.0), 0.0, depth - 0.12)
        a, b = bed.at(x, v), bed.at(u, w)
        d = b - a
        span = np.linalg.norm(d)
        if span < 0.74:
            continue
        mesh.block(
            BOARD,
            (a + b) * 0.5,
            (span + 0.24, 0.157, 0.184),
            r(0.23, 0.59),
            atan2(d[1], d[0]),
            atan2(d[2], hypot(*d[:2])),
            r(-0.35, 0.35),
            bite=0.048,
        )
    if depth < 2.0:
        return
    # Fallen contiguous strips of tiled sheathing. The two long bearing
    # lines follow the pile. Keep exposed battens at the missing tiles.
    count = 2 if area > 44 else 1
    for k in range(count):
        x0 = left + (right - left) * (k + 0.29) / count
        x1 = x0 + min(r(1.65, 3.05), 0.57 * (right - left) / count)
        v = r(0.89, depth - 0.84)
        a, b = bed.at(x0, v), bed.at(x1, v)
        angle = atan2(b[2] - a[2], x1 - x0)
        u = (b - a) / np.linalg.norm(b - a)
        lean = r(-0.42, 0.42)
        side = np.array((-sin(angle) * sin(lean), cos(lean), cos(angle) * sin(lean)))
        up = np.cross(u, side)
        for j in range(-2, 3):
            start = a + j * 0.295 * side
            length = np.linalg.norm(b - a)
            mesh.block(
                BOARD, start + u * (length * 0.5), (length + 0.17, 0.095, 0.125), 0.46, pitch=angle, roll=lean
            )
            for n in range(int(length / 0.235)):
                if rng.random() < 0.15 + 0.32 * (n == 0):
                    continue
                mesh.block(
                    TILE,
                    start + u * (n + 0.5) * 0.235 + up * 0.077,
                    (0.222, 0.316, 0.052),
                    r(0.62, 1.03),
                    pitch=angle,
                    roll=lean + 0.073,
                    bite=0.13,
                )
        for t in (0.0, 1.0):
            mesh.block(
                BOARD,
                a + (b - a) * t - up * 0.082,
                (1.57, 0.135, 0.135),
                0.36,
                atan2(side[1], side[0]),
                atan2(side[2], hypot(*side[:2])),
            )


def spill(mesh, rng, bed):
    # Rubble overtops the footing in lobes, then runs out to individual
    # fragments on the ground. Keep the occupied footprint sockets unchanged.
    r = rng.uniform
    left, right, depth = bed.x[0], bed.x[-1], bed.v[-1]
    sign = mesh.plan.sign
    centre = r(left + 1.72, right - 1.72)
    phase = r(-pi, pi)
    last = None
    for x in bed.x:
        burst = exp(-(((x - centre) / 1.74) ** 2))
        width = 0.14 + 0.51 * (0.5 + 0.5 * sin(1.74 * x + phase)) + 1.39 * burst
        width *= min(1.0, (x - left + 0.02) * 1.5, (right - x + 0.02) * 1.5)
        back = bed.at(x, depth - 0.39)
        base = bed.at(x, depth)
        lip = base + np.array((0.0, sign * 0.095, 0.0))
        lip[2] = 0.15 + 0.48 * width + r(-0.07, 0.05)
        foot = base + np.array((0.0, -sign * width, 0.0))
        foot[2] = 0.055
        row = (back, lip, foot)
        if last is not None:
            for a, b, c, d in zip(last, last[1:], row, row[1:]):
                for tri in ((a, c, b), (d, b, c)):
                    mesh.face(
                        STONE, tri[::-1] if sign > 0 else tri, np.array((0.44, 0.36, 0.31)) * r(0.76, 1.04), 0.8
                    )
        last = row
        for _ in range(int(1.0 + 3.2 * width)):
            t = r(0.14, 1.0)
            point = lip * (1.0 - t) + foot * t
            point[0] += r(-0.22, 0.22)
            span = r(0.14, 0.54) + 0.26 * burst
            mesh.block(
                rng.choice((BRICK, BRICK, LIME, STONE, TILE)),
                point,
                (span, 0.56 * span, 0.36 * span),
                r(0.28, 0.66),
                r(-2.0, 2.0),
                r(-0.53, 0.53),
                r(-0.55, 0.55),
                bite=r(0.15, 0.71),
            )
        # Grade is 10 cm up the plinth. Embed the small outliers at grade.
        for _ in range(rng.randint(0, 3)):
            span = r(0.1, 0.37)
            mesh.block(
                rng.choice((BRICK, TILE, STONE)),
                (x + r(-0.21, 0.21), foot[1] - sign * r(0.0, 0.73), 0.108),
                (span, 0.59 * span, 0.116),
                r(0.36, 0.66),
                r(-pi, pi),
                r(-0.3, 0.3),
                bite=0.38,
            )
    # Loose pieces run round the outer corners of the collapsed wing.
    lateral = -1 if left == 0 else 1
    edge = left if lateral < 0 else right
    for _ in range(26):
        v = r(0.0, depth)
        reach = r(0.08, 1.48) * (0.15 + 0.85 * v / depth)
        size = r(0.11, 0.43)
        mesh.block(
            rng.choice((BRICK, STONE, TILE)),
            (edge + lateral * reach, mesh.plan.split - sign * v, 0.12),
            (size, 0.62 * size, 0.36 * size + 0.046),
            r(0.31, 0.66),
            r(-pi, pi),
            r(-0.47, 0.47),
            bite=0.45,
        )
    # A slab of the outside wall fell outward. Its brick core and the
    # remnant lime face are bonded, tilted as one and buried at the toe.
    if (left == 0.0) == (sign > 0):
        return
    yaw = r(-0.42, 0.42)
    along = np.array((cos(yaw), sin(yaw), 0.0))
    roll = sign * r(0.41, 0.68)
    side = np.array((-sin(yaw) * cos(roll), cos(yaw) * cos(roll), sin(roll)))
    top = np.cross(along, side)
    mid = bed.at(centre, depth)
    mid[1] -= sign * 0.96
    mid[2] = 0.41
    mesh.block(BRICK, mid, (2.43, 1.58, 0.335), 0.52, yaw, roll=roll, bite=0.53)
    for j in range(4):
        length = r(0.49, 1.36)
        centre = mid + 0.175 * top + (0.5 * length - 0.77) * along + (j - 1.5) * 0.314 * side
        mesh.block(LIME, centre, (length, 0.317, 0.041), r(0.15, 0.29), yaw, roll=roll, bite=r(0.31, 0.93))


def torn_bay(mesh, bed, rng):
    # A section of upper floor bridges the old bearing line and pile.
    # Both ends of each split joist land on actual geometry.
    left, right, depth = bed.x[0], bed.x[-1], bed.v[-1]
    if depth < 1.8:
        return
    sign = mesh.plan.sign
    origin = rng.uniform(left + 1.5, right - 1.9)
    dx = rng.uniform(-0.89, 0.89)
    reach = min(depth - 0.44, rng.uniform(1.32, 1.73))
    joists = []
    for k in range(3):
        x = origin + 0.58 * (k - 1)
        start = np.array((x, mesh.plan.split + sign * 0.16, 2.62))
        end = bed.at(x + dx, reach + rng.uniform(-0.31, 0.36))
        delta = end - start
        pitch = atan2(delta[2], hypot(*delta[:2]))
        mesh.block(
            BOARD,
            (start + end) * 0.5,
            (np.linalg.norm(delta) + 0.17, 0.137, 0.15),
            rng.uniform(0.21, 0.42),
            atan2(delta[1], delta[0]),
            pitch,
            bite=0.13,
        )
        joists.append((start, delta))
    for j in range(1, 10):
        if j in (4, 8) or rng.random() < 0.21:
            continue
        a, b, c = [s + (j * 0.099) * d for s, d in joists]
        # The raised junction covers all three joists and follows their twist.
        for u, v in ((a, b), (b, c)):
            delta = v - u
            mesh.block(
                BOARD,
                (u + v) * 0.5 + np.array((0.0, 0.0, 0.102)),
                (np.linalg.norm(delta) + rng.uniform(0.014, 0.32), 0.211, 0.052),
                rng.uniform(0.24, 0.56),
                pitch=atan2(delta[2], delta[0]),
                roll=sign * 0.51,
                bite=0.23,
            )


def damage(mesh):
    p = mesh.plan
    rng = Random((81 if p.name == "village_house_1" else 47) * 100 + p.sign)
    shell(mesh, rng)
    for left, right, south, north in p.strips():
        heights = sorted([p.kept(south), p.kept(north)])
        rooms(mesh, rng, left, right, heights[1])
        bed = Heap(mesh, rng, left, right, -heights[0])
        scatter(mesh, rng, bed)
        spill(mesh, Random(rng.getrandbits(32)), bed)
        if heights[1] >= 1.45:
            torn_bay(mesh, bed, Random(221 + int(left) + p.sign))


def export(source, dest):
    dest.mkdir()
    rows = []
    for name in SOURCE:
        data = (source / "glb" / (name + "_lod0.glb")).read_bytes()
        for fall in ("low", "high"):
            mesh = Mesh(survey(name, fall))
            p = mesh.plan
            windows = retain(mesh, data)
            damage(mesh)
            binary = mesh.encode()
            (dest / (p.asset + ".glb")).write_bytes(binary)
            rows.append(
                dict(
                    asset=p.asset,
                    source=name,
                    fall=fall,
                    sockets_cm=p.sockets(),
                    windows=windows,
                    slots=list(mesh.rows),
                    triangles=sum(len(tris) // 3 for tris in mesh.rows.values()),
                    sha256=sha256(binary).hexdigest(),
                )
            )
            print(p.asset, rows[-1]["triangles"], "triangles", len(windows), "window sockets")
    (dest / "parts.json").write_bytes((json.dumps(rows, indent=2) + "\n").encode("ascii"))


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
