"""Optional empty-pack AT meshes, rebuilt by the original run 15-b authoring scripts."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

SOURCES = {
    'build': '229bc6bed9611781d842d52f2f31ed0d07d6c56fb7c77f34f376a50f4ddf3498',
    'context': 'bd8e9512b0c5cc9695e729eca063d6ce193e28a021f4d5ea48ca04d6ef7f3c29',
    'forms': '293c990b582566a6e2ed8714ccfd0e6d8fcf80632e49de143af573f931b827c5',
    'kit': '0439f146e39f5bb13ca4ade49b661c46dfc41de6e6f6f117df585b258a601a80',
    'weapons': '78f10cdc65dc952a4c33634b650e7a1cef2dc4cd49780f5ac4c56a4da7c6ffe1',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(root):
    for module, pin in SOURCES.items():
        if digest(root/'source'/f'{module}.py') != pin:
            raise ValueError(f'Expected original run 15-b {module}')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root/'source'))


def read_rig(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False)
    rig, = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    man, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if man.find_armature() != rig or not all(v.groups for v in man.data.vertices):
        raise ValueError(f'Unbound soldier {path}')
    return [(b.name, b.parent.name if b.parent else '', np.asarray(rig.matrix_world @ b.matrix_local))
            for b in rig.data.bones], [s.material.name for s in man.material_slots]


def rebuild(root, out):
    source(root)
    import build
    build.isolated_mpfb()
    import kit
    base = kit.build_kit

    def empty(fit, suit, faction, role, lod, material):
        if role != 'at':
            raise ValueError(role)
        # Same soldier, generated from the original AT seed and macro values.
        # The rifleman's equipment branch omits the launcher and cradle together.
        return base(fit, suit, faction, 'rifleman', lod, material)

    kit.build_kit = empty
    out.mkdir(parents=True, exist_ok=False)
    results = []
    with TemporaryDirectory(dir=out.parent) as tmp:
        build.ROOT = Path(tmp)
        build.WORK = build.ROOT/'work'
        build.WORK.mkdir()
        shutil.copytree(root/'textures', build.ROOT/'textures')
        for fid in ('adc', 'edp'):
            build.build(fid, 3)
            row = json.loads((build.WORK/f'{fid}_3.json').read_bytes())
            for lod in row['lods']:
                original = root/lod['fbx']
                variant = build.ROOT/lod['fbx']
                original_rig, slots = read_rig(original)
                rig, actual = read_rig(variant)
                if len(rig) != 53 or len(original_rig) != len(rig) or slots != actual:
                    raise ValueError(f'Skeleton or materials changed on {fid}')
                for (name, parent, t), (ref, old_parent, matrix) in zip(rig, original_rig):
                    if name != ref or parent != old_parent or not np.allclose(t, matrix, rtol=0, atol=1.e-5):
                        raise ValueError(f'Bind mismatch on {fid} {name}')
                dst = out/f"at_empty_{fid}_lod{lod['level']}.fbx"
                shutil.copyfile(variant, dst)
                results.append(dict(faction=fid, level=lod['level'], file=dst.name, sha256=digest(dst),
                                    original=original.name, original_sha256=digest(original), tris=lod['tris']))
    (out/'empty.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    rebuild(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
