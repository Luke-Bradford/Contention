"""Coordinates in millimetres for the two role-zero cloth studies."""
import numpy as np

# The bands on the source shells form separate loose rings. The far mesh
# omits the band, but preserves the small ADC team mark.
OLD={"adc":(664,121,None),"edp":(687,112,None)}
BLUE=(1452,232,65)
MEASUREMENTS={"adc":(1710.,-.060,.018),"edp":(1638.,-.165,.012)}
FINGERS=("index","middle","ring","pinky")


def unit(v):
    return v/np.linalg.norm(v)


def frame(h,side):
    """Right and left share a mirrored chart. U points towards the index finger."""
    joints=np.array([h[key+"_01_"+side] for key in FINGERS])
    origin=np.array(h["hand_"+side])
    forward=unit(joints.mean(0)-origin)
    line=joints[0]-joints[-1]
    axis=unit(line-(line@forward)*forward)
    back=np.cross(axis,forward)*(1 if side=="l" else -1)
    return origin,np.array([axis,forward,back]).T


def chart(local):
    # Use the original dark swatch for a fallback. Keep the chart clear
    # of the adjacent trim cells after half precision and FBX V inversion.
    return (.625+local[0]/840.,.125+(local[1]-70.)/1200.)


def level(team,point):
    height,dy,dx=MEASUREMENTS[team]
    return point[2]-height-dy*(point[1]+50.)-dx*point[0]


def lift(h):
    return max(0.,min(1.,(10.-abs(h))/2.6))*2.65
