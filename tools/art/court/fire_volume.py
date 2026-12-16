"""Pack 64 moving 3D density fields into each of two linear R8 textures."""

from functools import lru_cache
from pathlib import Path
import json
import struct
import sys
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_fire import HERE, checked, digest
from fire_flow import SETS, NFRAME

LENGTH = 64
OVERLAP = 16
META = "fire_volume.json"
FPS = 25.6


def check_plane(h, w):
    # Both the lower gather index and the exclusive upper bound (size - 1)
    # travel in bytes. Each sample must have a second neighbour on both axes.
    if not (2 <= h <= 256 and 2 <= w <= 256):
        raise ValueError("Plane exceeds bilinear byte layout")


def shape(kind):
    (x, y, z), _, _ = SETS[kind]
    check_plane(y // 2, x // 2)
    return ((z - 8) // 2, y // 2, x // 2)


def frame_sources(index):
    if index not in range(LENGTH):
        raise ValueError("Frame")
    u = max(0.0, (index - LENGTH + OVERLAP) / OVERLAP)
    w = u * u * (3 - 2 * u)
    a = NFRAME + 1 - LENGTH + index
    yield a, 1 - w
    if w:
        yield a - LENGTH, w


def read(root, kind, n):
    import openvdb

    size, step, _ = SETS[kind]
    vdb = root / kind / "data" / f"fluid_data_{n:04}.vdb"

    def field(name):
        g = openvdb.read(str(vdb), name)
        lo, hi = g.evalActiveVoxelBoundingBox()
        if (
            not np.allclose(g.transform.voxelSize(), step)
            or min(lo) < 0
            or np.any(np.array(hi) >= size)
        ):
            raise ValueError("Changed grid " + str(vdb))
        a = np.zeros(size, dtype="f")
        g.copyToArray(a)
        if not np.isfinite(a).all() or not a.any():
            raise ValueError(name)
        return a

    field3d = 0.76 * field("density") + 0.24 / 1.83 * field("temperature")
    # Retain the strongest folds when reducing to one value per 2x2x2 block.
    d, h, w = shape(kind)
    blocks = field3d[:, :, 8:].T.reshape(d, 2, h, 2, w, 2)
    axes = (1, 3, 5)
    return 0.81 * blocks.mean(axes) + 0.19 * blocks.max(axes)


def smooth(a, b, p):
    t = np.clip((p - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


@lru_cache(maxsize=2)
def eddies(d, h, w):
    # Two smooth, periodic noise fields. Different vertical advection rates
    # keep the fine folds from lining up like diagonal stripes.
    rng = np.random.default_rng(916000 + d)

    def band(layers, passes):
        a = rng.normal(size=(layers, h, w)).astype("f")
        for _ in range(passes):
            for axis in (0, 1, 2):
                a = (np.roll(a, -1, axis) + 2 * a + np.roll(a, 1, axis)) * 0.25
        return a / a.std()

    return band(64, 7), band(128, 2)


def grade(a, frame):
    # Guard all four walls and the ceiling. The open base meets the surface.
    d, h, w = a.shape
    z, y, x = np.ogrid[:d, :h, :w]
    rim = np.minimum(np.minimum(x, w - x - 1), np.minimum(y, h - y - 1))
    edge = smooth(1, 6, rim) * smooth(1, 10, d - 1 - z)
    broad, fine = eddies(d, h, w)
    curl = broad[(np.arange(d) - frame) % 64]
    grain = fine[(np.arange(d) - 2 * frame) % 128]
    q = (a + (0.049 * grain + 0.041 * curl) * np.minimum(a * 3, 1)) * edge
    return np.rint(255 * np.clip(q, 0, 1)).astype(np.uint8)


def pack(frames):
    total, d, h, w = frames.shape
    if total != LENGTH or d % 8:
        raise ValueError("Slice count")
    return (
        frames.reshape(8, 8, d // 8, 8, h, w)
        .transpose(0, 2, 4, 1, 3, 5)
        .reshape(d * h, 64 * w)
    )


def unpack(sheet, kind):
    d, h, w = shape(kind)
    if sheet.shape != (d * h, 64 * w) or sheet.dtype != np.uint8:
        raise ValueError("Volume dimensions")
    return (
        sheet.reshape(8, d // 8, h, 8, 8, w)
        .transpose(0, 3, 1, 4, 2, 5)
        .reshape(LENGTH, d, h, w)
    )


def png(path, a):
    def chunk(label, data):
        payload = label + data
        return (
            struct.pack(">I", len(data))
            + payload
            + struct.pack(">I", zlib.crc32(payload))
        )

    height, width = a.shape
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    rows = b"".join(b"\0" + row.tobytes() for row in a)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 6))
        + chunk(b"IEND", b"")
    )


def measure(frames, kind):
    if frames.shape != (LENGTH, *shape(kind)) or frames.dtype != np.uint8:
        raise ValueError("Frame format")
    if any(
        a.any()
        for a in (
            frames[:, :, :, :2],
            frames[:, :, :, -2:],
            frames[:, :, :2, :],
            frames[:, :, -2:, :],
            frames[:, -2:],
        )
    ):
        raise ValueError("Open perimeter")
    starts = frames[:, 0].max(axis=(1, 2))
    sums = frames.sum(axis=(1, 2, 3))
    if starts.min() < 60 or sums.min() <= 0:
        raise ValueError("Empty source")
    diff = np.abs(np.diff(frames.astype(np.int16), axis=0, append=frames[:1])).sum(
        axis=(1, 2, 3)
    )
    if diff.min() == 0 or diff[-1] > 2 * diff[:-1].max():
        raise ValueError("Check continuity")
    return dict(
        minimum_base_peak=int(starts.min()),
        seam_vs_median=round(float(diff[-1] / np.median(diff)), 4),
    )


def record(root, volumes):
    layers = {}
    for kind, frames in volumes.items():
        file = kind + ".png"
        d, h, w = shape(kind)
        layers[kind] = dict(
            file=file,
            sha256=digest(root / file),
            shape_xyz=[w, h, d],
            voxel_m=2 * SETS[kind][1],
            slice_grid=[8, d // 8],
            **measure(frames, kind),
        )
    return dict(
        format="R8 linear",
        axes=["+X", "+Y", "+Z"],
        frames=LENGTH,
        fps=FPS,
        frame_grid=[8, 8],
        layers=layers,
        presentation_only=True,
    )


def bake(root):
    dest = root / "Kit"
    dest.mkdir(exist_ok=False)
    volumes = {}
    for kind in SETS:
        frames = []
        for i in range(LENGTH):
            a = sum(read(root, kind, n) * w for n, w in frame_sources(i))
            frames.append(grade(a, i))
        data = np.stack(frames)
        sheet = pack(data)
        if not np.array_equal(unpack(sheet, kind), data):
            raise ValueError("Packing")
        png(dest / (kind + ".png"), sheet)
        volumes[kind] = data
    rec = record(dest, volumes)
    (dest / META).write_text(
        json.dumps(rec, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def load(root):
    from PIL import Image

    folder = root / "Kit"
    expected = json.loads((HERE / META).read_bytes())
    if json.loads((folder / META).read_bytes()) != expected:
        raise ValueError("Changed handoff")
    fields = {}
    for kind in SETS:
        path = folder / (kind + ".png")
        checked(path, expected["layers"][kind]["sha256"])
        with Image.open(path) as image:
            if image.mode != "L" or image.format != "PNG":
                raise ValueError(kind)
            fields[kind] = unpack(np.array(image), kind)
    if record(folder, fields) != expected:
        raise ValueError("Changed field")
    return fields


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    mode, folder = args
    if mode not in ("bake", "verify"):
        raise ValueError(mode)
    (bake if mode == "bake" else load)(Path(folder).resolve(strict=True))
