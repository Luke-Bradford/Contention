"""Shared Brodek cameras in map metres. Battle uses a reversed Y axis for yaw."""
import json
from math import hypot,degrees,atan2
VIEWS={
    'atlas':((512,512,1420),(512,512,0),0),
    'village':((641,238,201),(505,509,7),44),
    'church':((557,414,81),(494,522,17),46),
    'south':((453,-18,109),(442,202,15),32),
    'north':((535,1031,111),(465,768,14),36),
    'woods':((109,351,134),(297,507,12),42),
    'pond':((971,565,99),(675,501,5),41),
    'valley':((129,221,104),(579,556,10),51),
    'street':((536,342,37),(504,554,21),59),
    'belfry':((430,472,24),(472,533,26.1),32),
    'pavement':((523,392,14.1),(516,473,16),37),
    'arrival':((521,288,13.47),(524,322,13.54),39),
    'chancel':((503,504,14.79),(478,533,20.79),31),
    'meadow':((658,243,45),(773,646,14),47)}

ORDER=('atlas','valley','village','north','south','woods','meadow','pond','church','street','belfry','pavement','arrival','chancel')

def match(key):
    if key=='atlas':
        # Battle renders a perspective view with the full boundary visible.
        return '512 512 1384 -90 -90 72'
    (x,y,z),(u,v,w),lens=VIEWS[key]
    pitch=degrees(atan2(w-z,hypot(u-x,v-y)))
    yaw=degrees(atan2(y-v,u-x))
    fov=2*degrees(atan2(18,lens))
    return f'{x} {y} {z} {pitch:.4f} {yaw:.4f} {fov:.4f}'

if __name__=='__main__':
    print(json.dumps([dict(name='whole' if k=='atlas' else k,pose=match(k)) for k in ORDER]))
