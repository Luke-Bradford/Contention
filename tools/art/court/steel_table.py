"""Compact position-only sections consumed by Steel::Mesh."""
from array import array
import struct
import sys


def pack(points, indices):
    if sys.byteorder!='little' or array('f').itemsize!=4 or array('I').itemsize!=4:
        raise ValueError('Expected little endian float32 and uint32')
    if (not 3<=len(points)<=2000000 or not 3<=len(indices)<=3000000 or len(indices)%3
            or min(indices)<0 or max(indices)>=len(points)):
        raise ValueError('Invalid tank geometry')
    if any(len(v)!=3 or not sum(x*x for x in v)<2000.**2 for v in points):
        raise ValueError('Invalid tank vertex')
    vertices = array('f',(a for p in points for a in p))
    return struct.pack('<II',len(points),len(indices))+vertices.tobytes()+array('I',indices).tobytes()
