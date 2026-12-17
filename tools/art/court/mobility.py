"""Offline illustration of the two possible mobility states. No gameplay inference."""

from hashlib import sha256
from pathlib import Path
import json
import numpy as np

from junction_clock import ARMOUR, FPS

HERE = Path(__file__).resolve().parent
REGION = (214, 128, 746, 374)
FOCUS = (500.4, 585.8, 12.0)
ANGLE = 0.54
FIRST = 48
LAST = 191
CONTACT = ARMOUR[-1]
SETTLE = CONTACT + 42
VIEWS = (40, 150)
TAKES = ("hold", "roll")
# Local indices refer only to the pinned fictional body mesh in this study.
COUNT = 94
GROUPS = (range(35, 51), range(51, 73))
FALLEN = tuple(i for group in GROUPS for i in group)
KEPT = tuple(i for i in range(COUNT) if i not in FALLEN)
SOURCE = "4bfb9d3c4ca19ac79e49c44938e2608c7a75c0bff4b0476af60be2c993cbb434"


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def through(f):
    # Matched velocity through contact, brief hesitation, then recover.
    t = (f - CONTACT) / FPS
    return -1.3125 + 3.15 * t - 0.57 * (1 - np.exp(-2 * t * t))


def normal(v):
    length = np.linalg.norm(v, axis=-1, keepdims=True)
    if np.min(length) < 1e-8:
        raise ValueError("Coincident points")
    return v / length


def axes(p, tilt):
    along = normal(np.gradient(p, axis=0))
    across = normal(np.cross(np.array([0.0, 0.0, 1.0]), along))
    up = np.cross(along, across)
    c, s = np.cos(tilt)[:, None], np.sin(tilt)[:, None]
    return np.stack([along, across * c + up * s, up * c - across * s], axis=2)


def solve(rest, grade):
    """Two strips of rigid shoes. Substep gravity, drag, bending and length constraints.
    Positions are in the brake-to-rest frame (+X along the street)."""
    if rest.shape != (COUNT, 60, 3):
        raise ValueError("Remap the source mesh")
    paths = []
    for n, ids in enumerate(GROUPS):
        shoes = rest[list(ids)]
        start = shoes[:, :8].mean(axis=1)
        start[:, 0] += through(CONTACT)
        delta = shoes - shoes[:, :8].mean(axis=1, keepdims=True)
        widths = np.linalg.norm(np.diff(start, axis=0), axis=1)
        base = axes(start, np.zeros(len(ids)))
        p = start.copy()
        u = np.linspace(0.0, 1.0, len(ids))
        # Broadside movement separates the two pieces before either lands.
        if n == 0:
            v = np.column_stack(
                (3.80 + 0.61 * u, -1.99 - 0.79 * u, 1.6 + 0.74 * np.cos(4 * u))
            )
        else:
            v = np.column_stack(
                (
                    2.62 - 0.35 * u,
                    -2.15 + 0.76 * np.sin(5.5 * u - 0.50),
                    1.42 + 0.64 * np.sin(5.8 * u),
                )
            )
        path = []
        land = None
        substeps = 5
        dt = 1 / (substeps * FPS)
        for step in range((SETTLE - CONTACT) * substeps + 1):
            age = step * dt
            if step:
                old = p.copy()
                v[:, 2] -= 9.81 * dt
                p += v * dt
                for _ in range(12):
                    # Resist an accordion fold, then project the distance constraints.
                    p[1:-1] += 0.0025 * (p[2:] + p[:-2] - 2 * p[1:-1])
                    for parity in (0, 1):
                        a = p[parity:-1:2]
                        b = p[parity + 1 :: 2]
                        pull = 0.5 * (b - a - normal(b - a) * widths[parity::2, None])
                        a += pull
                        b -= pull
            tilt = (
                (0.42 if n == 0 else -0.36)
                * np.sin(7.7 * age)
                * np.sin(3.14 * u + 0.48)
                * np.clip(1.23 - age * 1.65, 0, 1)
            )
            rot = axes(p, tilt) @ base.transpose(0, 2, 1)
            offset = delta @ rot.transpose(0, 2, 1)
            if step:
                # Use the actual road and curb under the full shoe footprint.
                q = p[:, None, :] + offset
                contact = grade(q[:, :, 0], q[:, :, 1]) - q[:, :, 2]
                raise_by = contact.max(axis=1) + 0.003
                grounded = raise_by > 0
                p[:, 2] += np.maximum(raise_by, 0)
                landing = v[:, 2].copy()
                v = (p - old) / dt
                if age > 0.86:
                    v *= 0.82
                if age > 1.25:
                    v *= 0.24
                if age > 1.50:
                    v *= 0.0
                if grounded.any():
                    if land is None:
                        land = step
                    v[grounded, :2] *= 0.43
                    v[grounded, 2] = np.maximum(-0.15 * landing[grounded], 0.0)
                    v[grounded & (abs(v[:, 2]) < 0.18), 2] = 0
            if step % substeps == 0:
                path.append((p.copy(), rot.copy()))
        if land is None:
            raise ValueError("No ground contact")
        paths.append((round(land / substeps) + CONTACT, path))
    return paths


