"""Carry variations in soot load with the simulated velocity before projecting smoke."""
import numpy as np

from billow_gas import FPS, SCALE

# Cache frame time. This step advects a visual tracer only, never moves the
# simulated gas boundary or supplies motion to a game object.
STEP = SCALE/FPS


def trilinear(grid, points):
    """Sample within a padded grid, clipping excursions to its empty rim."""
    x, y, z = np.clip(points, 0., np.asarray(grid.shape, 'f')-1.001).T
    i, j, k = x.astype('i'), y.astype('i'), z.astype('i')
    u, v, w = (x-i).astype('f'), (y-j).astype('f'), (z-k).astype('f')

    def row(b, c):
        return (1-u)*grid[i, b, c]+u*grid[i+1, b, c]

    def slab(c):
        return (1-v)*row(j, c)+v*row(j+1, c)

    return (1-w)*slab(k)+w*slab(k+1)


def source(size):
    # Fixed fields in cache coordinates. Feed new tracer where the initial
    # jets meet. Stretch that tracer with the flow after the jets die down.
    rng = np.random.default_rng(916904)
    return [(pitch, gain, rng.standard_normal((size//pitch+3,)*3).astype('f'))
            for pitch, gain in ((15, .64), (7, .92), (3, .51))]


def roll(xyz, frame):
    """Extra mixing of soot within the solved gas as the impulse loses speed."""
    # Cross-axis shear. Each added component is independent of its own
    # axis, so it introduces no divergent source of gas. Units are cells.
    x, y, z = (xyz*.103).T
    t = STEP*frame
    strength = .95*min(1., frame/20.)
    u = np.sin(z-1.24*t)*np.cos(y+.67*t)
    v = np.cos(x-.82*t)*np.sin(z+1.05*t)
    w = np.cos(y-.94*t)*np.sin(x+.79*t)
    return strength*np.column_stack((u, v, w))


def carry(density, corner, velocity, inlet, prior, frame):
    """Backward trace through the new velocity grid in local voxel coordinates."""
    if (density.ndim != 3 or velocity.shape != (*density.shape, 3)
            or not np.isfinite(velocity).all() or not np.isfinite(density).all() or density.min() < 0.):
        raise ValueError('Check gas fields')
    active = np.nonzero(density > .0005)
    mass = density[active]
    if not mass.size:
        raise ValueError('Empty gas')
    xyz = np.column_stack(active).astype('f')+np.asarray(corner, dtype='f')
    fresh = sum(gain*trilinear(field, (xyz+1.)/pitch) for pitch, gain, field in inlet)
    if prior is None:
        load = fresh
    else:
        field, offset = prior
        point = xyz-STEP*velocity[active]-roll(xyz, frame)
        advected = trilinear(field, point-offset)
        # Stop feeding the foot of the cloud when the jet sources stop.
        feed = .025
        if frame <= 17:
            feed += .31*np.clip((20.-xyz[:, 2])/15., 0., 1.)
        load = (1.-feed)*advected+feed*fresh

    # Counter interpolation diffusion, then redistribute soot within the
    # actual smoke. Keep total mass and cap contrast to avoid isolated embers.
    load -= np.average(load, weights=mass)
    load /= max(.45, float(np.sqrt(np.average(load*load, weights=mass))))
    load = np.clip(load, -2.3, 2.3)
    state = np.zeros_like(density)
    state[active] = load
    weights = np.exp(1.15*load)
    out = density.copy()
    out[active] = mass*weights/np.average(weights, weights=mass)
    return out, (state, np.asarray(corner, dtype='f'))
