"""#1081 shot-local reference. Metres, +X along the horizontal bearing, Z up."""
from math import cos, isfinite, radians, sin, sqrt

# Per-instance floats. Heights are the 3x3 ground grid, rows from -Y to +Y.
COMMON = ('Life', 'Amount', 'FlipY', 'Shear', 'DriftX', 'DriftY',
          'PigmentR', 'PigmentG', 'PigmentB', 'SunX', 'SunY', 'Light')
HEIGHTS = ('Grade01', 'Grade23', 'Grade45', 'Grade67', 'Grade8')
GRADE_STEP = .02
PIGMENT = {
    'dry_grass': (.184, .146, .092, .88),
    'earth': (.164, .117, .079, 1.),
    'track': (.212, .168, .118, 1.),
    'wet_mud': (.092, .072, .057, .24),
    'hard': (.158, .148, .131, .32),
    'snow': (.38, .41, .43, .77),
    'water': (0., 0., 0., 0.),
}
GAS = (.242, .242, .237, 1.)
SPAN = {'Lift': (24., 24., 2.25), 'Jet': (12., 6., 6.)}
DURATION = {'Lift': 3.25, 'Jet': 1.575}
SAMPLES = tuple((x, y) for y in (-12., 0., 12.) for x in (-9., 3., 15.))


def frame(kind, age):
    if kind not in DURATION or not isfinite(age) or not 0 <= age <= DURATION[kind]:
        raise ValueError('Shot outside clip')
    q = age/DURATION[kind]
    return 63*(sqrt(q) if kind == 'Lift' else q)


def terrain(heights):
    """Pack adjacent heights in 20 bits to stay below the HitProxyVS TEXCOORD6 slot."""
    if len(heights) != 9 or not all(isfinite(h) and abs(h) <= 10.22 for h in heights):
        raise ValueError('Need nine relative ground heights within 10.22 m')
    q = [round(h/GRADE_STEP)+512 for h in heights]
    values = [a+1024*b for a, b in zip(q[:8:2], q[1:8:2])]
    values.append(q[8])
    return tuple(map(float, values)), (min(q)-512)*GRADE_STEP, (max(q)-512)*GRADE_STEP


def profile(values, slot):
    """32² terrain samples, X fastest. Slot is zero-based in the shared 256² R8 atlas."""
    if (type(slot) is not int or slot not in range(64) or len(values) != 1024
            or not all(isfinite(v) for v in values)):
        raise ValueError('Invalid shot profile')
    low, high = min(values), max(values)
    span = max(.01, high-low)
    tile = bytes(min(255, max(0, round((v-low)*255/span))) for v in values)
    return (float(low), float(low+span), slot), tile


def pose(kind, age, pigment, seed, heights=(), wind=(0., 0.), sun=(.6, .3), light=1., bed=None):
    """Return local centre, cube scale and custom data. Heights relative to ground under tip."""
    frame(kind, age)
    dust = kind == 'Lift'
    if (len(heights) != (9 if dust and bed is None else 0) or (bed is not None and not dust)
            or (dust and pigment not in PIGMENT) or len(wind) != 2 or len(sun) != 2
            or type(seed) is not int or not all(map(isfinite, (*heights, *wind, *sun, light)))
            or light < 0 or any(abs(a) > 1 for a in sun)):
        raise ValueError('Invalid shot parameters')
    w, d, z = SPAN[kind]
    if dust:
        r, g, b, amount = PIGMENT[pigment]
        if bed is None:
            heights, lo, hi = terrain(heights)
        else:
            lo, hi, slot = bed
            if (not all(map(isfinite, bed)) or not lo < hi or type(slot) is not int or slot not in range(64)):
                raise ValueError('Invalid profile header')
            heights = (lo, hi, 0., 0., -1.-slot)
        z += hi-lo
        # The lowest field sample is empty. Put grade between the next two samples.
        centre = (3., 0., lo+z*.5-.1875)
    else:
        r, g, b, amount = GAS
        centre = (4.5, 0., .75)
    drift = [max(-1., min(1., v*age*.31)) for v in wind]
    if not dust:
        # A smaller box leaves less room for crosswind.
        drift = [a*.46 for a in drift]
    data = (age/DURATION[kind], amount, float(seed & 1), ((seed >> 1) % 256)/127.5-1.,
            *drift, r, g, b, *sun, light, *heights)
    return centre, (w, d, z), data


# Run-13 turret-local trunnion and barrel lip in metres, +X forward, +Y right, Z up.
# The damaged shapes already bake in turret slew, hull roll and barrel droop.
LEVEL = ((1.46, 0., .4), (5.85, 0., .4))
DAMAGED = {
    'adc_mbt': ((1.463815, .343506, .309487), (5.770551, 1.064792, -.142036)),
    'edp_mbt': ((1.423900, -.320357, .338490), (5.611050, -1.588001, -.026139)),
}


def barrel(unit, damaged, pitch_deg):
    """Apply the material's gun pitch around UV1 before applying the turret transform."""
    if unit not in DAMAGED or type(damaged) is not bool or not isfinite(pitch_deg):
        raise ValueError('Unknown barrel or elevation')
    pivot, lip = DAMAGED[unit] if damaged else LEVEL
    p = radians(pitch_deg)
    x = lip[0]-pivot[0]
    z = lip[2]-pivot[2]
    return pivot, (pivot[0]+x*cos(p)-z*sin(p), lip[1], pivot[2]+x*sin(p)+z*cos(p))