def evaluate(rest, paths, f):
    moving = []
    for ids, (_, path) in zip(GROUPS, paths, strict=True):
        pieces = rest[list(ids)]
        p, rot = path[min(SETTLE, f) - CONTACT]
        moving.append(
            (pieces - pieces[:, :8].mean(axis=1, keepdims=True))
            @ rot.transpose(0, 2, 1)
            + p[:, None, :]
        )
    return np.concatenate(moving)


def check_samples(poses):
    poses = np.asarray(poses, dtype=float)
    if (
        poses.shape != (SETTLE - CONTACT + 1, len(FALLEN), 7)
        or not np.isfinite(poses).all()
    ):
        raise ValueError("Invalid link transforms")
    if not np.allclose(np.linalg.norm(poses[:, :, 3:], axis=2), 1, atol=2e-6, rtol=0):
        raise ValueError("Non-unit rotation")
    if not np.allclose(poses[-1], [0, 0, 0, 1, 0, 0, 0], atol=2e-6, rtol=0):
        raise ValueError("Jump on transition to static mesh")
    if np.min(np.linalg.norm(poses[0, :, :3], axis=1)) < 0.1:
        raise ValueError("Missing release")


def verify(folder, *, variant="mobility"):
    if variant not in ("mobility", "aftermath"):
        raise ValueError("Unknown debris take")
    if variant == "aftermath":
        from aftermath_clock import LANDINGS

        landings = list(LANDINGS)
    else:
        # Original #980 group order. Its first strip lands first. In the
        # aftermath take the hanging end reaches the ground a frame later.
        landings = [96, 97]
    manifest = variant + "_kit.json"
    record = json.loads((HERE / manifest).read_bytes())
    if record != json.loads((folder / manifest).read_bytes()):
        raise ValueError("Kit version changed")
    if (
        record["source"] != SOURCE
        or record["fps"] != FPS
        or record["start"] != CONTACT
        or record["end"] != SETTLE
        or record["presentation_only"] is not True
        or record["contact_frames"] != landings
    ):
        raise ValueError("Wrong clock or source")
    if set(record["pieces"]) != {"anchor", "strip", "anchor_far", "strip_far"}:
        raise ValueError("Incomplete kit")
    for key, info in record["pieces"].items():
        links = len(FALLEN) if key.startswith("strip") else len(KEPT)
        vertices, triangles = (16, 24) if key.endswith("_far") else (60, 96)
        if (info["links"], info["vertices"], info["triangles"]) != (
            links,
            links * vertices,
            links * triangles,
        ):
            raise ValueError("Wrong counts for " + key)
        name = "SM_adc_mbt_" + variant + "_" + key
        for suffix, tag in ((".fbx", "mesh"), (".json", "sidecar")):
            p = folder / (name + suffix)
            if digest(p) != info[tag]:
                raise ValueError(f"Changed {p}")
    if digest(folder / "poses.json") != record["poses"]:
        raise ValueError("Motion changed")
    check_samples(json.loads((folder / "poses.json").read_bytes()))
    return record
