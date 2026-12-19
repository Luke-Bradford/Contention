"""Playback of the one-shot layer on the existing Hull907 instance."""
from math import isfinite, log1p, tau
from pathlib import Path

import hull_fire

NAME = 'Brew'
SIDE = 64
FRAMES = 48
TILES = 16
DIMS = {NAME: (SIDE*4, SIDE*4, SIDE*3)}
SLOTS = {NAME: hull_fire.SLOTS[hull_fire.NAME]+('BurstFrame', 'BurstAngle', 'BurstScale')}
END = 2.25
PITCH = {18: 30.314102434898068, 40: 42.17779, 150: 52.78174}
FOLDER13 = "/Game/Units/Vehicles/Combat/Wreck13"


def event(seconds, phase, *, brewed):
    """Append these three controls to the wreck. Frame zero is valid. Scale zero disables."""
    if (not isfinite(seconds) or seconds < 0. or not 0. <= phase <= 1.
            or not isinstance(brewed, bool)):
        raise ValueError('Invalid ignition event')
    if not brewed or seconds >= END:
        return (0., 0., 0.)
    # Use the wreck's saved phase. Keep all draws in the original sim and
    # presentation streams untouched. Negative scale mirrors the vent pattern.
    speed = 5.+3.*((phase*17.) % 1.)
    frame = (FRAMES-1)*log1p(speed*(seconds/END))/log1p(speed)
    width = .81+.19*((phase*11.) % 1.)
    return (frame, phase*tau, -width if phase < .5 else width)


def private_stage(root, project):
    """Reject the game project and linked asset trees, even in an empty level."""
    root = Path(root).resolve(strict=True)
    stage = Path(project).resolve(strict=True)
    if (stage.parent != root or root.parent.name != "Court" or root.parent.parent.name != "Saved"
            or not (stage/"Reload.uproject").is_file() or (stage/"Contention.uproject").exists()):
        raise ValueError("Use a disposable Reload project below Saved/Court/<study>")
    content = stage/"Content"
    if not content.is_dir():
        raise ValueError("Missing stage content")
    pending = [content]
    while pending:
        folder = pending.pop()
        if folder.resolve(strict=True) != folder:
            raise ValueError(f"Linked content directory {folder}")
        for file in folder.iterdir():
            if file.is_dir():
                pending.append(file)
            elif file.is_symlink() or file.stat().st_nlink != 1:
                raise ValueError(f"Linked content file {file}")


def instance(values, seconds, phase, *, brewed):
    burst = event(seconds, phase, brewed=brewed)
    if len(values) != len(hull_fire.SLOTS[hull_fire.NAME]) or len(values)+len(burst) != len(SLOTS[NAME]):
        raise ValueError("Hull and ammunition instance layout mismatch")
    return tuple(values) + burst
