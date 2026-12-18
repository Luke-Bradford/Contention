"""Validate the optional private C++ trace before any actor or batch is created."""
from clatter_shader import SLOTS


def rows(trace):
    samples = []
    for i, line in enumerate(trace.splitlines()):
        v = list(map(float, line.split()))
        if (len(v)!=42+len(SLOTS) or not all(abs(x)<10000. for x in v)
                or v[:3]!=[i//8, i//4%2, (0, 8, 18, 34)[i%4]]):
            raise ValueError(f'Unexpected panel trace row {i}')
        for start in (6,18,30):
            a, b, c = (v[k:k+3] for k in range(start,start+9,3))
            cross = [a[j-2]*b[j-1]-a[j-1]*b[j-2] for j in range(3)]
            if (any(abs(sum(x*x for x in axis)-1.)>1.e-5 for axis in (a,b,c))
                    or any(abs(x-y)>1.e-5 for x,y in zip(c,cross))):
                raise ValueError('Non-rigid panel basis')
        if (not all(.1<=x<=4. for x in v[39:42])
                or not all(0.<=x<=1. for x in v[42:45])
                or any(abs(x-y)>1.e-5 for x,y in zip(v[39:42],v[-3:]))):
            raise ValueError('Bad landing volume')
        samples.append(v)
    if len(samples)!=64:
        raise ValueError('Incomplete panel trace')
    return samples
