"""A shoulder-led pass through brush. Keep the full walk and both rifle grips."""
from hashlib import sha256
import json
import math

import vale_stride as gait

CUES = '18764053936d2c9efc156a74802ae43c1f4514eaa75761c64a506bb19e499edf'
NAME = 'A_PushThrough'


def sources(root):
    data = (root.parent/'ValeStride/cues.json').read_bytes()
    if sha256(data).hexdigest() != CUES:
        raise ValueError('Wrong stride release')
    pins = json.loads(data)['study']
    gait.check_files(root/'Content', pins)
    return {name: name.removesuffix('A_Walk')+NAME for name in pins if name.endswith('/A_Walk')}


def angles(role, key):
    """Degrees in mannequin space. Each passing step changes the shoulder load."""
    if role not in gait.ROLES or type(key) is not int or not 0 <= key <= gait.INTERVALS:
        raise ValueError('Invalid brush key')
    phase = math.tau*(gait.CYCLES['Walk']*key/gait.INTERVALS + gait.START[role]/4)
    load = math.sin(phase)
    lean = (19, 17, 20, 18)[gait.ROLES.index(role)]
    return -lean - 2*math.cos(phase*2), 24 + 4*load, 6 + 2*load


def check_motion(walk, brush, expected=None):
    gait.check_joints(walk)
    gait.check_joints(brush, expected)
    for key in range(gait.INTERVALS+1):
        for name in (*gait.FEET, 'calf_l', 'calf_r', 'pelvis'):
            if math.dist(walk[name][key], brush[name][key]) > .1:
                raise ValueError('Changed step on '+name)
        span = [math.dist(pose['hand_l'][key], pose['hand_r'][key]) for pose in (walk, brush)]
        if abs(span[0]-span[1]) > .1:
            raise ValueError('Lost rifle grip')
        if brush['head'][key][2] >= walk['head'][key][2]-1:
            raise ValueError('Missing duck')


# A private comparison only. The moving men in this trace exceed the
# crouch walk's cap, so the fallback player runs at 1.3x scrubbing speed.
PREVIEW_INTERVALS = 59


def preview_sample(key):
    if type(key) is not int or not 0 <= key <= PREVIEW_INTERVALS:
        raise ValueError('Invalid preview key')
    i, fraction = divmod(key*gait.INTERVALS, PREVIEW_INTERVALS)
    return i, min(i+1, gait.INTERVALS), fraction/PREVIEW_INTERVALS
