"""Validation for the Vale locomotion study. No firing, action or reaction clips."""
from hashlib import sha256
import json
import math
from pathlib import Path

MOVES = ('Walk', 'Run', 'CrouchWalk')
ROLES = ('rifle', 'gunner', 'leader', 'launcher')
FEET = ('ball_l', 'ball_r', 'foot_l', 'foot_r')
JOINTS = (*FEET, 'calf_l', 'calf_r', 'pelvis', 'head', 'hand_l', 'hand_r', 'root')


def clips():
    for side in ('adc', 'edp'):
        for index, role in enumerate(ROLES):
            for move in MOVES:
                yield f'Units/Soldiers/Anims_{side}_{index}/A_{move}', role, move


def originals():
    return json.loads(Path(__file__).with_name('vale_stride.json').read_bytes())


def check_files(content, pins):
    """Every target must be a physical, single-link file in this copy."""
    if set(pins) != {name for name, _, _ in clips()}:
        raise ValueError('Expected exactly three locomotion loops per skeleton')
    for name, digest in pins.items():
        file = content/(name+'.uasset')
        if file.resolve(strict=True) != file or not file.is_file() or file.stat().st_nlink != 1:
            raise ValueError('Linked or missing '+name)
        if sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError('Changed '+name)


def stage(project, script):
    root = Path(project).resolve(strict=True)
    court = root.parent
    if (court.name != 'Court' or court.parent.name != 'Saved' or
            root != Path(script).resolve(strict=True).parents[3] or
            (root/'Content').resolve(strict=True) != root/'Content' or
            (root/'Saved').resolve(strict=True) != root/'Saved'):
        raise ValueError('Expected a private staging copy under Saved/Court')
    return root


# All 46 samples are distinct, including the final sample.
# Three full strides in the jog. The other two loops have two.
FPS = 30
INTERVALS = 45
SECONDS = INTERVALS/FPS
CYCLES = {'Run': 3, 'Walk': 2, 'CrouchWalk': 2}
# Offset in quarter strides. Rifle and gunner lead on opposite feet.
START = dict(rifle=0, gunner=2, leader=1, launcher=3)
# Degrees around the skeleton's lateral axis. A turn of the entire
# upper body keeps the two hands, weapon grip and pack together.
PITCH = {'Run': (11, 14, 8, 12), 'Walk': (5, 7, 2, 6), 'CrouchWalk': (3, 5, 1, 4)}


def sample(role, move, key):
    """Two adjacent source poses and their mix. Output key 45 repeats key zero."""
    if role not in ROLES or move not in MOVES or type(key) is not int or not 0 <= key <= INTERVALS:
        raise ValueError('Invalid stride sample')
    count = INTERVALS + 1
    den = 4 * CYCLES[move]
    # Exact integer wrap is important at both the new and old seam.
    numerator = (key*den + START[role]*INTERVALS) * count
    index, sub = divmod(numerator, INTERVALS*den)
    return index % count, (index+1) % count, sub/(INTERVALS*den)


def cue_time(role, move, seconds):
    """Map an original UE timestamp to the new 1.5 s loop, wrapping backwards."""
    if role not in ROLES or move not in MOVES or not 0 <= seconds <= SECONDS:
        raise ValueError('Invalid marker')
    phase = START[role]/(4*CYCLES[move])
    return SECONDS*((seconds*FPS/(INTERVALS+1) - phase) % 1.0)


def check_joints(cm, expected=None):
    """Test the sampled joints both before save and after a fresh editor load."""
    if set(cm) != set(JOINTS):
        raise ValueError('Missing motion samples')
    for name, keys in cm.items():
        if len(keys) != INTERVALS + 1 or any(
                len(v) != 3 or not all(math.isfinite(x) for x in v) for v in keys):
            raise ValueError('Invalid motion samples for '+name)
        if math.dist(keys[0], keys[-1]) > .1:
            raise ValueError('Open loop for '+name)
        if name == 'root' and any(math.dist(v, (0, 0, 0)) > .01 for v in keys):
            raise ValueError('Root moved')
        if name in FEET and max(v[1] for v in keys) - min(v[1] for v in keys) < 35:
            raise ValueError('Lost stride '+name)
        if expected is not None:
            if len(expected[name]) != len(keys) or any(
                    not (math.dist(a, b) <= .1) for a, b in zip(keys, expected[name])):
                raise ValueError('Pose changed after load for '+name)
