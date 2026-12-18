"""UE linear readbacks against the pinned materials. Called from gable_gpu in a blank level."""
from array import array
from statistics import median

import unreal as ue

from column_import import BASE
from flare_build import COLUMNS, NEW
from flare_check import expansion, motion, smoke_ratio
from gable import ROOFS
from gable_import import ROOT, asset
from muzzle_gpu import set_data


def compare_fire(take, batch, slot, tile, h):
    def red(i, mirror):
        set_data(batch, slot, (i/64., 1., mirror, tile))
        return array('f', (p.r for p in take()))

    # Eight poses per roof, including both mirrored and normal gas.
    def poses(path):
        batch.set_material(0, asset(path+'/M_Gable'))
        return [red(i*8, i % 2) for i in range(8)]

    before, after = poses(ROOT), poses(NEW)
    ratios = [expansion(a, b) for a, b in zip(before, after)]
    areas = [median(sum(v > .1 for v in frame) for frame in take_set) for take_set in (before, after)]
    ue.log(f'FLARE {ROOFS[tile]} {h} areas {areas} footprint ratios {min(ratios):.3f} to {max(ratios):.3f}')
    if tile in (1, 4):
        frames = [red(i, tile % 2) for i in range(64)]
        mid, seam, peak = motion(frames)
        ue.log(f'FLARE {ROOFS[tile]} {h} median {mid:.4f} seam {seam:.4f} peak {peak:.4f}')


def compare_smoke(take, batch, h):
    def sample(path, name, heat, sky):
        batch.set_material(0, asset(path+'/'+name))
        set_data(batch, 0, (.29, 1., 1., 0., 0., .4, .3, sky, heat, 0., 32.))
        pixels = take()
        return tuple(array('f', (getattr(p, channel) for p in pixels)) for channel in 'rgb')

    for name in COLUMNS:
        for heat, sky in ((0., 1.), (1., 0.), (1., 1.)):
            before, after = (sample(path, name, heat, sky) for path in (BASE, NEW))
            for channel, a, b in zip('rgb', before, after):
                ratio, peak = smoke_ratio(a, b, bool(heat and sky))
                ue.log(f'FLARE {name} {h} heat={heat} sky={sky} {channel} ratio {ratio:.6f} peak delta {peak:.8f}')
