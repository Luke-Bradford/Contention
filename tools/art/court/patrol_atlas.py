"""Isolate UV packing from Blender's embedded Python. Process geometry only."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np


def check(uv):
    """Catch collapsed faces and triangle centres covered by another face."""
    def cross(a,b):
        return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    a = uv[:,0]
    b,c = uv[:,1]-a,uv[:,2]-a
    det = cross(b,c)
    if np.any(abs(det)<1e-13) or not np.isfinite(uv).all() or uv.min()<0 or uv.max()>1:
        raise ValueError('Collapsed or invalid chart')
    bins = defaultdict(list)
    lo,hi = (uv.min(axis=1)*64).astype(int),(uv.max(axis=1)*64).astype(int)
    for i,((x0,y0),(x1,y1)) in enumerate(zip(lo,hi)):
        for x in range(x0,x1+1):
            for y in range(y0,y1+1):
                bins[x,y].append(i)
    overlaps = 0
    for centre in uv.mean(axis=1):
        ids = np.asarray(bins[tuple((centre*64).astype(int))])
        u = cross(centre-a[ids],c[ids])/det[ids]
        v = cross(b[ids],centre-a[ids])/det[ids]
        if np.count_nonzero((u>=0)&(v>=0)&(u+v<=1))!=1:
            overlaps += 1
    if overlaps:
        raise ValueError(f'{overlaps} ambiguous texel regions')


def unwrap(path):
    import xatlas
    with np.load(path) as data:
        xyz,faces = data['verts'],data['faces']
    atlas = xatlas.Atlas()
    atlas.add_mesh(xyz,faces)
    pack = xatlas.PackOptions()
    pack.resolution = 2048
    pack.padding = 6
    atlas.generate(pack_options=pack)
    source,index,uv = atlas[0]
    if not np.array_equal(source[index],faces):
        raise ValueError('Changed corner order')
    corners = uv[index]
    check(corners)
    np.save(path.with_suffix('.npy'),corners)


if __name__=='__main__':
    unwrap(Path(sys.argv[1]))
