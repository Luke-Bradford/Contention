"""Build additional Eject assets inside a disposable project. Reuse the existing fields."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

import brew
import eject
import eject_import
from muzzle_import import make
from ruin_fire_import import KIND, LIB, MEL, asset
from spill_import import atlas, RAW
import strata
from strata_shader import ATLAS_NAME, debris, plume

ROOT = "/Game/Bench/Court/Strata"
PROBE = ROOT + "Probe"


def verify_inputs(root):
    record = json.loads(Path(__file__).with_name("eject_release.json").read_bytes())
    folder = root.parent / "Eject904/Bake"
    for cue in eject.CUES:
        name = "SM_" + cue + ".fbx"
        path = folder / name
        if path.resolve(strict=True) != path or sha256(path.read_bytes()).hexdigest() != record["bake"][name]:
            raise ValueError(name)
    for name, expected in (("T_Folds", "8e0c115cb46fe92a4a355da1c35859afede3de616b66163fb4e59ed50ef0c6fb"),
                           ("T_Empty", "24a611b150c1703c5de4d8940f2847c5d1d5c4c4033caf0cbc11a34513163764")):
        path = root / "Blend" / (name + ".png")
        if path.resolve(strict=True) != path or sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(name)
    return folder


def build(root, *, reopen=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    folder = verify_inputs(root)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    eject_import.check(world, True)
    fields = {cue: (asset(eject_import.ROOT + "/V_" + cue),
                    asset(eject_import.ROOT + "/T_" + cue + "Bed")) for cue in eject.CUES}
    if not reopen:
        if LIB.does_directory_exist(ROOT) or LIB.does_directory_exist(PROBE):
            raise FileExistsError("Reopen or start from a fresh study")
        empty = atlas(root / "Blend", "T_Empty", root=ROOT)
        atlas(root / "Blend", "T_Folds", root=PROBE)
        for cue, (field, bed) in fields.items():
            make(cue, field, root=ROOT, slots={cue: strata.VOLUME}, shaders=plume(), fallout=bed,
                 surface=(ATLAS_NAME, empty))
            mat = eject_import.solid(cue, root=ROOT, slots=strata.CHIPS, move_code=debris(cue),
                                     textures=(("Bed", empty, KIND.SAMPLERTYPE_LINEAR_COLOR),))
            eject_import.import_chips(folder / ("SM_" + cue + ".fbx"), mat, root=ROOT,
                                      extensions=((100., 100., 1050.), (100., 100., 450.)))
    default, probe = asset(ROOT + "/T_Empty"), asset(PROBE + "/T_Folds")
    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    for tex in (default, probe):
        if ((tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != (strata.ATLAS, strata.ATLAS)
                or tex.get_editor_property("srgb") or not tex.get_editor_property("never_stream")
                or tex.get_editor_property("mip_gen_settings") != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS
                or tex.get_editor_property("compression_settings") != RAW):
            params = [tex.get_editor_property(k) for k in ("srgb", "never_stream", "mip_gen_settings", "compression_settings")]
            raise ValueError(f"{tex.get_name()} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()} {params}")
    for cue, (field, bed) in fields.items():
        dust = asset(ROOT + "/M_" + cue)
        chip = asset(ROOT + "/M_Chip_" + cue)
        mesh = asset(ROOT + "/SM_" + cue)
        if mesh.get_material(0) != chip or mesh.get_num_sections(0) != 1:
            raise ValueError("Fragment binding")
        for mat in (dust, chip):
            if not mat.get_editor_property("used_with_instanced_static_meshes"):
                raise ValueError("Instancing")
        if reopen:
            if (set(map(str, MEL.get_scalar_parameter_names(dust))) != set(strata.VOLUME)
                    or not {field, bed, default} <= set(MEL.get_material_used_textures(dust))
                    or default not in MEL.get_material_used_textures(chip)):
                raise ValueError("Incomplete ground graph")
    ue.log(f"STRATA materials ready reopen={reopen}")
    return probe
