"""Recover the 3D contact, sun and depth from the street comparison. Blender only."""

import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from street_stage import SOURCE, site, setup
from street_verify import verify
from street_timing import BEATS


def capture(root, h, out):
    from deck_scene import passes

    if h not in (40, 150):
        raise ValueError("Unknown street camera")
    verify(root / "StreetDamage")
    sc = setup(root, h, 1280, 2)
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 1
    state = site(sc, root, h == 150)
    state(BEATS["verge"])
    sc.view_layers[0].update()
    out.mkdir()
    camera = sc.camera
    sun = sc.objects["Sun"]
    rec = dict(
        height=h,
        eye=list(camera.location),
        lens=camera.data.lens,
        matrix=[list(row) for row in camera.matrix_world],
        sun=list(sun.matrix_world.to_3x3().col[2]),
        points=[list(p) for p in SOURCE[:2]],
    )
    (out / "pose.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf8")
    passes(sc, out)
    sc.render.filepath = str(out / "plate.png")
    bpy.ops.render.render(write_still=True, scene=sc.name)
    (path,) = out.glob("*Depth*.exr")
    img = bpy.data.images.load(str(path))
    buf = np.empty(len(img.pixels), dtype="f")
    img.pixels.foreach_get(buf)
    depth = buf.reshape(720, 1280, -1)[::-1, :, 0]
    if not np.isfinite(depth).all() or depth.min() <= 0 or np.ptp(depth) < 1:
        raise ValueError("Bad Z pass")
    np.save(out / "depth.npy", depth)
    print(h, rec, flush=True)


if __name__ == "__main__":
    folder, utils, height, dest = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(utils).resolve(strict=True)))
    capture(Path(folder).resolve(strict=True), int(height), Path(dest).resolve())
