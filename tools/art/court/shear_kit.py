"""Build and check a separate, private candidate. Previous kits stay immutable."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from shear_body import IDS, CONTACT, LAST, SPAN, folded, coat
from shear_air import CUES, LEVELS, N, FPS, DX, DZ, WIDTH, HEIGHT, solve

MANIFEST = Path(__file__).with_suffix(".json")
NAMES = {"paint.png", "trim.json"} | {
    cue + suffix for cue in CUES for suffix in (".png", "_far.png")
}


def poses(folder):
    data = np.load(folder / "trim.npy", allow_pickle=False)
    if data.shape != (LAST - CONTACT + 1, len(IDS), 3) or not np.allclose(
        data, [folded(data[0], i) for i in range(CONTACT, LAST + 1)], atol=1e-6, rtol=0
    ):
        raise ValueError("Fold poses do not match the model")
    return dict(
        space="metres in lead body at start",
        ids=IDS,
        first=CONTACT,
        xyz=data.round(6).tolist(),
    )


def bake(root):
    from grit_field import pack, pack_far

    folder = root / "Kit"
    folder.mkdir()
    for cue in CUES:
        grids = list(solve(cue))
        for method, suffix in [(pack, ".png"), (pack_far, "_far.png")]:
            a = np.stack([method(g) for g in grids])
            n = a.shape[1]
            sheet = (
                a.reshape(8, 8, n, n, 4)
                .transpose(0, 2, 1, 3, 4)
                .reshape(8 * n, 8 * n, 4)
            )
            Image.fromarray(sheet).save(folder / (cue + suffix))
    Image.fromarray(np.rint(coat()[::-1] * 255).astype("u1")).save(folder / "paint.png")
    (folder / "trim.json").write_text(
        json.dumps(poses(root / "moving40"), separators=(",", ":")),
        encoding="utf8",
        newline="\n",
    )
    return record(folder)


def readback(layers, far):
    from grit_field import unpack, unpack_far

    totals = []
    for tile in layers:
        g = (unpack_far if far else unpack)(tile)
        if g[:, [0, -1]].any() or g[:, :, [0, -1]].any() or (not far and g[-1].any()):
            raise ValueError("Clipped volume")
        totals.append(g.sum(dtype="f8") * (4 if far else 1) * DX**2)
    a = np.array(totals)
    last = int(np.nonzero(a)[0][-1]) if a.any() else -1
    if (
        len(a) != N
        or a[0]
        or a[-1]
        or last < 40
        or 0 in a[1 : last + 1]
        or a.argmax() > 12
    ):
        raise ValueError("Missing cloud or wrong timing")
    return a


def record(folder):
    from grit_kit import tiles
    from grit_layout import CUTS

    if set(f.name for f in folder.iterdir()) != NAMES:
        raise ValueError("Unexpected kit")
    rows = []
    for cue, z in zip(CUES, LEVELS, strict=True):
        near, far = [readback(tiles(folder, cue, b), b) for b in (False, True)]
        delta = float(abs(near - far).max() / near.max())
        if delta > 0.02:
            raise ValueError("Changed optical area at distance")
        rows.append(
            dict(
                cue=cue,
                anchor_height_m=z,
                peak_age=int(near.argmax()),
                peak_m2=round(float(near.max()), 5),
                max_delta_over_peak=round(delta, 6),
            )
        )
    return dict(
        fps=FPS,
        grid=[WIDTH, WIDTH, HEIGHT],
        cell_m=[DX, DX, DZ],
        far_cuts=list(CUTS),
        frames=N,
        paint_span_m=SPAN,
        first=CONTACT,
        last=LAST,
        smoke=rows,
        sha256={
            name: sha256((folder / name).read_bytes()).hexdigest()
            for name in sorted(NAMES)
        },
    )


def check(root, all_views=False):
    folder = root / "Kit"
    if record(folder) != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Wrong private delivery")
    trim = json.loads((folder / "trim.json").read_bytes())
    for sub in (
        ("moving40", "moving150", "finalstill40", "finalstill150")
        if all_views
        else ("moving40",)
    ):
        entry = json.loads(json.dumps(poses(root / sub)))
        if entry != trim:
            raise ValueError("Mismatched fold in " + sub)


if __name__ == "__main__":
    base, support, mode = sys.argv[1:]
    sys.path.append(str(Path(support).resolve(strict=True)))
    path = Path(base).resolve(strict=True)
    if mode == "bake":
        print(json.dumps(bake(path), indent=2))
    elif mode == "verify":
        check(path, True)
    else:
        raise ValueError(mode)
