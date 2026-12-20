"""Brodek Vale west lane. Work the four parcels without moving the grade or roads."""

import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from furrow import boundaries
from reed_field import rows
from vale_ground import PPM, SIZE, noise, saturate
from vale_map_digest import map_digests

STRIPS = (11, 12, 13, 14)
GRADE = "28769d3b2b67d145ff18fae528a91bec6b13dd5063d13873fe12dc6d27e06caa"


def inset(mask, radius=13):
    """Distance in metres to the unworked edge. Smooth the turn, keep the actual cut line."""
    # Minimum squared distance to an unowned pixel. First search horizontally
    # in both directions, then compare the reachable rows in that column.
    cells = radius * PPM
    x = np.broadcast_to(np.arange(mask.shape[1], dtype=np.int32), mask.shape)
    left = x - np.maximum.accumulate(np.where(mask, -cells, x), axis=1)
    right = np.minimum.accumulate(np.where(mask, mask.shape[1] + cells, x)[:, ::-1], axis=1)[:, ::-1] - x
    dx2 = np.minimum(cells, np.minimum(left, right)) ** 2
    dist = dx2.copy()
    for step in range(1, min(cells, len(dist))):
        d = step * step
        np.minimum(dist[step:], dx2[:-step] + d, out=dist[step:])
        np.minimum(dist[:-step], dx2[step:] + d, out=dist[:-step])
    metres = np.maximum(np.sqrt(dist) - 0.5, 0.0) / PPM
    im = Image.fromarray(np.rint(metres * (255.0 / radius)).astype("uint8"))
    turn = np.asarray(im.filter(ImageFilter.GaussianBlur(1.7 * PPM)), dtype="f") * (radius / 255.0)
    return metres, turn


def barriers(world):
    # Cross-field hedges divide the work. Do not turn around every individual
    # bush or provide a new path through a missing section.
    image = Image.new("L", (SIZE, SIZE))
    draw = ImageDraw.Draw(image)
    for t in world["features"] + world["terrain"]:
        if "polygon" in t and (t.get("class") not in ("track", "field") or t["id"].endswith("_plot")):
            draw.polygon([(PPM * x, PPM * y) for x, y in t["polygon"]], 255)
        if t.get("type") == "hedge":
            draw.line([(x * PPM, y * PPM) for x, y in t["line"]], 255, width=2 * PPM, joint="curve")
    return np.asarray(image) != 0


def low_ground(grade, x, y):
    """Damp soil where a point is below the surrounding slopes, including on pitched land."""
    i = np.rint(2 * x).astype(int)
    j = np.rint(2 * y).astype(int)
    dx = np.minimum(12, np.minimum(i, grade.shape[1] - i - 1))
    dy = np.minimum(12, np.minimum(j, grade.shape[0] - j - 1))
    level = (grade[j, i + dx] + grade[j, i - dx] + grade[j + dy, i] + grade[j - dy, i]) * 0.25
    return saturate((level - grade[j, i]) * 3.1)


def returning(v, pitch, inset_m, radius, clearance):
    """Join neighbouring tramlines with paired arcs tangent to the return strip."""
    index = np.floor(v / pitch + 0.5)
    hand = np.where(index % 2 == 0, 1.0, -1.0)
    a = (v - index * pitch) * hand
    b = inset_m - 4.12
    axis = radius - np.hypot(np.maximum(0.0, radius - a), np.maximum(0.0, radius - b))
    # A return needs two usable runs. Test the two centres along the local
    # cross-field axis. In narrow corners let it fade before a phantom loop.
    space = np.minimum(clearance(-a * hand), clearance((pitch - a) * hand))
    ready = saturate((space - 1.8) / 4.6)
    straight = saturate((b - radius + 2.7) / 3.9)
    path = saturate(1.48 - 4.47 * np.abs(np.abs(axis) - 0.91))
    return path * np.maximum(ready, straight)


