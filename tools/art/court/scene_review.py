"""Validate review movies and keep the older standalone sheet inspectors usable."""
from hashlib import sha256
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = HERE/'scene_release.json'
SCENES = {
    'pickup': ('Pickup', 'A brief flash on the bonnet, then smoke. Fire spreads towards the cab.'),
    'truck': ('Cargo truck', 'Smoke hangs beside the load for several seconds before the canvas catches.'),
    'armour': ('Cook-off', 'Short, uneven bursts above the vehicle fade into a steady fire.'),
    'cottage': ('Cottage', 'The upstairs window lights first. Smoke rolls across the gable and over the roof.'),
}


def movies(court):
    root = court/'Organic/Reel'
    if not root.exists():
        return []
    try:
        doc = json.loads((root/'reel.json').read_bytes())
        pin = json.loads(PIN.read_bytes())
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError('Missing or malformed reel.json or scene_release.json') from error
    if not isinstance(doc, dict) or not isinstance(pin, dict):
        raise ValueError('Missing or malformed reel.json or scene_release.json')
    if doc != pin:
        raise ValueError('Unverified effects reel')
    if set(doc) != set(SCENES):
        raise ValueError('Incomplete effects scene list')
    result = []
    for key, (title, note) in SCENES.items():
        file = root/(key+'.mp4')
        try:
            data = file.read_bytes()
            digest = sha256(data).hexdigest()
            if data[4:8] != b'ftyp' or digest != doc[key]['sha256'] or len(data) != doc[key]['bytes']:
                raise ValueError('Check movie '+key)
        except (OSError, KeyError, TypeError) as error:
            raise ValueError('Missing movie or bad record for '+key) from error
        result.append(dict(key=key, title=title, note=note,
                           src='../Court/Organic/Reel/'+file.name+'?v='+digest[:16]))
    return result


def inspectors(combat):
    """Only rewrite generated HTML. Keep the template markers used by combat_followup.player."""
    from gallery import check_viewer, update
    template = (HERE/'combat_preview.html').read_text(encoding='utf8')
    for marker in ('const shots =', 'let running=', 'for(const [key,label]', 'const views=', 'Import/Textures/'):
        if template.count(marker) != 1:
            raise ValueError('Update inspector for template marker '+marker)
    pages = {combat/'index.html': template}
    for folder in ('Followup', 'Kills'):
        root = combat/folder
        records = json.loads((root/(folder.lower()+'.json')).read_bytes())['effects']
        labels = [[r['name'], r['name'].replace('_', ' ').title(), r['duration_s']] for r in records]
        if not labels or any(not re.fullmatch('[a-z0-9_]+', key) or type(t) not in (float, int)
                             or not math.isfinite(t) or t <= 0 for key, _, t in labels):
            raise ValueError('Check sheet list '+folder)
        page = template[:template.index('const shots =')]+'const shots = '+json.dumps(labels)+'\n'
        page += template[template.index('let running='):template.index('for(const [key,label]')]
        page += template[template.index('const views='):]
        pages[root/'index.html'] = page.replace('Import/Textures/', 'Textures/')
    for path, page in pages.items():
        if path.is_symlink() or path.resolve() != path.absolute():
            raise ValueError(path)
        check_viewer(page.encode())
    for path, page in pages.items():
        update(path, page.encode())


if __name__ == '__main__':
    import sys
    inspectors(Path(sys.argv[1]).resolve())
