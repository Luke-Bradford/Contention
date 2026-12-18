"""Full-weight Vale patches for a matched surface, lip and debris depth test."""
import json
from math import cos, sin
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from muzzle_check import read
from muzzle_grade import PATCHES, VALE
from rim_grade import falloff, pack
from vale_landform import sample


def encode(ground, big, with_rim=True):
    low, high = ground.min(), ground.max()
    span = high-low
    if ground.shape!=(69,69) or not np.isfinite(ground).all() or span>400.:
        raise ValueError('Unsupported terrain')
    centre = (low+high)*.5
    z, extent, tile = pack(ground, big)
    patch = np.zeros((80,80), dtype='u1')
    if span>0.:
        patch[:69,:69] = np.floor((ground-low)*255./span+.5)
    if with_rim:
        patch[69:].flat[:tile.size] = tile.ravel()
    patch[-1,-1] = 255
    return centre, span, z, extent, tile, patch


def stress(pixels,rims):
    # 5 rows of 6 impacts, 6.5 m apart. Include the adjacent cuts in each patch.
    coords = np.arange(-120,121)*.25
    x,y = coords[None,:],coords[:,None]
    grid = np.zeros((241,241))
    rows = []
    for i in range(30):
        cx,cy = (i%6-2.5)*6.5,(i//6-2)*6.5
        grid -= (100. if (i//2)%2 else 30.)*falloff(x-cx)*falloff(y-cy)
    for i in range(30):
        cx,cy = (i%6-2.5)*6.5,(i//6-2)*6.5
        a,b = int(cx*4)+120,int(cy*4)+120
        big = bool((i//2)%2)
        local = grid[b-34:b+35,a-34:a+35]
        centre,span,rz,extent,tile,patch = encode(local,big)
        slot = 512+i
        j,a = divmod(slot,32)
        pixels[80*j:80*j+80,80*a:80*a+80] = patch
        j,a = divmod(slot,64)
        rims[32*j:32*j+29,32*a:32*a+29] = tile
        yaw = i*1.93
        rim = [slot,400 if big else 180,0.,0.,cos(i),sin(i),(i//2)%2+(0 if i%2 else 2),extent,0.,1.]
        values = [0.,(i*.419)%1.,cos(yaw),sin(yaw),span,-centre,rz-centre,*rim]
        rows.append(dict(x=cx,y=cy,z=centre,yaw=yaw,data=values))
    return dict(terrain=grid.ravel().tolist(),hits=rows)


def check(grade, folder):
    grid = np.frombuffer(read(grade, VALE), '<f4').reshape(2049,2049,2)[::2,::2]
    pixels = np.zeros((5120,2560), 'u1')
    rims = np.zeros((1024,2048), 'u1')
    q = np.arange(-34,35)*.25
    x, y = q[None,:], q[:,None]
    rows = []
    for i, (px,py) in enumerate(PATCHES):
        cx, cy = px|1, py|1
        h = sample(grid,(cx+x)*.5,(cy-y)*.5)
        if h[:,:,1].min()<.9999:
            raise ValueError('Full grade required')
        z = (h[:,:,0]-h[34,34,0])*100.
        launch = (sample(grid,(cx+.09)*.5,(cy+.06)*.5)[0]-h[34,34,0])*100.
        yaw = .39+i*1.408
        for k in range(3):
            big = k!=0
            ground = z-(100. if big else 30.)*falloff(x)*falloff(y)
            if k==2:
                ground -= 100.*falloff(x-2.)*falloff(y)
            centre, span, rz, extent, tile, patch = encode(ground,big)
            slot = (0,31,32,63,64,2047)[i] if not big else 96+2*i+k
            j, a = divmod(slot,32)
            pixels[80*j:80*j+80,80*a:80*a+80] = patch
            j, a = divmod(slot,64)
            rims[32*j:32*j+29,32*a:32*a+29] = tile
            rim = [slot,400 if big else 180,9,-6,cos(yaw),sin(yaw),i%2,extent,0.,1.05 if i%2 else .95]
            values = [0.,(i*.471+.17)%1.,cos(yaw),sin(yaw),span,launch-centre,rz-centre,*rim]
            rows.append(dict(data=values,z=centre,ground=ground.ravel().tolist(),yaw=yaw))
    folder.mkdir(exist_ok=False)
    (folder/'stress.json').write_text(json.dumps(stress(pixels,rims)),encoding='utf8')
    Image.fromarray(pixels).save(folder/'T_LandingTest.png')
    Image.fromarray(rims).save(folder/'T_RimTest.png')
    (folder/'sites.json').write_text(json.dumps(rows),encoding='utf8')


if __name__=='__main__':
    check(Path(sys.argv[1]),Path(sys.argv[2]))
