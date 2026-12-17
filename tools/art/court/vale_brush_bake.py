"""Bake a new clip on each staging skeleton. No existing movement slot changes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vale_brush as brush
import vale_stride as gait
from vale_stride_bake import prepare, sample_joints
from vale_hauler_rules import check_targets
from pose_edit import AL, Pose, set_keys
from pose_math import X, Y, Z, qaxis


def lean(seq, role, key):
    pose = Pose(seq, key)
    pitch, yaw, roll = brush.angles(role, key)
    # Lead with the shoulder and lower the barrel under the branches.
    # Carry the grips together and let the gaze return towards the path.
    pose.turn('spine_01', qaxis(X, pitch))
    pose.turn('spine_01', qaxis(Y, roll))
    pose.turn('spine_01', qaxis(Z, yaw))
    pose.turn('neck_01', qaxis(Z, -.78*yaw))
    pose.turn('neck_01', qaxis(Y, -.6*roll))
    pose.turn('neck_01', qaxis(X, -.55*pitch))
    return pose


def run():
    root = gait.stage(ue.Paths.project_dir(), __file__)
    mode = os.environ['CONTENTION_BRUSH']
    if mode not in ('bake', 'verify'):
        raise ValueError('Unknown brush job')
    dest = root/('Saved/brush-'+mode+'.json')
    if dest.exists():
        raise ValueError('Use a fresh stage')
    previous = json.loads((root/'Saved/brush-bake.json').read_bytes()) if mode == 'verify' else {}
    paths = brush.sources(root)
    roles = {name: role for name, role, move in gait.clips() if move == 'Walk'}
    jobs = {}
    library = ue.EditorAssetLibrary
    for name, target in paths.items():
        folder = (root/'Content'/target).parent
        source, _ = prepare(name)
        if mode == 'bake':
            check_targets(folder, [brush.NAME])
            if library.does_asset_exist('/Game/'+target):
                raise ValueError('Existing asset '+target)
        elif sha256((folder/(brush.NAME+'.uasset')).read_bytes()).hexdigest() != previous[target]['sha256']:
            raise ValueError('Changed clip '+target)
        jobs[target] = source, roles[name]

    report = {}
    for target, (source, role) in jobs.items():
        if mode == 'bake':
            copy = library.duplicate_asset(source.get_path_name().split('.')[0], '/Game/'+target)
            if not copy or copy.get_path_name().split('.')[0] != '/Game/'+target:
                raise ValueError('Wrong copy '+target)
            set_keys(copy, gait.INTERVALS+1, lambda key: lean(source, role, key), 'Brush crossing')
        seq, _ = prepare(target)
        if (seq.get_editor_property('skeleton') != source.get_editor_property('skeleton') or
                AL.get_animation_sync_markers(seq) or AL.get_animation_notify_events(seq)):
            raise ValueError('Wrong skeleton or stale cues '+target)
        walk = sample_joints(source)
        cm = sample_joints(seq)
        brush.check_motion(walk, cm, previous[target]['cm'] if mode == 'verify' else None)
        if mode == 'bake' and not library.save_loaded_asset(seq, False):
            raise RuntimeError('Save failed '+target)
        file = root/'Content'/(target+'.uasset')
        report[target] = dict(cm=cm, sha256=sha256(file.read_bytes()).hexdigest())

    brush.sources(root)
    with dest.open('x', encoding='utf8') as stream:
        json.dump(report, stream)
    ue.log('Vale brush '+mode+' complete')


if __name__ == '__main__':
    run()
