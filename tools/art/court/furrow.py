"""Crop-specific Vale ground maps. Read the original masks and write a new private delivery."""

from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from vale_plan import PARCELS
from vale_edges import path, pixels
from vale_ground import PPM, SIZE, bands, noise, saturate


def digest(data):
    return hashlib.sha256(data).hexdigest()


def map_digests(plan):
    """Accept the map record from either supported checkout line ending."""
    lf = plan.replace(b"\r\n", b"\n")
    return digest(lf), digest(lf.replace(b"\n", b"\r\n"))


def bearing(poly):
    delta = np.roll(poly, -1, axis=0) - poly
    dx, dy = delta[np.linalg.norm(delta, axis=1).argmax()]
    return float(np.arctan2(dy, dx))


def boundaries(world):
    """Use the same outlines as vale_edges, including the bends at each strip end."""
    owner = Image.new("L", (SIZE, SIZE))
    draw = ImageDraw.Draw(owner)
    orientations = np.full(len(PARCELS) + 1, np.nan, "f")
    crop = np.zeros(len(orientations), "uint8")
    kinds = ("wheat", "stubble", "ploughed", "fallow")
    for t in world["terrain"]:
        if not t["id"].startswith("strip_"):
            continue
        idx = int(t["id"][6:])
        if (
            t["id"] != f"strip_{idx}"
            or idx not in range(len(PARCELS))
            or t["class"] != "field"
            or np.isfinite(orientations[idx + 1])
        ):
            raise ValueError("Unexpected strip " + t["id"])
        use, poly = PARCELS[idx]
        if not np.array_equal(poly, t["polygon"]):
            raise ValueError("Check crop allocation on " + t["id"])
        outline, _ = path(poly, 2.85, True)
        draw.polygon(pixels(outline), idx + 1)
        orientations[idx + 1] = bearing(poly)
        crop[idx + 1] = kinds.index(use) + 1
    if not np.isfinite(orientations[1:]).all():
        raise ValueError("Missing field")
    orientations[0] = 0.0
    margin = owner.point([0] + [255] * 255).filter(ImageFilter.GaussianBlur(4.25 * PPM))
    return np.array(owner), np.array(margin), orientations, crop


def undisturbed(world, owner, marks):
    """Keep the original bearings on beds and painted wheel/puddle pixels.

    Straight strip polygons and rounded strip paint each remove the old rows.
    Garden beds write zero into the straight strip mask, keeping their
    original bearing on this map. Painted wheel and pool pixels always
    keep the original bearing.
    """
    original = Image.new("F", (SIZE, SIZE), np.nan)
    strips = Image.new("L", (SIZE, SIZE))
    rows = ImageDraw.Draw(original)
    field = ImageDraw.Draw(strips)
    for t in world["terrain"]:
        if t["class"] != "field":
            continue
        poly = np.asarray(t["polygon"])
        pts = [tuple(q) for q in (poly * PPM).tolist()]
        rows.polygon(pts, bearing(poly))
        field.polygon(pts, int(t["id"].startswith("strip_")))
    active = ((np.asarray(strips) != 0) | (owner != 0)) & (marks[..., 1] == 0) & (marks[..., 2] == 0)
    angle = np.array(original)
    angle[active] = np.nan
    return angle


