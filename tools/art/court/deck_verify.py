"""Verify the two deck loops, plume and registered burn in the private handoff."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from deck_check import sheet, validate, verify
from deck_fire import checked


def burn_checks(colour, mask):
    a = colour[..., 3].astype('f')/255
    m = mask[..., 0].astype('f')/255
    s = np.clip((a-.08)/.81, 0, 1)
    if np.max(abs(m-s*s*(3-2*s))) > .006:
        raise ValueError('Grass does not follow the burn')
    y, x = np.where(a > .05)
    cover = (np.array([np.ptp(x), np.ptp(y)])+1)/1024
    if np.max(abs(cover-[.72, .85])) > .005:
        raise ValueError('Decal extent changed')
    v, u = (np.indices(a.shape)+.5-512)/512
    r = np.hypot(u/.72, v/.85)
    core, ring = r < .32, (r > .58) & (r < .8)
    rgb = colour[..., :3].astype('f')/255
    if (a[core].mean() < .94 or rgb[core].mean() > .08 or m[core].mean() < .99
            or a[ring].mean() < .86 or not .135 < rgb[ring].mean() < .23
            or np.ptp(rgb[ring].mean(0)) > .012 or a[r > 1.05].any()):
        raise ValueError('Check ash, grass or halo')
    return cover.tolist()


def check(court):
    release = court/'Wreck1040'
    deck, burn = release/'Deck', release/'Burn'
    kit = court/'Organic/WreckFire/Kit'
    pins = json.loads((HERE/'wreck_deck.json').read_bytes())
    for path, key in [(deck/'deck.json', 'deck'), (burn/'burn.json', 'burn')]:
        if json.loads(path.read_bytes()) != pins[key]:
            raise ValueError(path)
    for name, digest in pins['deck']['sha256'].items():
        checked((kit/'Textures' if name == 'wreck_flame.png' else deck)/name, digest)
    for name, digest in pins['burn']['sha256'].items():
        checked(burn/name, digest)
    report = verify(kit)
    low = sheet(deck/'wreck_low.png')
    report['low'] = validate(low)
    # At distant mip sizes every frame still has a core, clear borders and a lower peak.
    tiny = low[..., 3].reshape(64, 16, 16, 16, 16).mean((2, 4))/255
    if ((tiny > .25).sum((1, 2)).min() < 10 or tiny[:, :2].max() > .01 or
            (tiny > .25).any(2).sum(1).max() > 9):
        raise ValueError('Low flame footprint')
    report['cover_uv'] = burn_checks(sheet(burn/'wreck_scorch.png', 1, 1024)[0],
                                     sheet(burn/'wreck_grass.png', 1, 1024)[0])
    return report


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
