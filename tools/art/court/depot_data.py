"""Read the game catalogue and the actual Brodek order of battle."""
import csv,json
from collections import Counter
from pathlib import Path

DATA=Path(__file__).resolve().parents[3]/'data'
FOOT=('rifle','mg','at','recon','mortar','engineer')
CARS=('ltv','apc','ifv','mbt')
TEAMS=('adc','edp')
NAMES=dict(rifle='Rifle infantry',mg='Machine guns',at='Anti-armour',recon='Reconnaissance',
           mortar='Mortars',engineer='Engineers',crew='Vehicle crew',ltv='Light vehicle',
           apc='Armoured carrier',ifv='Infantry fighting vehicle',mbt='Main battle tank',
           artillery='Mobile artillery',air_defence='Air defence',logistics='Logistics',
           uav='Recon UAV',fire_support='Fire support',ew='Electronic warfare',hq='Headquarters')


def read_csv(name):
    with (DATA/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def catalogue():
    sides=json.loads((DATA/'factions.json').read_text(encoding='utf-8-sig'))['factions']
    forces=json.loads((DATA/'maps/greybox_01/scenario_slice.json').read_text(encoding='utf-8-sig'))['forces']
    counts=Counter(f['unit'] for f in forces)
    kit={row['id']:row['name'] for row in read_csv('weapons.csv')}
    result={f['id']:dict(name=f['name'],colour=f['colour'],rows=[]) for f in sides}
    units=read_csv('units.csv')
    ids={u['id'] for u in units}
    if set(counts)-ids or len(ids)!=len(units):
        raise ValueError('Scenario IDs')
    for u in units:
        k=u['id']
        category='Infantry' if u['mobility']=='foot' else 'UAVs' if u['class']=='drone' else 'Vehicles'
        result[u['faction']]['rows'].append(dict(id=k,name=u['name'],role=u['role'],category=category,
            kind=NAMES[u['role']],size=int(u['size']),count=counts[k],
            kit=[kit[a] for a in u['weapons'].split(';') if a]))
    return result


def battle():
    sides=catalogue()
    keys=[(f,r['role']) for f,s in sides.items() for r in s['rows'] if r['count']]
    if Counter(keys)!=Counter((f,r) for f in TEAMS for r in FOOT+CARS):
        raise ValueError('Check new scenario lineup before reusing these models')
    return [r for f in TEAMS for r in sides[f]['rows'] if r['count']]
