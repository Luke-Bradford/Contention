"""Private Vale fallow trial. Preserve the lane, damp hollows and other crops."""
import json
from pathlib import Path
import sys

import numpy as np

from furrow import boundaries, digest
from silt import publish, read, smooth
from vale_ground import noise, PPM
from vale_map_digest import map_digests
from vale_plan import PARCELS

IDLE = tuple(i+1 for i, (use, _) in enumerate(PARCELS) if use == 'fallow')
MIN_MARGIN = 136


def cover(x, y, angle, parcel, wet):
    """Short stretches of broken stubble with grass and exposed earth on the same surface."""
    u = x * np.cos(angle) + y * np.sin(angle)
    v = y * np.cos(angle) - x * np.sin(angle) + 2.31 * parcel
    drift = noise(x, y, 22.6, 3038)
    stand = noise(x, y, 5.4, 6163)
    sod = noise(x, y, 1.42, 3941)
    grit = noise(x, y, .34, 8463)
    a = u + .09 * sod
    b = v + .24 * drift + .12 * stand + .035 * sod + .043 * grit
    stalk = noise(.29 * a, b, .72, 2157)
    chaff = noise(.38 * a, b, .32, 4309)
    scatter = noise(x, y, 9.82, 5205)
    # Broken turf. Keep darker clumps at the roots while the stalks
    # collect in remnants of the working direction.
    roots = smooth(.50 + .27 * stand + .31 * sod + .29 * grit - .19 * stalk + .43 * drift)
    exposed = smooth(.22 - .28 * scatter - .23 * sod - .11 * stand + .42 * chaff)
    dry = np.array([123., 103., 74.])
    grass = np.array([91., 91., 61.])
    soil = np.array([91., 74., 57.])
    rgb = dry + (grass - dry)*roots[:, None]
    rgb += (soil - rgb)*exposed[:, None]
    tone = .95 + .048*drift + .041*stand + .059*sod + .171*grit + .056*stalk + .095*chaff + .022*scatter
    # A few old paired wheel lines follow Furrow's passes, broken by regrowth.
    width = 17.3 + 1.45 * (parcel % 4)
    pos = np.abs((b + .5*width) % width - .5*width)
    memory = smooth(.37 + .51*stand + .42*scatter + .12*grit)
    hollow = smooth(1.44 - 4.94 * np.abs(pos-.91)) * memory
    tone -= .31 * hollow
    colour = rgb * (tone * (1.-.21*wet))[:, None]
    dirt = np.clip(.18 + .62 * exposed + .06*grit - .07*roots + .42*hollow, 0., 1.)
    rough = np.clip(.87 - .28*wet + .09*sod - .14*exposed + .06*chaff - .21*hollow, .32, .98)
    return colour, 255. * np.column_stack((rough, dirt))


def apply(world, marks, colour, mix):
    owner, margin, angles, _ = boundaries(world)
    inside = np.isin(owner, IDLE) & (margin > MIN_MARGIN) & (marks[..., 1] == 0) & (marks[..., 2] == 0)
    for i in range(0, len(owner), 192):
        j, ix = np.nonzero(inside[i:i+192])
        iy = j+i
        if len(ix) == 0:
            continue
        k = owner[iy, ix]
        blend = smooth((margin[iy, ix].astype(float)-MIN_MARGIN)/58.)
        blend *= 1.-marks[iy,ix,0]/255.
        rgb, surface = cover((ix+.5)/PPM, (iy+.5)/PPM, angles[k], k, mix[iy, ix, 2]/255.)
        for target, fresh in ((colour,rgb),(mix[..., :2],surface)):
            old = target[iy, ix].astype(float)
            target[iy, ix] = np.clip(np.rint(old+(fresh-old)*blend[:, None]),0,255).astype("uint8")
    return int(inside.sum())


def export(organic, previous, source, dest):
    if dest.exists():
        raise FileExistsError(dest)
    data = source.read_bytes()
    meta = json.loads((previous / "ground.json").read_bytes())
    edges = (organic / "edges.json").read_bytes()
    if (meta != json.loads(Path(__file__).with_name("silt_release.json").read_bytes())
            or meta["map_sha256"] not in map_digests(data) or digest(edges) != meta["edge_sha256"]):
        raise ValueError("Wrong input maps")
    marks = read(organic, json.loads(edges)["edges"])
    colour, mix = (read(previous, meta[key]) for key in ("albedo", "substrate"))
    print('Eligible texels', apply(json.loads(data), marks, colour, mix))
    publish(dest, meta, colour, mix)


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
