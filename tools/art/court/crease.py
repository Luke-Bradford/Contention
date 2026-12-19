"""Map the existing split doors to their own bent exterior sheets, in local UE cm."""
from hashlib import sha256
import json
import math
import re

PIN = 'c974e16f6beec1cdd56bf8a1f95c6daf9bbdea2c38374c404b078f2959182c91'
MASK_PIN = 'c591240c8a688eef34d09dcf65f5c451217c4f8e67d0a1cdc17c1894d94f5134'
SIDES = ('adc', 'edp')
KEYS = ('neg_front', 'neg_rear', 'pos_front', 'pos_rear')
POSES = ('', 'burnt_', 'disabled_', 'turret_off_')
SIZE = (256, 128)


def bindings():
    for faction in SIDES:
        for key in KEYS:
            pattern = faction+'_'+key
            for pose in POSES:
                mesh = f'SM_{faction}_ltv_{pose}{key}_bent'
                yield mesh, 'char' if pose else faction, pattern


def records(raw):
    if sha256(raw).hexdigest() != PIN:
        raise ValueError('Expected Metal907/plates.json')
    panels = json.loads(raw)
    return {name: panels[name] for name, _, _ in bindings()}


def width(quad):
    a, b, c, d = quad
    return .5*(math.dist(a, b)+math.dist(c, d))


def paint_width(pattern):
    """Undeformed width in cm, matching CourtDoor::Paint::width for Mark0..3."""
    if pattern not in {s+'_'+k for s in SIDES for k in KEYS}:
        raise ValueError(pattern)
    return 160. if pattern.endswith('_front') else 138.


def check_destination(root, static):
    if (not re.fullmatch(r'/Game(?:/[A-Za-z0-9_]+)+', root)
            or root.casefold() == static.rstrip('/').casefold()):
        raise ValueError('Use a separate game folder for marked folds')


def checked(folder):
    raw = (folder/'crease.json').read_bytes()
    if sha256(raw).hexdigest() != MASK_PIN:
        raise ValueError('Changed crease pack')
    doc = json.loads(raw)
    masks = {'T_Fold_'+p+'.png' for _, _, p in bindings()}
    if doc['plates'] != PIN or set(doc['files']) != masks:
        raise ValueError('Wrong door kit')
    for name in sorted(masks):
        if sha256((folder/name).read_bytes()).hexdigest() != doc['files'][name]:
            raise ValueError(name)
    return sorted(masks)
