"""A ground burn and its registered foliage mask in #1041 decal UVs."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_atlas import bilinear, png, smooth
from deck_fire import digest


def ground():
    y, x = (np.indices((1024, 1024), np.float32)+.5)/1024.
    rng = np.random.default_rng(1041)

    def noise(n, m):
        return bilinear(rng.standard_normal((m+2, n+2), dtype=np.float32), n*x, m*y)

    # Match the battle's V (length) and U (width) scales so a smaller
    # vehicle still gets its existing 2.5 m nominal margin.
    u, v = (x-.5)/.367, (y-.5)/.43
    radius = np.hypot(u, v)
    patches = .54*noise(9, 13)+.29*noise(21, 29)+.16*noise(64, 71)
    flakes = .56*noise(140, 180)+.44*noise(515, 700)
    # Flattened, swept blades among the ash, with a wavering direction.
    swept = noise(32, 45)
    blades = np.sin(1480*x+355*y+5.7*swept)*noise(119, 87)
    r = radius+.106*patches+.052*flakes+.022*blades
    border = 1-smooth(.935, 1.005, radius)
    cover = (1-smooth(.79, 1.015, r))*border
    ash = smooth(.18, .45, r)*(1-smooth(.76, .99, r))
    oil = 1-smooth(.28, .66, r+.11*swept)
    # sRGB soot, grey stalks and small patches of pale mineral ash.
    grey = (.067+.035*patches+.029*flakes)*(1-.53*oil)
    grey += ash*(.124+.046*blades+.047*flakes+.101*smooth(.42, .85, patches))
    grey = np.clip(grey, .018, .39)
    alpha = cover*np.clip(.98-.067*ash+.047*flakes, .73, 1.)
    # Dense centre with no surviving green tufts, then a softer char band.
    mask = smooth(.08, .89, alpha)
    colour = np.dstack((grey, grey*.995, grey*.976, alpha))
    foliage = np.dstack((mask, mask, mask, np.ones_like(mask)))
    return [np.rint(255*data).astype('uint8') for data in (colour, foliage)]


def export(dest):
    dest.mkdir(parents=True, exist_ok=False)
    files = {}
    for name, pixels in zip(('wreck_scorch.png', 'wreck_grass.png'), ground()):
        path = dest/name
        png(path, pixels)
        files[name] = digest(path)
    doc = dict(sha256=files, size_px=1024, margin_m=2.5, cover_uv=[.72, .85],
               scorch='sRGB, straight alpha', grass='linear R, 1 suppress, 0 retain, same UV as scorch')
    (dest/'burn.json').write_text(json.dumps(doc, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    export(Path(sys.argv[1]))
