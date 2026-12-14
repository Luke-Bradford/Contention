"""Expose the complete private Motorpool through the existing local art review."""
import json,struct
from gallery import read,update,SITE,refresh_review
from yard_data import OUT,ARCHIVE,FACTIONS,FAMILIES,HEIGHTS,TANKS,TRUCKS,BUSES,NEW,models,sheet,views
from pathlib import Path
from prototype_gallery import digest,encode
from depot_zoom import CONFIG
from fleet_design import PLATES,BOARD,STUDIES
from yard_data import PASSENGERS,PIVOTS

ART=Path(__file__).with_name('fleet_art.json')
SHEETS={n+'.png' for n in PLATES}|{'paint.png'}
BASELINES={folder+'/'+n+'-base.png' for n in BOARD for folder in ('Proof63','Fleet01')}
RETAINED={'adc_logistics','edp_logistics','edp_mbt'}


def drawings():
    data=read(ART)
    for name,group in PLATES.items():
        notes=data[name]['review']
        if len(notes)!=len(group.split()):raise ValueError(name)
        for i,(key,note) in enumerate(zip(group.split(),notes)):
            cols=1 if name in ('scout','edp63') else 2
            yield key,(name,i%cols,i//cols,cols,len(notes)//cols,note)

MANIFEST=OUT/'published.json'
LINEUPS='Faction vehicles'
CAMERAS='Vehicle zoom'
DRIVE='Loaded cargo truck'
TURN='Full rotation'
STUDY='Vehicle studies'
BEFORE='Earlier and rebuilt'
ROLES='ADC and EDP'
MATCHES={'Trucks':'logistics','Carriers':'apc','Tanks':'mbt'}
FILMS={'packhorse':(1024,576),'turn':(1280,720)}
CONCEPT='EDP 63'
TANK_REVIEW='Tank studies'
TANK_COMPARE='Tank revisions'
ANGLES={f'{team.upper()} {label}':team+'-'+stem for label,stem in (
    ('road','road'),('profile','profile'),('detail','close'),('grey','neutral')) for team in ('adc','edp')}
REVISIONS={'ADC':'adc_mbt-base','EDP':'edp_mbt-base','Both':'pair-mbt'}
MOTION={'edp63-scene.blend','edp63.png','edp63_sheet.png','autumn.png','packhorse/motion.json','finish.png','haul.png','wear.png','patina.png'}|{'FirstPass/'+v+'.png' for v in REVISIONS.values()}|{k+end for k in FILMS for end in ('/Frame0001.png','.mp4','.blend')}
FEATURED={'ADC truck':'adc_logistics-base','Rear':'adc_logistics-rear','Cab':'adc_logistics-cab',
          'Grey model':'adc_logistics-clay','EDP truck':'edp_logistics-base',
          'ADC tank':'adc_mbt-base','EDP tank':'edp_mbt-base','Boarding':'adc_apc-rear',
          'Passengers':'edp_apc-inside','Design sheet':'haul'}
PAIRS={label:stem for label,stem in FEATURED.items() if stem.endswith('-base')}
PAIRS.update({'ADC carrier':'adc_apc-base','EDP carrier':'edp_apc-base'})


def images():
    for key in STUDIES:
        for suffix in ('field','cast'):yield key+'-'+suffix+'.png',(1920,984)
    yield 'edp63-render.png',(2104,1076)
    for stem in ANGLES.values():yield stem+'.png',(1920,1350 if stem.endswith(('-close','-neutral')) else 900)
    for r in models():
        for v in views(r['id']).values():yield r['id']+'-'+v+'.png',(1440,864)
    for role in MATCHES.values():yield 'pair-'+role+'.png',(2160,945)
    for team in FACTIONS:yield team+'-line.png',(2160,1116)
    for h in HEIGHTS:yield 'height-'+str(h)+'.png',(1920,1080)


def index():
    result={r['id']:r for r in models()}
    if len(result)!=52 or {r['team'] for r in result.values()}!=set(FACTIONS):
        raise ValueError('Check the ground roster')
    return result


def record():
    art=read(ART)
    for filename in SHEETS-{'edp63.png'}:
        if digest(OUT/filename)!=art[filename[:-4]]['sha256']:raise ValueError(filename)
    if set(dict(drawings()))!=set(index()):raise ValueError('Review notes')
    checked=read(OUT/'checked.json')
    check_motion(read(OUT/'packhorse/motion.json'))
    if digest(OUT/'finish.png')!=read(Path(__file__).with_name('yard_finish.json'))['sha256']:
        raise ValueError('Finish atlas')
    if digest(OUT/'haul.png')!=read(Path(__file__).with_name('haul_source.json'))['sha256']:
        raise ValueError('Packhorse design sheet')
    source=read(Path(__file__).with_name('edp63_source.json'))
    for entry in (source,source['sheet'],source['field']):
        if digest(OUT/entry['file'])!=entry['sha256']:raise ValueError('EDP drawing '+entry['file'])
    if not (OUT/'edp_mbt.blend').stat().st_mtime_ns<=(OUT/'edp63-scene.blend').stat().st_mtime_ns<=(OUT/'edp63-render.png').stat().st_mtime_ns:
        raise ValueError('Refresh EDP photo')
    sheets=read(Path(__file__).with_name('tank_source.json'))['files']
    for name in ('patina.png','wear.png'):
        if digest(OUT/name)!=sheets[name]['sha256']:raise ValueError('Tracked vehicle reference '+name)
    for stem in ANGLES.values():
        team=stem.split('-')[0]
        if (OUT/(team+'_mbt.blend')).stat().st_mtime_ns>(OUT/(stem+'.png')).stat().st_mtime_ns:
            raise ValueError('Refresh '+stem)
    if max((OUT/(t+'_mbt.blend')).stat().st_mtime_ns for t in ('adc','edp'))>(OUT/'turn.blend').stat().st_mtime_ns:
        raise ValueError('Refresh full turn')
    for k,size in FILMS.items():
        encode(k,1,144,size,24,root=OUT,scene=OUT/(k+'.blend'))
    refs={name:digest(OUT/name) for name in MOTION}
    for key in index():
        name=key+'.blend'
        refs[name]=digest(OUT/name)
        if checked.get(key)!={'sha':refs[name],'angles':360 if key in PIVOTS else 0}:raise ValueError('Reopen '+key)
    for name,size in images():
        with (OUT/name).open('rb') as stream:
            header=stream.read(24)
        if header[:8]!=b'\x89PNG\r\n\x1a\n' or struct.unpack('>II',header[16:])!=size:
            raise ValueError(name)
        refs[name]=digest(OUT/name)
    if len(set(refs.values()))!=len(refs):raise ValueError('Duplicate asset or render')
    for key in STUDIES:
        for mode in ('cast','field'):
            if (OUT/(key+'.blend')).stat().st_mtime_ns>(OUT/(key+'-'+mode+'.png')).stat().st_mtime_ns:
                raise ValueError('Refresh mesh review '+key)
    for key in index():
        previous=digest(OUT/'Fleet01'/(key+'-base.png'))
        if (previous==refs[key+'-base.png'])!=(key in RETAINED):raise ValueError('Unexpected revision '+key)
    refs.update({name:digest(OUT/name) for name in SHEETS|BASELINES})
    for role in MATCHES.values():
        if any((OUT/(team+'_'+role+'.blend')).stat().st_mtime_ns>(OUT/('pair-'+role+'.png')).stat().st_mtime_ns for team in ('adc','edp')):
            raise ValueError('Refresh comparison '+role)
    for team in FACTIONS:
        if any((OUT/(r['id']+'.blend')).stat().st_mtime_ns>(OUT/(team+'-line.png')).stat().st_mtime_ns for r in sheet(team)):
            raise ValueError('Refresh lineup '+team)
    inputs=[CONFIG]+[OUT/(team+'_'+role+'.blend') for team in ('adc','edp') for role in ('ltv','apc','ifv','mbt')]
    if max(p.stat().st_mtime_ns for p in inputs)>min((OUT/('height-'+str(h)+'.png')).stat().st_mtime_ns for h in HEIGHTS):
        raise ValueError('Refresh the camera comparison')
    earlier={stem:digest(ARCHIVE/(stem+'.png')) for stem in PAIRS.values()}
    update(MANIFEST,json.dumps(dict(files=refs,roster=index(),camera=digest(CONFIG),earlier=earlier),indent=1).encode())


def check_motion(stats):
    if not (stats['frames']==144 and 0<=stats['floor_mm']<2 and stats['arch_mm']>5
            and stats['down']<-.6 and stats['up']>.6 and abs(stats['rest'])<.05):
        raise ValueError('Inspect Packhorse motion')


def populate(doc,photo,clip):
    mapping=index()
    concepts=dict(drawings())
    order={}
    for code in FACTIONS:
        rows=[r for r in doc['depot'][code]['rows'] if r['category']=='Vehicles']
        order[code.upper()]=[r['name'] for r in rows]
        if [r['id'] for r in rows]!=[r['id'] for r in sheet(code)]:raise ValueError(code)
        for row in rows:
            key=row['id']
            model=mapping.pop(key)
            row['family']=FAMILIES[model['family']]
            row['vehicleViews']=list(views(key))
            row['photos']=[photo(key+'-'+s) for s in views(key).values()]
            board,x,y,cols,rows,note=concepts[key]
            row['concept']=dict(src=photo(board),x=x,y=y,cols=cols,rows=rows,note=note)
            row['previous']=photo(('Proof63/' if key in RETAINED else 'Fleet01/')+key+'-base')
            row['study']='Retained' if key in RETAINED else 'Revised'
            if key in TANKS:row['family']='Tracked heavy · crew hatch'
            if key in BUSES:row['family']='8×8 · passenger compartment'
            if key in TRUCKS:row['family']='6×6 · load bed'
    if mapping:raise ValueError(list(mapping))
    cards=doc['review']['units']
    fleet=dict(name=LINEUPS,source='52 vehicles · six factions',lineups=order,
               views={code.upper():photo(code+'-line') for code in FACTIONS},
               note='All six factions use the same scale. Open a vehicle to see its Blender render, concept art, design review and previous model.')
    cameras=dict(name=CAMERAS,source='Blender · game camera settings · 1080p',
                 views={str(h)+' m':photo('height-'+str(h)) for h in HEIGHTS},
                 note='At 12 m, ADC is on the left and EDP on the right. At 40 m and 90 m, ADC is behind EDP. Each row shows the patrol vehicle, carrier, fighting vehicle and tank. Check outline and contrast at full size. These are flat road renders.')
    motion=dict(name=DRIVE,source='ADC · six seconds · Blender suspension study',
                views={'Packhorse':photo('packhorse/Frame0001')},clips={'Packhorse':clip['packhorse']},
                note='Follow the loaded cab against the wheels. Braking starts at three seconds. The camera swings round from the side. This is a flat road animation in Blender.')
    spin=dict(name=TURN,source='ADC and EDP · Blender · six seconds',
              views={'Full turn':photo('turn/Frame0001')},clips={'Full turn':clip['turn']},
              note='The upper shell, crew and hatch move together. The saved scenes with animated pivots were checked at one-degree intervals in their displayed poses.')
    feature=dict(name=STUDY,source='ADC and EDP · model review',
                 views={label:photo(stem) for label,stem in FEATURED.items()},
                 note='ADC truck, Rear and Cab are Blender renders. Grey model shows the geometry. Design sheet shows the generated reference used for modelling and textures. Boarding and Passengers show the two carriers.')
    together=dict(name=ROLES,source='Blender · matched pairs',
                  views={label:photo('pair-'+role) for label,role in MATCHES.items()},
                  note='ADC on the left and EDP on the right. Each pair shares the same road, camera and scale.')
    tracked=dict(name=TANK_REVIEW,source='ADC and EDP · Blender',
                 views={label:photo(stem) for label,stem in ANGLES.items()},
                 note='Profile shows the silhouette at a common scale. Detail and grey use the same camera, with a neutral material across the grey scene. The red lenses are a visual effect.')
    revisions=dict(name=TANK_COMPARE,source='Blender · same camera',
                   views={label:photo(stem) for label,stem in REVISIONS.items()},
                   installed={label:photo('FirstPass/'+stem) for label,stem in REVISIONS.items()},
                   primary='Current',baseline='Previous',note='Use Compare to inspect the change in height, width and profile. Both shows the two factions in the same frame.')
    concept=dict(name=CONCEPT,source='EDP 63 · concept and 3D model',
                 views={'Field':photo('edp63-render'),'Profile':photo('edp-profile')},
                 installed={'Field':photo('edp63'),'Profile':photo('edp63_sheet')},
                 primary='Blender',baseline='Drawing',
                 note='Choose Compare to see the original generated artwork alongside the model. The field render uses an empty landscape plate and a closed hatch. Tank studies includes the neutral mesh and the crew.')
    mesh=dict(name='Mesh review',source='Blender · ground-level studies',
              views={v[0]:photo(k+'-field') for k,v in STUDIES.items()},
              installed={v[0]:photo(k+'-cast') for k,v in STUDIES.items()},
              primary='Painted',baseline='Grey mesh',
              note='The two views use the same saved geometry, light and camera. Grey mesh replaces every vehicle material, including the glass. The empty autumn landscape is a generated backdrop.')
    changes=dict(name='Fleet revisions',source='Blender · previous and current',
              views={v[0]:photo(k+'-base') for k,v in STUDIES.items()},
              installed={v[0]:photo('Fleet01/'+k+'-base') for k,v in STUDIES.items()},
              primary='Revised',baseline='Previous',
              note='Compare the most recent two passes on the same road. The lens and angle match. Framing follows the vehicle bounds. Open the roster to see the original concept art.')
    fresh=[feature,spin,fleet,cameras,motion,together,tracked,revisions,concept,mesh,changes]
    replace={c['name'] for c in fresh}|{'Battle vehicles',BEFORE}
    cards[:]=fresh+[c for c in cards if c['name'] not in replace]


def install(doc,image,folder=SITE):
    info=read(MANIFEST)
    if info['roster']!=index() or info['camera']!=digest(CONFIG):raise ValueError('Stale vehicle roster or camera')
    expected=MOTION|SHEETS|BASELINES|{key+'.blend' for key in index()}|{name for name,size in images()}
    if set(info['files'])!=expected:raise ValueError('Incomplete vehicle assets')
    for name,h in info['files'].items():
        if digest(OUT/name)!=h:raise ValueError(name)
    clips={}
    for k in FILMS:
        name=k+'.mp4'
        sha=info['files'][name]
        path='media/'+sha[:24]+'.mp4'
        if not (folder/path).exists():update(folder/path,(OUT/name).read_bytes())
        if digest(folder/path)!=sha:raise ValueError(path)
        clips[k]=path
    populate(doc,lambda stem:image(OUT/(stem+'.png')),clips)
    for stem in PAIRS.values():
        if digest(ARCHIVE/(stem+'.png'))!=info['earlier'][stem]:raise ValueError(stem)
    doc['review']['units'].insert(1,dict(name=BEFORE,source='Blender · two model generations',
        views={label:image(OUT/(stem+'.png')) for label,stem in PAIRS.items()},
        installed={label:image(ARCHIVE/(stem+'.png')) for label,stem in PAIRS.items()},
        primary='Rebuilt',baseline='Earlier',note='Choose Compare to see both versions. The earlier bodies have the packs off. Lighting and framing changed with the geometry.'))


if __name__=='__main__':
    from depot_gallery import install as depot
    record()
    refresh_review(SITE,depot)
