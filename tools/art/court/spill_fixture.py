"""Make test data with the C++ fitter and real Vale relief. No editor dependency."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

from mg_output import release
from muzzle_check import read
from muzzle_grade import PATCHES, VALE
from spill_shader import SLOTS
from vale_landform import sample

CUES = {
    'reset': (0., 0., 0., 0., 0.),
    'dry_hot': (0., 1., 0., 0., 0.),
    'start': (.82, 0., 0., 0., 0.),
    'lighting': (.82, 1., 0., 0., 0.),
    'wet': (6.5, 0., 0., 0., 0.),
    'ignited': (6.5, 1., 0., 0., 0.),
    'gust': (6.5, 1., 0., .57, .1),
    'later': (7.2, 1., 0., .57, .1),
    'cold': (90., 0., 1., .57, .1),
}


def bake(executable, grade, output):
    grid = np.frombuffer(read(grade, VALE), '<f4').reshape(2049, 2049, 2)
    axis = np.arange(-14, 15)*.25
    x, y = np.meshgrid(axis, axis)
    beds = [np.zeros_like(x), -4.*x, 4.*x]
    for a, b in PATCHES:
        v = sample(grid, a+x, b-y)
        if v[..., 1].min()<.9999:
            raise ValueError('Partial Vale patch')
        beds.append((v[..., 0]-v[14, 14, 0])*100.)
    beds.extend(np.zeros_like(x) for _ in range(4))
    atlas = np.zeros((1024, 1024, 4), 'u1')
    rows = []
    for i, (slot, bed) in enumerate(zip((0, 7, 8, 9, 17, 29, 38, 56, 63, 24, 33, 47, 62), beds, strict=True)):
        seed = 391 if i<3 else i*113
        raw = ' '.join(map(str, [slot, seed, *bed.ravel(), *np.ravel(list(CUES.values()))]))
        lines = subprocess.run([str(executable.resolve()), '--fixture'], input=raw, capture_output=True,
                               text=True, check=True, timeout=30).stdout.splitlines()
        z, span, phase = map(float, lines[0].split())
        tile = np.fromstring(lines[1], dtype='u1', sep=' ').reshape(128, 128, 4)
        a, b = divmod(slot, 8)
        atlas[a*128:(a+1)*128, b*128:(b+1)*128] = tile
        restored = z+(tile[:113:4, :113:4, 3]/255.-.5)*span
        error = np.max(np.abs(restored-bed))
        if error>span/510.+.001:
            raise ValueError('Vertex displaced by more than half a height step')
        data = {k: list(map(float, line.split())) for k, line in zip(CUES, lines[2:], strict=True)}
        if any(len(v)!=len(SLOTS) or not np.isfinite(v).all() or v[0]!=slot for v in data.values()):
            raise ValueError('Invalid pose')
        rows.append(dict(slot=slot, z=z, span=span, phase=phase, bed=bed.ravel().tolist(), data=data))
        print(slot, 'maximum grade error cm', round(error, 4))
    # Copy the same pattern to a row boundary, between dissimilar tiles.
    atlas[256:384, :128] = atlas[:128, :128]
    with release(output) as out:
        Image.fromarray(atlas).save(out/'T_TestSpill.png')
        (out/'sites.json').write_text(json.dumps(rows), encoding='utf8')


if __name__ == '__main__':
    bake(*map(Path, sys.argv[1:]))
