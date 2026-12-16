"""Build the offline Mill Lane comparisons without copying private images."""
import argparse
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SHOTS = [
    ('mill_lane', 'Mill Lane · 40 m', 'vale_01_village_40', 'village-5', 'Czernin'),
    ('mill_aerial', 'Mill Lane · 150 m', 'vale_05_lowsun_150', 'village-1', 'Kadłubiec'),
    ('mill_house', 'West gable · 40 m', 'plots-40', 'town-1', 'Tykocin')
]


def view_data(folder, baseline, refs, terrain=False):
    photos = {r['id']: r for r in json.loads((refs/'credits.json').read_bytes())}
    result = {}

    def picture(path):
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(path)
        return path.resolve().as_uri()

    for key, name, shot, photo, village in SHOTS:
        if photo not in photos:
            raise ValueError('Missing photo ID '+photo)
        row = photos[photo]
        if not all(isinstance(row.get(k), str) and row[k].strip()
                   for k in ('author', 'license', 'license_url', 'source', 'photo')):
            raise ValueError('Missing photo credit for '+photo)
        if not all(row[k].startswith('https://') for k in ('license_url', 'source')):
            raise ValueError('Check photo credits for '+photo)
        ref = (refs/row['photo']).resolve()
        if not ref.is_relative_to(refs.resolve()):
            raise ValueError('Photo outside the reference folder')
        filename = shot+'.png'
        gable = key == 'mill_house'
        prior = 'MillLane' if terrain else ('buildings-full' if gable else 'matched/buildings')
        old = folder.parent/prior/filename
        if old.resolve() == (folder/filename).resolve():
            raise ValueError('Use a separate folder for the new render')
        result[key] = dict(name=name, now=picture(folder/filename), previous=picture(old),
                           battle=None if gable else picture(baseline/filename),
                           photo=picture(ref), village=village, author=row['author'],
                           license=row['license'], rights=row['license_url'], source=row['source'])
    return result


def build(folder, baseline, refs, terrain=False):
    data = view_data(folder, baseline, refs, terrain)
    page = (HERE/'mill_review.html').read_text(encoding='utf8')
    page = page.replace('MILL_TITLE', 'Mill Lane · Terrain' if terrain else 'Mill Lane')
    page = page.replace('BATTLE_ID', '#933' if terrain else '#915')
    page = page.replace('MILL_DATA', escape(json.dumps(data), quote=True))
    target = folder/'index.html'
    with TemporaryDirectory(dir=folder, prefix='.review-') as scratch:
        pending = Path(scratch)/'index.html'
        pending.write_text(page, encoding='utf8')
        pending.replace(target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for arg in ('folder', 'baseline', 'refs'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--terrain', action='store_true')
    build(**vars(parser.parse_args()))
