"""Build the offline Contention catalogue from selected, current renders only."""
from hashlib import sha256
import re
from pathlib import Path

from gallery import COURT, SITE, read, publish, update, valid
from depot_data import catalogue, FOOT, TEAMS

# Order controls the opening sequence. Featured items point at the same files
# as their collections. No screenshots or renders are distributed with Git.
FEATURED = ('edp_mbt', 'adc_crew', 'parish', 'adc_mbt', 'edp_crew', 'tram', 'dsa_pickup', 'brodek')
PLACES = (
    ('parish', 'Parish church', 'Brodek Vale', 'Field/BrodekVale/Engine/Vale_14_chancel.png'),
    ('brodek', 'Main street', 'Brodek Vale', 'Field/BrodekVale/Engine/Vale_10_street.png'),
    ('village', 'The village', 'Brodek Vale', 'Field/BrodekVale/Engine/Vale_03_village.png'),
    ('lake', 'Mill pond', 'Brodek Vale', 'Field/BrodekVale/Engine/Vale_08_pond.png'),
    ('tram', 'Tram avenue', 'City', 'Skyline/Blocks/Blocks_01_cloud_row.png'),
    ('books', 'Corner bookshop', 'City', 'Fronts/Fronts/Fronts_05_corner.png'),
    ('flats', 'Courtyard flats', 'City', 'Fronts/Fronts/Fronts_07_flats.png'),
    ('cottages', 'Cottages', 'Village', 'Field/Rose/Row/Bank/Plots/Limewash/Gate.png'),
    ('barns', 'Farm buildings', 'Village', 'Field/Pantile/Row/AddressRow.png'),
    ('lane', 'Western lane', 'Brodek Vale', 'Field/BrodekVale/Engine/Vale_06_woods.png'),
)
GENERATED=re.compile(r'[0-9a-f]{24}\.(?:png|mp4)')


def selection():
    from pool_data import FACTIONS, models
    from vale_gallery import publish as validate_vale
    # Check the active scene, logs and package hashes without copying any
    # inspection views to the site.
    vale={}
    validate_vale(vale, str)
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
    for key,name,region,file in PLACES:
        path=COURT/file
        if 'BrodekVale' in file and not any(v.get('battle')==str(path) for v in vale['vale']['views'].values()):
            raise ValueError('Expected an Unreal capture for '+key)
        yield 'Places',key,name,region,'',path,None


def write_site(rows,folder,highlights):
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
    publish(dict(items=items,featured=list(highlights)),folder)
    # This directory contains generated, content-addressed copies. Never
    # traverse subfolders, follow links or remove the source render.
    for old in media.iterdir():
        if (old.name not in renders and GENERATED.fullmatch(old.name)
                and old.is_file() and not old.is_symlink() and old.resolve().parent==media):
            old.unlink()
    print(f'{len(items)} current renders')


def rebuild():
    write_site(selection(),SITE,FEATURED)


if __name__=='__main__':rebuild()
