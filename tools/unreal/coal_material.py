"""Codex's Coal wreck smoke (#1186, tools/art/court/COAL.md) for the hull fire and brew-up builds: setup_hull_fire.py and
setup_brew.py import this, it runs nothing on import.

Coal is one shader change for both materials (coal_shader.SHADERS): the integrated unlit RGB is multiplied by
View.OneOverPreExposure once, so the smoke and the flame keep their colour under the game's exposure (the old shaders' smoke read
pale grey under the default exposure and the flame nearly vanished under lowsun). The textures, volumes, instance slots and blend
settings are the ones the builders already make; only the Custom node's code differs. The C++ passes Sky = 1 and no exposure
factor (ContentionHullFire.h), so the correction is applied once.

  use(builder, name)    point a private hull_import / brew_import instance at Coal: their run() hands the module global SHADERS to
                        make(), so this swaps that global on the instance (Codex's modules themselves are never changed)
  remake(...)           only the material again, over the folder's existing sheet and volume (the T_ and V_ stay, so M_Brew's
                        reference to V_HullFire is not nulled): delete M_<name>, then make() it with the builder's SHADERS
  check(material, name) the built material's Custom node carries exactly Coal's code (the restart run): logs its sha256
"""
import hashlib
import importlib.util
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
COURT = os.path.abspath(os.path.join(HERE, "..", "art", "court"))
GAIN = "View.OneOverPreExposure"   # coal_shader.GAIN without its '*': one pre-exposure correction per shader

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def shaders():
    """coal_shader.SHADERS from a private instance (its helpers brew, brew_shader, eject, hull_fire and hull_shader are imported by
    name from the court folder and only read). Each wreck shader must carry the pre-exposure correction exactly once."""
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location("contention_coal_shader", os.path.join(COURT, "coal_shader.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # string constants only
    code = module.SHADERS
    for name in ("HullFire", "Brew"):
        if name not in code or code[name].count(GAIN) != 1:
            raise RuntimeError(f"coal_shader.SHADERS['{name}'] is missing or does not apply {GAIN} exactly once: it changed")
    return code


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def use(builder, name):
    """The builder instance's SHADERS replaced by Coal's. Refuses a builder whose SHADERS has no entry for name (it changed how it
    picks its shader, so the swap could silently do nothing). Returns the code the material will carry."""
    old = getattr(builder, "SHADERS", None)
    if not isinstance(old, dict) or name not in old:
        raise RuntimeError(f"{builder.__name__} has no SHADERS['{name}']: Codex's builder changed")
    builder.SHADERS = shaders()
    return builder.SHADERS[name]


def custom_code(material):
    """The code of the Custom node feeding the material's emissive mask (muzzle_import.make's graph: Custom -> mask -> emissive)."""
    colour = mel.get_material_property_input_node(material, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    nodes = [n for n in (mel.get_inputs_for_material_expression(material, colour) if colour else [])
             if isinstance(n, unreal.MaterialExpressionCustom)]
    if len(nodes) != 1:
        raise RuntimeError(f"{material.get_path_name()}: no single Custom node behind the emissive colour")
    return str(nodes[0].get_editor_property("code"))


def check(material, name):
    """The built material carries Coal's shader for name; returns its sha256."""
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"M_{name} did not load as a Material ({type(material).__name__}): run the build first")
    want = shaders()[name]
    got = custom_code(material)
    if got != want:
        raise RuntimeError(f"{material.get_path_name()}: shader sha256 {sha(got)} is not coal_shader.SHADERS['{name}'] {sha(want)} "
                           "(built before #1186: rebuild the material)")
    return sha(want)


def referencers(path):
    """The packages that reference the asset at path (a package path such as /Game/Fx/HullFire/V_HullFire). A commandlet's asset
    registry may not have gathered /Game yet, and then the query answers nothing (setup_wake.py hit this), so /Game is scanned
    first (a no-op once gathered). Proven on V_HullFire, which M_Brew reads (#1186 PR)."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(["/Game"], False)
    registry.wait_for_completion()
    return sorted(str(p) for p in eal.find_package_referencers_for_asset(path, True))


def remake(builder, name, out, field, fallout, ignition=None):
    """M_<name> in out made again from the builder's SHADERS (use() first), reading the existing field and fallout volumes (and the
    brew-up's ignition volume). Nothing but the material is deleted; a referencer outside out stops it (the editor's delete is a
    force delete and would null it)."""
    path = f"{out}/M_{name}"
    for volume in (field, fallout, ignition):
        if volume is not None and not eal.does_asset_exist(volume):
            raise SystemExit(f"{volume} missing: run the full build (without the material-only switch) first")
    if eal.does_asset_exist(path):
        others = referencers(path)
        if others:
            raise RuntimeError(f"{path} is referenced by {others}: not deleted")
        if not eal.delete_asset(path) or eal.does_asset_exist(path):
            raise RuntimeError(f"{path} could not be deleted")
    extra = {} if ignition is None else {"ignition": builder.asset(ignition)}
    builder.make(name, builder.asset(field), root=out, slots=builder.SLOTS, shaders=builder.SHADERS,
                 fallout=builder.asset(fallout), **extra)
    if not eal.does_asset_exist(path):
        raise RuntimeError(f"{path} was not built")
