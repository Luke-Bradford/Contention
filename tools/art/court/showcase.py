"""Build the offline Contention catalogue from selected, current renders only."""
from hashlib import sha256
import re
from pathlib import Path

from gallery import COURT, SITE, read, publish, update, valid
from depot_data import catalogue, FOOT, TEAMS

# Order controls the opening sequence. Featured items point at the same files
# as their collections. No screenshots or renders are distributed with Git.
FEATURED = ('edp_mbt', 'adc_crew', 'adc_mbt', 'edp_crew', 'tram', 'dsa_pickup')
PLACES = (
    ('tram', 'Tram avenue', 'City', 'Skyline/Blocks/Blocks_01_cloud_row.png'),
    ('books', 'Corner bookshop', 'City', 'Fronts/Fronts/Fronts_05_corner.png'),
    ('flats', 'Courtyard flats', 'City', 'Fronts/Fronts/Fronts_07_flats.png'),
    ('cottages', 'Cottages', 'Village', 'Field/Rose/Row/Bank/Plots/Limewash/Gate.png'),
    ('barns', 'Farm buildings', 'Village', 'Field/Pantile/Row/AddressRow.png'),
)
GENERATED=re.compile(r'[0-9a-f]{24}\.(?:png|mp4)')

MILL_STUDIES = (
    ('mill_lane', 'Mill Lane · 40 m', 'vale_01_village_40'),
    ('mill_aerial', 'Mill Lane · 150 m', 'vale_05_lowsun_150'),
    ('mill_house', 'West gable · 40 m', 'plots-40'),
)
# These are full replacements, newest first. A review page marks a
# published set. A partial publish must never mix frames from two passes.
MILL_RELEASES = {
    'MillParish': 'Brodek Vale · Churchyard · Blender study',
    'MillAutumn': 'Brodek Vale · Late autumn · Blender study',
    'MillTerrain': 'Brodek Vale · Blender study',
    'MillLane': 'Brodek Vale · Blender study',
}


# The review page links these extra files directly. The gallery lists only day frames.
NIGHT_VIEWS = {'MillParish': ('mill_lane','mill_aerial')}


def vale_selection(court):
    for release in MILL_RELEASES:
        folder = court/'Organic'/release
        if not (folder/'index.html').is_file():
            continue
        for key, _, image in MILL_STUDIES:
            if key in NIGHT_VIEWS.get(release, ()):
                for suffix in ('-lit', '-dark'):
                    frame = folder/(image+suffix+'.png')
                    if not frame.is_file() or not frame.stat().st_size:
                        raise FileNotFoundError(frame)
        for key, title, image in MILL_STUDIES:
            source = folder/(image+'.png')
            if not source.is_file():
                raise FileNotFoundError(source)
            yield 'Places', key, title, MILL_RELEASES[release], '', source, None
        return


DETAILS = {
    'Farmsteads': [('cottage-40', 'West cottage · 40 m'), ('barn-40', 'Store barn · 40 m')],
    'Copse': [('east-150', 'Eastern field row · 150 m'), ('row-40', 'Field edge · 40 m'),
              ('wood-150', 'Wood margin · 150 m')],
}


def detail_id(stem):
    return 'vale_'+stem.replace('-', '_')


def checked_detail(folder, name, pins):
    path = folder/name
    try:
        expected = pins[folder.name][name]
        digest = sha256(path.read_bytes()).hexdigest()
    except (KeyError, OSError, TypeError) as error:
        raise ValueError('Missing Vale file or digest for '+str(path)) from error
    if expected != digest:
        raise ValueError('Changed Vale file '+str(path))
    return expected


def details(court):
    pins = read(Path(__file__).with_name('vale_detail_frames.json'))
    for package, views in DETAILS.items():
        folder = court/'Organic'/package
        if not (folder/'preview').exists():
            continue
        checked_detail(folder, package.lower()+'.json', pins)
        for stem, title in views:
            file = 'preview/'+stem+'.png'
            yield ('Places', detail_id(stem), title,
                   'Brodek Vale · Blender study', '', folder/file, checked_detail(folder, file, pins))


