"""Seven dormant hedge sections for the two-metre battle scatter. No opaque core."""
from pathlib import Path
import sys

import numpy as np


def hedge(index):
    rng = np.random.default_rng(91600+index)
    rand = rng.uniform
    bark = np.array([.088, .061, .038])
    leaf = np.array([[.115, .095, .042], [.093, .092, .051], [.14, .096, .057], [.088, .082, .045],
                     [.162, .099, .048], [.156, .116, .064], [.046, .080, .035]][index])
    top = [1.68, 1.79, 1.57, 1.82, 1.71, 1.67, 1.75][index]
    verts, faces, colors = [], [], []

    def stem(a, b, width):
        # Triangular taper with three lit faces. The rising branches never
        # run along the X axis, so this basis remains defined.
        delta = b-a
        u = np.cross(delta, [1, 0, 0])
        u *= width/np.linalg.norm(u)
        v = np.cross(delta, u)/np.linalg.norm(delta)
        i = len(verts)
        verts.extend([a+u, a-.5*u+.866*v, a-.5*u-.866*v, b])
        colors.extend([bark*rand(.54, 1.22)]*3+[bark*1.3])
        faces.extend([(i, i+1, i+3), (i+1, i+2, i+3), (i+2, i, i+3)])

    def spray(a, b):
        # Folded sprays of retained leaves break the outline without an alpha texture.
        tone = leaf*rand(.6, 1.52)*np.clip(.52+.41*b[2], .58, 1.2)
        u = rng.normal(size=3)
        u *= rand(.043, .105)/np.linalg.norm(u)
        i = len(verts)
        verts.extend([a, .52*a+.48*b+u, b, .36*a+.64*b-u*.77+[0, 0, .035]])
        colors.extend([tone*.44, tone*.93, tone*1.24, tone])
        faces.extend([(i, i+1, i+2), (i, i+2, i+3)])

    for j in range(14):
        base = np.array([-1.+2*(j+rand(.1, .9))/14, rand(-.38, .38), -.045])
        bend = base+[rand(-.16, .16), rand(-.18, .18), rand(.36, .68)]
        stem(base, bend, rand(.026, .054))
        for _ in range(5):
            end = np.array([rand(-1.21, 1.21), rand(-.58, .58), top*rand(.52, 1.)])
            end[0] = .59*bend[0]+.41*end[0]
            stem(bend, end, .021)
            for t in (.3, .56, .78, 1.):
                a = bend+t*(end-bend)
                b = a+[rand(-.32, .32), rand(-.32, .32), rand(.10, .34)]
                stem(a, b, .010)
                for k in range(4):
                    root = a+(.18+.25*k)*(b-a)
                    tip = root+[rand(-.17, .17), rand(-.17, .17), rand(-.085, .21)]
                    if rng.random() < (.92 if index == 6 else .54 if index >= 4 else .74):
                        spray(root, tip)
                    else:
                        stem(root, tip, .006)
    # Straw and bramble at the foot. Keep slivers of daylight between trunks.
    for _ in range(190):
        a = np.array([rand(-1.08, 1.08), rand(-.63, .63), -.03])
        spray(a, a+[rand(-.22, .22), rand(-.17, .17), rand(.18, .64)])
    return np.asarray(verts), np.asarray(faces), np.asarray(colors)


def export(dest, builder=hedge, *, prefix='SM_hedge_', count=7):
    import bpy
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from combat_export import array_mesh
    from court_fbx import save_json, write_fbx
    from wreck_lod import load

    dest.mkdir(parents=True, exist_ok=False)
    records = []
    for index in range(count):
        name = prefix+str(index)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj = array_mesh(name, [builder(index)], 'Thorn')
        rec = write_fbx(obj, dest)
        load(dest/(name+'.fbx'), rec)
        records.append(rec)
    save_json(dest/'hedges.json', records)


if __name__ == '__main__':
    export(Path(sys.argv[sys.argv.index('--')+1]).resolve())
