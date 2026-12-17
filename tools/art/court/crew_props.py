"""Static visual props for run 15-b support crews. Author in the source forms' +Y frame."""
from math import pi, sin
from mathutils import Matrix, Vector


def leg(g, top, foot, radius):
    a, b = Vector(top), Vector(foot)
    g.tube('Painted strut', [a, a.lerp(b, .55), b], [radius*1.24, radius, radius*.83], 'steel', sides=12)
    g.tube('Lock sleeve', [a.lerp(b, .45), a.lerp(b, .58)], [radius*1.34]*2, 'paint', detail=1)
    g.hard_box('Broad shoe', b, (.074, .093, .024), 'rubber', rounding=.18)
    g.hard_box('Foot flange', b+Vector((0, 0, .012)), (.058, .064, .014), 'steel', detail=0)


def bipod(g):
    # The deployed receiver replaces the magazine bag with an open tin and hanging belt.
    h = .315
    g.parts = [p for p in g.parts if not p.name.startswith(('Offset box-', 'Box magazine', 'Folded support'))]
    for s in (-1, 1):
        leg(g, (s*.022, .412, .006), (s*.198, .49, .012-h), .014)
    g.hard_box('Bipod yoke', (0, .412, .004), (.094, .069, .058), 'paint')
    g.hard_box('Painted tin', (-.33, .042, .102-h), (.20, .31, .204), 'paint')
    g.hard_box('Dark opening', (-.33, .042, .206-h), (.179, .288, .012), 'dark')
    g.hard_box('Inner belt folds', (-.334, .049, .214-h), (.122, .226, .016), 'web', detail=1)
    g.hard_box('Lid', (-.485, .042, .134-h), (.018, .31, .192), 'paint',
               rotation=Matrix.Rotation(-.64, 3, 'Y'))
    for side in (-1, 1):
        g.hard_box('End latch', (-.33, .042+side*.155, .139-h), (.061, .016, .062), 'steel', detail=1)
        for x in (-.376, -.284):
            g.hard_box('Pressed rib', (x, .042+side*.154, .085-h), (.016, .008, .109), 'paint', detail=0)
    path = []
    for i in range(17):
        t = i/16
        q = Vector((-.037-.29*t, .058+.01*sin(t*pi), .018-.07*t-.022*sin(pi*t)-.04*t**4))
        path.append(q)
        g.tube('Cartridge', [q+Vector((0, k, .004)) for k in (-.036, .015, .029)],
               [.008, .007, .004], 'thread', sides=7, detail=0)
    g.ribbon('Belt', path[::4], .048, 'web', detail=2, guide=(0, 1, 0))
    g.hard_box('Feed cover', (-.025, .057, .018), (.044, .084, .042), 'steel')
    return Vector((0, 0, h))


def machine_gun(fid, lod, deployed):
    import weapons
    from forms import Forms

    class Parts(Forms):
        def create(self, name, material, rig=None):
            return self

    # Get the named components before the original generator joins the mesh.
    old = weapons.Forms
    try:
        weapons.Forms = Parts
        g = weapons.handheld(fid, 'gunner', lod, None)
    finally:
        weapons.Forms = old
    grip = weapons.visual_grips(fid, 'gunner')[1]
    shift = bipod(g) if deployed else -grip
    muzzle = (0, .71 if fid == 'adc' else .75, .018)
    return g, shift, dict(muzzle=muzzle, grip=grip, stock=(0, -.345 if fid == 'adc' else -.39, -.015))


def optic(g, side):
    g.hard_box('Optical block', (side, .076, .023), (.116, .257, .145), 'paint', rounding=.21)
    g.hard_box('Optic foot', (side*.51, .07, -.011), (abs(side), .14, .056), 'steel')
    for z, r in ((.054, .044), (-.012, .023)):
        q = (side, .19, z)
        g.tube('Hood', [q, (side, .245, z)], [r*1.1, r], 'rubber', sides=18)
        g.tube('Lens', [(side, .244, z), (side, .247, z)], [r*.77]*2, 'glass', sides=16, detail=1)
    g.tube('Eyecup', [(side, -.04, .048), (side, -.126, .048)], [.026, .039], 'rubber', sides=18)
    for i in range(5):
        g.hard_box('Sight rib', (side-.057, -.008+i*.029, .036), (.009, .014, .084), 'polymer', detail=0)


def launcher(fid, lod, deployed):
    from forms import Forms
    import weapons
    g = Forms(lod)
    light = fid == 'adc'
    weapons.launcher(g, light, (0, 0, 0), (0, 1, 0))
    shift = Vector((0, 0, 0))
    if light or deployed:
        g.parts = [p for p in g.parts if not p.name.startswith(('Folded sight', 'Sight housing', 'Sealed transit'))]
        for s in (-1, 1):
            end = (.41 if light else .445)*s
            g.tube('Worn rim', [(0, end-.022, 0), (0, end+.022, 0)], [.057]*2, 'rubber', sides=24)
            g.tube('Recess', [(0, end-.023, 0), (0, end+.023, 0)], [.043]*2, 'dark', sides=24)
    if light:
        g.hard_box('Shoulder pad', (0, -.079, -.059), (.081, .192, .053), 'rubber')
        g.hard_box('Hand rest', (0, .16, -.083), (.045, .08, .13), 'polymer', rounding=.23)
        g.hard_box('Raised sight', (-.043, .05, .068), (.067, .14, .088), 'paint')
        g.tube('Scope', [(-.043, -.069, .082), (-.043, .151, .082)], [.027, .034], 'steel', sides=18)
        g.tube('Glass', [(-.043, .15, .082), (-.043, .153, .082)], [.024]*2, 'glass', detail=1)
        shift = Vector((0, .079, .0855))
    else:
        g.tube('Outer jacket', [(0, k, 0) for k in (-.398, -.31, .32, .398)],
               [.056, .076, .076, .056], 'paint', sides=24)
        for k in (-.32, -.276, .297, .333):
            g.tube('Jacket band', [(0, k, 0), (0, k+.015, 0)], [.078]*2, 'web', detail=1, sides=18)
        if deployed:
            h = .811
            shift.z = h
            optic(g, -.158)
            g.hard_box('Cradle', (0, 0, -.079), (.162, .328, .078), 'polymer')
            g.tube('Head', [(0, 0, -.21), (0, 0, -.11)], [.091, .071], 'paint', sides=20)
            for x, y in ((-.37, -.283), (.37, -.283), (0, .481)):
                leg(g, (.14*x, .14*y, -.165), (x, y, .012-h), .026)
                g.tube('Brace', [(0, 0, -.28), (.61*x, .61*y, -.515)], [.01]*2, 'steel', detail=1)
            g.tube('Tie block', [(0, 0, -.299), (0, 0, -.19)], [.042]*2, 'steel', detail=1)
        else:
            for x in (-.041, 0, .041):
                g.tube('Folded strut', [(x, -.34, -.086), (x, .34, -.086)], [.02]*2, 'steel')
            for y in (-.22, .22):
                g.hard_box('Sling tie', (0, y, -.087), (.139, .038, .049), 'web', detail=1)
            g.hard_box('Packed sight', (-.097, .066, -.006), (.089, .249, .138), 'canvas')
    return g, shift, dict(muzzle=(0, .433 if light else .468, 0))
