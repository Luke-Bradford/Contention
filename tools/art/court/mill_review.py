"""Build the offline Mill Lane comparisons without copying private images."""
import argparse
from html import escape
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SHOTS = [
    ('mill_lane', 'Mill Lane · 40 m', 'vale_01_village_40', 'village-5', 'Czernin'),
    ('mill_aerial', 'Mill Lane · 150 m', 'vale_05_lowsun_150', 'village-1', 'Kadłubiec'),
    ('mill_house', 'West gable · 40 m', 'plots-40', 'town-1', 'Tykocin')
]


def view_data(folder, baseline, refs, terrain=False, autumn=False, parish=False):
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
        if autumn:
            prior = 'MillTerrain'
        if parish:
            prior = 'MillAutumn'
        old = folder.parent/prior/filename
        if old.resolve() == (folder/filename).resolve():
            raise ValueError('Use a separate folder for the new render')
        result[key] = dict(name=name, now=picture(folder/filename), previous=picture(old),
                           battle=None if gable else picture(baseline/filename),
                           photo=picture(ref), village=village, author=row['author'],
                           license=row['license'], rights=row['license_url'], source=row['source'])
        if parish and not gable:
            for state in ('lit', 'dark'):
                result[key][state] = picture(folder/(shot+'-'+state+'.png'))
    return result


def build(folder, baseline, refs, terrain=False, autumn=False, parish=False):
    autumn = autumn or parish
    data = view_data(folder, baseline, refs, terrain, autumn, parish)
    game = {}
    title = 'Mill Lane · Terrain' if terrain else 'Mill Lane'
    if autumn:
        from mill_layers import inspect_data
        if parish:
            from mill_layers import check_night
            check_night(folder, SHOTS)
        game = inspect_data(folder, SHOTS)
        title = 'Mill Lane · Churchyard' if parish else 'Mill Lane · Late autumn'
    page = (HERE/'mill_review.html').read_text(encoding='utf8')
    battle = '#933' if terrain else '#915'
    if autumn:
        number = baseline.parent.name
        battle = '#'+number if number.isdecimal() and baseline.name=='after' else 'Battle'
    # Substitute only in the template. Captions and IDs can contain template words.
    values = dict(MILL_TITLE=title, BATTLE_ID=battle, GAME_DATA=json.dumps(game, separators=(',', ':')),
                  MILL_DATA=json.dumps(data))
    page = re.sub('|'.join(map(re.escape, values)), lambda m: escape(values[m[0]], quote=True), page)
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
    parser.add_argument('--autumn', action='store_true')
    parser.add_argument('--parish', action='store_true')
    build(**vars(parser.parse_args()))
