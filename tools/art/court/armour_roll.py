"""Loop the authored links and rotate wheel groups from one animation displacement."""

import numpy as np


def spin(xz, centre, angle):
    x, z = np.moveaxis(xz - centre, -1, 0)
    c, s = np.cos(angle), np.sin(angle)
    return centre + np.stack([x * c + z * s, z * c - x * s], axis=-1)


def link_path(rest):
    # Every six adjacent islands form one complete shoe. Use the centre block
    # of each one as the knot on the cyclic path, including its rise and fall.
    knot = rest[:, :8].mean(1)
    delta = np.roll(knot, -1, axis=0) - knot
    lengths = np.linalg.norm(delta, axis=1)
    if not np.all((lengths > 0.09) & (lengths < 0.2)):
        raise ValueError("Track spacing")
    arc = np.r_[0.0, np.cumsum(lengths)]
    tangent = np.roll(knot, -1, axis=0) - np.roll(knot, 1, axis=0)
    heading = np.arctan2(tangent[:, 1], tangent[:, 0])

    def sample(distance):
        # Reverse the loop relative to the body so the lower run stays on the road.
        d = np.mod(arc[:-1] - distance, arc[-1])
        segment = np.searchsorted(arc, d, side="right") - 1
        u = ((d - arc[segment]) / lengths[segment])[:, None]
        location = knot[segment] + u * delta[segment]
        t = tangent[segment] * (1 - u) + tangent[(segment + 1) % len(knot)] * u
        angle = heading - np.arctan2(t[:, 1], t[:, 0])
        return (
            spin(rest, knot[:, None, :], angle[:, None]) + (location - knot)[:, None, :]
        )

    return sample


def roller(ob):
    mesh = ob.data
    xyz = np.empty((len(mesh.vertices), 3), "f")
    mesh.vertices.foreach_get("co", xyz.ravel())
    idx = [0, 2]
    if ob.name.startswith("Linked tread"):
        if len(mesh.polygons) != 94 * 42 or len(xyz) % 94:
            raise ValueError("Remap track")
        points = xyz[:, idx].reshape(94, -1, 2)
        update = link_path(points.astype(float))

        def roll(x):
            xyz[:, idx] = update(x).reshape(-1, 2)
    else:
        if len(mesh.polygons) != 18402:
            raise ValueError("Remap wheels")
        start = [
            min(mesh.polygons[i].vertices)
            for i in [*(2072 * k for k in range(8)), 16450, 18396]
        ]
        groups = []
        for begin, end in zip(start, start[1:]):
            rest = xyz[begin:end, idx].astype(float)
            centre = (rest.max(0) + rest.min(0)) * 0.5
            r = np.ptp(rest[:, 1]) * 0.5
            if not 0.32 < r < 0.42:
                raise ValueError("Remap roller")
            groups.append((begin, end, rest, centre, r))

        def roll(x):
            for begin, end, rest, centre, radius in groups:
                xyz[begin:end, idx] = spin(rest, centre, x / radius)

    def pose(x):
        roll(x)
        mesh.vertices.foreach_set("co", xyz.ravel())
        mesh.update()

    return pose
