"""Check the pinned flame and dust inputs before staging a smoke-only substitution."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from mg_output import release

KEEP = ('dirt_column.png', 'dust_burst.png', 'fireball.png', 'fire_loop.png', 'smoke_light.png')
SMOKE = ('smoke_heavy.png', 'smoke_heavy_rlt.png', 'smoke_heavy_bbf.png', 'smoke_heavy.json')
INDEX = Path(__file__).with_name('billow_release.json')


def checked(source, expected):
    payload = source.read_bytes()
    if sha256(payload).hexdigest() != expected:
        raise ValueError('Unexpected file '+str(source))
    return payload


def stage(court, out):
    """Prepare --tex-dir for build_vfx.py in an unused directory. No engine calls."""
    ref = json.loads(INDEX.read_bytes())
    if ref['path'] != 'Saved/Court/Billow904' or set(ref['sha256']) != set(SMOKE):
        raise ValueError('Wrong shell smoke kit')
    base = court/'Combat'/'Import'
    old = json.loads(checked(base/'combat.json', ref['combat']))
    atlas = old['textures']
    # Keep exactly the six PNG inputs the Niagara builder reads. In particular
    # the dust burst doubles as the light-weapon impact effect.
    inputs = {p: checked(base/'Textures'/p, atlas[p]) for p in KEEP}
    pack = {p: checked(court/'Billow904'/p, ref['sha256'][p]) for p in SMOKE}
    original, = [r for r in old['effects'] if r['name'] == 'smoke_heavy']
    if json.loads(pack['smoke_heavy.json']) != dict(original, resolution=224):
        raise ValueError('Changed smoke playback contract')
    inputs[SMOKE[0]] = pack[SMOKE[0]]
    with release(out) as target:
        for name, data in inputs.items():
            (target/name).write_bytes(data)


if __name__ == '__main__':
    root, destination = sys.argv[1:]
    stage(Path(root), Path(destination))
