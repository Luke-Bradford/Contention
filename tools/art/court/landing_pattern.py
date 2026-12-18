"""Independent decoder for the positions measured in Unreal. UE centimetres."""
from math import floor, hypot, isfinite
from struct import pack, unpack


def landing(u, v, seed):
    if not (0.<=u<=1. and 0.<=v<=1. and 0.<=seed<1. and isfinite(seed)):
        raise ValueError('Out-of-range pivot or seed')
    x,y = (u-.5)*1600.,(v-.5)*1600.
    r = hypot(x,y)
    if not .01<r<=800.:
        raise ValueError('Bad reach')
    key = floor(u*8192.+.5) | (floor(v*8192.+.5)<<14)
    # The event double can round to exactly one when passed to the GPU.
    # Match fit()'s clamp to the preceding float before building the key.
    code = min(65535,floor(unpack('f',pack('f',seed))[0]*65536.))
    k = key ^ ((code*0x9e3779b9)&0xffffffff)
    k = ((k^(k>>16))*0x7feb352d)&0xffffffff
    k = ((k^(k>>15))*0x846ca68b)&0xffffffff
    k ^= k>>16
    reach = r+min(.17*r,800.-r)*((k&65535)/32767.5-1.)
    sweep = ((k>>16)/32767.5-1.)*.19
    a,b = x-y*sweep,y+x*sweep
    return a*reach/hypot(a,b),b*reach/hypot(a,b)
