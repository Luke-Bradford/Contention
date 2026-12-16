"""Optional compact UV lookup for a shared 12-vertex upper smoke mesh."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from combat_atlas import png
from deck_fire import checked, digest, HERE
from smoke_bounds import MIPS, area, contains, outline, support
from smoke_light import inspect, load, PIN as SOURCE
from smoke_cells import STEPS, TILE


def layout(full_res):
    if full_res:
        return "Near", "drift_near.png", "smoke_near.json", (1,)
    return "Cut", "drift_uv.png", "smoke_cut.json", MIPS


TRIANGLES = [[0, i, i + 1] for i in range(1, 11)]


def endpoints(alpha, steps):
    # Preserve the bilinear footprint for BOTH cells mixed over this interval.
    # Check the actual quantized shape so rounding cannot trim a faint wisp.
    poly, _ = outline(alpha, steps=steps)
    n = len(poly)
    if not 3 <= n <= 12:
        raise ValueError("Wrong fan size")
    packed = np.rint(poly * 255).astype(np.uint8)
    uv = packed.astype(float) / 255
    points = np.concatenate([support(alpha, s) for s in steps]) / TILE
    if not contains(uv, points) or any(area(uv[t]) <= 0 for t in TRIANGLES[: n - 2]):
        raise ValueError("Rounded fan misses smoke or folds")
    # Trailing copies of the last vertex collapse unused triangles.
    return np.pad(packed, ((0, 12 - n), (0, 0)), mode="edge")


def table(alpha, *, steps=MIPS):
    if alpha.shape != (64, TILE, TILE) or alpha.dtype != np.uint8:
        raise ValueError("Smoke coverage layout")
    rows = []
    for i in range(len(alpha)):
        # At the last sample, repeat the preceding interval. Never cross
        # from one pocket to the next.
        first = i - 1 if i % STEPS == STEPS - 1 else i
        rows.append(endpoints(alpha[first : first + 2], steps))
    return np.stack(rows).reshape(64, 6, 4)


def expected(root, steps):
    load(root, 40)
    a, _, _ = inspect(root)
    return table(a[..., 3], steps=steps)


def bake(root, *, full_res=False):
    folder, file, pin, steps = layout(full_res)
    data = expected(root, steps)
    dest = root / folder
    try:
        dest.mkdir()
    except FileExistsError as error:
        raise FileExistsError(f"Keep {dest} intact. Bake in a fresh tree.") from error
    png(dest / file, data)
    rec = dict(
        texture=file,
        sha256=digest(dest / file),
        source_sha256=digest(root / "Kit" / SOURCE),
        triangles=TRIANGLES,
        rows=64,
        columns=6,
        channels=["even_u", "even_v", "odd_u", "odd_v"],
        filter="point",
        box_steps=list(steps),
        linear=True,
        presentation_only=True,
    )
    (dest / pin).write_text(
        json.dumps(rec, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def read(root, *, full_res=False):
    folder, file, pin, steps = layout(full_res)
    dest = root / folder
    rec = json.loads((dest / pin).read_bytes())
    if (
        rec != json.loads((HERE / pin).read_bytes())
        or rec["texture"] != file
        or rec["box_steps"] != list(steps)
    ):
        raise ValueError("Unselected smoke mesh")
    checked(dest / file, rec["sha256"])
    checked(root / "Kit" / SOURCE, rec["source_sha256"])
    with Image.open(dest / file) as im:
        if im.mode != "RGBA" or im.size != (6, 64):
            raise ValueError("Smoke UV layout")
        data = np.array(im)
    if not np.array_equal(data, expected(root, steps)):
        raise ValueError("Mismatched smoke mesh")
    return data.reshape(64, 12, 2) / 255.0


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    if mode in ("bake", "bake-near"):
        bake(root, full_res=mode == "bake-near")
    elif mode in ("verify", "verify-near"):
        print(read(root, full_res=mode == "verify-near").shape)
    else:
        raise ValueError(mode)
