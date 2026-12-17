"""Winter hedgerow for Vale. Seven single-sided, vertex-painted 2 m sections."""
from pathlib import Path
import sys

import numpy as np

# Common thorn, two copper-leaved sections and one evergreen. Linear reflectance.
COLOURS = ((.125, .116, .059), (.140, .122, .070), (.100, .103, .057),
           (.137, .112, .060), (.194, .116, .064), (.171, .112, .058), (.050, .092, .043))
HEIGHTS = (1.72, 1.52, 1.89, 1.60, 1.58, 1.81, 1.70)


def brushes():
    verts, faces, paint = [], [], []

    def shoot(a, b, width, tone):
        # A tapered triangular shoot. The three faces catch light from either
        # side of the row with a one-sided material.
        axis = b - a
        u = np.cross(axis, [1, 0, 0])
        u *= width / np.linalg.norm(u)
        v = np.cross(axis, u) / np.linalg.norm(axis)
        i = len(verts)
        verts.extend((a + u, a - .5*u + .866*v, a - .5*u - .866*v, b))
        paint.extend((tone*.73, tone*.9, tone, tone*1.27))
        faces.extend(((i, i+1, i+3), (i+1, i+2, i+3), (i+2, i, i+3)))

    def frond(a, delta, width, tone):
        # Fold along the vein. Wind the spray upwards for the RTS camera.
        across = np.cross([0, 0, 1], delta)
        across *= width / np.linalg.norm(across)
        i = len(verts)
        verts.extend((a, a + .62*delta - across, a + delta,
                      a + .38*delta + across*.83 + [0, 0, .04]))
        paint.extend((tone*.53, tone, tone*1.23, tone*.82))
        faces.extend(((i, i+1, i+2), (i, i+2, i+3)))

    return verts, faces, paint, shoot, frond


def hedge(index):
    rng = np.random.default_rng(916700 + index)
    rand = rng.uniform
    bark = np.array([.127, .095, .067])
    leaf = np.array(COLOURS[index])
    straw = np.array([.236, .183, .097])
    verts, faces, paint, shoot, frond = brushes()

    # A low saddle drifts along the row. No clearance or path is implied.
    dip = rand(-.82, .82)
    for j in range(9):
        x = -1 + 2*(j + rand(.15, .85))/9
        height = HEIGHTS[index] * rand(.82, 1.02) * (1 - .39*np.exp(-((x-dip)/.35)**2))
        base = np.array([x, rand(-.26, .26), -.05])
        joint = base + [rand(-.11, .11), rand(-.12, .12), rand(.36, .58)]
        shoot(base, joint, rand(.038, .067), bark*.69)
        for _ in range(4):
            tip = np.array([.94*x + rand(-.28, .28), rand(-.55, .55), height*rand(.79, 1.07)])
            shoot(joint, tip, .026, bark*rand(.76, 1.13))
            tint = leaf * rand(.68, 1.29)
            for t in (.28, .63, .98):
                root = joint + t*(tip-joint)
                end = root + [rand(-.23, .23), rand(-.27, .27), rand(.15, .34)]
                shoot(root, end, .014, bark)
                for pos in (.4, .72, 1.):
                    start = root + pos*(end-root)
                    delta = np.array([rand(-.23, .23), rand(-.23, .23), rand(-.11, .22)])
                    # Section 6 intentionally skips this draw. Preserve the seeded release.
                    if index != 6 and rng.random() < .23:
                        shoot(start, start+delta, .008, bark)
                    else:
                        frond(start, delta, rand(.055, .117), tint*rand(.72, 1.27))
    # Tangled straw at the foot, with scattered tall seed heads.
    for _ in range(35):
        tuft = np.array([rand(-1, 1), rand(-.67, .67), -.04])
        for _ in range(4):
            delta = np.array([rand(-.24, .24), rand(-.24, .24), rand(.15, .58)])
            frond(tuft, delta, rand(.023, .066), straw*rand(.54, 1.07))
    return np.asarray(verts), np.asarray(faces), np.asarray(paint)


def cut(index):
    """A scuffed two-metre patch for a cut cell. Local X follows the hedge."""
    rng = np.random.default_rng(916800 + index)
    rand = rng.uniform
    bark = np.array([.105, .082, .060])
    wood = np.array([.334, .225, .124])
    leaf = np.array(COLOURS[(0, 4, 6)[index]])
    verts, faces, paint, shoot, frond = brushes()

    # Exposed wood splits above the break. Some roots are sheared close to
    # the ground. Leave the centre low for the crossing.
    for x in (-.82, -.60, -.22, .14, .64, .82):
        base = np.array([x, rand(-.32, .32), -.065])
        end = np.array([x + rand(-.07, .07), base[1] + rand(-.08, .08),
                        rand(.09, .21) if abs(x) > .5 else .055])
        shoot(base, end, .073, bark)
        fork = base + .68*(end-base)
        for _ in range(3):
            shoot(fork, end + [rand(-.058, .058), rand(-.058, .058), rand(.015, .094)],
                  rand(.011, .022), wood*rand(.58, 1.17))

    # Fallen branches splay out on both sides with a few leaves attached.
    for j in range(7):
        x = rand(-.56, .56)
        a = np.array([x, rand(-.25, .25), .015])
        b = np.array([x + rand(-.25, .25), (-1)**j * rand(.53, .74), rand(.046, .12)])
        shoot(a, b, rand(.034, .05), bark)
        for pos in (.31, .57, .84):
            root = a + pos*(b-a)
            end = root + [rand(-.22, .22), rand(-.15, .15), rand(.02, .096)]
            shoot(root, end, .017, bark)
            for _ in range(2):
                delta = np.array([rand(-.126, .126), rand(-.116, .116), rand(-.04, .071)])
                frond(end, delta, .049, leaf*rand(.62, 1.15))
    for _ in range(53):
        a = np.array([rand(-.79, .79), rand(-.78, .78), .009])
        delta = np.array([rand(-.154, .154), rand(-.141, .141), rand(.014, .059)])
        frond(a, delta, rand(.021, .081), wood*.75 if rng.random() < .26 else leaf*.78)
    return np.asarray(verts), np.asarray(faces), np.asarray(paint)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from vale_briar import export
    dest = Path(sys.argv[sys.argv.index('--')+1]).resolve()
    export(dest, hedge)
    export(dest/'Cut', cut, prefix='SM_hedge_cut_', count=3)
