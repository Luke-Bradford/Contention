"""Independent private release, timing, ground contact and tank tip checks for #1081."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import argparse

import numpy as np
from PIL import Image

import muzzle as gun
from muzzle_bake import age, block, DX, DUST, GAS

RUN13 = '5b23709b1ba7ca11eef195e353a78aa40bde49a03287b9335d3c66c8c854cef2'


def read(path, pin):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise ValueError(f'Wrong hash {path}')
    return raw


def check_weapon(raw, unit, damaged):
    """Measure the front lip of the weapon in the pinned run-13 glTF hierarchy."""
    n, = struct.unpack_from('<I', raw, 12)
    doc = json.loads(raw[20:20+n])
    nodes = doc['nodes']
    idx, = [i for i, a in enumerate(nodes) if a['name'] == 'weapon']
    weapon = nodes[idx]
    points = []
    for part in doc['meshes'][weapon['mesh']]['primitives']:
        pos = doc['accessors'][part['attributes']['POSITION']]
        view = doc['bufferViews'][pos['bufferView']]
        if pos['type'] != 'VEC3' or pos['componentType'] != 5126:
            raise ValueError('Expected XYZ floats')
        start = n+28+view.get('byteOffset', 0)+pos.get('byteOffset', 0)
        points.append(np.ndarray((pos['count'], 3), '<f4', raw, start, (view.get('byteStride', 12), 4)))
    vertices = np.concatenate(points)
    lip = vertices[vertices[:, 0] >= vertices[:, 0].max()-.003]
    centre = (lip.max(0)+lip.min(0))*.5
    if len(lip) < 8 or min(np.ptp(lip, axis=0)[1:]) < .14 or abs(centre[0]-4.39) > .001:
        raise ValueError('Check muzzle opening')
    p = np.stack((np.zeros(3), centre))
    for label in ('weapon', 'turret_pose', 'turret_pivot', 'hull'):
        node = nodes[idx]
        if node['name'] != label or set(node).intersection(('matrix', 'scale')):
            raise ValueError('Unexpected weapon placement')
        x, y, z, w = node.get('rotation', (0., 0., 0., 1.))
        axis = np.array((x, y, z))
        p = p+2*np.cross(axis, np.cross(axis, p)+w*p)+node['translation']
        idx, = [i for i, a in enumerate(nodes) if idx in a.get('children', ())]
    # vehicle_split.py joins the posed weapon and turret about the nominal ring.
    measured = p[:, (0, 2, 1)]-(.35, 0., 1.87)
    np.testing.assert_allclose(measured, gun.barrel(unit, damaged, 0.), atol=.001)


def check_tanks(root):
    m = json.loads(read(root/'manifest.json', RUN13))
    for unit in ('adc_mbt', 'edp_mbt'):
        for state in ('intact', 'damaged'):
            for level in ('0', '1', '2'):
                row = m['assets'][unit]['states'][state]['lods'][level]
                check_weapon(read(root/row['file'], row['sha256']), unit, state == 'damaged')
    print('12 tank meshes, barrel lip and pivot verified')


def unpack(sheet, shape):
    x, y, z = (4*n for n in shape)
    if sheet.shape != (z//8*y, 8*x, 4) or sheet.dtype != np.uint8:
        raise ValueError('Unexpected sheet dimensions or encoding')
    volume = np.empty((x, y, z, 4), 'u1')
    for i in range(z):
        u, v = (i%8)*x, (i//8)*y
        volume[:, :, i] = sheet[v:v+y, u:u+x].transpose(1, 0, 2)
    return volume


def measure(vol, shape):
    dust = shape == DUST
    x, y, z = np.ogrid[tuple(slice(n) for n in shape)]
    x = (x+.5)*DX-(9. if dust else 1.5)
    y = (y+.5)*DX-(12. if dust else 3.)
    z = (z+.5)*DX-(DX if dust else 2.25)
    radius = np.hypot(x, y)
    area = []
    for i in range(64):
        a = vol[block(i, shape)][..., 3]
        for axis in range(3):
            if np.take(a, [0, -1], axis=axis).any():
                raise ValueError(f'Cut face in frame {i}')
        if i in (0, 63) and a.any():
            raise ValueError('One-shot must start and end clear')
        d = (a.astype('f')/255)**2
        w = 1.-np.exp(-2.4*d.sum(axis=2, keepdims=True)*DX)
        area.append(float(w.sum()*DX**2))
        if dust and 16 <= i <= 48:
            fwd = w[x[:, 0, 0] > 0].sum()/w.sum()
            low = d[:, :, :7].sum()/d.sum()
            if not (.60 < fwd < .93 and low > .88 and d[:, :, 1].sum() > 0):
                raise ValueError('Lost ground contact, low profile or forward bias')
            if i == 25:
                hollow = w[radius < 1.].mean()
                rim = w[(radius > 4.) & (radius < 7.)].mean()
                if not rim > 3*hollow:
                    raise ValueError('Expected a hollow centre')
                print(f'Dust at {age(i, True):.3f}s forward={fwd:.3f} low={low:.3f} '
                      f'centre={hollow:.3f} rim={rim:.3f} mean height={(d*z).sum()/d.sum():.2f}m')
        if not dust and 3 <= i <= 22:
            if (d*z).sum()/d.sum() < -.1 or w[x[:, 0, 0] > 0].sum() < .8*w.sum() or w.max() > .6:
                raise ValueError('Gas too low, too far back or too dense')
    print('Dust' if dust else 'Jet', 'projected opacity area m2', np.round(np.array(area)[[1, 9, 16, 25, 32, 48, 59]], 3))
    if dust:
        if not (0 < area[9] < area[16] < area[25] and max(area) < 59 and 0 < area[59] < area[48] < area[32]):
            raise ValueError('Dust no longer spreads or settles')
    elif not (0 < area[1] < area[6] and .3 < max(area) < 2. and area[32] < area[12]):
        raise ValueError('Lost muzzle pulse')


def check(folder, tanks=None, verify=False):
    doc = json.loads((folder/'bore.json').read_bytes())
    for name, shape in (('Lift', DUST), ('Jet', GAS)):
        png = folder/f'T_{name}.png'
        if doc[name] != dict(sha256=sha256(png.read_bytes()).hexdigest(), duration_s=gun.DURATION[name],
                             voxels=list(shape), frames=64, metres_per_voxel=DX):
            raise ValueError(f'Invalid {name} metadata')
        with Image.open(png) as image:
            measure(unpack(np.asarray(image), shape), shape)
    if doc['Bed'] != dict(sha256=sha256((folder/'T_Bed.png').read_bytes()).hexdigest(), side=256, tile=32):
        raise ValueError('Bad terrain texture record')
    with Image.open(folder/'T_Bed.png') as bed:
        if bed.size != (256, 256) or bed.mode != 'L' or bed.getextrema() != (128, 128):
            raise ValueError('Expected a neutral G8 default')
    if tanks:
        check_tanks(tanks)
    if verify:
        release = json.loads(Path(__file__).with_name('muzzle_release.json').read_bytes())
        packages = {f'{prefix}_{effect}' for prefix in 'TVM' for effect in ('Lift', 'Jet')}
        files = {'bore.json', 'T_Bed.png', 'T_Lift.png', 'T_Jet.png'}
        files.update(f'Install/Content/Bench/Court/Bore/{name}.uasset' for name in packages | {'T_Bed'})
        if release['path'] != 'Saved/Court/Bore1081' or set(release['sha256']) != files:
            raise ValueError('Unexpected release files')
        for file, pin in release['sha256'].items():
            read(folder/file, pin)
        print('Eleven files verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('tanks', type=Path)
    parser.add_argument('--release', action='store_true')
    args = parser.parse_args()
    check(args.folder, args.tanks, args.release)