def ground(x, y, parcels, marks, angle, crop, index, inside, legacy):
    # Keep the original lane and wet hollows. No blanket row function.
    base, mix = bands(x, y, parcels, marks, legacy)
    verge, wear, pool = np.moveaxis(marks / np.float32(255), -1, 0)
    u = x * np.cos(angle) + y * np.sin(angle)
    v = y * np.cos(angle) - x * np.sin(angle) + 2.31 * index
    long = noise(x, y, 22.6, 3038)
    patch = noise(x, y, 5.4, 6163)
    sod = noise(x, y, 1.42, 3941)
    grit = noise(x, y, 0.34, 8463)
    # A working width varies by field. Drift and soil interruptions are shared by both wheels.
    across = v + 0.24 * long + 0.12 * patch + 0.035 * sod
    width = 17.3 + 1.45 * (index % 4)
    offset = np.abs((across + 0.5 * width) % width - 0.5 * width)
    pass_wear = saturate(1.5 - 4.3 * np.abs(offset - 0.91))
    # Value of the soft boundary mask follows distance into a strip.
    # Turn the final passes along that contour. Fade them over broken soil.
    rim = inside + 0.004 * patch + 0.005 * sod + 0.007 * grit
    run = saturate(4.4 * (rim - 0.693) + 0.08 * patch + 0.085 * sod)
    turn = saturate(1.3 - 44 * np.abs(rim - 0.717)) + saturate(1.2 - 65 * np.abs(rim - 0.841))
    boundary = 1.0 - run
    # Fine marks run down the working direction with an interrupted length and ragged edges.
    a = u + 0.09 * sod
    b = across + 0.043 * grit
    strokes = noise(a * 0.038, b, 0.72, 2157)
    fine = noise(a * 0.075, b, 0.32, 4309)
    sweep = noise(a * 0.106, b, 2.75, 5308)
    broken = saturate(0.6 + patch * 0.32 + long * 0.41 + sod * 0.11)
    wet = mix[..., 2] / np.float32(255)
    tracks = np.maximum(pass_wear * run, turn * 0.86) * saturate(
        0.65 + 0.26 * sweep + 0.26 * patch + 0.26 * grit
    )
    seed, straw, soil, idle = (crop == k for k in (1, 2, 3, 4))
    # Dark overwintering wheat. Failed emergence and damp patches interrupt the tramlines.
    grass = saturate(0.86 + 0.21 * long + 0.11 * sod + 0.16 * patch - 0.3 * wet)
    t = run * (strokes * 0.062 + fine * 0.083 + 0.061 * sweep)
    green = 0.922 + 0.137 * long + 0.062 * patch + 0.087 * sod + 0.126 * grit + t - 0.32 * tracks
    straw_tone = (
        0.932
        + 0.135 * long
        + 0.11 * patch
        + 0.081 * sod
        + 0.117 * grit
        + run * (0.12 * sweep + 0.084 * strokes + 0.134 * fine)
        - 0.218 * tracks
    )
    # Fresh earth has uneven runs of disturbed soil and almost no green between turns.
    ploughed = saturate(8.7 * (rim - 0.537) + 0.11 * sod)
    lip = saturate(1.32 - 23.0 * np.abs(rim - 0.564)) * (0.69 + 0.26 * sod + 0.33 * grit)
    turned = (
        0.938
        + 0.13 * long
        + 0.09 * patch
        + 0.11 * sod
        + 0.168 * grit
        + ploughed * (0.061 * sweep + 0.10 * strokes + 0.163 * fine)
        - 0.07 * turn
        + 0.086 * boundary * sod
        - 0.21 * lip
    )
    idle_tone = (
        0.902
        + 0.081 * long
        + 0.099 * patch
        + 0.094 * sod
        + 0.16 * grit
        + ploughed * (0.069 * sweep + 0.058 * strokes + 0.119 * fine)
        - 0.072 * turn * broken
        - 0.18 * lip
    )

    def tint(first, second, value):
        p = np.asarray(first, "f")
        return p + value[..., None] * (np.asarray(second, "f") - p)

    rgb = tint((127, 112, 77), (87, 103, 68), grass - 0.21 * boundary) * green[..., None]

    def put(m, other):
        rgb[m] = other[m]

    put(straw, tint((115, 99, 75), (158, 138, 100), broken) * straw_tone[..., None])
    put(soil, tint((94, 77, 64), (75, 65, 59), wet) * turned[..., None])
    put(
        idle,
        tint(
            (129, 115, 80),
            (94, 101, 68),
            saturate(0.37 + 0.34 * patch + 0.65 * sod + 0.29 * long + 0.63 * grit - 0.29 * ploughed * strokes),
        )
        * idle_tone[..., None],
    )
    edge = np.where(
        soil | idle,
        saturate((inside - 0.48) * 30 + 0.23 * sod + 0.18 * grit) * (1.0 - 0.24 * verge),
        saturate((inside - 0.49) * 12 + 0.26 * sod + 0.23 * grit) * (1.0 - verge),
    )
    blend = edge * (wear == 0) * (pool == 0) * (crop > 0)
    # The substrate shifts the live material's existing grass and earth scans.
    dirt = (
        seed * (1 - grass + 0.5 * tracks)
        + straw * (0.33 + 0.22 * tracks + 0.19 * patch)
        + soil * (0.93 + 0.12 * sod)
        + idle * (0.16 + 0.26 * sod + 0.21 * grit)
    )
    new_mud = saturate(wet + 0.11 * soil * broken + 0.1 * tracks)
    damp = 1.0 - 0.21 * new_mud
    out = base + (rgb * damp[..., None] - base) * blend[..., None]
    sub = np.stack((0.89 - 0.28 * new_mud + 0.04 * sod, dirt, new_mud), -1)
    substrate = mix + (255 * saturate(sub) - mix) * blend[..., None]
    return np.rint(np.clip(out, 0, 255)).astype("uint8"), np.rint(substrate).astype("uint8")


