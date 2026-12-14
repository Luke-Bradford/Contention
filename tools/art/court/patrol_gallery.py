"""Place the Patrol meshes and the two drives in the existing private review."""
import json
from pathlib import Path
from gallery import COURT, SITE, update, read, refresh_review
from prototype_gallery import encode, digest

OUT = COURT/'Field/Patrol'
MANIFEST = OUT/'published.json'
TROOPS = 'Field uniforms'
ROAD = 'Roadside arrival'
TEAMS = ('adc','edp')
PLATES = {'Pair':'pair','Close up':'detail','ADC':'adc-turn','EDP':'edp-turn',
          'Export':'portable','40 m':'range40','90 m':'range90'}


def validate(stats):
    if set(stats)!=set(TEAMS):
        raise ValueError('Both factions required')
    for team,row in stats.items():
        if not (23000<=row['triangles']<=24100 and 1.8<row['height']<1.91 and row['bones']==15):
            raise ValueError('Check reimport for '+team)


def record():
    stats = read(OUT/'portable.json')
    validate(stats)
    files = [OUT/'portable.json',OUT/'range40.blend']
    for name in PLATES.values():
        files.append(OUT/(name+'.png'))
        if name in ('pair','detail','adc-turn','edp-turn'):
            files.append(OUT/(name+'.blend'))
    for team in TEAMS:
        asset = OUT/(team+'.glb')
        if stats[team]['bytes']!=asset.stat().st_size or asset.stat().st_mtime_ns>(OUT/'portable.png').stat().st_mtime_ns:
            raise ValueError('Recheck '+asset.name)
        drive = team+'-road'
        scene = OUT/(drive+'.blend')
        files.extend([asset, scene, OUT/(drive+'.png'),encode(drive,1,180,(1024,576),30,root=OUT,scene=scene)])
    update(MANIFEST,json.dumps({p.name:digest(p) for p in files},indent=2).encode())


def cards(image,folder):
    hashes = read(MANIFEST)
    for name,h in hashes.items():
        if digest(OUT/name)!=h:
            raise ValueError('Patrol file changed '+name)
    a = dict(name=TROOPS,source='Blender · original 3D models',
             views={label:image(OUT/(key+'.png')) for label,key in PLATES.items()},
             note='ADC wears sand and blue. EDP wears green and red. Choose Close up for webbing and faces, then ADC or EDP to turn the figure. Export shows both lighter rigs after reimport. The elevated views use those rigs and the Battle camera angles in Blender.')
    clips = {}
    photos = {}
    for team in TEAMS:
        name = team+'-road.mp4'
        h = hashes[name]
        path = 'media/'+h[:24]+'.mp4'
        if not (folder/path).exists():
            update(folder/path,(OUT/name).read_bytes())
        if digest(folder/path)!=h:
            raise ValueError('Wrong video '+name)
        clips[team.upper()] = path
        photos[team.upper()] = image(OUT/(team+'-road.png'))
    b = dict(name=ROAD,source='Blender · staged suspension and scale',
             views={**photos,**{key+' still':src for key,src in photos.items()}},clips=clips,
             note='Watch the wheel arches as the transport pulls away, brakes at three seconds and settles beside the soldier. Both drives cover ten metres on level ground. Choose a still for a closer look at the paint and kit.')
    return a,b


def install(doc,items):
    a,b = items
    if (a['name'],b['name'])!=(TROOPS,ROAD) or list(a['views'])!=list(PLATES) or list(b['clips'])!=['ADC','EDP']:
        raise ValueError('Incomplete patrol comparison')
    rows = doc['review']['units']
    rows[:] = [r for r in rows if r['name'] not in (TROOPS,ROAD)]
    # Preserve the fixed prefix used by independent Battle capture refreshers.
    slot = next((i for i,r in enumerate(rows) if r['name']=='Starting and stopping'),
                next((i for i,r in enumerate(rows) if r.get('faction')),len(rows)))
    rows[slot:slot] = [a,b]


if __name__=='__main__':
    record()
    refresh_review(SITE,lambda doc,image:install(doc,cards(image,SITE)))
