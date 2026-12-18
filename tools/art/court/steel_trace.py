"""Decode the optional C++ steel study before creating any UE actors."""
from math import dist, hypot

from steel_shader import SLOTS


def rows(trace):
    samples = []
    for i, line in enumerate(trace.splitlines()):
        v = list(map(float, line.split()))
        if (len(v)<24 or v[:3]!=[i//8, i//2%4, i%2] or v[3] not in (1,2) or v[4] not in (0,1)
                or not all(abs(x)<10000 for x in v) or abs(hypot(*v[14:17])-1.)>.00001):
            raise ValueError(f'Invalid steel sample {i}')
        if v[4] and (v[2] or not 1999.99<=dist(v[11:14],v[17:20])<=6000.01):
            raise ValueError('Unexpected long tracer')
        frames = []
        start = 20
        for phase in range(4):
            if start>=len(v) or v[start] not in range(12):
                raise ValueError('Bad streak count')
            n = int(v[start])
            if (phase==0 and n!=1) or (phase==3 and n):
                raise ValueError('Bad flash timing')
            start += 1
            frame = []
            for _ in range(n):
                data = v[start:start+15+len(SLOTS)]
                start += len(data)
                if (len(data)!=15+len(SLOTS) or not all(0<x<=12 for x in data[3:6])
                        or not all(0<=x<=30 for x in data[15:]) or data[-1]>1.):
                    raise ValueError('Bad streak')
                a, b, c = (data[k:k+3] for k in (6,9,12))
                cross = [a[j-2]*b[j-1]-a[j-1]*b[j-2] for j in range(3)]
                if any(abs(hypot(*axis)-1.)>.00001 for axis in (a,b,c)) or dist(cross,c)>.00001:
                    raise ValueError('Bad streak orientation')
                frame.append(data)
            frames.append(frame)
        if start!=len(v) or dist(frames[0][0][:3],v[11:14])>.001:
            raise ValueError('Displaced contact')
        samples.append((v[:20],frames))
    if len(samples)!=32:
        raise ValueError('Missing steel samples')
    return samples


def bore_rows(trace):
    aim = []
    for i, line in enumerate(trace.splitlines()):
        v = list(map(float,line.split()))
        if (len(v)!=6 or v[:3]!=[i//6,(-5,0,12)[i//2%3],(40,150)[i%2]]
                or not all(abs(x)<1000. for x in v)):
            raise ValueError('Unexpected pitch fixture')
        aim.append((int(v[0]), v[1], int(v[2]), v[3:]))
    if len(aim)!=24:
        raise ValueError('Missing pitch samples')
    return aim
