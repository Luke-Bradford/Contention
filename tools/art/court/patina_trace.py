"""The private GPU probe consumes the exact C++ fixture order, including both signs."""
from math import isfinite


def samples(text):
    lines = text.splitlines()
    if len(lines)!=80:
        raise ValueError('Incomplete tank sample')
    for index, line in enumerate(lines):
        unit, part, state, *values = line.split()
        part, state, data = int(part), int(state), list(map(float, values))
        expected = (('adc_mbt_', 'edp_mbt_')[index//40], (0,1,1,2)[index//10%4], index%5)
        if ((unit, part, state)!=expected or len(data)!=32 or not all(map(isfinite, data))
                or any(data[8:]) or max(map(abs, data[:3]))>=2000
                or data[3]!=(4 if part==2 else 10)*(1 if index%10<5 else -1)
                or abs(sum(n*n for n in data[4:7])-1.)>1.e-4
                or abs(data[7]-(10 if part==2 else 0))>3.142):
            raise ValueError(line)
        yield unit, part, state, data


def pivots(text):
    expected = {side+'_mbt_Turret'+suffix for side in ('adc','edp') for suffix in ('','_Damaged')}
    lines = text.splitlines()
    points = {k: (float(x), float(z)) for k, x, z in (line.split() for line in lines)}
    if (len(lines)!=len(expected) or set(points)!=expected
            or any(not abs(v)<1000 for pair in points.values() for v in pair)):
        raise ValueError('Bad pivot table')
    return points
