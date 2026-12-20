"""Build a private Unreal playback table and audit the physical shoe corners."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from tread_grade import route_from

# One row per observed transform. Use paired high and low bytes, nearest, linear.
# The game can instead provide one floating point texel (x, z, cos, sin) per bone.
SCALE = np.array([8.0, 4.0, 2.0, 2.0])
OFFSET = np.array([-4.0, -1.0, -1.0, -1.0])


def pack(bones):
    n = len(bones)
    if bones.shape != (n, 172, 4) or not np.isfinite(bones).all() or not 0 < n <= 512:
        raise ValueError("Unexpected pose stream")
    f = (bones - OFFSET) / SCALE
    if f.min() < 0 or f.max() > 1:
        raise ValueError("Transform outside texture")
    data = np.rint(f * 65535).astype(np.uint16)
    pixels = np.zeros((512, 512, 4), "uint8")
    pixels[:n, :344:2] = data >> 8
    pixels[:n, 1:344:2] = data & 255
    return pixels


def unpack(pixels):
    raw = pixels[:, :344:2] * 256.0 + pixels[:, 1:344:2]
    return OFFSET + raw * (SCALE / 65535.0)


def triangles(grid, x, y):
    u, v = (x - 329) * 0.5, (y - 744) * 0.5
    if u.min() < 0 or v.min() < 0 or u.max() >= 40 or v.max() >= 40:
        raise ValueError("Outside staging triangles")
    i, j = u.astype(int), v.astype(int)
    a, b = u - i, v - j
    return (
        (1 - np.maximum(a, b)) * grid[j, i]
        + np.minimum(a, b) * grid[j + 1, i + 1]
        + abs(a - b) * np.where(a > b, grid[j, i + 1], grid[j + 1, i])
    )


def audit(grid, poses, seats, bones):
    # Rotate the actual straight-run pad face at three places across each link.
    def gap(x, y, z):
        index = (slice(None),) + (None,) * (x.ndim - 1)
        rad = poses[:, 2][index]
        c, s = np.cos(rad), np.sin(rad)
        pitch, roll = seats[:, 1][index], seats[:, 2][index]
        w = y * np.sin(roll) + z * np.cos(roll)
        f = x * np.cos(pitch) - w * np.sin(pitch)
        lateral = y * np.cos(roll) - z * np.sin(roll)
        ground = triangles(
            grid, poses[:, 0][index] + f * c - lateral * s, poses[:, 1][index] + f * s + lateral * c
        )
        return seats[:, 0][index] + x * np.sin(pitch) + w * np.cos(pitch) - ground

    both = bones.reshape(-1, 2, 86, 4)
    unit = np.linalg.norm(both[:, :, :, 2:], axis=-1)
    if not np.allclose(unit, 1, atol=0.00003):
        raise ValueError("Non-rigid bone")
    shoes = both[:, :, :77]
    x, z, c, s = np.moveaxis(shoes, 3, 0)
    clearance = np.minimum.reduce(
        [
            gap(x + c * d + s * 0.048, np.array([[-1.49], [1.49]]) + y, z + s * d - c * 0.048)
            for y in (-0.282, 0, 0.282)
            for d in (-0.089, 0, 0.089)
        ]
    )
    deepest = clearance.min((1, 2))
    centres = shoes[:, :, :, :2]
    step = np.linalg.norm(centres - np.roll(centres, 1, axis=2), axis=-1)
    tyres = both[:, :, 77:84, :2]
    space = np.linalg.norm(tyres[:, :, 1:] - tyres[:, :, :-1], axis=-1)
    if not (
        deepest.min() > -0.04
        and deepest.max() < 0.04
        and step.min() > 0.16
        and step.max() < 0.20
        and space.min() > 0.71
        and tyres[:, :, :, 1].min() > 0.216
        and tyres[:, :, :, 1].max() < 0.553
    ):
        raise ValueError("Belt or wheel clearance outside trial limits")
    return dict(
        peak_mm=round(float(-1000 * deepest.min()), 2),
        tick=int(deepest.argmin()) + 100,
        stop_mm=round(float(-1000 * deepest[-1]), 2),
        near_min=int((clearance < 0.03).sum((1, 2)).min()),
        pitch_range_mm=[round(1000 * float(v), 2) for v in (step.min(), step.max())],
    )


def contact_mask(mask, coverage):
    data = np.frombuffer(mask, dtype=np.uint8).reshape(-1, 4).astype(np.int32)
    weight = np.frombuffer(coverage, dtype=np.uint8)
    if len(data) != len(weight) or not np.all(data[:, 3] == 255):
        raise ValueError("Incomplete tread")
    data[:, 0] = 255 - data[:, 0]
    data[:, :3] = (data[:, :3] * weight[:, None] + 127) // 255
    data[:, 0] = 255 - data[:, 0]
    return data.astype("uint8").tobytes()


# The release table includes libm results. Use the same compiler for the private byte checks.
RELEASE_CL = "87b094e4fb3c646247b8eb515b5daa4fd73f991fe7cc42e98c0c9e3d3805d6fb"


def run_trace(values):
    """Build the reader from this checkout once for both outputs."""
    if sys.platform != "win32":
        raise RuntimeError("The release bake requires Windows x64 and MSVC 19.52.37029")
    compiler = shutil.which("cl.exe")
    if not compiler:
        raise RuntimeError("Use an MSVC x64 developer shell")
    if sha256(Path(compiler).read_bytes()).hexdigest() != RELEASE_CL:
        raise RuntimeError("Expected the MSVC 19.52.37029 x64 release compiler")
    source = str(Path(__file__).resolve().with_name("ride_trace.cpp"))
    with TemporaryDirectory() as tmp:
        exe = str(Path(tmp).resolve() / "ride.exe")
        cmd = [compiler, "/nologo", "/std:c++20", "/O2", "/MD", "/EHsc", "/fp:precise", source, "/Fe:" + exe]
        build = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, errors="replace")
        if build.returncode:
            raise RuntimeError(f"Trace build failed\n{build.stdout}{build.stderr}")
        data = values.encode("ascii")

        def read(*args):
            return subprocess.run(
                [exe, *args], cwd=tmp, input=data, stdout=subprocess.PIPE, check=True
            ).stdout

        return read(), read("--contacts")


def bake(organic, trace, output):
    from till import GRADE

    if output.exists():
        raise FileExistsError(output)
    grade = (organic / ("grade-" + GRADE[:16] + ".rg32f")).read_bytes()
    if sha256(grade).hexdigest() != GRADE:
        raise ValueError("Unknown grade")
    pins = json.loads(Path(__file__).with_name("till_traces.json").read_bytes())
    text = (trace / "poses.txt").read_text(encoding="ascii")
    poses = np.asarray(route_from(text))
    if sha256(text.encode("ascii")).hexdigest() != pins[trace.name]["poses.txt"]:
        raise ValueError("Unexpected recording")
    # SW (329,744), 80 m square of the same 2 m grid as furrow_study.
    grid = np.frombuffer(grade, dtype="<f4").reshape(2049, 2049, 2)[1488:1649:4, 658:819:4, 0].astype(float)
    values = " ".join(map(str, grid.ravel())) + "\n" + text
    raw, contact = run_trace(values)
    table = np.loadtxt(BytesIO(raw))
    if (
        table.shape != (501, 692)
        or not np.isfinite(table).all()
        or not np.array_equal(table[:, 0], np.arange(100, 601))
    ):
        raise ValueError("Missing rig samples")
    bones = table[:, 4:].reshape(501, 172, 4)
    pixels = pack(bones)
    actual = unpack(pixels)[:501]
    report = audit(grid, poses, table[:, 1:4], actual)
    report["poses"] = pins[trace.name]["poses.txt"]
    # This observed drive only. Intersect the old surface-specific marks
    # with actual support, without creating ink on any new receiver.
    weight = bytes.fromhex(contact.decode("ascii"))
    if len(weight) != 1024**2:
        raise ValueError("Missing coverage")
    sources = {}
    for name in ("mask.rgba", "sward.json"):
        raw = (trace / name).read_bytes()
        if sha256(raw).hexdigest() != pins[trace.name][name]:
            raise ValueError(name)
        sources[name] = raw
    sources["poses.txt"] = text.encode("ascii")
    sources["mask.rgba"] = contact_mask(sources["mask.rgba"], weight)
    report["seats"] = table[:, 1:4].tolist()
    output.mkdir()
    import tread_encode

    track = output / "Track"
    track.mkdir()
    for name, raw in sources.items():
        (track / name).write_bytes(raw)
    tread_encode.encode(track)
    target = output / "Ride.png"
    Image.fromarray(pixels).save(target)
    report["texture"] = sha256(target.read_bytes()).hexdigest()
    print(trace.name, {k: v for k, v in report.items() if k != "seats"})
    (output / "ride.json").write_text(
        json.dumps(report, allow_nan=False) + "\n", encoding="ascii", newline="\n"
    )


if __name__ == "__main__":
    bake(*(Path(s) for s in sys.argv[1:]))
