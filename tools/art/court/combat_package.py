"""Validate the private handoff with the shared importer rules, then index it."""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import sys

import numpy as np
from PIL import Image
from combat_bake import CUES, ROOT
from combat_export import HERE, DEST
from court_fbx import save_json


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixels(path, width):
    with Image.open(path) as img:
        if img.size!=(width,width) or img.mode!='RGBA':
            raise ValueError(f'{path} must be {width} px square RGBA')
        return np.array(img)


def check_effect(name, folder):
    row = json.loads((folder/f'{name}.json').read_bytes())
    if (row['name'],row['duration_s'],row['frames'],row['grid'],row['tile_px']) != (name,CUES[name][0],64,[8,8],256):
        raise ValueError('Stale timing or grid '+name)
    if row['loop']!=(name=='fire_loop') or row['texture']!=name+'.png':
        raise ValueError('Wrong sprite or playback '+name)
    if row['colour']!=('linear emissive' if name.startswith('fire') else 'sRGB'):
        raise ValueError('Incorrect colour space '+name)
    original = pixels(folder/row['texture'],2048)
    a = original[:,:,3].reshape(8,256,8,256).transpose(0,2,1,3).reshape(64,256,256)
    # An 8-bit fade can round the penultimate frame down to zero.
    if np.any(a[:,[0,-1],:]) or np.any(a[:,:,[0,-1]]) or np.any(a[:62].max(axis=(1,2))==0):
        raise ValueError('Bleeding or empty tile '+name)
    if row['loop']:
        q = original.astype('f').reshape(8,256,8,256,4).transpose(0,2,1,3,4).reshape(64,256,256,4)
        q[:,:,:,:3] *= q[:,:,:,3:]/255
        step = np.abs(q-np.roll(q,1,axis=0)).mean(axis=(1,2,3))
        if min(step)<=0 or step[0]>2*np.median(step):
            raise ValueError('Loop discontinuity')
        row['wrap_relative_to_median'] = float(step[0]/np.median(step))
    elif a[-1].any():
        raise ValueError('Sequence does not fade to zero '+name)
    suffixes = ['_rlt','_bbf'] if name.startswith('smoke') else ['_normal'] if name=='dirt_column' else []
    if row['data_linear']!=[name+s+'.png' for s in suffixes]:
        raise ValueError('Missing data maps '+name)
    for data in row['data_linear']:
        aux = pixels(folder/data,2048)
        if not np.array_equal(aux[:,:,3],original[:,:,3]):
            raise ValueError('Unregistered alpha '+data)
    return row


def roster(rows, index):
    if len(index)!=52:
        raise ValueError('Expected the 52 Motorpool exteriors')
    wanted = set()
    for key, variants in index.items():
        if set(variants) not in ({'burnt'},{'burnt','detached','turret_off'}):
            raise ValueError('Incomplete set for '+key)
        for state,label in variants.items():
            row = rows[label]
            if row['unit']!=key or row['state']!=state:
                raise ValueError(label)
            if state!='detached':
                if set(row['attach_m'])!={'fire','smoke'}:
                    raise ValueError(label)
                for site in row['attach_m'].values():
                    if not all(x-.001<=v<=y+.001 for x,y,v in zip(*row['bounds'],site,strict=True)):
                        raise ValueError('Off mesh '+label)
            wanted.add(label)
        if 'detached' in variants:
            if rows[variants['turret_off']]['separation_m']!=rows[variants['detached']]['mount_m']:
                raise ValueError('Unmatched pivots '+key)
    return wanted


def mesh_record(path, rules):
    rec = rules.read_record(str(path.with_suffix('.json')))
    if path.stem!=rec['name'] or digest(path)!=rec['sha256']:
        raise ValueError('Stale FBX '+str(path))
    errs = rules.problems(rec,*rules.expected_bounds_cm(rec),rec['slots'])
    if errs:
        raise ValueError(errs)
    return json.loads(path.with_suffix('.json').read_bytes())


def build(rules):
    folder = DEST/'Textures'
    effects = [check_effect(k,folder) for k in CUES]
    rows = {}
    files = []
    for group in ('Craters','Debris','Sections','Vehicles'):
        for path in sorted((DEST/group).glob('*.fbx')):
            row = mesh_record(path,rules)
            if row['name'] in rows:
                raise ValueError('Name collision '+row['name'])
            rows[row['name']] = row
            files.append(path.relative_to(DEST).as_posix())
    data = json.loads((HERE.parents[2]/'data/constructions.json').read_bytes())
    wanted = roster(rows,json.loads((DEST/'vehicles.json').read_bytes()))
    wanted.update('SM_fragment_'+k+'_'+str(i) for k in ('clod','brick','tile','timber','panel') for i in (1,2,3))
    for part,states in [('walls',['holed','breached','collapse']),('roofs',['holed','open','collapse'])]:
        wanted.update('SM_'+k+'_'+s for k in data[part] for s in states)
    for key in ('small','medium','large'):
        name = 'SM_crater_'+key
        wanted.add(name)
        if rows[name]['textures']!=[f'{kind}_{key}.png' for kind in ('scorch','soil')]:
            raise ValueError('Missing terrain decal '+key)
        for dec in rows[name]['textures']:
            if not pixels(folder/dec,1024)[:,:,3].any():
                raise ValueError(dec)
    if wanted!=set(rows):
        raise ValueError(wanted.symmetric_difference(rows))
    textures = {p.name:digest(p) for p in sorted(folder.glob('*.png'))}
    if len(textures)!=17:
        raise ValueError('Unexpected textures '+str(textures.keys()))
    package = dict(version=1,effects=effects,files=files,textures=textures,
                   channels=dict(rlt=['right','left','top','opacity'],bbf=['bottom','back','front','opacity']),
                   sprite_height_m=dict(small=[2,2],medium=[6,8],large=[12,15]))
    save_json(DEST/'combat.json',package)
    shutil.copyfile(HERE/'combat_preview.html',ROOT/'index.html')
    print(Counter(p.split('/')[0] for p in files),len(textures),'textures')
    print('Loop seam ratio',effects[-1]['wrap_relative_to_median'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--importer',type=Path,default=HERE.parents[2]/'tools/unreal')
    args = parser.parse_args()
    sys.path.insert(0,str(args.importer.resolve()))
    import asset_import_rules
    build(asset_import_rules)
