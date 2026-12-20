"""Decorative growth and sub-grid surface detail for the west lane study."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from furrow import boundaries
from vale_ground import noise, saturate
from vale_map_digest import map_digests

X, Y = 240, 672
SIDE = 256
PPM = 4
N = SIDE * PPM


def read_image(folder, item):
    path = folder / item["file"]
    if (
        path.resolve(strict=True).parent != folder.resolve(strict=True)
        or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]
    ):
        raise ValueError("Wrong Vale texture")
    with Image.open(path) as im:
        if im.size != (4096, 4096) or im.mode != "RGB":
            raise ValueError(path)
        return np.asarray(im.crop((X * PPM, Y * PPM, (X + SIDE) * PPM, (Y + SIDE) * PPM)))


def exclusions(plan):
    # Stay out of farm plots, roads and the village. For the wandering farm
    # track the painted wear and substrate take precedence over the grid.
    mask = Image.new("L", (N, N))
    draw = ImageDraw.Draw(mask)
    for row in plan["terrain"] + plan["features"]:
        if "polygon" in row and (row.get("class") not in ("track", "field") or row["id"].endswith("_plot")):
            draw.polygon([((x - X) * PPM, (y - Y) * PPM) for x, y in row["polygon"]], 255)
    return np.asarray(mask.filter(ImageFilter.MaxFilter(11))) != 0


def rows(x, y, angle, field):
    u = x * np.cos(angle) + y * np.sin(angle)
    v = y * np.cos(angle) - x * np.sin(angle) + 2.31 * field
    v += 0.24 * noise(x, y, 22.6, 3038) + 0.12 * noise(x, y, 5.4, 6163) + 0.035 * noise(x, y, 1.42, 3941)
    return u, v


def margins(x, y):
    return saturate(np.minimum(np.minimum(x - 255, 479 - x), np.minimum(y - 710, 866 - y)) / 14.0)


def scatter(crop, angle, field, keep, roots, soil, inside):
    """One jittered candidate per square metre. Only apply to the proof window."""
    rng = np.random.default_rng(91642)
    j, i = np.indices((SIDE, SIDE))
    x = X + i + rng.random(i.shape)
    y = Y + j + rng.random(j.shape)
    idx = ((y - Y) * PPM).astype(int), ((x - X) * PPM).astype(int)
    use = crop[idx]
    yaw = angle[idx]
    u, v = rows(x, y, yaw, field[idx])
    clump = noise(x, y, 3.1, 3381)
    broad = noise(x, y, 11.1, 4591)
    growth = saturate(0.47 + 0.57 * clump + 0.51 * broad + roots[idx] * 0.68)
    rough = (use == 0) | (use == 4)
    rank = rough & (growth > 0.42)
    # Bent and standing straw on the bank. Smaller clumps in fallow soil.
    # Interrupted drill lengths in wheat and stubble, avoiding headland turns.
    variant = np.where(rough, np.where(broad + 0.31 * clump > 0.19, 1, 0), np.where(use == 1, 2, 3))
    line = noise(u * 0.18, v, 0.61, 8191)
    offsets = np.abs((v / (17.3 + 1.45 * (field[idx] % 4)) + 0.5) % 1 - 0.5) * (
        17.3 + 1.45 * (field[idx] % 4)
    )
    room = (np.abs(offsets - 0.91) > 0.65) & (inside[idx] > 0.879)
    density = np.where(rough, 0.21 + 0.81 * growth, saturate(0.59 + 0.42 * line + 0.41 * clump) * room)
    scale = np.where(rough, 0.49 + 0.56 * growth, 0.95)
    scale *= np.where(use == 4, 0.64, 1.0)
    scale *= np.where((use == 0) & ~rank, 0.74, 1.0)
    height = scale * rng.uniform(0.78, 1.29, i.shape)
    width = scale * rng.uniform(1.03, 1.52, i.shape)
    rotation = np.where(rough, rng.normal(0.45, 1.03, i.shape), yaw + rng.normal(0, 0.081, i.shape))
    valid = keep[idx] & (use != 3) & ((use != 0) | (soil[idx] < 0.33))
    valid &= rng.random(i.shape) < density * margins(x, y)
    bank = variant * 2 + rng.integers(0, 2, i.shape)
    return np.stack((bank, x, y, rotation, width, height), axis=-1)[valid].round(5).tolist()


def root_map(plants, trees, hedges):
    # A small litter apron at the foot of each actual crown, cane and hedge.
    roots = np.zeros((N, N), dtype="f")
    anchors = [(*p["at"], 0.32 * p["height_m"]) for p in trees]
    anchors.extend(
        (p["x"], p["y"], p["radius"] * 1.69) for p in plants if p["kind"] in ("fruit", "alder", "scrub")
    )
    anchors.extend((*p["xy"], 1.27 * p["radius"]) for p in hedges)
    for x, y, r in anchors:
        if not X - r < x < X + SIDE + r or not Y - r < y < Y + SIDE + r:
            continue
        a, b = (x - X) * PPM - 0.5, (y - Y) * PPM - 0.5
        d = PPM * r
        box = np.s_[max(0, int(b - d)) : min(N, int(b + d + 2)), max(0, int(a - d)) : min(N, int(a + d + 2))]
        j, i = np.ogrid[box]
        roots[box] = np.maximum(roots[box], saturate(1.0 - ((i - a) ** 2 + (j - b) ** 2) / d**2) ** 2)
    return roots


def surface(crop, angle, field, keep, roots, _soil, inside):
    # 8 texels/m. HLSL differentiates the filtered height in metres. Neither
    # terrain position nor the grade sampled at a plant or track is displaced.
    result = np.zeros((N * 2, N * 2, 3), dtype="uint8")
    shoulder = Image.fromarray(keep.astype("uint8") * 255).filter(ImageFilter.GaussianBlur(2.1))
    blend = np.asarray(shoulder.resize((2 * N, 2 * N), Image.Resampling.BILINEAR)) / 255.0
    for start in range(0, N * 2, 128):
        j, i = np.indices((128, 2 * N))
        j += start
        x, y = X + (i + 0.5) / 8, Y + (j + 0.5) / 8
        idx = j // 2, i // 2
        u, v = rows(x, y, angle[idx], field[idx])
        use = crop[idx]
        patch = noise(x, y, 3.9, 443)
        grain = noise(x, y, 0.23, 881)
        growth = noise(x, y, 1.14, 6631)
        tilt = 2 * np.pi * (v + 0.041 * grain + 0.039 * growth) / 0.53
        furrow = (0.55 * np.sin(tilt) + 0.19 * np.sin(2 * tilt + 0.16)) * saturate(6.0 * (inside[idx] - 0.65))
        # Bare ground has the strongest flanks, fallow the weakest.
        bump = np.choose(use, [0.04, 0.125, 0.188, 0.43, 0.07]) * furrow + 0.24 * grain + 0.093 * growth
        active = blend[j, i] * margins(x, y)
        # Accumulated litter and darker hollows; keep worn ruts clean.
        apron = saturate(roots[idx] * (0.92 + grain * 0.28 + growth * 0.33) + 0.12 * grain)
        growth = saturate(0.46 + 0.36 * patch + 0.29 * growth + 0.21 * grain)
        result[start : start + 128] = np.rint(
            255
            * np.stack(
                (
                    saturate(0.5 + bump * active),
                    apron * active,
                    np.where(use == 0, 0.55 + 0.45 * growth, 0.29 + 0.14 * growth) * active,
                ),
                axis=-1,
            )
        )
    return result


def export(organic, kit, folder):
    plan = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    world = json.loads(plan)
    maps = map_digests(plan)
    edges = (organic / "edges.json").read_bytes()
    info = json.loads(edges)
    plants = json.loads((organic / "plants.json").read_bytes())
    ground = json.loads((kit / "ground.json").read_bytes())
    if (
        ground != json.loads(Path(__file__).with_name("furrow_release.json").read_bytes())
        or hashlib.sha256(edges).hexdigest() != ground["edge_sha256"]
        or ground["map_sha256"] not in maps
        or plants["map_sha256"] not in maps
    ):
        raise ValueError("Mismatched study input")
    owner, margin, angles, kinds = boundaries(world)
    box = np.s_[Y * PPM : Y * PPM + N, X * PPM : X * PPM + N]
    field = owner[box]
    marks = read_image(organic, info["edges"])
    soil = read_image(kit, ground["substrate"])[..., 1] / 255.0
    keep = ~exclusions(world) & (marks[..., 1] < 9) & (marks[..., 2] == 0)
    roots = root_map(plants["instances"], world["trees"], info["hedge"])
    args = kinds[field], angles[field], field, keep, roots, soil, margin[box] / 255.0
    instances = scatter(*args)
    rgb = surface(*args)
    folder.mkdir()
    tex = folder / "Reed.png"
    Image.fromarray(rgb).save(tex)
    record = dict(
        map_sha256=maps[0], sha256=hashlib.sha256(tex.read_bytes()).hexdigest(), instances=instances
    )
    (folder / "reed_field.json").write_text(json.dumps(record, separators=(",", ":")), encoding="utf8")
    print(len(instances), "clumps", np.bincount([int(row[0]) for row in instances]), record["sha256"])


if __name__ == "__main__":
    export(*(Path(arg) for arg in sys.argv[1:]))
