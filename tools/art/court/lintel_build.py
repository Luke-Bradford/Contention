"""Seven material-only variants over the pinned private releases. Use a blank UE stage."""
import hearth_import as hearth
import ruin_fire_import as ruin

from ruin_fire_import import BASE, FAMILIES, LIB, MEL, asset

ROOT = '/Game/Bench/Court/Lintel'


def run(verify=False):
    old_wall, old_burnt = hearth.ROOT, ruin.OUT
    if (old_wall, old_burnt)!=('/Game/Bench/Court/Hearth', '/Game/Bench/Court/RuinFire'):
        raise ValueError('Use the original private packs')
    if not verify and LIB.does_directory_exist(ROOT):
        raise ValueError('Use a clean stage')
    field, streak = [asset(old_wall+'/'+n) for n in ('V_Hearth', 'T_Streak')]
    smoke = [asset(old_burnt+'/'+n) for n in ('T_Lintel', 'T_AshGrain')]
    pairs = [('M_HearthPane', old_wall, [field, streak], 'panel', '')]
    for family in FAMILIES:
        maps = [asset(f'{BASE}/Textures/T_Ruin_{family}_{kind}') for kind in ('basecolor', 'normal', 'orm')]
        pairs.append(('M_Streak_'+family, old_wall, [streak]+maps, 'wall', family))
        pairs.append(('M_BurntRuin_'+family, old_burnt, maps+smoke, 'burnt', family))
    if not verify:
        try:
            hearth.ROOT = ruin.OUT = ROOT
            for name, _, textures, mode, family in pairs:
                if mode=='burnt':
                    ruin.material(name, family, False, textures)
                else:
                    hearth.make(name, textures, mode)
        finally:
            hearth.ROOT, ruin.OUT = old_wall, old_burnt
        return
    for name, original, textures, _, _ in pairs:
        before, after = [asset(p+'/'+name) for p in (original, ROOT)]
        for prop in ('used_with_instanced_static_meshes', 'used_with_nanite', 'blend_mode',
                     'disable_depth_test', 'two_sided'):
            if before.get_editor_property(prop)!=after.get_editor_property(prop):
                raise ValueError((name, prop))
        controls = [set(map(str, MEL.get_scalar_parameter_names(m))) for m in (before, after)]
        if controls[0]!=controls[1] or not controls[0]:
            raise ValueError((name, controls))
        for m in (before, after):
            if set(MEL.get_material_used_textures(m))!=set(textures):
                raise ValueError((name, m.get_name()))
