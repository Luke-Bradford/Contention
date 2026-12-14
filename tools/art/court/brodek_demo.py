"""Publish the demo comparison next to the local art gallery."""
import json,hashlib,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(REPO/'tools/unreal'))
from street_manifest import load
from gallery import SITE,refresh_review
BASE=REPO/'Saved/Court/Field/BrodekGround'
ENGINE=Path('D:/Contention/work/883')
SHOTS=['01_map_top','07_gate_40','02_village_150','03_village_40','04_farm_150','05_farm_40','06_fields_150']
NAMES=['Whole map','Gate · 40 m','Village · 150 m','Village · 40 m','Farm · 150 m','Farm · 40 m','Fields · 150 m']
PLOTS={'open':'Rough grass','garden':'Lawn','fallow':'Fallow','stubble':'Stubble','ploughed':'Ploughed','wheat':'Winter wheat','yard':'Farmyard','verge':'Verge','track':'Track'}


def validate():
    assets,warnings=load(str(BASE/'Import'))
    required={'brodek_'+name for name in [*PLOTS,'tuft','weed','stalk']}
    if warnings or len(assets)!=12 or {a['id'] for a in assets}!=required:raise ValueError(warnings or 'Manifest')
    for a in assets:
        if a['place'] or a['collision']!='none':raise ValueError(a['id'])
        raw=Path(a['mesh']).read_bytes()
        header,version,total,n,typ=struct.unpack('<4sIII4s',raw[:20])
        if (header,version,total,typ)!=(b'glTF',2,len(raw),b'JSON'):raise ValueError(a['id'])
        geo=json.loads(raw[20:20+n])['meshes'][0]['primitives'][0]['attributes']
        if not {'POSITION','NORMAL','TEXCOORD_0'}<=geo.keys():raise ValueError(geo)
    for key,spec in json.loads((HERE/'brodek_targets.json').read_text()).items():
        if hashlib.sha256((BASE/(key+'.png')).read_bytes()).hexdigest()!=spec['sha256']:raise ValueError(key)
    seen=set()
    for key in PLOTS:
        for h in (40,150):
            path=BASE/f'{key}-{h}.png'
            raw=path.read_bytes()
            if path.stat().st_mtime_ns<(BASE/'Brodek.blend').stat().st_mtime_ns:raise ValueError(path)
            if struct.unpack('>II',raw[16:24])!=(1440,810):raise ValueError(path)
            seen.add(hashlib.sha256(raw).hexdigest())
    if len(seen)!=18:raise ValueError('Repeated view')
    return len(assets)


def publish(doc,image):
    shots={}
    for name,file in zip(NAMES,SHOTS):
        shots[name]={label:image(ENGINE/folder/('ground_'+file+'.png')) for label,folder in
                     [('Engine · A3','a3'),('Engine · A2','a2'),('Earlier','before2')]}
    for name,file in zip(NAMES,['overview','gate']):
        shots[name]['Art target']=image(BASE/(file+'.png'))
    plots={title:{str(h)+' m':image(BASE/f'{key}-{h}.png') for h in (40,150)} for key,title in PLOTS.items()}
    doc['brodekDemo']=[shots,plots]


if __name__=='__main__':
    print('Checked',validate(),'import assets and 18 camera studies')
    refresh_review(SITE,publish)
