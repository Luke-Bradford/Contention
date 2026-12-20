"""Laid hedges for a late-autumn Vale. One opaque slot per 2 m section."""

from math import cos, pi, sin
from pathlib import Path
import sys

import numpy as np

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from vale_thorn import HEIGHTS, brushes, cut, hedge


def section(index):
    if index not in range(7):
        raise ValueError("Unknown hedge section")
    # Retain the Thorn stools, twig tips and grassy feet under the old
    # scatter names. The unbroken winter row needs a denser lower storey
    # or a player at 150 m can mistake standing cover for a breach.
    v, t, c = hedge(index)
    c *= np.array((0.65, 0.64, 0.59))
    rng = np.random.default_rng(741600 + index)
    r = rng.uniform
    verts, faces, paint, shoot, frond = brushes()
    bark = np.array((0.088, 0.056, 0.032))
    holly = index == 6
    ivy = np.array((0.041, 0.054, 0.021)) if holly else np.array((0.071, 0.073, 0.027))
    if index in (4, 5):
        ivy = np.array((0.096, 0.072, 0.033))
    h = HEIGHTS[index]
    bend = r(-0.29, 0.29)
    slope = r(-0.39, 0.39)

    def spray(base, angle, length, width, tint, lift):
        # Lateral branches carry overlapping groups of ivy leaves. The
        # central crease catches light while the scalloped edge stays open.
        axis = np.array([cos(angle), sin(angle), lift])
        side = np.array([-sin(angle), cos(angle), 0.0])
        for j in range(4):
            u = 0.07 + j * 0.224
            origin = base + length * u * axis
            delta = length * axis * (0.40 - 0.024 * j)
            for sign in (-1, 1):
                reach = width * r(0.63, 1.24) * (1.0 - 0.092 * j)
                direction = delta + sign * side * reach
                direction[2] += r(-0.086, 0.084)
                frond(origin, direction, 0.63 * reach, tint * r(0.63, 1.23))
        shoot(base, base + length * axis, 0.018, bark)

    # Two levels of stems laid diagonally through the stools. Each
    # stays inside its own segment when the next cell is breached.
    for side in (-1, 1):
        for j in range(6):
            x = -0.93 + j * 0.34 + r(-0.07, 0.07)
            foot = np.array([x, side * r(0.11, 0.29), -0.073])
            elbow = foot + np.array([r(-0.11, 0.11), side * r(0.04, 0.18), r(0.27, 0.54)])
            end = elbow + np.array([(1 if x < 0 else -1) * r(0.52, 0.93), r(-0.14, 0.14), r(0.21, 0.59)])
            shoot(foot, elbow, 0.061, bark * 0.68)
            shoot(elbow, end, 0.038, bark)
            for k in range(6):
                root = elbow + (end - elbow) * r(0.0, 1.0)
                # Lift shoots away from the low end, keeping one saddle
                # along the section and avoiding uniform trimmed tops.
                cover = 0.64 + 0.31 * cos(2.7 * (root[0] - slope))
                z = min(h * 0.91, root[2] + r(0.07, 0.34) + cover * 0.37)
                az = side * pi * 0.5 + r(-1.1, 1.1)
                radius = r(0.14, 0.35)
                tip = np.array([root[0] + radius * cos(az), root[1] + radius * sin(az), z])
                shoot(root, tip, 0.022, bark * r(0.51, 1.1))
                colour = ivy * r(0.64, 1.22) * (0.56 + 0.42 * z)
                spray(tip, az, r(0.23, 0.44), r(0.124, 0.206), colour, r(-0.59, 0.32))
            for _ in range(2):
                base = foot + (elbow - foot) * r(0.56, 0.97)
                spray(base, side * pi * 0.5 + r(-0.93, 0.93), r(0.27, 0.48), 0.175, ivy * 0.57, r(0.24, 0.83))
    # Tangled late grass at the edge, carried away with this cell.
    for side in (-1, 1):
        straw = np.array((0.184, 0.142, 0.061))
        for tuft in range(7):
            base = np.array([r(-0.98, 0.98), side * r(0.42, 0.92), -0.069])
            lean = r(-0.37, 0.28)
            rise = r(0.33, 0.73)
            for blade in range(11):
                root = base + np.array([r(-0.18, 0.18), r(-0.12, 0.12), 0.0])
                delta = np.array([lean + r(-0.17, 0.17), side * r(0.06, 0.23), rise * r(0.45, 1.17)])
                frond(root, delta, r(0.026, 0.056), straw * r(0.51, 1.17))
    extra = np.asarray(verts)
    out = np.vstack((v, extra))
    # The exposed shoulder leans and drops around one weak stool.
    # Leave the high twigs of the source plant and its root line in place.
    pressure = np.exp(-3.6 * (out[:, 0] - slope) ** 2)
    out[:, 1] += np.minimum(out[:, 2], 1.0) * bend * np.cos(2.25 * out[:, 0])
    out[:, 1] *= 1.0 - 0.26 * pressure
    out[:, 2] *= 1.0 - (0.21 + 0.041 * (index % 3)) * pressure * np.minimum(1.0, np.maximum(0.0, out[:, 2]))
    out[:, 2] *= np.where(out[:, 2] > 0.0, v[:, 2].max() / out[:, 2].max(), 1.0)
    # Keep the live cut and crossing footprint clear, even at the tall end.
    for axis, limit in enumerate((1.33, 0.991)):
        excess = np.maximum(np.abs(out[:, axis]) - limit + 0.27, 0.0)
        out[:, axis] -= np.sign(out[:, axis]) * (excess - 0.27 * np.tanh(excess / 0.27))
    return out, np.vstack((t, np.asarray(faces) + len(v))), np.vstack((c, np.asarray(paint)))


