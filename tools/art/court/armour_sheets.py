"""Project the steel impact and its lingering smoke separately for the combat material."""

from pathlib import Path
import json
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armour_motion import FPS, HITS, HERE, digest, travel
from armour_flow import STEP, BINS, fields, bake, emitters
from combat_atlas import N, X, Y, project, png, smooth, bilinear

SUFFIXES = ("", "_rlt", "_bbf")
BURST = "armour_grit"
TRAIL = "armour_haze"
# Each sheet is allowed to finish once. Never replay its warm-up on a survivor.
CLIPS = {BURST: (HITS[-1], HITS[-1] + 55, 10.4), TRAIL: (85, 224, 8.9)}


def active(key):
    rows = emitters()["target"]
    return [
        r
        for r in rows
        if (r[-2] == 3 if key == TRAIL else r[-2] != 3 and r[0] >= HITS[-1])
    ]


def image(field, key, frame, sources):
    grid = bake(field, "target", frame, sources)[0]
    if not grid.activeVoxelCount():
        return np.zeros((N, N, 7), "f")
    lo, hi = map(np.array, grid.evalActiveVoxelBoundingBox())
    lo -= 2
    val = np.zeros(tuple(hi - lo + 3), "f")
    grid.copyToArray(val, ijk=tuple(map(int, lo)))
    slab = project(val, None, STEP)
    origin = lo * STEP + np.array(BINS["target"][0])
    first, last, span = CLIPS[key]
    centre = 1.36 if key == TRAIL else 1.53 + travel(first)
    base = 0.86 if key == TRAIL else 0.0
    x = (X + 0.5 - 128) * span / N + centre
    z = (245.5 - Y) * span / N + base
    out = bilinear(slab, (x - origin[0]) / STEP, (z - origin[2]) / STEP)
    out[..., 0] *= smooth(5, 16, np.minimum.reduce([X, Y, N - 1 - X, N - 1 - Y]))
    return out.astype("f")


def tiles(key, planes):
    for i in range(64):
        pos = i * (len(planes) - 1) / 63.0
        left = min(int(pos), len(planes) - 2)
        p, q = planes[left : left + 2]
        u = pos - left
        a = p[:, :, :1] * (1 - u)
        b = q[:, :, :1] * u
        alpha = a + b
        lights = (p[:, :, 1:] * a + q[:, :, 1:] * b) / np.maximum(alpha, 1.0e-7)
        tint = [0.608, 0.546, 0.463] if key == BURST else [0.359, 0.334, 0.301]
        colour = tint * (0.24 + 0.57 * lights[:, :, 2:3] + 0.18 * lights[:, :, 5:6])
        # Quantize coverage once, independent of the precision of each colour array.
        coverage = np.rint(np.clip(alpha, 0, 1) * 255).astype("uint8")
        yield [
            np.concatenate(
                [np.rint(np.clip(v, 0, 1) * 255).astype("uint8"), coverage], axis=2
            )
            for v in (colour, lights[:, :, :3], lights[:, :, 3:])
        ]


def inspect(sheets):
    alpha = sheets[0][..., 3]
    if any(
        s.shape != (2048, 2048, 4) or not np.array_equal(s[..., 3], alpha)
        for s in sheets
    ):
        raise ValueError("Inconsistent opacity")
    blocks = alpha.reshape(8, N, 8, N).transpose(0, 2, 1, 3).reshape(64, N, N)
    if (
        blocks[0].any()
        or blocks[-1].any()
        or blocks[:, [0, 1, 2, 3, 4, -1, -2, -3, -4, -5]].any()
        or blocks[:, :, [0, 1, 2, 3, 4, -1, -2, -3, -4, -5]].any()
    ):
        raise ValueError("Cut tile or unfinished tail")
    power = blocks.sum((1, 2))
    active = np.flatnonzero(power)
    if len(active) < 45 or not np.all(np.diff(active) == 1) or alpha.max() < 118:
        raise ValueError("Missing or weak frames")
    return dict(
        peak=int(alpha.max()),
        strongest=int(np.argmax(power)),
        active=[int(active[0]), int(active[-1])],
    )


def export(dest):
    dest.mkdir(parents=True, exist_ok=False)
    field = fields()
    manifest = {}
    for key, (start, last, span) in CLIPS.items():
        src = active(key)
        planes = []
        for frame in range(start, last + 1):
            planes.append(image(field, key, frame, src))
            if frame % 12 == 0:
                print(key, frame, flush=True)
        sheets = [np.empty((2048, 2048, 4), "uint8") for _ in SUFFIXES]
        for i, images in enumerate(tiles(key, planes)):
            row, col = divmod(i, 8)
            for sheet, part in zip(sheets, images, strict=True):
                sheet[row * N : row * N + N, col * N : col * N + N] = part
        stats = inspect(sheets)
        names = []
        hashes = {}
        for suffix, sheet in zip(SUFFIXES, sheets, strict=True):
            path = dest / ("T_" + key + suffix + ".png")
            png(path, sheet)
            names.append(path.name)
            hashes[path.name] = digest(path)
        manifest[key] = dict(
            unit="adc_mbt",
            name=key,
            presentation_only=True,
            grid=[8, 8],
            tile_px=256,
            frames=64,
            order="row-major top left",
            pivot_uv=[0.5, 246 / 256],
            alpha="straight",
            span_m=span,
            duration_s=(last - start) / FPS,
            loop=False,
            base_height_m=0.86 if key == TRAIL else 0.0,
            colour="sRGB",
            texture=names[0],
            data_linear=names[1:],
            sha256=hashes,
            coverage=stats,
        )
    (dest / "armour_sheets.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def verify(folder):
    from PIL import Image

    records = json.loads((HERE / "armour_sheets.json").read_bytes())
    if records != json.loads((folder / "armour_sheets.json").read_bytes()) or set(
        records
    ) != set(CLIPS):
        raise ValueError("Different smoke kit")
    for key, rec in records.items():
        images = []
        for suffix in SUFFIXES:
            name = "T_" + key + suffix + ".png"
            path = folder / name
            if digest(path) != rec["sha256"][name]:
                raise ValueError("Different atlas " + name)
            with Image.open(path) as im:
                if im.mode != "RGBA" or im.size != (2048, 2048):
                    raise ValueError("Atlas format")
                images.append(np.asarray(im))
        if inspect(images) != rec["coverage"]:
            raise ValueError("Alpha audit changed")


if __name__ == "__main__":
    if "--" in sys.argv:
        export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
    else:
        verify(Path(sys.argv[1]).resolve())
