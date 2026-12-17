"""One local damage case on the pinned EDP truck used in the 17 December Battle films."""
from pathlib import Path
from hashlib import sha256
import json

import numpy as np

HERE = Path(__file__).resolve().parent
UNIT = 'edp_logistics'
HULL = 'SM_edp_logistics_Hull'
COVERS = ('tilt', 'split', 'spent')
FRAGMENTS = 14
MOVING = ('mirror', 'door', *(f'chip{i}' for i in range(FRAGMENTS)))
FPS = 30
LAST = 150
# Staging only. These zero-based film cues are not a game damage rule.
CUE = dict(glass=23, mirror=28, door=35, split=94, spent=141, burnt=117)
# First frame within 15 mm of the test plane. Recheck from the FBXs for a new bake.
LAND = dict(mirror=55, door=58)
LAND.update({f'chip{i}': frame for i, frame in enumerate(
    (53, 51, 51, 55, 51, 46, 49, 50, 50, 59, 53, 49, 55, 51))})
PANE = (22733, 22745)
# Connected components on the *baked* delivery. Identify by minimum vertex, not screen side.
DOOR = (14697, 14878, 9647, 9638, 15034, 15009)
MIRROR = (15239, 14566, 14564)
CANVAS = 9663
CAB = 11667
WHEELS = (0, 1574, 3148, 4724, 6300, 7850)
SIZES = {'pane': 2, 'mirror': 68, 'tilt': 2331, 'door': 309, 'wheels': 19416}


def sites():
    # Three distinct outer surfaces in the *bound* truck. Hit probes are
    # checked against the reimport. The cab light is inside the window.
    points = {'pane': (1.046114, -1.78, 2.49), 'mirror': (1.408728, -2.58, 2.49),
              'door': (1.155208, -2.02, 1.84), 'fire': (.86, -1.86, 2.38)}
    return {key: dict(local_m=[x, y, z], ue_cm=[round(v*100, 4) for v in (-y, -x, z)])
            for key, (x, y, z) in points.items()}


def source(court):
    folder = court/'ValeHauler'
    row = json.loads((HERE/'vale_hauler.json').read_bytes())['states'][0]
    path = folder/(HULL+'.fbx')
    if (row['state'] != 'sound' or row['name'] != HULL or row['unit'] != UNIT
            or row != json.loads(path.with_suffix('.json').read_bytes())
            or sha256(path.read_bytes()).hexdigest() != row['sha256']):
        raise ValueError('Expected the original Vale Battle hauler')
    return path, row


def partition(xyz, faces):
    """The two cabin skins and waist strip run straight through the pressed door."""
    labels = np.arange(len(xyz))
    while True:
        old = labels.copy()
        np.minimum.at(labels, faces, old[faces[:, [1, 2, 0]]])
        labels = labels[labels]
        if np.array_equal(old, labels):
            break
    shell = labels[faces[:, 0]]
    t = xyz[faces]
    groups = dict(mirror=np.isin(shell, MIRROR), door=np.isin(shell, DOOR),
                  wheels=np.isin(shell, WHEELS), tilt=shell == CANVAS,
                  pane=np.isin(np.arange(len(faces)), PANE))
    for key, mask in groups.items():
        if mask.sum() != SIZES[key]:
            raise ValueError(f'Vale hauler topology changed for {key}: {mask.sum()} faces, expected {SIZES[key]}')
    # These full-length quads are replaced by a liner and two returns below.
    groups['liner'] = ((shell == CAB) & (t[:, :, 0].min(1) > .93)
                       & (np.ptp(t[:, :, 1], axis=1) > 1.6) & (t[:, :, 2].max(1) < 2.25))
    if (groups['liner'].sum() != 34 or not np.all(shell[list(PANE)] == CAB)
            or np.any(np.sum(list(groups.values()), 0) > 1)):
        raise ValueError('Changed cab topology')
    groups['body'] = ~np.any(list(groups.values()), 0)
    return groups


def subset(mesh, mask):
    p, t, c = mesh
    used, faces = np.unique(t[mask], return_inverse=True)
    return p[used].copy(), faces.reshape(-1, 3), c[used].copy()


