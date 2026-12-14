"""Generate packed linear material masks directly from window, gutter and road coordinates."""
import struct
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[3] / "Saved/Court/Proof"


def field(path, red, green, blue):
    pixels = np.stack(np.broadcast_arrays(blue,green,red),axis=2)
    h,w,_ = pixels.shape
    header = struct.pack("<BBB5x4xHHBB",0,0,2,w,h,24,32)
    path.write_bytes(header + np.rint(pixels.clip(0,1)*255).astype("u1").tobytes())


def noise(rng, nx, ny):
    grid = rng.random((ny+1,nx+1),dtype=np.float32)
    x = np.arange(2048)*nx/2048
    y = np.arange(1024)*ny/1024
    def smooth(t):
        f = t%1
        return np.float32(f*f*(3-2*f))
    i,j = x.astype(int),y.astype(int)
    rows = grid[:,i]*(1-smooth(x)) + grid[:,i+1]*smooth(x)
    return rows[j]*(1-smooth(y))[:,None]+rows[j+1]*smooth(y)[:,None]


def generate(folder):
    rng = np.random.default_rng(757)
    u = (np.arange(2048,dtype=np.float32)[None,:]+.5)/2048
    v = 1-(np.arange(1024,dtype=np.float32)[:,None]+.5)/1024
    x = np.where(u*36<22,u*36-11,u*36-29)
    z = v*18
    def fall(a):
        return np.exp(-a*a)
    fine = noise(rng,693,357)
    patch = noise(rng,54,41)*.57+noise(rng,126,96)*.43
    rain = .5*noise(rng,479,11)+.5*noise(rng,977,32)
    near = np.abs((x+1.5)%3-1.5)
    sill = (1.49-z)%3
    foot = fall((z-.66)*1.87)
    drain = fall((abs(x)-np.where(u*36<22,10.06,5.56))/.395)
    width = np.where((np.abs(x)>7.5)&(u*36<22),.94,.705)
    has_window = ((u*36<22)|((abs(x)<4.5)&(abs(x)>1.5))) & (z<11)
    leak = fall((near-width)/.139)*np.exp(-sill*1.57)*has_window
    stain = fall(near/.927)*np.exp(-sill*3.12)*has_window
    edge = np.maximum(0,(z-11.91)).clip(0,1)*(z<13)
    dirt = (.56*foot+.63*drain+.51*edge+.88*leak+.65*stain)
    dirt = dirt*(rain*.69+patch*.77+fine*.31) + (rain-.44)*.24+(patch-.46)*.21
    chalk = ((fine*.28+patch*.47+rain*.25-.56)*6).clip(0,1)*(.6*foot+drain*.5+leak*.79+.06)
    dx = (x-4.75)+.43*(z-10)+.66*(patch-.5)
    dust = fall(dx/4.13)*fall((z-10)/4.17)
    burn = (fall((dx-1.17)/2.04)+.47*fall((dx+1.46)/1.53))*fall((z-11.43)/3.75)
    ash = (dust*.85+burn*.96)*(.39+patch*.76+fine*.33+rain*.23)
    field(folder/"T_Runoff.tga",dirt,chalk,ash)
    # The pavement and road share a local 64 x 32 m sheet. The carriageway
    # runs from -19.35 to -10.68, with a crown at -15 m.
    y = v*32-32
    side = np.abs(y+15.03)
    wheel = fall((side-1.37)/.285)+fall((side-3.06)/.33)
    kerb = fall((side-4.3)/.61)
    low = noise(rng,21,15)*.44+patch*.46+fine*.1
    wet = ((low+.21*kerb+.055*wheel-.655)*9).clip(0,1)
    scuff = (.52*kerb+.21*wheel)*(.56+patch)+low*.33
    field(folder/"T_Gutter.tga",wet,scuff,low)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    generate(OUT)
