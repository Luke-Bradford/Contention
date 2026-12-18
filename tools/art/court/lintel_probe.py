"""Numeric readback regions on the actual wall plane. Units in centimetres."""
from hashlib import sha256
import json
from pathlib import Path
from math import cos, radians, sin, tan
from statistics import median


def camera(height, angle):
    pitch = radians({40: 42.17779, 150: 52.78174}[height])
    yaw = radians(angle-90)
    d = (100*height-200)/tan(pitch)
    eye = (200-d*cos(yaw), -d*sin(yaw), 100*height)
    return eye, pitch, yaw


def regions(height, angle, width, rows, openings, depth, interior=False):
    """Unproject visible masonry. Discard holes, protruding frames and silhouette edges."""
    (ex, ey, ez), pitch, yaw = camera(height, angle)
    focal = 960/tan(radians(25))
    zones = [[], [], []]
    for i, distance in enumerate(depth):
        if not 0 < distance < 30000:
            continue
        u = (i%width+.5-width/2)/focal
        v = (rows/2-(i//width+.5))/focal
        forward = cos(pitch)+v*sin(pitch)
        x = (ex+distance*(forward*cos(yaw)-u*sin(yaw)))/100
        y = ey+distance*(forward*sin(yaw)+u*cos(yaw))
        z = (ez+distance*(-sin(pitch)+v*cos(pitch)))/100
        surface = -47.<y<-32. if interior else -.6<y<2.9
        if not (.08<x<3.92 and surface and .45<z<3.5):
            continue
        hole = min(openings, key=lambda a: abs(x-a['xz_m'][0]))
        dx = abs(x-hole['xz_m'][0])
        rise = z-hole['lintel_m']
        if dx>hole['span_m'][0]/2+.20 and z<2.15:
            zones[0].append(i)
        if dx<.26*hole['span_m'][0]:
            if .12<rise<.58:
                zones[1].append(i)
            elif .73<rise<1.28:
                zones[2].append(i)
    return zones


def ratios(clean, sample, zones):
    return [median(sample[i]/clean[i] for i in zone if clean[i]>.012) for zone in zones]


def contrast(rows):
    """Old then new. Each set contains three coat levels followed by the collapsed finish."""
    _, mid, full, rubble, first, growing, peak, fallen = rows
    for sample in (first, growing, peak):
        if not .93<=sample[0]<=1.02:
            raise ValueError('Stained between openings before collapse')
    if not (peak[1]<growing[1]<first[1]<.86 and peak[2]<growing[2]<first[2]):
        raise ValueError('Deposit does not grow up the wall')
    if not (growing[1]<mid[1] and growing[2]<mid[2] and peak[2]<full[2]):
        raise ValueError('Weak deposit')
    if not (.5<fallen[0]<1. and fallen[0]>2*rubble[0] and fallen[1]<.16
            and fallen[1]<fallen[2]<.6*fallen[0]):
        raise ValueError('Lost contrast between cool masonry and the burnt lintel')


def indices(ruins, hearth):
    """Read both coordinate tables only from the released pair."""
    def pinned(path, expected):
        raw = path.read_bytes()
        if sha256(raw).hexdigest()!=expected:
            raise ValueError(path)
        return json.loads(raw)

    base = Path(__file__).resolve().parent
    old = json.loads((base/'ruin_fire_release.json').read_bytes())
    new = json.loads((base/'hearth_release.json').read_bytes())
    walls = pinned(ruins/'ruin_fire.json', old['index_sha256'])
    openings = pinned(hearth/'hearth.json', new['sha256']['hearth.json'])
    if openings['ruin_fire_sha256']!=old['index_sha256']:
        raise ValueError('Mismatched ruin and window masks')
    return walls, openings
