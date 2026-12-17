"""Unreal Python. Pose-only movement study in a physical copy of the soldier assets."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]/'tools/unreal'))

from pose_edit import AL, Pose, set_keys, tracks
from pose_math import qaxis, slerp
import vale_stride as gait


def blend_pose(a, b, names, t):
    result = Pose(None, 0, a.p.copy())

    def vector(x, y):
        return ue.Vector(*(v+(w-v)*t for v, w in ((x.x, y.x), (x.y, y.y), (x.z, y.z))))

    for bone in names:
        x, y = a.local(bone), b.local(bone)
        r, s = x.rotation, y.rotation
        out = ue.Transform()
        out.translation = vector(x.translation, y.translation)
        out.scale3d = vector(x.scale3d, y.scale3d)
        out.rotation = ue.Quat(*slerp((r.x, r.y, r.z, r.w), (s.x, s.y, s.z, s.w), t))
        result.set_local(bone, out)
    return result


def stride_pose(source, names, role, move, key):
    i, j, t = gait.sample(role, move, key)
    result = blend_pose(source[i], source[j], names, t)
    # Mannequin +Y is forward. Lean into the load, keeping the original
    # gaze and the two grips fixed relative to one another.
    angle = gait.PITCH[move][gait.ROLES.index(role)]
    result.turn('spine_01', qaxis((1, 0, 0), -angle))
    result.turn('neck_01', qaxis((1, 0, 0), angle))
    return result


def cue_sheet(seq, role, move):
    # Battle samples bone poses directly. Export the timings for Unreal
    # instead of leaving template effects on the old clock in the study.
    def cue(name, seconds):
        return [str(name), seconds, gait.cue_time(role, move, seconds)]

    markers = [cue(m.marker_name, m.time) for m in AL.get_animation_sync_markers(seq)]
    events = []
    for e in AL.get_animation_notify_events(seq):
        event = cue(e.notify_name, AL.get_anim_notify_event_trigger_time(e))
        duration = AL.get_anim_notify_event_duration(e)
        events.append([*event, duration, duration*gait.INTERVALS/(gait.INTERVALS+1)])
    return {'markers': markers, 'events': events}


def sample_joints(seq):
    poses = [Pose(seq, i) for i in range(gait.INTERVALS+1)]
    return {joint: [pose.pos(joint) for pose in poses] for joint in gait.JOINTS}


def prepare(name):
    seq = ue.load_asset('/Game/'+name)
    if (not seq or not isinstance(seq, ue.AnimSequence) or
            seq.get_path_name().split('.')[0] != '/Game/'+name or
            AL.get_num_frames(seq) != gait.INTERVALS or
            seq.get_play_length() != gait.SECONDS or seq.get_editor_property('enable_root_motion')):
        raise ValueError('Unexpected sequence '+name)
    names = tracks(seq)
    if not set((*gait.JOINTS, 'spine_01', 'neck_01')).issubset(names):
        raise ValueError('Missing bones on '+name+' '+str(names))
    return seq, names


def main():
    stage = gait.stage(ue.Paths.project_dir(), __file__)
    mode = os.environ['CONTENTION_STRIDE']
    if mode not in ('bake', 'verify'):
        raise ValueError(mode)
    source = stage/'Saved/stride-bake.json'
    dest = stage/('Saved/stride-'+mode+'.json')
    if dest.exists():
        raise ValueError('Use a fresh stage')
    original = gait.originals()
    recipe = json.loads(source.read_bytes()) if mode == 'verify' else {}
    gait.check_files(stage/'Content', recipe['hashes'] if mode == 'verify' else original)
    jobs = {name: prepare(name) for name in original}
    records = {}
    for name, role, move in gait.clips():
        seq, names = jobs[name]
        if mode == 'bake':
            records[name] = cue_sheet(seq, role, move)
            poses = [Pose(seq, i) for i in range(gait.INTERVALS+1)]
            for track in AL.get_animation_notify_track_names(seq):
                AL.remove_animation_notify_events_by_track(seq, track)
            AL.remove_all_animation_sync_markers(seq)
            set_keys(seq, len(poses), lambda i: stride_pose(poses, names, role, move, i), 'Vale stride')
        else:
            records[name] = {}
        if AL.get_animation_sync_markers(seq) or AL.get_animation_notify_events(seq):
            raise ValueError('Stale marker on '+name)
        joints = sample_joints(seq)
        records[name]['cm'] = joints
        reference = recipe['records'][name]['cm'] if mode == 'verify' else None
        gait.check_joints(joints, reference)
        ue.log('stride '+mode+' '+name)
    if mode == 'bake':
        gait.check_files(stage/'Content', original)
        for name, (seq, _) in jobs.items():
            if not ue.EditorAssetLibrary.save_loaded_asset(seq, False):
                raise RuntimeError(name)
    hashes = {name: sha256((stage/'Content'/(name+'.uasset')).read_bytes()).hexdigest() for name in jobs}
    with dest.open('x', encoding='utf8') as stream:
        json.dump(dict(records=records, hashes=hashes), stream)
    ue.log('stride '+mode+' done')


if __name__ == '__main__':
    main()
