"""Cosmetic articulated debris for one stopped vehicle in the Vale art scene."""

import numpy as np
from mobility import CONTACT, SETTLE, GROUPS, FPS, COUNT, axes, through


def sample(f):
    """Follow the original stopping pose from the cue to rest."""
    t = max(0, 102 - f)
    return -3.15 * t * t / (2 * FPS * 20)


def project(p, lengths):
    """Alternating distance projections and limited bending of a wide ribbon."""
    for parity in range(2):
        a = p[parity:-1:2]
        b = p[parity + 1 :: 2]
        d = b - a
        reduce = (
            0.5
            * d
            * (
                1
                - lengths[parity::2, None]
                / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-8)
            )
        )
        a += reduce
        b -= reduce


def drape(rest, grade):
    if (
        rest.shape != (COUNT, 60, 3)
        or not np.isfinite(rest).all()
        or abs(sample(CONTACT) - through(CONTACT)) > 1e-6
    ):
        raise ValueError("Unexpected reference geometry")
    paths = []
    for n, group in enumerate(GROUPS):
        strip = rest[list(group)]
        pivot = strip[:, :8].mean(axis=1)
        start = pivot.copy()
        start[:, 0] += through(CONTACT)
        lengths = np.linalg.norm(np.diff(start, axis=0), axis=1)
        centres = strip - pivot[:, None]
        u = np.linspace(0, 1, len(group))
        basis = axes(start, 0 * u)
        p = start.copy()
        # Art-directed initial motion in local m/s. The first section
        # trails the stopping body. Vary the outward speed along the freed
        # length to give the loose section its curve on landing.
        if n == 0:
            v = np.column_stack(
                (3.15 - u * 1.54, -2.8 * np.minimum(1.0, 3.1 * u), 0.91 + u * 0.47)
            )
        else:
            v = np.column_stack(
                (
                    1.61 + 2.38 * u,
                    -2.45 - 0.85 * np.sin(u * 5.3 - 0.72) - 0.44 * (1 - u),
                    1.21 + 0.72 * np.cos(u * 5.31),
                )
            )
        path = []
        land = None
        dt = 1 / (FPS * 6)
        for step in range((SETTLE - CONTACT) * 6 + 1):
            f = CONTACT + step / 6
            age = step * dt
            if step:
                before = p.copy()
                v[:, 2] -= 9.81 * dt
                p += dt * v
                if n == 0:
                    # Keep the first centre at its original seat. The remainder
                    # falls clear of the shoulder before contacting the walk.
                    seat = pivot[0] + [sample(f), 0, 0]
                for _ in range(19):
                    delta = p[:-2] + p[2:] - 2 * p[1:-1]
                    p[1:-1] += delta * np.where(
                        np.linalg.norm(delta, axis=1, keepdims=True) > 0.035,
                        0.052,
                        0.00004,
                    )
                    project(p, lengths)
                    # Use a 1.275 m support height for this mesh
                    # up to y=-1.90. Taper that support over about 0.29 m.
                    if n == 0:
                        p[0] = seat
                        p[:, 2] = np.maximum(
                            p[:, 2], 1.275 - np.clip((-1.90 - p[:, 1]) * 4.4, 0, 1.275)
                        )
                    p[:, 2] = np.maximum(p[:, 2], grade(p[:, 0], p[:, 1]) + 0.046)
            tilt = (
                np.sin(u * 3.25 + 0.19)
                * np.sin(8.5 * age)
                * np.clip(1.23 - 1.55 * age, 0, 1)
                * (0.27 if n == 0 else -0.57)
            )
            rot = axes(p, tilt) @ basis.transpose(0, 2, 1)
            if step:
                q = p[:, None] + centres @ rot.transpose(0, 2, 1)
                lift = (grade(q[:, :, 0], q[:, :, 1]) - q[:, :, 2]).max(axis=1) + 0.003
                grounded = lift > 0
                if grounded.any() and land is None:
                    land = round(step / 6) + CONTACT
                p[:, 2] += np.maximum(0, lift)
                down = v[:, 2].copy()
                v = (p - before) / dt
                v[grounded, :2] *= 0.52
                v[grounded, 2] = np.where(
                    down[grounded] < -0.8, -0.125 * down[grounded], 0
                )
                v *= 0.996 if age < 0.73 else (0.9 if age < 1.09 else 0.55)
                if age > 1.37:
                    v[:] = 0
            if step % 6 == 0:
                path.append((p.copy(), rot.copy()))
        if land is None:
            raise ValueError("No ground contact")
        paths.append((land, path))
    return paths
