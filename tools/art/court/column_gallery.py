"""Publish verified squad poses, helmet studies and transport drives locally."""
from math import isfinite
import json
from gallery import COURT, SITE, refresh_review, read, update
from prototype_gallery import encode,digest

OUT = COURT/'Field/Column'
MANIFEST = OUT/'published.json'
TEAMS = ('adc','edp')
SQUADS = 'Squad equipment'
FLEET = 'Field transports'
VIEWS = {'ADC':'adc-squad','EDP':'edp-squad','ADC helmets':'adc-faces',
         'EDP helmets':'edp-faces','40 m':'range40','90 m':'range90',
         'ADC head scale':'adc-compare','EDP head scale':'edp-compare'}
TRUCKS = {'ADC':'adc-drive','EDP':'edp-drive','ADC front':'adc-truck','EDP front':'edp-truck',
          'ADC rear':'adc-rear','EDP rear':'edp-rear'}


def check(stats,motion):
    for team in TEAMS:
        row = stats[team]
        figures = row['section']['figures']
        if [v['index'] for v in figures]!=[0,1,2] or row['transport']<20000:
            raise ValueError('Incomplete models')
        if not all(abs(v['sole_mm'])<=2 and 0<=v['max_extension_mm']<=55 for v in figures):
            raise ValueError('Check pose '+team)
        ride = motion[team]
        if not (all(isfinite(v) for v in ride.values()) and ride['frames']==144 and
                0<=ride['gap_mm']<1.5 and ride['arch_mm']>5 and ride['down']<0<ride['up']):
            raise ValueError('Check clearance '+team)


def record():
    stats = read(OUT/'verified.json')
    motion = {team:read(OUT/(team+'-drive')/'motion.json') for team in TEAMS}
    check(stats,motion)
    files = [OUT/(v+'.png') for v in [*VIEWS.values(),*TRUCKS.values()]]
    files.extend([OUT/'verified.json',OUT/'range40.blend'])
    for team in TEAMS:
        drive = team+'-drive'
        scene = OUT/(drive+'.blend')
        for i in (0,1,2):
            rig = OUT/f'{team}{i}.glb'
            if rig.stat().st_mtime_ns>(OUT/(team+'-squad.png')).stat().st_mtime_ns:
                raise ValueError('Recheck '+rig.name)
            files.append(rig)
        files.extend(OUT/(team+'-'+name) for name in
                     ('section.glb','transport.glb','faces.blend','truck.blend','squad.blend'))
        files.extend([scene,OUT/drive/'motion.json',encode(drive,1,144,(1024,576),24,root=OUT,scene=scene)])
    hashes = {p.relative_to(OUT).as_posix():digest(p) for p in files}
    update(MANIFEST,json.dumps(hashes,indent=1).encode())


def cards(image,folder):
    hashes = read(MANIFEST)
    for name,h in hashes.items():
        if digest(OUT/name)!=h:
            raise ValueError('Column file changed '+name)
    clips = {}
    for team in TEAMS:
        name = team+'-drive.mp4'
        path = 'media/'+hashes[name][:24]+'.mp4'
        if not (folder/path).exists():
            update(folder/path,(OUT/name).read_bytes())
        if digest(folder/path)!=hashes[name]:
            raise ValueError(name)
        clips[team.upper()] = path
    troops=dict(name=SQUADS,source='Blender · reimported squad rigs and detailed helmet studies',
                views={label:image(OUT/(key+'.png')) for label,key in VIEWS.items()},
                note='Head scale shows the original size on the left, 10% smaller in the middle and 17% smaller on the right. The squads use the middle size. At 40 m and 90 m the three soldiers repeat, with ADC on the left.')
    transport=dict(name=FLEET,source='Blender · staged drives and transport exports',
                   views={label:image(OUT/(key+'.png')) for label,key in TRUCKS.items()},clips=clips,
                   note='Both trucks pull away, brake after three seconds and settle. Check the tyre clearance as the cab dips. Front shows the detailed model and rear shows the reopened GLB. Roadside arrival uses the earlier cabs.')
    return troops,transport


def install(doc,items):
    troops,transport = items
    if ((troops['name'],transport['name'])!=(SQUADS,FLEET)
            or list(troops['views'])!=list(VIEWS) or list(transport['views'])!=list(TRUCKS)
            or list(transport['clips'])!=['ADC','EDP']):
        raise ValueError('Incomplete review')
    rows = doc['review']['units']
    rows[:] = [row for row in rows if row['name'] not in (SQUADS,FLEET)]
    for card,before in ((troops,'Field uniforms'),(transport,'Roadside arrival')):
        slot=next((i for i,row in enumerate(rows) if row['name']==before),
                  next((i for i,row in enumerate(rows) if row.get('faction')),len(rows)))
        rows.insert(slot,card)


if __name__=='__main__':
    record()
    refresh_review(SITE,lambda doc,image:install(doc,cards(image,SITE)))
