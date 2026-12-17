"""Bake, check and select the private street dust textures."""

from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

from grit_layout import CUES, N, SPAN, RISE, HEIGHT, TILE, FAR_WIDTH, CUTS
from grit_field import Field, pack, pack_far, unpack, unpack_far
from grit_ground import EDGE, deposit, surface
from grit_spray import spray, FAR, COUNT
from street_verify import sha, HERE, verify
from street_timing import FPS

PIN = "grit_kit.json"


def points(root, cue):
    # The NPY is a local readback of the selected EXR, never an engine input.
    samples = np.load(root / (cue + ".npy"), allow_pickle=False)
    if samples.dtype != np.float32 or not np.array_equal(
        samples, spray(cue).astype("f2").astype("f")
    ):
        raise ValueError("Invalid point cache")
    return samples


def bake(root):
    folder = root / "Kit"
    # The only allowed inputs here are the newly baked point tables.
    if {p.name for p in folder.iterdir()} != {cue + ".exr" for cue in CUES}:
        raise ValueError("Use a fresh folder with only the two point tables")
    for cue in CUES:
        rows = points(root, cue)
        field = Field(cue)
        regular, coarse = [], []
        for f in range(N):
            g = field.density(f)
            regular.append(pack(g))
            coarse.append(pack_far(g))
        for name, frames, n in [
            (cue, regular, TILE),
            (cue + "_far", coarse, FAR_WIDTH),
        ]:
            sheet = (
                np.stack(frames)
                .reshape(8, 8, n, n, 4)
                .transpose(0, 2, 1, 3, 4)
                .reshape(n * 8, n * 8, 4)
            )
            Image.fromarray(sheet).save(folder / (name + ".png"))
        Image.fromarray(deposit(cue, rows)).save(folder / (cue + "_fallout.png"))
        print(cue, "written", flush=True)


def tiles(folder, cue, far):
    n = FAR_WIDTH if far else TILE
    path = folder / (cue + ("_far" if far else "") + ".png")
    with Image.open(path) as img:
        if img.mode != "RGBA" or img.size != (8 * n, 8 * n):
            raise ValueError("Wrong field size")
        return (
            np.array(img)
            .reshape(8, n, 8, n, 4)
            .transpose(0, 2, 1, 3, 4)
            .reshape(N, n, n, 4)
        )


def stats(a, far):
    densities = []
    for tile in a:
        g = (unpack_far if far else unpack)(tile)
        if (
            np.any(g[:, [0, -1], :])
            or np.any(g[:, :, [0, -1]])
            or (not far and np.any(g[-1]))
        ):
            raise ValueError("Tile edge")
        densities.append(float(g.sum(dtype="f8")) * (4 if far else 1))
    moving = [i for i, v in enumerate(densities) if v]
    if not moving or moving != list(range(1, N - 1)) or np.argmax(densities) > 16:
        raise ValueError("Broken dust timing")
    return [int(np.argmax(densities)), round(max(densities), 3)]


def record(root):
    verify(root.parent / "StreetDamage")
    folder = root / "Kit"
    motion = json.loads((HERE / "street_motion.json").read_bytes())
    data = []
    for i, cue in enumerate(CUES):
        parent = motion["meshes"][i]
        if parent["cue"] != cue:
            raise ValueError("Wrong fragment cue")
        near = tiles(folder, cue, False)
        far = tiles(folder, cue, True)
        rows = points(root, cue)
        mask_path = folder / (cue + "_fallout.png")
        with Image.open(mask_path) as image:
            if (
                image.size != (EDGE, EDGE)
                or image.mode != "RGB"
                or not np.array_equal(np.array(image), deposit(cue, rows))
            ):
                raise ValueError("Wrong fallout")
        names = [
            cue + suffix for suffix in (".png", "_far.png", "_fallout.png", ".exr")
        ]
        data.append(
            dict(
                cue=cue,
                origin_m=parent["origin_m"],
                parent=parent["sha256"],
                near_peak=stats(near, False),
                far_peak=stats(far, True),
                sha256={name: sha(folder / name) for name in names},
            )
        )
    return dict(
        presentation_only=True,
        local_m=[SPAN, SPAN, RISE],
        frames=N,
        fps=FPS,
        layers=HEIGHT,
        far_boundaries=list(CUTS),
        points=COUNT,
        far_points=FAR,
        assets=data,
    )


def check(root):
    selected = json.loads((HERE / PIN).read_bytes())
    if (
        json.loads((root / "Kit" / PIN).read_bytes()) != selected
        or record(root) != selected
    ):
        raise ValueError("Unselected street textures")


def load(root, view, far):
    folder = root / "Kit"
    fields = {}
    for cue in CUES:
        data = tiles(folder, cue, far)
        with Image.open(folder / (cue + "_fallout.png")) as mask:
            ground = surface(view, cue, np.array(mask))

        def decode(f, tiles=data):
            return (unpack_far if far else unpack)(tiles[f])

        fields[cue] = (decode, points(root, cue), ground)
    return fields


if __name__ == "__main__":
    mode, path = sys.argv[1:]
    root = Path(path).resolve(strict=True)
    if mode == "bake":
        bake(root)
        with (root / "Kit" / PIN).open("x", encoding="utf8", newline="\n") as dst:
            json.dump(record(root), dst, indent=2)
            dst.write("\n")
    elif mode == "check":
        check(root)
    else:
        raise ValueError(mode)
