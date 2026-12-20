"""Generate small, stable tiles of decorative grass for a rural Vale verge study."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from furrow import boundaries
from vale_ground import noise, saturate
from vale_map_digest import map_digests


def scatter(x0, y0, use, edges, soil):
    """One 16 m tile. Inputs are the corresponding 64 by 64 SW-first mask windows."""
    if use.shape != (64, 64) or edges.shape != (64, 64, 3) or soil.shape != (64, 64):
        raise ValueError("Expected a 16 m tile")
    rng = np.random.default_rng([9182, x0, y0])
    # Jittered roots at 2.5 candidates per metre along each axis.
    j, i = np.indices((40, 40))
    x, y = (i + rng.random(i.shape)) * 0.4, (j + rng.random(j.shape)) * 0.4
    ix, iy = (x * 4).astype(int), (y * 4).astype(int)
    x, y = x + x0, y + y0
    verge, wear, puddle = edges[iy, ix].transpose(2, 0, 1) / 255.0
    crop = use[iy, ix]
    bare = soil[iy, ix] / 255.0
    broad = noise(x, y, 5.1, 451)
    tuft = noise(x, y, 1.17, 8609)
    shelter = saturate(0.25 + 0.49 * broad + 0.48 * tuft + 0.64 * verge)
    allowed = (crop == 0) | ((crop == 4) & (verge > 0.09))
    # Never put long blades in the cart ruts, standing water or worked strips.
    keep = allowed & (wear < 0.045) & (puddle == 0) & (bare < 0.29) & (rng.random(i.shape) < shelter**1.35)
    height = (0.19 + 0.42 * shelter + 0.085 * tuft) * rng.uniform(0.63, 1.22, i.shape)
    height *= np.where(crop == 4, 0.68, 1)
    # Mix pale dead stalks with darker leaves within each patch.
    variant = np.clip((1.1 + 1.1 * rng.random(i.shape) + broad * 0.72 + tuft * 0.5).astype(int), 0, 2)
    yaw = rng.uniform(0, 2 * np.pi, i.shape)
    return np.stack((variant, x, y, yaw, height), axis=-1)[keep].round(5).tolist()


def export(organic, kit, folder):
    plan = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    maps = map_digests(plan)

    def pixels(record, key):
        payload = record.read_bytes()
        meta = json.loads(payload)
        if meta["map_sha256"] not in maps or meta["origin"] != "southwest" or meta["pixels_per_m"] != 4:
            raise ValueError("Unmatched map")
        if key == "edges" and meta["masks"] != ["verge", "wear", "puddle"]:
            raise ValueError("Unexpected edge channels")
        if key == "substrate" and (
            meta["channels"] != ["roughness", "soil", "moisture"]
            or meta["edge_sha256"] != hashlib.sha256((organic / "edges.json").read_bytes()).hexdigest()
        ):
            raise ValueError("Wrong ground release")
        entry = meta[key]
        path = record.parent / entry["file"]
        if (
            path.resolve(strict=True).parent != record.resolve().parent
            or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]
        ):
            raise ValueError(key)
        with Image.open(path) as im:
            if im.size != (4096, 4096) or im.mode != "RGB":
                raise ValueError("Bad mask")
            return np.array(im)

    edges = pixels(organic / "edges.json", "edges")
    mix = pixels(kit / "ground.json", "substrate")
    owner, _, _, kinds = boundaries(json.loads(plan))
    rows = []
    # Rural test window only. A game caller needs the current exclusion masks
    # for roads, structures and water before expanding to other map tiles.
    for y in range(752, 832, 16):
        for x in range(320, 416, 16):
            s = np.s_[y * 4 : y * 4 + 64, x * 4 : x * 4 + 64]
            rows.extend(scatter(x, y, kinds[owner[s]], edges[s], mix[s][:, :, 1]))
    # Thin the outer 12 m of this comparison so its sample window has no square edge.
    rng = np.random.default_rng(641)
    rows = [r for r in rows if min(r[1] - 320, 416 - r[1], r[2] - 752, 832 - r[2]) > 12 * rng.random()]
    with (folder / "sward.json").open("x", encoding="utf8") as f:
        json.dump({"map_sha256": maps[0], "instances": rows}, f, separators=(",", ":"))
    print(len(rows), "grass instances")


if __name__ == "__main__":
    export(*(Path(arg) for arg in sys.argv[1:]))
