"""Validate the offline Brodek Vale change set before publishing its links."""
from hashlib import sha256
import json
from pathlib import Path


RELEASE = Path(__file__).with_name('vale_changes_release.json')
BATTLE_RELEASE = Path(__file__).with_name('vale_battle_release.json')
BATTLE = {
    'village': ('Village', 40, 'After adds ground textures and planting. Watch the tracks beside the road. The wear map still blurs their edges.'),
    'valley': ('Valley', 150, 'After adds the new field surfaces and planting. Compare the meadow and the tree line in low sun.'),
}
VIEWS = {
    'cottage': ('Cottage', 40, 'Look at the new lean-to on the near wall, the gentler roof pitch and the chimney farther along the ridge.'),
    'barn': ('Barn', 40, 'Watch the gable on the right. The new timber bay sits under a steeper roof. Look for the brick courses below the windows.'),
    'east': ('Tree line', 150, 'Follow the grassy strip between the fields. Groups of shorter trees and scrub break up the row of mature oaks.'),
}


def checked(file, expected):
    if sha256(file.read_bytes()).hexdigest() != expected:
        raise ValueError('Stale comparison input '+str(file))


def comparisons(court):
    directory = court/'Organic/ReviewPairs'
    index = directory/'views.json'
    battle = court/'Organic/BattlePairs'
    result = []
    if (battle/'views.json').is_file():
        try:
            actual = json.loads((battle/'views.json').read_bytes())
            if actual != json.loads(BATTLE_RELEASE.read_bytes()) or set(actual['views']) != set(BATTLE):
                raise ValueError('Unverified battle capture')
            result = pairs(battle, actual, BATTLE, 'Unreal')
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError('Malformed battle record in BattlePairs or its release pin') from exc
    if not index.is_file():
        return result
    try:
        return result+studies(directory, index)
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('Malformed study record in ReviewPairs or its release pin') from exc


def studies(directory, index):
    doc = json.loads(index.read_bytes())
    if doc != json.loads(RELEASE.read_bytes()):
        raise ValueError('Unverified change set. Check the actual release and camera poses.')
    if set(doc['views']) != set(VIEWS):
        raise ValueError('Incomplete Vale comparison')
    for package in ('Farmsteads', 'Copse'):
        checked(directory.parent/package/(package.lower()+'.json'), doc['sources'][package])
    return pairs(directory, doc, VIEWS, 'Blender')


def pairs(directory, doc, views, source):
    from PIL import Image
    result = []
    for key, (title, height, note) in views.items():
        rec = doc['views'][key]
        if rec['height'] != height:
            raise ValueError('Unexpected camera '+key)
        item = dict(key=key, title=title, height=height, note=note, source=source)
        for phase in ('before', 'after'):
            frame = {}
            for ext in ('webp', 'png'):
                base = rec.get('name', f'{key}-{height}')
                relative = f'{phase}/{base}.{ext}'
                file = directory/relative
                digest = rec[phase][ext]
                checked(file, digest)
                with Image.open(file) as im:
                    if im.size != (1920, 1080) or im.format != ext.upper():
                        raise ValueError('Bad comparison format '+relative)
                    im.load()
                frame[ext] = '../Court/Organic/'+directory.name+'/'+relative+'?v='+digest[:16]
            item[phase] = frame
        if any(rec['before'][ext] == rec['after'][ext] for ext in ('webp', 'png')):
            raise ValueError('Identical comparison '+key)
        item['digest'] = rec['after']['png']
        result.append(item)
    return result


def current_views(court, rows, changes):
    """Replace the three superseded study frames in Places and Featured too."""
    if not changes:
        return rows
    root = court/'Organic/ReviewPairs'
    replacements = {}
    for item in changes:
        key, height = item['key'], item['height']
        if key not in VIEWS:
            continue
        name = f'vale_{key}_{height}'
        replacements[name] = (root/'after'/f'{key}-{height}.png',
                              item['digest'])
    return [(*r[:5], *replacements[r[1]]) if r[1] in replacements else r for r in rows]
