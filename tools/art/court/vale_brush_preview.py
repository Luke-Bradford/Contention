"""Temporary close comparison in a disposable private Court stage only.

This deliberately substitutes the shared crouch-walk slot in the *copy* for
one film. Never deliver these substitutions or use them for normal movement.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vale_brush as brush
import vale_stride as gait
from vale_stride_bake import blend_pose, prepare
from pose_edit import AL, Pose, set_keys


def preview():
    root = gait.stage(ue.Paths.project_dir(), __file__)
    if os.environ.get('CONTENTION_BRUSH') != 'preview':
        raise ValueError('Private preview only')
    verified = json.loads((root/'Saved/brush-verify.json').read_bytes())
    jobs = []
    for source, action in brush.sources(root).items():
        path = root/'Content'/(action+'.uasset')
        if sha256(path.read_bytes()).hexdigest() != verified[action]['sha256']:
            raise ValueError('Changed '+action)
        name = source.removesuffix('A_Walk')+'A_CrouchWalk'
        target, bones = prepare(name)
        clip, tracks = prepare(action)
        if (set(bones) != set(tracks) or
                clip.get_editor_property('skeleton') != target.get_editor_property('skeleton')):
            raise ValueError('Mismatched tracks '+name)
        jobs.append((clip, bones, target))
    for clip, bones, target in jobs:
        keys = [Pose(clip, k) for k in range(gait.INTERVALS+1)]

        def pose(key):
            i, j, t = brush.preview_sample(key)
            return blend_pose(keys[i], keys[j], bones, t)

        set_keys(target, brush.PREVIEW_INTERVALS+1, pose, 'Temporary crossing comparison')
        # UE counts intervals here. The inclusive endpoint supplies key 60 for 59 frames.
        if AL.get_num_frames(target) != brush.PREVIEW_INTERVALS:
            raise ValueError('Preview clock')
    brush.sources(root)
    for _, _, target in jobs:
        if not ue.EditorAssetLibrary.save_loaded_asset(target, False):
            raise RuntimeError('Failed to save preview')
    ue.log('Vale brush preview complete')


if __name__ == '__main__':
    preview()
