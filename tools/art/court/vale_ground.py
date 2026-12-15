"""Bake a unique colour and substrate map for Brodek Vale from the edge pass."""
import hashlib
import json

import numpy as np
from PIL import Image, ImageDraw

from vale_plan import MAP, OUT

PPM = 4
SIZE = 1024*PPM


def noise(x, y, length, seed):
    """Smooth value noise on a rotated world-space lattice, no repeating tile."""
    a = (x*.872+y*.49)/length
    b = (y*.872-x*.49)/length
    i, j = np.floor(a).astype('i'), np.floor(b).astype('i')
    u, v = a-i, b-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)

    def value(s, t):
        k = s.astype(np.uint32)*0x8da6b343 ^ t.astype(np.uint32)*0xd8163841 ^ seed
        k = (k ^ (k >> 13))*0x5bd1e995
        return ((k ^ (k >> 15)) & 65535)/32768.-1

    return ((1-v)*((1-u)*value(i, j)+u*value(i+1, j)) +
            v*((1-u)*value(i, j+1)+u*value(i+1, j+1))).astype('f')


def saturate(x):
    return np.clip(x, 0, 1)


def bands(x, y, parcels, marks, angle):
    """Return sRGB colour and linear roughness, exposed soil and saturation."""
    verge, wheel, pool = np.moveaxis(marks/np.float32(255), -1, 0)
    broad = noise(x, y, 10, 713)
    mid = noise(x, y, 2.7, 921)
    patch = noise(x, y, .83, 653)
    grit = noise(x, y, .3, 187)
    # Low-lying margins, disturbed gateways and exposed clods darken differently.
    wetland = saturate(1-np.hypot((x-764)/73, (y-522)/84)+.19*mid+.07*patch)
    wear = saturate(wheel*(1.16+.32*patch+.33*grit))
    bare = saturate(.83*mid+.47*broad+.49*patch+.42*grit-.52+.77*verge+wear)
    wet = saturate(wetland+.87*wear**2+.38*bare-.19*patch-.05)
    puddle = saturate((pool-.19)*1.96+grit*.17)
    # Across-field distance varies with the local headland direction.
    cultivated = np.isfinite(angle)
    angle = np.where(cultivated, angle, 0)
    across = y*np.cos(angle)-x*np.sin(angle)+.31*broad+.084*mid
    row = np.sin(2*np.pi*across/.82)
    tram = np.abs(np.abs((across+8.5) % 17-8.5)-.86)
    farm = cultivated*(1-verge)*(1-wear)
    grade = .94+.14*broad+.135*mid+.12*patch+.157*grit
    grade += farm*(.09*row-.32*saturate(1.4-4*tram))

    def blend(rgb, tint, w):
        return rgb+(np.asarray(tint, 'f')-rgb)*w[..., None]

    rgb = blend(parcels.astype('f'), [123, 113, 67], .41*verge)
    rgb = blend(rgb, [129, 104, 76], .64*bare)
    rgb = blend(rgb, [151, 125, 96], wear)
    rgb = blend(rgb, [71, 56, 40], .82*wet)
    rgb = blend(rgb, [52, 56, 47], .75*puddle)
    rgb = np.clip(rgb*grade[..., None], 0, 255)
    rough = np.maximum(.065, .89-.28*wet-.69*puddle+.06*patch)
    return rgb.astype('uint8'), np.rint(255*saturate(np.stack((rough, np.maximum(bare, wear), wet), -1))).astype('uint8')


def export(folder, source):
    plan = source.read_bytes()
    world = json.loads(plan)
    if not isinstance(world.get('terrain'), list):
        raise ValueError('Missing Vale terrain')
    inputs = (folder/'edges.json').read_bytes()
    rec = json.loads(inputs)
    if (rec['map_sha256'] != hashlib.sha256(plan).hexdigest() or rec['pixels_per_m'] != PPM
            or rec['masks'] != ['verge', 'wear', 'puddle'] or rec['origin'] != 'southwest'):
        raise ValueError('Expected matching Vale edge masks')

    def load(name):
        path = folder/rec[name]['file']
        if hashlib.sha256(path.read_bytes()).hexdigest() != rec[name]['sha256']:
            raise ValueError(name)
        with Image.open(path) as im:
            if im.size != (SIZE, SIZE) or im.mode != 'RGB':
                raise ValueError('Expected full-size RGB masks')
            return np.array(im)

    parcels, marks = load('parcels'), load('edges')
    angles = Image.new('F', (SIZE, SIZE), np.nan)
    draw = ImageDraw.Draw(angles)
    # Each field follows its longest edge. Bearings change at the boundary.
    # On shared pixels the last field in map order wins, like the parcel bake.
    for field in world['terrain']:
        if field['class'] == 'field':
            p = np.array(field['polygon'])
            lines = np.roll(p, -1, axis=0)-p
            dx, dy = lines[np.linalg.norm(lines, axis=1).argmax()]
            draw.polygon([tuple(q) for q in (p*PPM).tolist()], float(np.arctan2(dy, dx)))
    angle = np.array(angles)
    colour, mix = np.empty_like(parcels), np.empty_like(marks)
    axis = (np.arange(SIZE, dtype='f')+.5)/PPM
    for i in range(0, SIZE, 128):
        s = slice(i, i+128)
        colour[s], mix[s] = bands(axis[None, :], axis[s, None], parcels[s], marks[s], angle[s])
    out = dict(map_sha256=rec['map_sha256'], edge_sha256=hashlib.sha256(inputs).hexdigest(),
               pixels_per_m=PPM, origin='southwest', channels=['roughness', 'soil', 'moisture'])
    for key, data in [('albedo', colour), ('substrate', mix)]:
        path = folder/(key+'.tmp')
        try:
            Image.fromarray(data).save(path, format='PNG', compress_level=2)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            file = f'{key}-{digest[:16]}.png'
            path.replace(folder/file)
        finally:
            path.unlink(missing_ok=True)
        out[key] = dict(file=file, sha256=digest)
    tmp = folder/'ground.tmp'
    try:
        tmp.write_text(json.dumps(out, indent=1)+'\n', encoding='utf-8')
        tmp.replace(folder/'ground.json')
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == '__main__':
    export(OUT/'Organic', MAP/'map.json')
