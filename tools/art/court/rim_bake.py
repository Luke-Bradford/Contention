"""Original, linear crater surface atlases. Two independently fractured variants per receiver."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

RES = 512
SPAN = 1.60  # Width in rim diameters.


def ease(lo, hi, x):
    u = np.clip((x-lo)/(hi-lo), 0., 1.)
    return u*u*(3.-2.*u)


def fracture(x, y, rng, frequency):
    """Distance from a displaced Voronoi edge and a stable value per broken piece."""
    px, py = x*frequency+32, y*frequency+32
    ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
    centres = rng.uniform(.04, .96, (64, 64, 3))
    first = second = np.full(x.shape, np.inf)
    tint = np.zeros_like(x)
    for i in range(-1, 2):
        for j in range(-1, 2):
            u, v, colour = centres[(iy+j)%64, (ix+i)%64].transpose(2, 0, 1)
            d = (px-ix-i-u)**2+(py-iy-j-v)**2
            tint = np.where(d<first, colour, tint)
            second = np.minimum(second, np.maximum(first, d))
            first = np.minimum(first, d)
    return np.sqrt(second)-np.sqrt(first), tint


def surface(road, seed):
    rng = np.random.default_rng(seed)
    y, x = (np.indices((RES, RES))+.5-RES*.5)*(SPAN/RES)

    def noise(n):
        tile = rng.standard_normal((n, n)).astype(np.float32)
        return np.asarray(Image.fromarray(tile).resize((RES, RES), Image.Resampling.BICUBIC))

    # Follow the lip in polar coordinates, but break the outer edge in
    # Cartesian space so it does not repeat as a concentric ring.
    grit, fine, grain = noise(82), noise(190), noise(RES)
    warp = noise(13)
    crack, plate = fracture(x+.012*warp+.002*grit, y+.013*noise(14)+.002*fine, rng, 8.2)
    gap, stone = fracture(x+.004*grit, y+.003*fine, rng, 29.)
    belly = np.arctan2(y, x)
    radius = np.hypot(x, y)
    bend = .021*np.sin(5*belly+seed)+.018*np.cos(9*belly-seed*.5)
    t = radius+bend+.022*warp+.007*grit
    soil = np.array([.112, .061, .031])
    rubble = np.array([.159, .132, .103])
    dark = np.array([.037, .033, .029])
    breakup = .075*grain+.087*fine+.115*grit+.085*warp
    gravel = ease(.03, .21, gap)*ease(.48, .94, stone)
    exterior = ease(.29, .46, t)
    if road:
        # Broken paving rolls up into slabs with open black joints.
        # Scattered light aggregate and exposed sub-base show through.
        slit = 1.-ease(.012, .083, crack+.008*grain)
        fresh = ease(.035, .077, crack)*(1.-ease(.078, .16, crack))
        mix = ease(.395, .49, t+.135*(plate-.5))
        colour = soil+(rubble-soil)*ease(.16, .43, t)[..., None]
        asphalt = dark*(.8+plate[..., None]*1.04)
        colour = colour+(asphalt-colour)*mix[..., None]
        colour += (fresh*exterior*.73+gravel*.38)[..., None]*rubble
        joint = slit*exterior
        colour *= (1.-.86*joint)[..., None]
        ridge = np.exp(-((t+.042*(plate-.5)-.484)/.081)**2)
        height = .067*ridge*(.22+.94*plate)*(1.-.83*joint)
        height += (.003+.008*gravel)*exterior
        edge = radius+.014*warp+.005*fine+.058*(plate-.5)
        cover = 1.-ease(.538, .608, edge)
        cover = np.maximum(cover, (joint+fresh*.4)*(1.-ease(.59, .725, radius)))
        rough = .84-.15*plate*mix+.12*joint
    else:
        # Disrupted soil, lifted sod and separate radial tongues of spoil.
        rays = (.5+.5*np.sin(23*belly+warp*1.4+2*seed))**4
        ridge = np.exp(-((t-.487)/.096)**2)
        height = .074*ridge*(.64+.34*stone+.14*warp+.11*grit)
        height += .011*exterior*(rays+.56*gravel)
        colour = soil*(.86+.43*stone[..., None])
        sod = ease(.46, .60, t)*ease(-.7, .9, warp)
        colour += (np.array([.066, .066, .025])-soil)*sod[..., None]
        colour += (.26*gravel+.15*ridge)[..., None]*rubble
        cover = 1.-ease(.539, .655, t-.065*rays+.025*grit+.014*fine)
        rough = .93-.11*stone
    # The terrain supplies all excavation depth. Never build a second bowl.
    grainy = ease(.07, .39, gap)*ease(.33, .95, stone)
    spray = ease(.49, .62, radius)*grainy*ease(-.3, .92, warp+.41*grit)
    cover = np.maximum(cover, spray)*(1.-ease(.681, .744, radius))
    height = np.maximum(height, 0.)*cover*ease(.225, .417, t)
    height = np.minimum(height, .09)
    shade = .24+.65*ease(.13, .45, t)+.21*ridge
    colour *= (shade*np.clip(1.+breakup, .34, 1.85))[..., None]
    rough = np.clip(rough-.11*(1.-exterior)+.046*fine, .43, 1.)
    # Remove the large slope supplied by the actual raised mesh. Keep
    # the flake edges, small clods and grain for pixel shading.
    low = Image.fromarray(np.rint(height*(255./.09)).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9.))
    detail = height-np.asarray(low)*(.09/255.)
    detail = .41*detail+.0015*gravel+.00038*fine+.00029*grain
    dy, dx = np.gradient(detail, SPAN/RES)
    length = np.sqrt(1.+dx*dx+dy*dy)
    finish = np.dstack((np.sqrt(np.clip(colour, 0., 1.)), rough))
    relief = np.stack((.5-.5*dx/length, .5-.5*dy/length, height/.09, cover), axis=-1)
    return np.rint(255.*np.concatenate((finish, relief), axis=-1)).astype(np.uint8)


def bake(folder):
    outputs = [folder/('T_Rim'+suffix+'.png') for suffix in ('Face', 'Relief', 'Grade')]
    if any(path.exists() for path in outputs):
        raise FileExistsError('Use an empty destination')
    sheet = np.vstack([np.hstack([surface(i==1, 916+2*i+j) for j in range(2)]) for i in range(2)])
    for image, path in zip((sheet[:, :, :4], sheet[:, :, 4:], np.zeros((1024, 2048), dtype=np.uint8)), outputs):
        with path.open('xb') as output:
            Image.fromarray(image).save(output, format='PNG')


if __name__ == '__main__':
    bake(Path(sys.argv[1]))