def box(lo, hi, colour):
    xyz = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                    for z in (lo[2], hi[2])], dtype='f')
    sides = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1],
                      [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    faces = sides[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    return xyz, faces, np.tile(colour, (8, 1)).astype('f')


def window(mesh, mask):
    """Split the actual pane in its plane. Keep the small edge teeth on the door."""
    points = subset(mesh, mask)[0]
    if len(points) != 4 or np.ptp(points[:, 0]) > .002:
        raise ValueError('Expected the near cab window')
    centre = points.mean(0)
    order = np.argsort(np.arctan2(points[:, 2]-centre[2], points[:, 1]-centre[1]))
    rim = points[order]
    centre[1:] += (.16, -.04)
    rng = np.random.default_rng(916)
    perimeter = []
    for a, b in zip(rim, np.roll(rim, -1, 0)):
        n = 5 if abs(b[1]-a[1]) > 1 else 2
        perimeter.extend(a+(b-a)*((i+rng.uniform(-.29, .29) if i else 0)/n) for i in range(n))
    if len(perimeter) != FRAGMENTS:
        raise ValueError('Pane subdivision changed')
    # The original pillar and header belong to the cab. Leave a separate
    # glazing channel round the door so teeth stay attached when it falls.
    pieces, teeth = [], []
    for a, b in zip(rim, np.roll(rim, -1, 0)):
        length = np.linalg.norm(b-a)
        direction = (b-a)/length
        normal = np.cross(direction, [1., 0., 0.])
        beam = box((-.014, -.022, -.008), (.035, length+.022, .035), (.049, .04, .027))
        x, y, z = beam[0].T.copy()
        beam[0][:] = a+x[:, None]*[1., 0., 0.]+y[:, None]*direction+z[:, None]*normal
        teeth.append(beam)
    for a, b in zip(perimeter, np.roll(perimeter, -1, 0)):
        tip = a+(b-a)*rng.uniform(.24, .79)
        tip += (centre-tip)*rng.uniform(.06, .25)
        # Two facets per shard. Their shared concave edge fits one tooth.
        tint = np.array([.115, .164, .176], 'f')*rng.uniform(.82, 1.12)
        pieces.append((np.array([centre, a, tip, b]), np.array([[0, 1, 2], [0, 2, 3]]),
                       np.array([tint*.58, tint, tint*2.1, tint])))
        teeth.append((np.array([a, b, tip]), np.array([[0, 1, 2]]),
                      np.array([tint, tint, tint*2.1])))
    return pieces, teeth


def hot(mesh):
    """Leave the entrance open and crush the cab on its struck side."""
    p, f, c = (v.copy() for v in mesh)
    x, y, z = p.T
    weight = np.exp(-((y+1.68)/1.6)**2)*np.clip((z-1.6)/1.15, 0, 1)
    z -= weight*(.19+.14*x)
    x -= .155*weight
    scale = .18+.2*np.sin(37*x+11*y+z)**2
    c[:] = c*scale[:, None]+[.011, .008, .006]
    return p, f, c


def breach(skin, level):
    """An irregular burn spreading from the front right seam towards the tail."""
    p, t, colour = skin
    x, y, z = p.T
    edge = y+.39 - .74*x + .17*np.sin(8*x+4*z) + .12*np.cos(27*z-6*y)
    dist = edge-(1.26 if level == 'split' else 4.02)
    # Retain the hem. Tear the upper sheet and darken the remaining edges.
    keep = (dist[t].mean(1) > 0) | (z[t].max(1) < 1.94)
    p = p.copy()
    burn = np.clip((.9-dist)/1.15, 0, 1)
    free = burn*np.clip((z-1.94)/.8, 0, 1)
    p[:, 2] -= free*(.42+.18*np.sin(y*9+2*x)+.12*np.cos(12*x))
    p[:, 0] *= 1.-.22*free
    p[:, 1] += .13*free*np.sin(z*16+x*5)
    tint = colour*(1-.81*burn[:, None])
    if level == 'spent':
        tint = tint*.45+[.009, .006, .003]
    return subset((p, t, tint), keep)


def stays(level):
    """Lashing bows under the original opaque roof, progressively buckled."""
    for i, y in enumerate((-.47, .68, 1.87, 3.05, 4.2)):
        amount = (0., .54, 1.)[COVERS.index(level)]*max(.08, 1.-i*.23)
        colour = (.09, .076, .057) if level != 'spent' else (.049, .038, .03)
        def bend(point):
            x, _, z = point.T
            w = np.clip(z-1.88, 0., 1.)*amount
            point[:, 2] -= w*(.55+.24*x+.09*np.sin(x*3+i))
            point[:, 1] += w*(.24-.23*x)
            point[:, 0] -= .22*w
        for side in (-1., 1.):
            x = side*1.11
            upright = box((x-.018, y-.02, 1.78), (x+.018, y+.02, 2.59), colour)
            bend(upright[0])
            yield upright
        for left in np.linspace(-1.13, 1.13, 9)[:-1]:
            rail = box((left, y-.02, 2.52), (left+2.26/8, y+.02, 2.56), colour)
            x = rail[0][:, 0]
            rail[0][:, 2] += .27*(1-(x/1.13)**2)
            bend(rail[0])
            yield rail


def assemble(mesh):
    p, f, _ = mesh
    masks = partition(p, f)
    shards, teeth = window(mesh, masks['pane'])
    frame = [subset(mesh, masks['body']),
             box((1., -2.84, 1.36), (1.074, -2.68, 2.19), (.05, .046, .028)),
             box((1., -1.20, 1.36), (1.074, -.96, 2.19), (.045, .04, .027))]
    panel = [subset(mesh, masks['door']),
             box((1., -2.68, 1.36), (1.091, -1.2, 2.19), (.045, .04, .027)), *teeth]
    groups = dict(body=frame, burnt=[hot(v) for v in frame], wheels=[subset(mesh, masks['wheels'])],
                  door=panel, mirror=[subset(mesh, masks['mirror'])])
    # The unbroken pane has one continuous gradient. Reveal reflective
    # fracture edges only when it separates.
    groups['pane'] = [(p, f, (.073+(p[:, 2:3]-2.19)*.028)*np.array([[.78, .93, 1.]]))
                      for p, f, _ in shards]
    groups['shards'] = shards
    skin = subset(mesh, masks['tilt'])
    for key in COVERS:
        groups[key] = [skin if key == 'tilt' else breach(skin, key), *stays(key)]
    return groups


def check_motion(run, rows):
    if (run['fps'] != FPS or run['frames'] != LAST or run['cues'] != CUE
            or set(run['xyz_wxyz']) != set(MOVING) or set(run['glass']) != set(MOVING[2:])):
        raise ValueError('Wrong damage tracks')
    for key, poses in run['xyz_wxyz'].items():
        meta = rows[key] if key in rows else run['glass'][key]
        track = np.array(poses, dtype=float)
        if (track.shape != (LAST, 7) or not np.isfinite(track).all()
                or not np.allclose(np.linalg.norm(track[:, 3:], axis=1), 1., rtol=0., atol=1e-5)):
            raise ValueError('Bad position or rotation '+key)
        start = CUE.get(key, CUE['glass'])
        if not np.allclose(track[:start+1], [*meta['bind_m'], 1., 0., 0., 0.], atol=1e-5, rtol=0.):
            raise ValueError('Moved before hit '+key)
        if (track[-1, 0] < 2. or track[-1, 2] > .29 or track[:, 2].min() < 0.
                or np.max(np.abs(track[-10:]-track[-1])) > .002):
            raise ValueError('Missing release or unsettled debris '+key)


def checked(folder):
    record = json.loads((HERE/'vale_break.json').read_bytes())
    if json.loads((folder/'contact.json').read_bytes()) != record or record['sites'] != sites():
        raise ValueError('Changed contact kit')
    for row in record['parts'].values():
        path = folder/(row['name']+'.fbx')
        if (json.loads(path.with_suffix('.json').read_bytes()) != row
                or sha256(path.read_bytes()).hexdigest() != row['sha256']):
            raise ValueError('Changed mesh '+row['name'])
    raw = (folder/'movement.json').read_bytes()
    if sha256(raw).hexdigest() != record['movement_sha256']:
        raise ValueError('Changed motion')
    motion = json.loads(raw)
    check_motion(motion, record['parts'])
    return record, motion
