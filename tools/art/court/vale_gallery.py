"""Publish north-up atlas, perspective views and terrain sections from one checked scene."""
from vale_plan import MAP,OUT,build,read,height,pairs
from vale_views import ORDER,match
from gallery import SITE,refresh_review
import math,json,hashlib,struct,re

VIEWS={
 'valley':('Across the valley','The church and shop sit on a shoulder above the water meadow. Three farmyards connect to the village by lanes.'),
 'atlas':('Whole map','North is up. Follow the bends of the main road, the narrower western lane or the section across the pond.'),
 'chancel':('East window','The east end faces the road. The chancel roof steps down from the nave. Look along the south wall for slate repairs, recessed tracery, ivy and rainwater pipes.'),
 'belfry':('Church tower','The old parish church has a square west tower with an open parapet and paired louvres.'),
 'pavement':('Pavement','The raised footway crosses dropped kerbs and paved drive entrances on the shop side. The opposite verge carries the lamps.'),
 'arrival':('Village entrance','The approach narrows visually at the village sign. Open grass and drain channels give way to garden fronts.'),
 'street':('Main road','Looking north past the church towards the dairy. The road drops into the village before climbing again.'),
 'village':('Village','Houses face the road. Outbuildings, kitchen gardens and orchard rows fill the long plots behind them.'),
 'church':('Church and shop','Mill Lane meets the village street beside the churchyard. The shop stands opposite the junction.'),
 'south':('From the south','The orchard farm and a smaller holding flank the southern approach. The western lane breaks away here.'),
 'north':('From the north','Looking south from the high ground past a roadside cottage and the dairy yard.'),
 'woods':('Western lane','The lane curves through smaller enclosures along the forest edge. Mill Lane links it back to the village.'),
 'pond':('Mill pond','The old pond occupies the low ground. The track runs along the drier ground to the north.'),
 'meadow':('Eastern fields','Large fields and a low meadow give the east a longer view. The forest rises beyond the far shoulder.')}
def profile(points):
    samples=[]
    run=0.
    for (x,y),(u,v) in pairs(points):
        length=math.hypot(u-x,v-y)
        n=math.ceil(length/4)
        for i in range(n):
            px,py=x+(u-x)*i/n,y+(v-y)*i/n
            samples.append([round(px,2),round(py,2),round(height(px,py),2),round(run+length*i/n,2)])
        run+=length
    x,y=points[-1]
    samples.append([x,y,round(height(x,y),2),round(run,2)])
    return samples

def check_draws(history,models):
    ids=re.findall(r'Map view: building (\w+) \([^\n]+?state 0\): run-20 model',history)
    if sorted(ids)!=sorted(models) or 'drawing the procedural building' in history:
        raise ValueError('Expected each intact Brodek mesh once. Missing '+str(sorted(set(models)-set(ids))))

def check_bindings(models,log):
    packages=OUT/'Battle/Trial/Content/Environment/Buildings/Meshes'
    report=read(OUT/'Battle/models.json')
    for key,plan in models.items():
        source=plan['source']
        rec=report[key]
        if rec['source']!=source or not rec['materials']:raise ValueError('Rebind '+key)
        for mesh,field in ((source,'original'),(key,'package')):
            asset=packages/('SM_'+mesh+'.uasset')
            if asset.stat().st_mtime_ns>log.stat().st_mtime_ns or hashlib.sha256(asset.read_bytes()).hexdigest()!=rec[field]:
                raise ValueError('Check model '+mesh+' and recapture')

def check_frontage(log):
    folder=OUT/'Street'
    trial=OUT/'Battle/Trial/Content'
    rec=read(folder/'placed.json')
    church=read(OUT/'Battle/models.json')['church']
    if church.get('variant')!='parish' or rec.get('parish',{}).get('file')!=hashlib.sha256((folder/'SM_church.fbx').read_bytes()).hexdigest():
        raise ValueError('Check the parish mesh and capture again')
    for key,path in [('plan',MAP/'map.json'),('battle',trial/'Maps/Battle.umap'),
                     ('file',folder/'SM_ValeStreet.fbx'),('package',trial/'Bench/BrodekVale/SM_ValeStreet.uasset')]:
        if rec[key]!=hashlib.sha256(path.read_bytes()).hexdigest() or path.stat().st_mtime_ns>log.stat().st_mtime_ns:
            raise ValueError('Rebuild and capture '+str(path))

def publish(doc,image):
    world,dress,scenario,layout=build()
    scene=OUT/'BrodekVale.blend'
    for data,path in [(world,MAP/'map.json'),(dress,MAP/'dressing.json'),
                      (scenario,MAP/'scenario_valley.json'),(layout,OUT/'layout.json')]:
        if json.loads(json.dumps(data))!=read(path) or path.stat().st_mtime_ns>scene.stat().st_mtime_ns:
            raise ValueError('Rebuild '+str(path))
    lines={v['id']:v['line'] for v in world['terrain'] if 'line' in v}
    data={'views':{},'sections':{
        'Across the valley':profile([[0,532],[1023,532]]),
        'Main road':profile(lines['main_road']),
        'Western lane':profile(lines['west_lane'])}}
    unique=set()
    for key,(title,note) in VIEWS.items():
        path=OUT/(key+'.png')
        raw=path.read_bytes()
        h=hashlib.sha256(raw).hexdigest()
        dimensions=(2400,2400) if key=='atlas' else (1920,1080)
        if h in unique or struct.unpack('>II',raw[16:24])!=dimensions or path.stat().st_mtime_ns<scene.stat().st_mtime_ns:
            raise ValueError('Refresh '+str(path))
        unique.add(h)
        data['views'][key]=dict(title=title,note=note,src=image(path))
    # A Blender-only build remains useful on machines without the private trial.
    capture=OUT/'Engine'
    log=capture/'Vale.log'
    files=[MAP/f for f in ('map.json','dressing.json','scenario_valley.json')]
    latest=max(p.stat().st_mtime_ns for p in files)
    if log.is_file() and log.stat().st_mtime_ns>=latest:
        history=log.read_text(encoding='utf-8-sig',errors='replace')
        if ('Battle started on brodek_vale, scenario valley' not in history or
            'Battle view done' not in history or ': Error:' in history or 'victory: control' in history):
            raise ValueError('Check '+str(log))
        check_draws(history,layout['models'])
        check_bindings(layout['models'],log)
        check_frontage(log)
        trial=OUT/'Battle/Trial/data/maps/brodek_vale'
        for path in files:
            if path.read_bytes()!=(trial/path.name).read_bytes():raise ValueError('Restage '+path.name)
        for i,key in enumerate(ORDER,1):
            if 'Contention.CameraMatch '+match(key) not in history:raise ValueError('Missing camera '+key)
            name='whole' if key=='atlas' else key
            path=capture/f'Vale_{i:02}_{name}.png'
            raw=path.read_bytes()
            h=hashlib.sha256(raw).hexdigest()
            if h in unique or struct.unpack('>II',raw[16:24])!=(1920,1080) or path.stat().st_mtime_ns<latest:
                raise ValueError('Recapture '+str(path))
            unique.add(h)
            data['views'][key]['battle']=image(path)
    doc['vale']=data

if __name__=='__main__':refresh_review(SITE,publish)
