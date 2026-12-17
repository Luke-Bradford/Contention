"""Check the packed layers in perspective against the two Blender Z passes."""

from itertools import product
import json

import numpy as np
from PIL import Image

from grit_layout import CUES, WIDTH, HEIGHT, DX, DZ, N, CUTS
from street_timing import BEATS, REGION, plate
from street_verify import HERE
from grit_ground import mark
from grit_throw import draw, particles

SIZE = (1280, 720)
PAD = 36


def sample(a, x, y):
    # Zero outside this slice. Clamp indices independently of visibility so
    # sampling a tile cannot pick up adjacent ages or packed layers.
    h, w = a.shape
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    i, j = x.astype("i"), y.astype("i")
    u, v = (x - i).astype("f"), (y - j).astype("f")
    return (1 - v) * ((1 - u) * a[j, i] + u * a[j, i + 1]) + v * (
        (1 - u) * a[j + 1, i] + u * a[j + 1, i + 1]
    )


def sweep(grid, direction, thickness=1):
    # Integrate over one layer thickness along this view/light direction.
    # A single lookup per plane leaves regularly spaced dark spots on thin,
    # steep plumes. Approximate a tent in Z with normalized shifted samples.
    x, y, z = direction
    j, i = np.indices(grid.shape, dtype="f")
    out = grid * 4
    for n in (-3, -2, -1, 1, 2, 3):
        shift = n * 0.25 * DZ * thickness / (DX * z)
        out += (4 - abs(n)) * sample(grid, i + x * shift, j + y * shift)
    return out / 16


def interpolate(grid, count):
    if count == 1:
        return grid
    p = np.clip((np.arange(HEIGHT * count) + 0.5) / count - 0.5, 0, HEIGHT - 1.001)
    k = p.astype(int)
    f = (p - k).astype("f")[:, None, None]
    return ((1 - f) * grid[k] + f * grid[k + 1]) / count


def illuminate(grid, sun, bands):
    # Integrate optical depth towards the light. Pad for the cast shadow.
    x, y, z = sun
    if z <= 0:
        raise ValueError("Daylight required")
    reach = (HEIGHT * DZ) * max(abs(x), abs(y)) / (z * DX)
    side = WIDTH + 2 * PAD
    j, i = np.indices((side, side), dtype="f")
    dx = x * DZ / (z * DX)
    dy = y * DZ / (z * DX)
    tau = np.zeros((side, side), "f")
    shade = np.empty_like(grid)
    region = np.s_[PAD : PAD + WIDTH, PAD : PAD + WIDTH]
    above = HEIGHT
    for k in reversed(range(len(grid))):
        mid, thick = bands[k]
        tau = sample(tau, i + dx * (above - mid), j + dy * (above - mid))
        above = mid
        v = grid[k] / z
        shade[k] = np.exp(-0.78 * (tau[region] + 0.5 * v))
        tau[region] += v if thick < 1 else sweep(v, sun, thick)
    # Detect a truncated shadow even when the field itself fits its tile.
    if reach > PAD and max(tau[[0, -1]].max(), tau[:, [0, -1]].max()) > 0.008:
        raise ValueError("Shadow outside apron")
    return shade, sample(tau, i + above * dx, j + above * dy)


