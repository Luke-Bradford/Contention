"""Three private A/B materials, using the existing textures and slots."""

import unreal as ue

import brew
import brew_import
import coal_shader
import eject_import
import hull_fire
import hull_import
from muzzle_import import LIB, MEL, PROP, asset, make

ROOT = "/Game/Bench/Court/Embers"


def build(root, verify=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if not verify and LIB.does_directory_exist(ROOT):
        raise FileExistsError(f"{ROOT} exists. Verify or use a fresh private project per COAL.md")
    hull_import.run(root.parent / "Hull907", verify=True)
    brew_import.run(root.parent / "Brew907", verify=True)
    hot = asset(hull_import.ROOT + "/V_HullFire")
    column = asset(hull_import.COLUMN)
    burst = asset(brew_import.ROOT + "/V_Brew")
    dirt = asset(eject_import.ROOT + "/V_verge")
    bed = asset(eject_import.ROOT + "/T_vergeBed")
    try:
        _materials(hot, column, burst, dirt, bed, verify)
    except Exception as exc:
        if verify:
            raise
        raise RuntimeError(f"Partial build at {ROOT}. Close without saving and retry in a fresh "
                           "private project per COAL.md") from exc


def _materials(hot, column, burst, dirt, bed, verify):
    for name, slots, field, fallout, ignition in (
        (hull_fire.NAME, hull_fire.SLOTS, hot, column, None),
        (brew.NAME, brew.SLOTS, hot, column, burst),
        ("verge", eject_import.SLOTS, dirt, bed, None),
    ):
        if not verify:
            make(name, field, root=ROOT, slots=slots, shaders=coal_shader.SHADERS,
                 fallout=fallout, ignition=ignition)
        m = asset(ROOT + "/M_" + name)
        colour = MEL.get_material_property_input_node(m, PROP.MP_EMISSIVE_COLOR)
        alpha = MEL.get_material_property_input_node(m, PROP.MP_OPACITY)
        if (not isinstance(colour, ue.MaterialExpressionComponentMask)
                or not isinstance(alpha, ue.MaterialExpressionComponentMask)
                or not m.get_editor_property('used_with_instanced_static_meshes')
                or m.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT):
            raise ValueError(name)
        if verify:
            if set(map(str, MEL.get_scalar_parameter_names(m))) != set(slots[name]):
                raise ValueError("Changed instance parameters")
            used = MEL.get_material_used_textures(m)
            if not all(t in used for t in [field, fallout, ignition] if t is not None):
                raise ValueError("Missing volume")
        ue.log(f'COAL material {name} reloaded={verify}')
