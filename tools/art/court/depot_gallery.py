"""Publish verified 3D photographs and the complete fictional unit list."""
import json
from gallery import COURT,SITE,read,update,refresh_review
from prototype_gallery import digest
from depot_data import battle,catalogue,CARS
from depot_zoom import VIEWS as ZOOM,GROUPS,CONFIG

ROOT=COURT/'Field/Depot'
MANIFEST=ROOT/'published.json'
STATES=['base','cargo','radio','loaded']
STUDIES={'ADC':'adc-shells','EDP':'edp-shells','Shape':'revised','Profile':'profile'}
EARLIER={'ADC':'adc-earlier','EDP':'edp-earlier','Shape':'initial-quarter','Profile':'initial'}


def pictures(row):
    key=row['id']
    if row['role'] in CARS:
        return [key+'-'+s for s in STATES]
    return [key]


def files():
    for shot in ZOOM.values():
        yield 'zoom-'+shot+'.png'
    for stem in (*STUDIES.values(),*EARLIER.values()):
        yield stem+'.png'
        if stem.endswith('-shells'):yield stem+'.blend'
    for row in battle():
        pics=pictures(row)
        yield pics[-1]+'.blend'
        for stem in pics:yield stem+'.png'


def record():
    inputs=[CONFIG,*(ROOT/(name+'.blend') for name,_ in GROUPS)]
    if max(p.stat().st_mtime_ns for p in inputs)>min((ROOT/('zoom-'+v+'.png')).stat().st_mtime_ns for v in ZOOM.values()):
        raise ValueError('Render the crew zoom comparison again')
    hashes={name:digest(ROOT/name) for name in files()}
    for row in battle():
        if len(set(hashes[p+'.png'] for p in pictures(row)))!=len(pictures(row)):
            raise ValueError('Identical options '+row['id'])
    checks=read(ROOT/'checked.json')
    for name,h in hashes.items():
        if name.endswith('.blend') and checks.get(name)!=h:
            raise ValueError('Reopen '+name)
    update(MANIFEST,json.dumps(hashes,indent=2).encode())


def install(doc,image,folder=SITE):
    hashes=read(MANIFEST)
    if set(files())!=set(hashes):raise ValueError('Incomplete roster')
    for name,h in hashes.items():
        if digest(ROOT/name)!=h:raise ValueError(name)
    def photo(stem):return image(ROOT/(stem+'.png'))
    sides=catalogue()
    teams={}
    vehicles={}
    for fid,side in sides.items():
        for row in side['rows']:
            if row['count']:
                row['photos']=[photo(p) for p in pictures(row)]
                target=vehicles if row['role'] in CARS else teams
                target[fid.upper()+' · '+row['name']]=row['photos'][-1]
    doc['depot']=sides
    rows=doc['review']['units']
    cards=[
        dict(name='Face and helmet fit',source='Blender · fitted crew models',
             views={k:photo(v) for k,v in STUDIES.items()},
             installed={k:photo(v) for k,v in EARLIER.items()},baseline='Earlier',
             note='Compare uses the same camera and light. Shape and Profile keep the new shell in both versions to isolate the face. ADC is above EDP, with unpainted geometry on the left.'),
        dict(name='Crew zoom',source='Blender · RTS camera settings on a flat road',
             views={k:photo('zoom-'+v) for k,v in ZOOM.items()},
             note='Closest and Side view use the 12 m limit. Start is 90 m. The 4K detail is a centre crop at 12 m. Other views are 1080p. Open the image at full size to judge detail. The game’s animation and lower detail meshes still need testing.'),
        dict(name='Battle teams',source='Blender · scenario groups',views=teams,
             note='Each group matches one team in Brodek. The Roster tab lists all six factions and the equipment in the game data. Some figures share stand-in props.'),
        dict(name='Battle vehicles',source='Blender · eight chassis',views=vehicles,
             note='Both optional packs are shown. Open Roster to switch the cargo and radio packs independently. Field transports shows the separate suspension studies.')]
    rows[:]=cards+[r for r in rows if r['name'] not in {c['name'] for c in cards}]
    from pool_gallery import MANIFEST as fleet,install as vehicles_install
    if fleet.exists():vehicles_install(doc,image,folder)


if __name__=='__main__':
    record()
    refresh_review(SITE,install)
