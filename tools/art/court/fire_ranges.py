"""Per-slice limits for bilinear samples, independent of the view."""

from pathlib import Path
import json
import sys
import numpy as np
from combat_atlas import png
from deck_fire import checked, digest, HERE
from fire_volume import LENGTH, META, check_plane, load, shape

TEXTURE = "limits.png"
PIN = "fire_ranges.json"
ORDER = ("crown", "skirt")


def rectangle(slice_):
    # A cell centre can contribute to a bilinear gather one cell below
    # and to its left. Store ranges of the gather's lower integer index.
    h, w = slice_.shape
    check_plane(h, w)
    v, u = np.nonzero(slice_)
    if len(u) == 0:
        return (0, 0, 0, 0)
    # Nonempty ranges always have both exclusive ends >= 1.
    return (
        max(0, u.min() - 1),
        max(0, v.min() - 1),
        min(w - 1, u.max() + 1),
        min(h - 1, v.max() + 1),
    )


def pack(fields):
    tables = []
    for kind in ORDER:
        volume = fields[kind]
        if volume.dtype != np.uint8 or volume.shape != (LENGTH, *shape(kind)):
            raise ValueError("Bad volume shape")
        tables.append(
            np.array([[rectangle(s) for s in frame] for frame in volume], np.uint8)
        )
    return np.concatenate(tables, axis=1).transpose(1, 0, 2).copy()


def bake(root):
    image = pack(load(root))
    dest = root / "Ranges"
    dest.mkdir(exist_ok=False)
    png(dest / TEXTURE, image)
    record = dict(
        texture=TEXTURE,
        sha256=digest(dest / TEXTURE),
        volumes_sha256=digest(root / "Kit" / META),
        columns=LENGTH,
        order=ORDER,
        rows=[shape(kind)[0] for kind in ORDER],
        channels=["min_x", "min_y", "end_x", "end_y"],
        end_exclusive=True,
        presentation_only=True,
    )
    (dest / PIN).write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def limits(root, fields):
    from PIL import Image

    dest = root / "Ranges"
    rec = json.loads((dest / PIN).read_bytes())
    if rec != json.loads((HERE / PIN).read_bytes()):
        raise ValueError("Unselected limits")
    checked(dest / TEXTURE, rec["sha256"])
    checked(root / "Kit" / META, rec["volumes_sha256"])
    with Image.open(dest / TEXTURE) as image:
        a = np.array(image)
    if not np.array_equal(a, pack(fields)):
        raise ValueError("Bounds mismatch")
    return dict(
        zip(
            ORDER,
            np.split(a.transpose(1, 0, 2), [shape(ORDER[0])[0]], axis=1),
            strict=True,
        )
    )


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    if mode == "bake":
        bake(root)
    elif mode == "verify":
        limits(root, load(root))
    else:
        raise ValueError(mode)
