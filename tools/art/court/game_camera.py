"""Flat-ground RTS framing from the same zoom bands as ContentionCameraPawn."""
import math
import re
from pathlib import Path

CONFIG=Path(__file__).resolve().parents[3]/'Config/DefaultGame.ini'
def config():
    section=CONFIG.read_text(encoding='utf-8-sig').split('[/Script/Contention.ContentionCameraSettings]')[1].split('\n[')[0]
    bands=[(float(h),-float(p)) for h,p in re.findall(r'HeightMetres=([.\d]+),PitchDegrees=(-[.\d]+)',section)]
    def number(key):
        return float(re.search('^'+key+r'=([.\d]+)',section,re.M)[1])
    return bands,number('StartHeightMetres'),number('FieldOfView')


def framing(height,bands,fov,width=1920):
    if not bands[0][0]<=height<=bands[-1][0]:raise ValueError(height)
    for (low,a),(high,b) in zip(bands,bands[1:]):
        if height<=high:
            t=math.log(height/low)/math.log(high/low)
            pitch=math.radians(a+(b-a)*t*t*(3-2*t))
            break
    d=height/math.sin(pitch)
    focal=.5/math.tan(math.radians(fov*.5))
    # Exact perspective projection of a standing reference at the focus.
    pixels=width*focal*1.8*math.cos(pitch)/(d-1.8*math.sin(pitch))
    return height/math.tan(pitch),36*focal,pixels
