"""Import Codex's low rolling smoke-screen clip (#1249, Bank916Kit; tools/art/court/BANK.md) for the battle view's smoke screens.

Run headless under the editor lock (the kit defaults to the main checkout's Saved/Court/Bank916Kit):
  set CONTENTION_SCREEN_BANK=D:/Repos/Contention/Saved/Court/Bank916Kit   (optional)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/setup_screen_bank.py"

Writes three textures (Content/ lives in Perforce, never git); a re-run re-imports exactly these in place (never a delete: an
asset delete is a force delete that would clear anything holding them):
  /Game/FxScreen/Textures/T_FxScreen_smoke       screen_smoke.png      Atlas      sRGB colour
  /Game/FxScreen/Textures/T_FxScreen_smoke_RLT   screen_smoke_rlt.png  SixWayRLT  linear right, left, top
  /Game/FxScreen/Textures/T_FxScreen_smoke_BBF   screen_smoke_bbf.png  SixWayBBF  linear bottom, back, front
each never streamed, LOD group Effects, default compression: the settings build_vfx.py gives the grey clip's own three sheets.
No material is built: the C++ sets the three on its own dynamic instance of the grey clip's material (M_FxFlip_building_smoke) for
smoke screens only, and falls back to the grey clip whole if any of them is missing. Nothing under /Game/Fx or /Game/Bench changes.
Every check (screen_bank.check_kit: the release pin, the three hashes, the layout) runs before the first import, and each sheet's
size is checked before it is saved (a refused sheet is never saved).
"""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import screen_bank  # noqa: E402  (this folder: pure rules and tests)

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION screen bank: {text}")


def main():
    kit = os.environ.get("CONTENTION_SCREEN_BANK") or str(screen_bank.main_checkout() / "Saved" / "Court" / screen_bank.KIT)
    sheets = screen_bank.check_kit(kit)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for path, asset, linear, digest in sheets:
        full = f"{screen_bank.FOLDER}/{asset}"
        task = unreal.AssetImportTask()
        task.filename = str(path)
        task.destination_path = screen_bank.FOLDER
        task.destination_name = asset
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
        tex = eal.load_asset(full)
        if not isinstance(tex, unreal.Texture2D):
            raise RuntimeError(f"{full}: the import of {path} left no texture")
        width, height = tex.blueprint_get_size_x(), tex.blueprint_get_size_y()
        if (width, height) != (screen_bank.SIZE, screen_bank.SIZE):
            raise RuntimeError(f"{full}: {width} x {height}, not {screen_bank.SIZE} x {screen_bank.SIZE}")
        tex.set_editor_property("srgb", not linear)
        # Never streamed (as the grey clip's sheets): a texture swap in one session must not draw from a low mip (#1249 A/B).
        tex.set_editor_property("never_stream", True)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
        eal.set_metadata_tag(tex, "ContentionSourceSha256", digest)
        tex.modify(True)
        if not eal.save_loaded_asset(tex, False):
            raise RuntimeError(f"{full}: save failed")
        log(f"{full} from {path} (sha256 {digest}), {width} x {height}, {'linear' if linear else 'sRGB'}")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION screen bank: FAILED: {e}")
        raise