def finish(x, y, field, heading, kind, edge, contour, low, clearance):
    """Colour, soil mix and microrelief share the same travel and turn coordinates."""
    u, v = rows(x, y, heading, field)
    broad = noise(x, y, 17.6, 69)
    bank = noise(x, y, 4.17, 431)
    sod = noise(x, y, 1.08, 1722)
    grain = noise(x, y, 0.29, 5849)
    speck = noise(x, y, 0.19, 5951)
    drift = 0.29 * broad + 0.13 * bank + 0.038 * sod
    cut = contour + drift
    # The implement lifts at the end of the main run. Some ridges overshoot,
    # and the last few metres are worked across them around the perimeter.
    depth = 6.3 + 0.61 * (field % 4) + 0.42 * bank + 0.19 * sod
    line = noise(u * 0.051, v, 0.73, 902)
    pass_end = cut - depth + 0.53 * line + 0.24 * grain
    run = saturate(0.52 + 0.86 * pass_end)
    lip = saturate(1.0 - np.abs(pass_end + 0.45) * 1.31)
    turn = 1.0 - run
    rim = cut + 0.038 * grain
    width = 17.3 + 1.45 * (field % 4)
    wheel = returning(v, width, cut, (0, 6.51, 5.83, 5.1, 4.65)[kind], clearance)
    wheel *= saturate(0.77 + 0.32 * bank + 0.4 * grain + 0.25 * sod)
    # Short and long lengths of broken straw/soil in the direction of work.
    swath = noise(u * 0.11, v, 2.6, 7142)
    stroke = noise(0.14 * u, v + 0.061 * sod, 0.38, 7221)
    sweep = noise(0.08 * (x + y), rim, 0.49, 6205)
    flute = line * 0.51 + 0.81 * stroke
    ripple = flute * run + sweep * turn
    broad = 0.83 * broad + 0.41 * swath * run
    grit = 0.63 * grain + 0.47 * speck
    dry = 0.27 * broad + 0.46 * bank + 0.57 * sod + 0.65 * grit
    damp = saturate(0.04 + 0.59 * low - 0.19 * dry + 0.14 * wheel)
    glint = 0.055 * broad + 0.074 * bank + 0.088 * sod + 0.15 * grit
    # Track width and pressure are agricultural. The sim-driven tread pass is later.
    if kind == 1:
        # Young wheat. Rows fail on wet ground. Wheel tracks turn across the crop.
        cover = saturate(0.89 + 0.19 * dry + 0.12 * ripple - 0.54 * damp - 0.33 * wheel)
        hue = colour((111, 97, 73), (82, 106, 60), cover)
        value = 0.99 + 0.82 * glint + 0.102 * ripple - 0.265 * wheel + 0.045 * lip
        dirt = 1.0 - cover
        bump = 0.15 * ripple + 0.13 * grit
    elif kind == 2:
        # Harvested rows, ragged windrows and gaps where straw has been taken up.
        # The stubble strip between the hedge and grass boundary is too
        # narrow to make a full pass. More litter and no paired wheel lines.
        narrow = saturate((10.0 - contour) / 3.8)
        wheel *= (0.74 - 0.54 * narrow) * saturate(0.79 + 0.54 * swath + 0.28 * bank)
        windrow = saturate(1.34 - 0.96 * np.abs((v + 3.1) % 6.2 - 3.1))
        windrow *= run * saturate(0.68 + 0.57 * swath + 0.41 * bank)
        litter = saturate(0.49 + 0.24 * dry + 0.31 * ripple + 0.51 * windrow - 0.34 * wheel + 0.12 * narrow)
        hue = colour((110, 93, 71), (161, 141, 104), litter)
        value = 0.95 + 0.7 * glint + 0.094 * ripple + 0.11 * windrow - 0.18 * wheel
        dirt = 0.73 - 0.52 * litter
        bump = 0.29 * ripple + 0.17 * grit + 0.16 * windrow
    elif kind == 3:
        # Clods with one dark face. The plough cuts the return strips last.
        wheel *= 0.39
        ridge = ribs(v + 0.065 * grain, 0.76) * run + ribs(rim, 0.82) * turn
        heave = 0.62 * ridge + 0.49 * ripple + 0.56 * grit
        clay = saturate(0.47 + 0.34 * broad + 0.27 * bank - 0.53 * damp + 0.21 * heave)
        hue = colour((83, 68, 56), (117, 91, 69), clay)
        value = 0.96 + 0.84 * glint + 0.22 * heave + 0.085 * lip - 0.18 * wheel - 0.046 * turn
        dirt = 0.96 + 0.07 * sod
        bump = 0.39 * heave + 0.16 * ridge
    elif kind == 4:
        # Last season's swaths survive in patches. A mat of lodged straw, fresh
        # green volunteers and open earth breaks up the old working direction.
        wheel *= saturate(0.41 + 0.25 * bank + 0.51 * sod + 0.26 * broad)
        old = saturate(0.48 + 0.49 * swath + 0.55 * bank - 0.26 * damp)
        mat = noise(0.81 * u, v + 0.26 * bank + 0.226 * sod, 0.23, 601)
        nap = saturate(0.42 + 0.31 * line + 0.38 * swath + 0.42 * bank + 0.39 * mat)
        flattened = saturate(0.34 + 0.44 * dry + 0.44 * old * ripple + 0.42 * nap)
        moss = saturate(0.45 - 0.62 * broad + 0.44 * bank + 0.46 * sod - 0.17 * grain)
        gap = saturate(0.1 - 0.4 * bank - 0.49 * sod - 0.44 * grit + 0.28 * damp + 0.37 * wheel)
        hue = colour((120, 111, 79), (149, 132, 98), flattened)
        hue += (np.array([102, 106, 70]) - hue) * moss[..., None]
        hue += (np.array([110, 94, 73]) - hue) * gap[..., None]
        value = 0.985 + 0.49 * glint + 0.139 * old * ripple + 0.037 * flattened - 0.19 * wheel - 0.06 * gap
        value += 0.064 * nap + 0.036 * mat
        damp *= 0.71
        dirt = 0.14 + 0.82 * gap
        bump = 0.092 * sod + 0.18 * grit + 0.126 * old * ripple - 0.05 * gap + 0.13 * mat * (0.53 + nap)
    else:
        raise ValueError("Unknown crop")
    wear = saturate(0.69 + 0.16 * sod + 0.1 * grain - 0.32 * edge)
    value *= 1.0 - 0.21 * damp - 0.14 * wear
    dirt = saturate(dirt + 0.36 * wheel + 0.26 * wear)
    sub = np.stack((0.88 - 0.28 * damp - 0.13 * wheel + 0.06 * sod, dirt, damp), axis=-1)
    return hue * value[..., None], 255 * saturate(sub), saturate(0.5 + bump - 0.24 * wheel + 0.11 * lip)


