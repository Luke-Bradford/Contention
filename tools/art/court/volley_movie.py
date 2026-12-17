"""Depth tested offline comparison using Blender poses and two linear flash sheets."""

import json
from math import cos, sin, exp, hypot, atan2
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np

from aftermath_compose import balance
from junction_audio import engine_loop, RATE
from junction_clock import FPS
from vale_take_view import locate, read
from volley_atlas import load, phase, TIME, PIVOT

COUNT = 96
BEAT = 18
WIND = np.array([0.6, 2.13, 0.0])


def sound(root, h, work):
    from armour_audio import bank, WEIGHT, MOTOR
    from exchange_audio import stereo, BEDS, CUTS

    cuts = bank(work)
    idx = np.arange(COUNT * RATE // FPS)
    bed = (
        engine_loop(cuts[MOTOR], idx * 0.74) * 0.14
        + engine_loop(cuts[BEDS["air"]], idx) * 0.16
    )
    mix = stereo(bed, 0)
    start = BEAT * RATE // FPS
    for k, speed in enumerate((1.05, 0.96, 1.08, 0.92)):
        raw = cuts["802/wav/" + CUTS["reports"][k % 3]]
        for v, level in ((raw, 0.25), (cuts[WEIGHT], 0.44)):
            t = idx[: len(idx) - start] * speed
            src = np.interp(t, np.arange(len(v)), v, right=0)
            mix[start:] += stereo(src * level, (k - 1.5) * (0.49 if h == 40 else 0.23))
    fade = np.clip(np.minimum(idx, len(idx) - idx - 1) / 5500, 0, 1)
    pcm = np.tanh(mix * 1.61) * fade[:, None] * (0.91 if h == 40 else 0.70)
    with wave.open(str(root / f"{h}.wav"), "wb") as out:
        out.setparams((2, 2, RATE, 0, "NONE", ""))
        out.writeframes(np.rint(pcm * 32767).astype("<i2").tobytes())


def sheet_point(cam, p, side, up, pivot, tile, depth, opacity, glow=1, flow=None):
    from deck_draw import fetch, fog

    x, y, z = cam.project(p)
    size = side * cam.focal / z
    # Rotation in screen coordinates. The depth softens the join with solids.
    r = size * 1.13
    box = np.s_[
        max(0, int(y - r)) : min(720, int(y + r + 1)),
        max(0, int(x - r)) : min(1280, int(x + r + 1)),
    ]
    yy, xx = np.ogrid[box]
    du, dv = ((xx + 0.5 - x) / size).astype("f"), ((yy + 0.5 - y) / size).astype("f")
    u = pivot[0] - up[1] * du + up[0] * dv
    v = pivot[1] - up[0] * du - up[1] * dv
    if flow:
        k, t, bend = flow
        # Move the edge continuously in local coordinates with a fast core
        # and thin side curls, carrying both light and extinction together.
        s = u - 0.5
        v = v + 0.095 * np.sin(11 * s + 4 * t + k) * np.sin(5 * v + 8 * k)
        u = (
            0.5
            + s * bend
            + 0.042 * np.sin(22 * v + 3 * t + 2 * k)
            + 0.026 * np.sin(43 * s + 17 * v - 9 * t)
        )
        v = (
            v
            + 0.048 * np.sin(16 * u + 14 * v - 5 * t)
            + 0.021 * np.sin(31 * v - 29 * u + 13 * t)
        )
    val = fetch(tile, u, v)
    a = val[..., 3:] * opacity * fog(depth[box], z, 0.40)[..., None]
    return box, val[..., :3] * glow, a


def clouds(sources, t):
    # Released in world space. Early pale smoke separates from low road dust.
    for k, source in enumerate(sources):
        p, d, c = (np.array(source[n]) for n in ("start", "axis", "centre"))
        rng = np.random.default_rng(9169 + k)
        cross = np.array([-d[1], d[0], 0])
        for i in range(13):
            a, b, e, m, turn, spin = rng.uniform(-1, 1, 6)
            dust = i >= 6
            side = -1 if i % 2 else 1
            age = t - 0.017 * (i % 6)
            life = (2.75 if dust else 2.19) + e * 0.61
            if not 0 < age < life:
                continue
            f = age / life
            push = 1 - exp(-age * 4.1)
            if dust:
                origin = c + (p - c) * (0.50 + 0.18 * a)
                origin[2] = c[2] + 0.19 + age * (0.62 + 0.39 * m)
                point = (
                    origin
                    + cross * (side * (1.64 + push * (1.92 + b * 1.47)))
                    + d * push * (0.96 + a)
                )
                size = (1.65 + push * 2.35 + 2.6 * f) * (1 + 0.16 * e)
            else:
                point = (
                    p
                    + d * (0.09 + push * (2.48 + 1.78 * a))
                    + cross * b * (0.25 + push * 2.18)
                )
                point[2] += age * (0.84 + 0.39 * m)
                size = (1.36 + push * 3.88 + 4.2 * f) * (1 + 0.19 * b)
            point += WIND * age * (0.38 + 0.54 * f)
            turn = turn * 0.96 + spin * 1.44 * age
            alpha = (0.38 if dust else 0.41) * min(1, age * 14) * (1 - f) ** 1.55
            yield point, size, turn, (i + k) % 4, f, alpha, dust, i + k * 13, d


def airborne(cam, rgb, depth, field, sources, t):
    from smoke_light import light

    for point, size, turn, k, f, opacity, dust, idx, axis in sorted(
        clouds(sources, t), key=lambda p: p[0] @ cam.back
    ):
        if not dust:
            turn += atan2(axis @ cam.up, axis @ cam.right)
        tile = light(field, k, min(1, 0.23 + 0.77 * f), cam, turn)
        tint = np.array([0.109, 0.084, 0.067] if dust else [0.211, 0.209, 0.19])
        tile[..., :3] *= 2.27 if dust else 3.74
        tile[..., :3] += tile[..., 3:] * (
            tint + np.array([1.1, 0.38, 0.04]) * exp(-18 * t)
        )
        # Sheet stores coverage-weighted light. Convert once before the standard
        # straight-alpha sampler. Keep empty cells black.
        tile[..., :3] /= np.maximum(1e-5, tile[..., 3:])
        box, v, a = sheet_point(
            cam,
            point,
            size,
            (sin(turn), -cos(turn)),
            (0.5, 0.5),
            tile,
            depth,
            opacity,
            flow=(idx, t, 0.69 if not dust else 0.82),
        )
        rgb[box] += a * (v - rgb[box])


def compare(root, h, frames):
    from smoke_light import load as lighting

    old, new = load(root / "Release")
    field = lighting(root.parent / "Drift", h)
    folder = root / f"view{h}"

    def pose(i):
        rec = json.loads((folder / f"{i}.json").read_bytes())
        rgb, depth = read(folder, str(i), (1280, 720))
        return locate(rec, h), rec["casts"], (rgb.astype("f") / 255) ** 2.2, depth

    cam, anchors, still, z = pose(12)
    for f in frames:
        n = f - BEAT
        if 0 <= n < 12:
            view, sources, base, depth = pose(n)
            if not np.array_equal(view.eye, cam.eye) or not np.array_equal(
                view.back, cam.back
            ):
                raise ValueError("Shifted view")
        else:
            sources, base, depth = anchors, still, z
        age = n / (FPS * TIME)
        active = 0 <= age < 1

        def render(revision):
            rgb = base.copy()
            if active:
                for k, s in enumerate(sources):
                    p, d = np.array(s["tip"]), np.array(s["axis"])
                    dx, dy, _ = np.subtract(cam.project(p + d), cam.project(p))
                    up = (dx / hypot(dx, dy), dy / hypot(dx, dy))
                    tile = new[phase(k, age)] if revision else old[int(63.99 * age)]
                    box, v, a = sheet_point(
                        cam, p, 4.4, up, PIVOT, tile.astype("f") / 255, depth, 1, 4.2
                    )
                    rgb[box] += a * (v - rgb[box])
            if n > 0:
                airborne(cam, rgb, depth, field, sources, n / FPS)
            return balance(np.rint(np.clip(rgb, 0, 1) ** (1 / 2.2) * 255).astype("u1"))

        # Only the flash changes. Both encoders get the same pixels outside the pulse.
        control = render(False)
        yield control, render(True) if active else control


def encode(ff, root, h):
    from contextlib import ExitStack

    out = root / "light"
    out.mkdir(exist_ok=True)
    with ExitStack() as stack:
        pipes = []
        for name in ("earlier", "revised"):
            cmd = [
                ff,
                "-nostdin",
                "-v",
                "error",
                "-n",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                "1280x720",
                "-r",
                str(FPS),
                "-i",
                "-",
                "-i",
                str(root / f"{h}.wav"),
                "-threads",
                "4",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-g",
                "24",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "144k",
                "-movflags",
                "+faststart",
                str(out / f"{name}{h}.mp4"),
            ]
            pipes.append(
                stack.enter_context(subprocess.Popen(cmd, stdin=subprocess.PIPE))
            )
        for pair in compare(root, h, range(COUNT)):
            for pipe, rgb in zip(pipes, pair, strict=True):
                pipe.stdin.write(rgb.tobytes())
        for pipe in pipes:
            pipe.stdin.close()
            if pipe.wait():
                raise ValueError("Encoder failed")


if __name__ == "__main__":
    directory, vehicles, street, fire, height, work, ff, *trial = sys.argv[1:]
    sys.path.extend(str(Path(p).resolve(strict=True)) for p in (vehicles, street, fire))
    root = Path(directory).resolve(strict=True)
    h = int(height)
    if h not in (40, 150):
        raise ValueError("Camera height")
    if trial:
        from PIL import Image

        for f, pair in zip(trial, compare(root, h, map(int, trial)), strict=True):
            for i, rgb in enumerate(pair):
                Image.fromarray(rgb).save(root / f"check{h}-{f}-{i}.png")
    else:
        sound(root, h, Path(work))
        encode(ff, root, h)
