"""Original 2 m Vale survey with optional street mesh lift, usable outside Blender."""
from functools import lru_cache

from vale_plan import checks, height


def ground(world, *, lift=.1):
    # Match the game's two original height triangles in each 2 m square.
    terrain=checks.terrain_lookup(world)
    def noise(x,y,period,seed):
        def val(i,j):
            v=((i*0x8da6b343)^(j*0xd8163841)^(seed*0xcb1ab31f))&0xffffffff
            v=((v^(v>>13))*0x5bd1e995)&0xffffffff
            return ((v^(v>>15))&0xffffff)/0xffffff
        u=x/period
        v=y/period
        a,b=int(u),int(v)
        t,s=u-a,v-b
        t,s=t*t*(3-2*t),s*s*(3-2*s)
        return ((1-t)*val(a,b)+t*val(a+1,b))*(1-s)+((1-t)*val(a,b+1)+t*val(a+1,b+1))*s
    @lru_cache(None)
    def corner(i,j):
        cells=[(i+u,j+v) for u in (-1,0) for v in (-1,0)]
        z=lift+sum(height(2*a+1,2*b+1) for a,b in cells)/4
        if any(terrain(c) in ('road','urban','water') for c in cells):return z
        return z+.34*noise(2*i,2*j,45,1)+.16*noise(2*i,2*j,13,2)
    def sample(x,y):
        i,j=int(x//2),int(y//2)
        a,b=x/2-i,y/2-j
        mid=corner(i+1,j) if a>b else corner(i,j+1)
        return corner(i,j)*(1-max(a,b))+mid*abs(a-b)+corner(i+1,j+1)*min(a,b)
    return sample
