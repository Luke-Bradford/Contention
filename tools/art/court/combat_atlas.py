"""CPU orthographic volume renderer for Blender's baked gas grids. No GPU context."""
from pathlib import Path
import json
import struct
import sys
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_bake import ROOT, CUES

OUT = ROOT/'Import'/'Textures'
N = 256
Y, X = np.indices((N, N), np.float32)
# Framing in domain widths, extinction per domain width.
CAMERA = {
    'fireball': (.56, .46, 27),
    'dirt_column': (.73, .63, 32),
    'smoke_heavy': (.56, .64, 37),
    'smoke_light': (.53, .57, 12),
    'dust_burst': (.85, .54, 18),
    'fire_loop': (.58, .36, 15),
}


def png(path, pixels):
    def block(tag, data):
        raw = tag + data
        return struct.pack('>I', len(data))+raw+struct.pack('>I', zlib.crc32(raw))
    h, w, c = pixels.shape
    assert c == 4 and pixels.dtype == np.uint8
    buf = b''.join(b'\0' + row.tobytes() for row in pixels)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' +
        block(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
        block(b'IDAT', zlib.compress(buf, 4)) + block(b'IEND', b''))


def smooth(a, b, v):
    t = np.clip((v-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def bilinear(grid, x, y):
    h, w = grid.shape[:2]
    x = np.clip(x, 0, w-1.001)
    y = np.clip(y, 0, h-1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = x-i, y-j
    if grid.ndim == 3:
        u, v = u[..., None], v[..., None]
    return (1-v)*((1-u)*grid[j,i] + u*grid[j,i+1]) + v*((1-u)*grid[j+1,i] + u*grid[j+1,i+1])


def turbulence(phase, seed):
    # A continuously drifting detail field, shared by all six lighting channels.
    rng = np.random.default_rng(seed)
    field = np.zeros((N,N,3), np.float32)
    for n, amp in ((8,.63),(19,.36),(41,.20),(89,.105),(162,.05)):
        q = rng.normal(size=(n*3+4,n*3+4,3)).astype(np.float32)
        field += amp*bilinear(q, (X/N+1-.17*phase)*n, (Y/N+.12+phase)*n)
    return field.transpose(2,0,1)


def optical_depth(tau, axis, reverse=False):
    slab = np.flip(tau,axis) if reverse else tau
    d = np.cumsum(slab,axis=axis) - .5*slab
    return np.flip(d,axis) if reverse else d


def project(density, flame, extinction):
    # Grid axes x,y,z. Camera looks along +Y. Integrate single-scattered
    # radiance under six independent unit sources through the same volume.
    tau = density * extinction
    front = optical_depth(tau, 1)
    weight = tau*np.exp(-front)
    total = weight.sum(1)
    alpha = -np.expm1(-tau.sum(1))
    channels = [alpha]
    for axis, reverse in ((0,True),(0,False),(2,True),(2,False),(1,True),(1,False)):
        sun = optical_depth(tau, axis, reverse)
        channels.append((np.exp(-sun*1.55)*weight).sum(1)/np.maximum(.000001,total))
    if flame is not None:
        channels.append((np.power(flame,1.8)*np.exp(-front*.47)).sum(1))
    return np.stack(channels,-1).transpose(1,0,2)


def read_frame(path, res, k, fire):
    import openvdb
    # Restrict work to the active part of the domain, plus a vacant border.
    source = str(path/'data'/f'fluid_data_{k:04}.vdb')
    grid = openvdb.read(source, 'density')
    lo, hi = map(np.array,grid.evalActiveVoxelBoundingBox())
    if np.any(hi < lo):
        raise ValueError(f'No gas at frame {k}: {path}')
    lo -= 2
    shape = tuple(hi+3-lo)
    def dense(g):
        out = np.zeros(shape, dtype=np.float32)
        g.copyToArray(out, ijk=tuple(map(int,lo)))
        return out
    density = dense(grid)
    flame = dense(openvdb.read(source,'flame')) if fire else None
    return density, flame, lo


def spray(t, rgb, a):
    # Seeded streaks and tumbling clumps in screen space. The same particles
    # follow continuous arcs across the sequence, including behind the plume.
    rng = np.random.default_rng(741)
    u, v, w, c, delay = rng.random((5,470))
    age = (t-delay*.12)
    x = 128 + (u-.5)*(15+277*age)
    y = 244 - age*(168+694*v) + 815*age**2
    for i in np.flatnonzero((age>0)&(y<245)&(x>6)&(x<249)):
        px, py = int(x[i]), int(y[i])
        r = .36+1.23*w[i]**7
        dy = np.clip((168+694*v[i]-1630*age[i])/92, -4, 5)
        sy = slice(max(py-7,0),py+8)
        sx = slice(px-5,px+6)
        dx = X[sy,sx]-x[i]
        dz = Y[sy,sx]-y[i]
        d = np.hypot(dx+dz*(u[i]-.5)*.43,dz/(1+abs(dy)*.29))
        b = np.clip(r+.42-d,0,.98)*(.54+.46*c[i])
        colour = (.38+.53*c[i])*np.array([.38,.275,.19])
        rgb[sy,sx] = rgb[sy,sx]*(1-b[...,None])+colour*b[...,None]
        a[sy,sx] += (1-a[sy,sx])*b


def soil_fan(t, p, q, f):
    # Individual wakes break the outline while the bulk of the cloud rises.
    rng = np.random.default_rng(267)
    h = 247-Y + 4*q
    fan = np.zeros_like(h)
    for slope in (-.91,-.54,-.35,-.13,.08,.24,.49,.71):
        peak = rng.uniform(107,219)*(1-.48*abs(slope))
        tip = peak*max(0,1-(t*2.26-1)**2)
        dx = X-128-slope*h+4*p
        width = 2+9*np.clip((tip-h)/75,0,1)+6*t
        streak = np.exp(-np.square(dx/width))*smooth(-7,19,tip-h)
        fan = np.maximum(fan,streak)
    return np.clip(fan*(.77+.46*f)*smooth(0,8,h)*(1-smooth(.24,.79,t)),0,1)


def shade(name, k, res, directory):
    fire = name in ('fireball','fire_loop')
    loop = name == 'fire_loop'
    width, height, extinction = CAMERA[name]
    density, flame, lo = read_frame(directory, res, k, fire)
    t = (k-1)/63
    raw = project(density,flame,extinction/res)
    p, q, f = turbulence(t*(.78 if not loop else 1.22),CUES[name][1])
    # The impulse opens out from the ground. Fade the boundary inside each tile.
    scale = 1 if loop else .21+.79*smooth(-.04,.27 if fire else .41,t)
    wx = 128 + (X-128)/scale + 7.8*p
    wz = (246-Y)/scale + 7.8*q
    if name.startswith('smoke'):
        wx -= t*wz*.095
        wz -= 40*t*t
    if loop:
        # Split the flame tips into tongues but keep the fuel bed continuous.
        h = np.clip(wz/N,0,1)
        wx += (wx-128)*h*.87 + h*14*q
        wz += h*(27*f+12*p)
    sample = bilinear(raw,(.5+(wx-128)*width/N)*res-lo[0],wz*height/N*res-lo[2])
    edge = smooth(3,18,np.minimum.reduce((X,Y,N-1-X,N-1-Y)))
    age = 1 if loop else 1-smooth(.44 if fire else .54,1,t)
    a = np.clip(sample[...,0]*(1+.32*f),0,1)
    right, left, top, bottom, back, front = sample[...,1:7].transpose(2,0,1)
    if name.startswith('smoke'):
        light = np.clip(sample[...,1:7]*(1+.17*f[...,None]),0,1)
        rgb = np.array([.51,.49,.465] if name=='smoke_heavy' else [.75,.74,.72])
        colour = (.32+.71*top+.21*left+.11*front+.09*f)[...,None]*rgb
        layers = {'':colour, '_rlt':light[...,:3], '_bbf':light[...,3:]}
    elif fire:
        hot = sample[...,7]*np.exp(1.08*f)*(.115 if loop else .51)
        if loop:
            hot *= smooth(-1.02,.42,p+.67*f+.65-h)
        hot = np.maximum(hot-.027,0)
        rgb = np.stack([1-np.exp(-hot*2.8),1-np.exp(-hot*.49),1-np.exp(-hot*.09)],-1)
        ash = (.14 + .14*top + .05*f)[...,None]*np.array([1,.91,.82])
        a = np.maximum(a*(.09 if loop else .78), 1-np.exp(-hot*3.5))
        layers = {'':rgb if loop else np.maximum(rgb,ash)}
    else:
        dirt = name=='dirt_column'
        col = [.38,.281,.194] if dirt else [.83,.767,.668]
        rgb = (.41+.68*top+.23*left+.1*front+.21*f)[...,None]*np.array(col)
        if dirt:
            fan = soil_fan(t,p,q,f)
            rgb = rgb*(1-fan[...,None])+np.array([.22,.16,.118])*fan[...,None]
            a += (1-a)*fan
            spray(t,rgb,a)
            dy, dx = np.gradient(a)
            n = np.stack((-dx*5,dy*5,.42+front*.58),-1)
            n /= np.linalg.norm(n,axis=-1,keepdims=True)
            layers = {'':rgb, '_normal':.5+.5*n}
        else:
            layers = {'':rgb}
    return {s:np.dstack((np.clip(c,0,1), a*age*edge)).astype(np.float32) for s,c in layers.items()}


def loop_sample(i):
    # The tail reaches source frame 48. Frame zero continues on 49.
    if i<40:
        return [(49+i,1)]
    mix = smooth(40,64,i)
    return [(49+i,1-mix),(i-15,mix)]


def write_atlas(name, res):
    directory = ROOT/f'Gas{res}'/name
    textures = {}
    for i in range(64):
        keys = loop_sample(i) if name=='fire_loop' else [(i+1,1)]
        frames = [(shade(name,k,res,directory),w) for k,w in keys if w>0]
        for suffix in frames[0][0]:
            image = frames[0][0][suffix]
            if len(frames)>1:
                # Cross-fade in associated alpha to avoid a pulse on the seam.
                a = sum(w*frame[suffix][:,:,3:] for frame,w in frames)
                rgb = sum(w*frame[suffix][:,:,:3]*frame[suffix][:,:,3:] for frame,w in frames)
                image = np.dstack((rgb/np.maximum(a,1e-6),a))
            if suffix not in textures:
                textures[suffix] = np.zeros((N*8,N*8,4),np.uint8)
            y, x = divmod(i,8)
            textures[suffix][y*N:(y+1)*N,x*N:(x+1)*N] = np.rint(255*image).astype(np.uint8)
    OUT.mkdir(parents=True,exist_ok=True)
    for s, pixels in textures.items():
        png(OUT/(name+s+'.png'),pixels)
    record = dict(name=name, duration_s=CUES[name][0], loop=name=='fire_loop', frames=64,
        grid=[8,8], tile_px=N, pivot_uv=[.5,246/N], alpha='straight', order='row-major top left',
        colour='linear emissive' if name.startswith('fire') else 'sRGB',
        data_linear=[name+s+'.png' for s in textures if s], texture=name+'.png', resolution=res)
    (OUT/(name+'.json')).write_text(json.dumps(record,indent=2))
    print('Rendered',name,sorted(textures),flush=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    for cue in args[1:]:
        write_atlas(cue,int(args[0]))