def export(folder, source, dest):
    if dest.exists():
        raise FileExistsError(dest)
    original = source.read_bytes()
    world = json.loads(original)
    if world.get("id") != "brodek_vale":
        raise ValueError("Expected Brodek Vale")
    inputs = (folder / "edges.json").read_bytes()
    rec = json.loads(inputs)
    if (
        rec["map_sha256"] not in map_digests(original)
        or rec["pixels_per_m"] != PPM
        or rec["masks"] != ["verge", "wear", "puddle"]
        or rec["origin"] != "southwest"
    ):
        raise ValueError("Expected corresponding Vale edge masks")

    def load(key):
        entry = rec[key]
        name = entry["file"]
        file = folder / name
        if (
            Path(name).name != name
            or file.resolve(strict=True).parent != folder.resolve(strict=True)
            or digest(file.read_bytes()) != entry["sha256"]
        ):
            raise ValueError(key)
        with Image.open(file) as im:
            if im.mode != "RGB" or im.size != (SIZE, SIZE):
                raise ValueError(key)
            return np.array(im)

    parcels, marks = load("parcels"), load("edges")
    owner, margin, angles, kinds = boundaries(world)
    legacy = undisturbed(world, owner, marks)
    colour, mix = np.empty_like(parcels), np.empty_like(marks)
    axis = (np.arange(SIZE, dtype="f") + 0.5) / PPM
    for i in range(0, SIZE, 96):
        s = slice(i, i + 96)
        cell = owner[s]
        colour[s], mix[s] = ground(
            axis[None, :],
            axis[s, None],
            parcels[s],
            marks[s],
            angles[cell],
            kinds[cell],
            cell,
            margin[s] / np.float32(255),
            legacy[s],
        )
    dest.mkdir()
    out = dict(
        map_sha256=rec["map_sha256"],
        edge_sha256=digest(inputs),
        pixels_per_m=PPM,
        origin="southwest",
        channels=["roughness", "soil", "moisture"],
    )
    for key, data in (("albedo", colour), ("substrate", mix)):
        tmp = dest / (key + ".tmp")
        Image.fromarray(data).save(tmp, format="PNG", compress_level=2)
        h = digest(tmp.read_bytes())
        name = f"{key}-{h[:16]}.png"
        tmp.rename(dest / name)
        out[key] = dict(file=name, sha256=h)
    with (dest / "ground.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Original Organic folder with edges.json and both masks")
    parser.add_argument("source", type=Path, help="Original Vale map.json")
    parser.add_argument("dest", type=Path, help="New private output directory")
    args = parser.parse_args()
    export(args.folder, args.source, args.dest)