def colour(a, b, f):
    return np.asarray(a) + f[..., None] * (np.asarray(b) - a)


def ribs(q, pitch):
    # Off-centre crest, broad broken backs and a tighter shaded face.
    t = (q / pitch) % 1
    return 0.43 - np.abs(t - 0.34) * np.where(t < 0.34, 1 / 0.34, 1 / 0.66)


def read(folder, record):
    name = record["file"]
    path = folder / name
    if not name or Path(name).name != name or path.resolve(strict=True).parent != folder.resolve(strict=True):
        raise ValueError(name)
    data = path.read_bytes()
    if digest(data) != record["sha256"]:
        raise ValueError(name)
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_map(folder, record):

    with Image.open(BytesIO(read(folder, record))) as im:
        if im.size != (SIZE, SIZE) or im.mode != "RGB":
            raise ValueError("Unexpected field layout")
        return np.array(im)


def work(mask, marks, grade, field, heading, kind, outputs, height):
    from reed_field import SIDE, X, Y, margins

    j, i = np.nonzero(mask)
    if not i.size:
        raise ValueError("Missing work area")
    left, right = max(0, i.min() - 1), min(mask.shape[1], i.max() + 2)
    first, last = max(0, j.min() - 1), min(mask.shape[0], j.max() + 2)
    dist, turns = inset(mask[first:last, left:right])
    # Use the exact same basis at both scales. A single material sample of the
    # optional 8 px/m shoulder mask already exists in the planted scene.
    for scale in (1, 2):
        ppm = scale * PPM
        top, bottom, start, stop = first * scale, last * scale, left * scale, right * scale
        if scale == 2:
            top, bottom = max(top, Y * ppm), min(bottom, (Y + SIDE) * ppm)
            start, stop = max(start, X * ppm), min(stop, (X + SIDE) * ppm)
            if start >= stop or top >= bottom:
                continue
        dims = ((right - left) * scale, (last - first) * scale)

        def sample(grid):
            if scale == 1:
                return grid
            return np.asarray(Image.fromarray(grid).resize(dims, Image.Resampling.BILINEAR))

        distance, smooth = sample(dist), sample(turns)
        for row in range(top, bottom, 112):
            yindex = np.arange(row, min(row + 112, bottom))[:, None]
            xindex = np.arange(start, stop)[None, :]
            ix = (yindex // scale, xindex // scale)
            local = (yindex - first * scale, xindex - left * scale)
            x, y = (xindex + 0.5) / ppm, (yindex + 0.5) / ppm
            d = distance[local]

            def clearance(m):
                tx = np.rint(local[1] - np.sin(heading) * m * ppm).astype(int)
                ty = np.rint(local[0] + np.cos(heading) * m * ppm).astype(int)
                return smooth[ty.clip(0, dims[1] - 1), tx.clip(0, dims[0] - 1)]

            a, s, h = finish(x, y, field, heading, kind, d, smooth[local], low_ground(grade, x, y), clearance)
            edge = marks[ix]
            amount = mask[ix] * (edge[..., 1] == 0) * (edge[..., 2] == 0)
            cut = saturate((d - 0.21 + 0.46 * noise(x, y, 0.71, 233) + 0.19 * noise(x, y, 0.29, 97)) / 1.04)
            blend = cut * amount * saturate(1.0 - edge[..., 0] / 175.0)

            def coat(old, fresh, factor):
                return np.clip(np.rint(old + factor * (fresh - old)), 0, 255).astype("uint8")

            if scale == 1:
                for out, data in zip(outputs, (a, s), strict=True):
                    out[ix] = coat(out[ix], data, blend[..., None])
            else:
                target = (yindex - Y * ppm, xindex - X * ppm)
                height[target] = coat(height[target], h * 255.0, blend * margins(x, y))


def stubble(mask, soil_map, heading, origin):
    """Small fallen-straw and seed patches. Use the same pass direction as the surface."""
    rng = np.random.default_rng(91611)
    # Erode by a clump radius to keep the oversailing sprays off the lane.
    eligible = np.asarray(Image.fromarray(mask.astype("uint8")).filter(ImageFilter.MinFilter(7)))
    j, i = np.nonzero(eligible)
    x = origin[0] + (i + rng.random(i.shape)) / PPM
    y = origin[1] + (j + rng.random(i.shape)) / PPM
    u, v = rows(x, y, heading, 12)
    patch = noise(x, y, 2.6, 134)
    wind = noise(u * 0.16, v, 0.81, 851)
    growth = noise(x, y, 0.79, 184)
    soil = soil_map[j, i] / 255.0
    fill = saturate(0.54 + 0.43 * wind + 0.57 * growth + 0.31 * patch)
    # Lodged growth follows broken lengths of the previous passes.
    line = noise(0.16 * u, v + 0.17 * patch, 0.37, 894)
    gather = saturate(0.71 + 0.67 * line + 0.25 * wind)
    keep = rng.random(i.shape) < (0.019 + 0.224 * fill**1.7) * gather * saturate(1.11 - 1.26 * soil)
    dry = rng.random(i.shape) < 0.35 + 0.39 * wind - 0.31 * patch
    # A few taller seed heads survive in unworked patches.
    grown = (fill > 0.7) & (growth > 0.06) & (rng.random(i.shape) < 0.11)
    kind = 2 * grown + dry
    key = 2 * kind + rng.integers(0, 2, i.shape)
    yaw = heading + rng.normal(0, 0.26, i.shape) + 0.44 * patch + np.pi * rng.integers(0, 2, i.shape)
    width = rng.uniform(0.57, 1.06, i.shape)
    height = rng.uniform(0.58, 1.39, i.shape) * (0.7 + 0.4 * fill) * np.where(grown, 0.67, 1.0)
    return np.stack((key, x, y, yaw, width, height), axis=1)[keep].round(5).tolist()


def export(organic, source, shoulder, dest):
    if dest.exists():
        raise FileExistsError(dest)
    path = Path(__file__).resolve()
    map_bytes = (path.parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    world = json.loads(map_bytes)
    record = json.loads((source / "ground.json").read_bytes())
    edges = (organic / "edges.json").read_bytes()
    grade = json.loads((organic / "grade.json").read_bytes())
    maps = map_digests(map_bytes)
    if (
        record != json.loads(path.with_name("furrow_release.json").read_bytes())
        or record["map_sha256"] not in maps
        or record["edge_sha256"] != digest(edges)
        or grade["map_sha256"] not in maps
        or grade["sha256"] != GRADE
    ):
        raise ValueError("Unmatched Vale sources")
    surface = np.frombuffer(read(organic, grade), dtype="<f4").reshape(2049, 2049, 2)[..., 0]
    marks = load_map(organic, json.loads(edges)["edges"])
    pair_maps = [load_map(source, record[key]) for key in ("albedo", "substrate")]
    reed = (shoulder / "Reed.png").read_bytes()
    if digest(reed) != "d1781fbebd25a430c912fd7366489fbeac31c85044bd4ebd37aaa4f5ab6ab776":
        raise ValueError("Wrong west lane detail layer")
    with Image.open(BytesIO(reed)) as im:
        detail = np.array(im)
    owner, _, angles, kinds = boundaries(world)
    excluded = barriers(world)
    for strip in STRIPS:
        k = strip + 1
        work((owner == k) & ~excluded, marks, surface, k, angles[k], kinds[k], pair_maps, detail[..., 0])

    use = (owner == 12) & ~excluded & ~marks[..., 1:].any(axis=2) & (marks[..., 0] < 105)
    r, c = np.nonzero(use)
    area = (slice(r.min() - 4, r.max() + 5), slice(c.min() - 4, c.max() + 5))
    sprays = stubble(
        use[area], pair_maps[1][area][..., 1], angles[12], (area[1].start / PPM, area[0].start / PPM)
    )
    dest.mkdir()
    payload = json.dumps(sprays, separators=(",", ":")).encode("ascii")
    (dest / "stubble.json").write_bytes(payload)
    litter = dict(file="stubble.json", count=len(sprays), sha256=digest(payload))
    print(litter)
    keys = ("albedo", "substrate", "detail")
    files = {}
    for key, pixels in zip(keys, (*pair_maps, detail), strict=True):
        temp = dest / (key + ".tmp")
        Image.fromarray(pixels).save(temp, format="PNG", compress_level=2)
        sha = digest(temp.read_bytes())
        name = key + "-" + sha[:16] + ".png"
        temp.rename(dest / name)
        files[key] = dict(file=name, sha256=sha)
    detail_record = files.pop("detail")
    record.update(files)
    (dest / "ground.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf8", newline="\n")
    release = dict(
        ground=record,
        detail=detail_record,
        litter=litter,
        previous_detail=digest(reed),
        grade=GRADE,
        strips=STRIPS,
    )
    (dest / "till.json").write_text(json.dumps(release, indent=2) + "\n", encoding="utf8", newline="\n")
    print(dest, detail_record["sha256"])


if __name__ == "__main__":
    export(*(Path(x) for x in sys.argv[1:]))