def selection():
    from pool_data import FACTIONS, models
    sides=catalogue()
    fleet=COURT/'Field/Motorpool/Yard'
    crew=COURT/'Field/Depot'
    fleet_manifest=read(fleet/'published.json')
    teams=read(crew/'published.json')
    roster={row['id']:row for row in models()}
    if fleet_manifest['roster']!=roster or len(roster)!=52:
        raise ValueError('Check the current vehicle roster')
    for team in TEAMS:
        label=sides[team]['name']
        file=team+'-shells.png'
        yield 'Infantry', team+'_crew', 'Vehicle crew', label, team, crew/file, teams[file]
        for row in sides[team]['rows']:
            if row['count'] and row['role'] in FOOT:
                file=row['id']+'.png'
                yield 'Infantry', row['id'], row['name'], label, team, crew/file, teams[file]
    for team in FACTIONS:
        for key,row in roster.items():
            if row['team']!=team:continue
            files=fleet_manifest['files']
            file=key+'-field.png'
            if key=='edp_mbt':file='edp63-render.png'
            elif file not in files:file=key+'-base.png'
            yield 'Vehicles', key, row['name'], sides[team]['name'], team, fleet/file, files[file]
    yield from details(COURT)
    yield from vale_selection(COURT)
    for key,name,region,file in PLACES:
        path=COURT/file
        yield 'Places',key,name,region,'',path,None


def write_site(rows,folder,highlights,*,reviews=(),changes=(),movies=()):
    folder=Path(folder)
    media=folder/'media'
    if folder.resolve()!=folder.absolute() or media.resolve()!=media.absolute():
        raise ValueError('Refusing a linked gallery directory')
    items=[]
    ids=set()
    renders={}
    for section,key,name,label,team,path,expected in rows:
        if key in ids or section not in ('Vehicles','Infantry','Places'):
            raise ValueError('Check the showcase entry '+key)
        ids.add(key)
        if path.suffix!='.png':raise ValueError(path)
        w,h=valid(path)
        digest=sha256(path.read_bytes()).hexdigest()
        if expected and expected!=digest:raise ValueError('Refresh the render manifest for '+path.name)
        file=digest[:24]+'.png'
        if file in renders:raise ValueError('Repeated picture '+file)
        renders[file]=(path,digest)
        items.append(dict(id=key,name=name,label=label,team=team,section=section,
                          src='media/'+file,width=w,height=h))
        if key in NIGHT_VIEWS.get(path.parent.name, ()):
            items[-1]['night']=True
    if not items or not highlights or set(highlights)-ids or len(set(highlights))!=len(highlights):
        raise ValueError('Check the featured models')
    media.mkdir(parents=True,exist_ok=True)
    for file,(source,digest) in renders.items():
        dest=media/file
        if dest.is_symlink() or dest.resolve()!=dest.absolute():raise ValueError(dest)
        if not dest.is_file():
            data=source.read_bytes()
            if sha256(data).hexdigest()!=digest:raise ValueError(source)
            update(dest,data)
        if sha256(dest.read_bytes()).hexdigest()!=digest:raise ValueError(dest)
    doc=dict(items=items,featured=list(highlights))
    if reviews:
        doc['reviews']=list(reviews)
    if changes:
        doc['changes']=list(changes)
    if movies:
        doc['movies']=list(movies)
    publish(doc,folder)
    # This directory contains generated, content-addressed copies. Never
    # traverse subfolders, follow links or remove the source render.
    for old in media.iterdir():
        if (old.name not in renders and GENERATED.fullmatch(old.name)
                and old.is_file() and not old.is_symlink() and old.resolve().parent==media):
            old.unlink()
    print(f'{len(items)} current renders')


def rebuild():
    from vale_changes import comparisons, current_views
    from truck_release import review
    changes = comparisons(COURT)
    rows = current_views(COURT, list(selection()), changes)
    mill={row[1]:row[5].parent.name for row in rows if row[1].startswith('mill_')}
    latest=tuple(key for key,_,_ in MILL_STUDIES if key in mill)
    reviews=[]
    if mill:
        if (set(mill)!={key for key,_,_ in MILL_STUDIES} or len(set(mill.values()))!=1
                or mill[latest[0]] not in MILL_RELEASES):
            raise ValueError('Incomplete or mixed Mill Lane release')
        reviews.append(mill[latest[0]])
    if (COURT/'Combat/Followup/index.html').is_file():
        reviews.append('effects')
    if (COURT/'Combat/Kills/index.html').is_file():
        reviews.append('kills')
    available = {r[1] for r in rows}
    detail_keys = [detail_id(stem) for views in DETAILS.values() for stem, _ in views
                   if detail_id(stem) in available]
    write_site(rows,SITE,(*detail_keys,*latest,*FEATURED),reviews=reviews,changes=changes,movies=review(COURT))


if __name__=='__main__':rebuild()