def breach(index):
    """Torn stool roots, crushed straw and damp earth. Keep the crossing low."""
    if index not in range(3):
        raise ValueError("Unknown breach patch")
    v, t, c = cut(index)
    # The loader selects by cell, independently of which neighbours
    # were cut. Keep one lightly broken patch and alternating root lips.
    if index == 2:
        return v, t, c
    rng = np.random.default_rng(741900 + index)
    r = rng.uniform
    verts, faces, paint, shoot, frond = brushes()
    soil = np.array([0.058, 0.035, 0.018])
    straw = np.array([0.194, 0.141, 0.061])
    wood = np.array([0.29, 0.177, 0.081])
    # Grade runs through each clod. No sheet across the full cell.
    for j in range(8):
        n = 9
        x = (1 if index == 0 else -1) * r(0.44, 0.77)
        y = r(-0.42, 0.42)
        w = min(0.96 - abs(x), r(0.172, 0.295))
        d = r(0.23, 0.48)
        rise = r(0.057, 0.113)
        centre = len(verts)
        verts.append([x, y, rise])
        paint.append(soil * r(0.76, 1.42))
        for k in range(n):
            angle = 2.0 * pi * (k + r(-0.28, 0.28)) / n
            u = w * cos(angle) * r(0.74, 1.0)
            s = d * sin(angle) * r(0.67, 1.0)
            verts.extend(([x + 0.61 * u, y + 0.61 * s, r(0.021, rise)], [x + u, y + s, -0.091]))
            paint.extend((soil * r(0.52, 1.48), soil * 0.56))
            a, b = centre + 1 + 2 * k, centre + 1 + 2 * ((k + 1) % n)
            faces.extend(((centre, a, b), (a, a + 1, b), (a + 1, b + 1, b)))
        for k in range(3):
            base = np.array([x, y, rise * 0.79])
            delta = np.array([r(-0.13, 0.13), (-1) ** k * r(0.21, 0.48), r(-0.028, 0.063)])
            frond(base, delta, r(0.026, 0.064), straw * r(0.47, 1.18))
        if j % 2 == 0:
            base = np.array([x, y, 0.02])
            tip = base + np.array([r(-0.12, 0.12), r(0.09, 0.37), r(0.071, 0.149)])
            shoot(base, tip, 0.062, wood * 0.56)
            shoot(tip + 0.15 * (base - tip), tip + np.array([0.025, 0.048, 0.047]), 0.035, wood)
    return np.vstack((v, verts)), np.vstack((t, np.asarray(faces) + len(v))), np.vstack((c, paint))


if __name__ == "__main__":
    from vale_briar import export

    dest = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    export(dest, section)
    export(dest / "Cut", breach, prefix="SM_hedge_cut_", count=3)
