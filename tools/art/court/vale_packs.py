"""Recover the four existing soldier packs for an isolated Vale comparison.

No editor or project destination. Only write a new Court/ValePacks folder.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MATERIAL = 'Content/Bench/Field/March/M_Travel.uasset'
PACKS = ('SM_adc_bedroll', 'SM_adc_drybag', 'SM_edp_pannier', 'SM_edp_wrap')


def release():
    pins = json.loads((HERE/'vale_packs.json').read_bytes())
    if set(pins['kits']) != set(PACKS):
        raise ValueError('Expected the four Battle kit models')
    return pins


def packages(pins):
    yield MATERIAL, pins['material']
    for name in PACKS:
        yield 'Content/Units/Kits/'+name+'.uasset', pins['kits'][name]['asset']


def exports(pins):
    for name in PACKS:
        levels = pins['kits'][name]['lods']
        if len(levels) != 3:
            raise ValueError(name)
        for suffix, (_, digest) in zip(('', '_lod1', '_lod2'), levels):
            yield name+suffix+'.fbx', digest


def checked(base, relative, digest):
    path = base/relative
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError('Expected original file '+relative)
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Changed '+relative)
    return data


def verify(folder, pins):
    expected = dict(packages(pins))
    files = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}
    if files != set(expected):
        raise ValueError('Expected only the four kits and their material')
    for name, digest in expected.items():
        checked(folder, name, digest)


def recover(court, pins):
    field = court/'Field'
    for name, digest in exports(pins):
        checked(field/'March/Build', name, digest)
    source = field/'BrodekVale/Battle/Trial'
    data = {name: checked(source, name, digest) for name, digest in packages(pins)}
    # Check every source before creating a new delivery. Never replace an earlier one.
    folder = court/'ValePacks'
    folder.mkdir()
    for name, content in data.items():
        path = folder/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(content)
    verify(folder, pins)


if __name__ == '__main__':
    action, root = sys.argv[1:]
    base = Path(root).resolve(strict=True)
    if action == 'recover':
        recover(base, release())
    elif action == 'verify':
        verify(base/'ValePacks', release())
    else:
        raise ValueError('Use recover or verify followed by the private Court directory')