class View:
    def __init__(self, root, h):
        if h not in (40, 150):
            raise ValueError("Unknown camera")
        folder = root / f"z{h}"
        rec = json.loads((folder / "pose.json").read_bytes())
        self.height = h
        self.eye = np.array(rec["eye"])
        axes = np.array(rec["matrix"])[:3, :3]
        self.right, self.up, self.back = axes.T
        self.sun = np.array(rec["sun"])
        self.points = np.array(rec["points"])
        self.focal = rec["lens"] * SIZE[0] / 36
        self.depth = np.load(folder / "depth.npy", allow_pickle=False)
        motion = json.loads((HERE / "street_motion.json").read_bytes())
        anchors = [m["origin_m"] for m in motion["meshes"][:2]]
        if (
            rec["height"] != h
            or not np.allclose(axes.T @ axes, np.eye(3), atol=1e-5)
            or self.depth.shape != SIZE[::-1]
            or not np.isfinite(self.depth).all()
            or not np.allclose(anchors, self.points, rtol=0, atol=0.001)
        ):
            raise ValueError("Unmatched street")
        for point in self.points:
            x, y, z = self.project(point)
            if abs(self.depth[int(y), int(x)] - z) > 0.15:
                raise ValueError("Check Z convention")
        y, x = np.indices(SIZE[::-1], dtype="f")
        self.rays = (
            (
                (x[..., None] + 0.5 - 640) * self.right
                + (360 - y[..., None] - 0.5) * self.up
            )
            / self.focal
            - self.back
        ).astype("f")
        if self.rays[..., 2].max() >= 0:
            raise ValueError("View includes horizon")

    def project(self, point):
        v = point - self.eye
        z = -v @ self.back
        if not z > 0:
            raise ValueError("Behind camera")
        s = self.focal / z
        return 640 + s * (v @ self.right), 360 - s * (v @ self.up), z

    def crop(self, origin, a, z, pad=0):
        rows, cols = np.nonzero(a > 0.00035)
        if not len(cols):
            return None
        centre = (WIDTH - 1) / 2 + pad
        corners = [
            self.project(origin + [(x - centre) * DX, (y - centre) * DX, z])[:2]
            for x, y in product(
                (cols.min() - 6, cols.max() + 6), (rows.min() - 6, rows.max() + 6)
            )
        ]
        left, top = np.floor(np.min(corners, axis=0)).astype(int) - 2
        right, bottom = np.ceil(np.max(corners, axis=0)).astype(int) + 2
        left, top = max(0, left), max(0, top)
        right, bottom = min(SIZE[0], right), min(SIZE[1], bottom)
        if left >= right or top >= bottom:
            return None
        box = np.s_[top:bottom, left:right]
        rays = self.rays[box]
        d = (np.float32(origin[2] + z - self.eye[2])) / rays[..., 2]
        u = (np.float32(self.eye[0] - origin[0]) + rays[..., 0] * d) / DX + centre
        v = (np.float32(self.eye[1] - origin[1]) + rays[..., 1] * d) / DX + centre
        return box, d, u, v

    def apply(self, rgb, cue, frame, grid, rows, shadow=True):
        earth = cue == "verge"
        origin = self.points[CUES.index(cue)]
        if frame not in range(N):
            raise ValueError("Dust age")
        coarse = len(grid) == 4
        if coarse:
            j, i = np.indices((WIDTH, WIDTH), dtype="f")
            grid = np.array([sample(a, i * 0.5 - 0.25, j * 0.5 - 0.25) for a in grid])
            bands = [
                ((lo + hi) / 2, hi - lo)
                for lo, hi in zip(CUTS[:-1], CUTS[1:], strict=True)
            ]
        else:
            count = 3 if frame < 22 else 1
            grid = interpolate(grid, count)
            bands = [((k + 0.5) / count, 1 / count) for k in range(len(grid))]
        light, tau = illuminate(grid, self.sun, bands)
        areas = []
        covered = self.crop(origin, tau, 0, PAD)
        if shadow and covered is not None:
            box, d, u, v = covered
            weight = np.clip(1 - np.abs(d - self.depth[box]) / 0.76, 0, 1)
            s = (1 - np.exp(-sample(tau, u, v))) * weight
            rgb[box] *= 1 - 0.51 * s[..., None]
        tint = np.array([0.206, 0.130, 0.072] if earth else [0.211, 0.194, 0.172], "f")
        sky = np.array([0.032, 0.025, 0.019] if earth else [0.042, 0.043, 0.041], "f")
        grains = particles(self, origin, rows, frame, earth)
        for k, a in enumerate(grid):
            mid, thick = bands[k]

            def scatter():
                if coarse:
                    for item in grains[CUTS[k] : CUTS[k + 1]]:
                        draw(rgb, item)
                elif k % count == count // 2:
                    draw(rgb, grains[k // count])

            crop = self.crop(origin, a, mid * DZ)
            if crop is None:
                scatter()
                continue
            box, d, u, v = crop
            step = 1 / (-self.rays[box][..., 2])
            partial = np.clip((self.depth[box] - d) / (thick * DZ * step) + 0.5, 0, 1)
            extinction = sample(
                a if thick < 1 else sweep(a, self.eye - origin, thick), u, v
            )
            alpha = 1 - np.exp(-extinction * partial * step)
            direct = sample(light[k], u, v)
            grit = (1 - np.exp(-extinction / thick * 3.36)) * max(0, 1 - frame / 28)
            tone = (sky + tint * direct[..., None] ** 1.36) * (
                1 - (0.84 if earth else 0.42) * grit[..., None]
            )
            if frame < 4:
                # The plate already contains the surface flash.
                r2 = ((u - 63.5) ** 2 + (v - 63.5) ** 2) * DX**2 + (mid * DZ) ** 2
                tone += (
                    np.exp(-r2[..., None] * 0.41)
                    * np.array([1.3, 0.51, 0.09])
                    * (1 - frame / 4) ** 3
                )
            patch = rgb[box]
            patch += (tone - patch) * alpha[..., None]
            scatter()
            areas.append((alpha.size, int((alpha > 1 / 255).sum())))
        return areas


def original(folder, h, f):
    path = folder / f"view{h}"
    a = np.array(Image.open(path / f"{plate(f):04}.png").convert("RGB"))
    if h == 150:
        x, y, w, ht = REGION
        if a.shape != (ht, w, 3):
            raise ValueError("Wrong border")
        full = np.array(Image.open(path / "wide.png").convert("RGB"))
        full[y : y + ht, x : x + w] = a
        a = full
    if a.shape != (720, 1280, 3):
        raise ValueError("Wrong frame dimensions")
    return a


def compose(view, base, fields, f, shadow=True):
    rgb = (base.astype("f") / 255) ** 2.2
    stats = []
    for cue in CUES:
        mark(rgb, fields[cue][2], f - BEATS[cue], cue == "verge")
    for cue in reversed(CUES):
        age = f - BEATS[cue]
        if 0 <= age < N:
            grid, rows, _ = fields[cue]
            stats += view.apply(rgb, cue, age, grid(age), rows, shadow)
    return np.rint(np.clip(rgb, 0, 1) ** (1 / 2.2) * 255).astype("u1"), stats
