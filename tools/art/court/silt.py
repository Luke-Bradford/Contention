"""Follow the original Vale tractor lines. Replace colour, roughness and soil within worn ground."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageFilter

from furrow import digest
from vale_edges import path
from vale_ground import SIZE, PPM, noise, saturate
from vale_map_digest import map_digests


def measure(points, curves, reach=2.2):
    """Exact point-to-segment distances. Bin short edges to avoid a points by whole map table."""
    if not len(points):
        return np.empty(0)
    bins = {}
    for curve in curves:
        for a, b in zip(curve, curve[1:]):
            if np.array_equal(a, b):
                continue
            lo = np.floor((np.minimum(a, b) - reach) / 6).astype(int)
            hi = np.floor((np.maximum(a, b) + reach) / 6).astype(int)
            for j in range(lo[1], hi[1] + 1):
                for i in range(lo[0], hi[0] + 1):
                    bins.setdefault((i, j), []).append((a, b - a))
    values = np.full(len(points), reach ** 2, dtype=float)
    indices = np.floor(points / 6).astype(int)
    buckets, order, counts = np.unique(indices, axis=0, return_inverse=True, return_counts=True)
    groups = np.split(np.argsort(order.ravel()), np.cumsum(counts[:-1]))
    for key, ix in zip(buckets, groups, strict=True):
        if tuple(key) not in bins:
            continue
        p, d = np.asarray(bins[tuple(key)]).transpose(1, 0, 2)
        q = points[ix, None, :] - p
        t = saturate((q * d).sum(axis=2) / (d * d).sum(axis=1))
        values[ix] = np.minimum(values[ix], ((q - t[..., None] * d) ** 2).sum(axis=2).min(axis=1))
    return np.sqrt(values)


def wheel_paths(world):
    """Do not reproduce the 5-segment brush strokes of the old wear map."""
    centres, wheels, roads = [], [], []
    for row in world["terrain"]:
        if row["class"] == "road":
            roads.append(path(row["line"], .11)[0])
        if row["class"] != "track":
            continue
        p, n = path(row["line"], .57 if row["id"].endswith("_lane") else .32)
        centres.append(p)
        gauge = .82 + .093 * np.sin(.49 * p[:, 0] + .33 * p[:, 1])
        for side in (-1., 1.):
            wheels.append(p + side * n * gauge[:, None])
    return centres, wheels, roads


def smooth(x):
    t = saturate(x)
    return t * t * (3. - 2. * t)


def surfaces(points, cross, wheel, pool):
    """Water in the low cut, lighter displaced rims and broken grass on the crown."""
    x, y = points.T
    patch = noise(x, y, 2.8, 298)
    clod = noise(x, y, .54, 208)
    grit = noise(x, y, .28, 403)
    drift = noise(x, y, 5.7, 491)
    loose = noise(x, y, 1.17, 182)
    grind = smooth(.55 + .57 * loose + .42 * patch + .39 * drift - .24 * clod)
    half = .193 + .103 * grind + .061 * patch + .063 * clod + .062 * grit
    rut = smooth((half + .152 - wheel) / .30)
    lip = smooth(1 - abs(wheel - half - .096 - .046 * clod) / .212)
    crown = smooth((.67 - cross) / .52) * smooth(.44 + .61 * drift - .48 * loose + .47 * clod)
    shoulder = smooth((cross - 1.12 + .139 * loose + .046 * grit) / .58)
    weeds = np.maximum(crown, shoulder) * (1 - rut)
    # The old blue puddle mask is sparse. Use it as one input, with
    # larger, less regular patches of damp clay along the same wheel.
    hollow = .32 + .53 * drift - .49 * loose + .26 * patch + .22 * grit
    # A saturated brush stroke must still taper. Its blurred trace
    # raises the chance of ponding without becoming the outline.
    hollow += .78 * pool + .18 * clod
    water = smooth((hollow - .49) * 1.52)
    water *= smooth((half + .092 - wheel + .075 * loose + .061 * clod) / .217)
    wet = saturate(.45 + .53 * patch + .39 * loose - .16 * grit + .39 * water)
    wet *= .22 + .78 * rut
    # A washed or grassed-over length still has a trace. Interrupt
    # both the hard lip and the dark cut, keeping wet hollows intact.
    wear = np.maximum(.22 + .78 * grind, water)
    rut *= wear
    lip *= wear
    dry = .796 + .108 * clod + .097 * patch + .113 * grit + .198 * lip + .045 * loose
    dirt = np.array([137, 111, 84]) * dry[:, None]
    cut = np.array([105, 89, 74]) * (.91 + .16 * grit + .14 * loose - .27 * wet)[:, None]
    grass = np.array([102, 99, 63]) * (.88 + .22 * loose + .17 * clod + .18 * grit)[:, None]
    albedo = dirt + (cut - dirt) * rut[:, None]
    albedo += (grass - albedo) * weeds[:, None]
    albedo += (np.array([71, 65, 54]) - albedo) * water[:, None]
    rough = np.clip(.84 - .34 * wet + .049 * grit - .54 * water, .09, .975)
    soil = saturate(.82 + .2 * rut - .65 * weeds + .16 * clod)
    return albedo, 255 * np.column_stack((rough, soil)), rut, water


def apply(world, marks, colour, mix):
    centre, tracks, roads = wheel_paths(world)
    iy, ix = np.nonzero(marks[..., 1])
    points = (np.column_stack((ix, iy)) + .5) / PPM
    cross = measure(points, centre)
    wheel = measure(points, tracks)
    street = measure(points, roads, 3.7)
    blur = Image.fromarray(marks[..., 2]).filter(ImageFilter.GaussianBlur(1.65))
    pool = np.asarray(blur)[iy, ix] / 255.
    rgb, rg, rut, water = surfaces(points, cross, wheel, pool)
    blend = smooth((2.13 - cross) / .67) * smooth((street - 3.) / .7)
    blend *= smooth(marks[iy, ix, 1] / 63.)
    for target, revised in ((colour, rgb), (mix[..., :2], rg)):
        before = target[iy, ix].astype(float)
        target[iy, ix] = np.clip(np.rint(before + (revised - before) * blend[:, None]), 0, 255).astype("uint8")
    return dict(tracks=len(centre), affected=int((blend > 0).sum()),
                wheel=int((blend * rut > .5).sum()), water=int((blend * water > .5).sum()))


def read(folder, entry):
    file = folder / entry["file"]
    if (file.name != entry["file"] or file.resolve(strict=True).parent != folder.resolve(strict=True)
            or digest(file.read_bytes()) != entry["sha256"]):
        raise ValueError("Ground source changed")
    with Image.open(file) as im:
        if im.mode != "RGB" or im.size != (SIZE, SIZE):
            raise ValueError("Expected full size RGB Vale maps")
        return np.array(im)


def publish(dest, record, colour, mix):
    """A failed encode or write leaves the requested path available for a retry."""
    if dest.exists():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=dest.parent) as session:
        ready = Path(session) / "ready"
        ready.mkdir()
        for key, array in (("albedo", colour), ("substrate", mix)):
            file = ready / (key + ".tmp")
            Image.fromarray(array).save(file, format="PNG", compress_level=2)
            h = digest(file.read_bytes())
            name = key + "-" + h[:16] + ".png"
            file.rename(ready / name)
            record[key] = dict(file=name, sha256=h)
        (ready / "ground.json").write_bytes((json.dumps(record, indent=1) + "\n").encode("ascii"))
        if dest.exists():
            raise FileExistsError(dest)
        ready.rename(dest)


def export(organic, furrow, source, dest):
    if dest.exists():
        raise FileExistsError(dest)
    data = source.read_bytes()
    prior = json.loads(Path(__file__).with_name("furrow_release.json").read_bytes())
    edges = (organic / "edges.json").read_bytes()
    maps = map_digests(data)
    edge_pin = digest(edges)
    if (json.loads((furrow / "ground.json").read_bytes()) != prior or prior["map_sha256"] not in maps
            or edge_pin != prior["edge_sha256"]):
        raise ValueError("Expected the matching Vale, Furrow and edge deliveries")
    marks = read(organic, json.loads(edges)["edges"])
    colour, mix = (read(furrow, prior[k]) for k in ("albedo", "substrate"))
    print(apply(json.loads(data), marks, colour, mix))
    # Keep the #1234 schema and Furrow's map line-ending convention.
    record = dict(map_sha256=next(pin for pin in maps if pin == prior["map_sha256"]),
                  edge_sha256=edge_pin, pixels_per_m=PPM, origin="southwest",
                  channels=["roughness", "soil", "moisture"])
    publish(dest, record, colour, mix)


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
