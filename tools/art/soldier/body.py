"""Generate soldier base bodies with MPFB (MakeHuman for Blender; CC0 output) — ADR-0010 Track A.

Run inside Blender (MPFB 2.0.18+ installed as an extension):
    blender -b -P tools/art/soldier/body.py -- --out build/art/soldier --count 4 --seed 1 [--rig game_engine]
        [--skin D:/Contention/tools/mpfb/assets] [--preview]

For each body: a seeded variation of build, height, age and appearance within the range of serving soldiers,
a game-engine skeleton (or cmu_mb, which matches the CMU motion-capture skeleton), the CC0 skin if the
MakeHuman system asset pack is installed, then <out>/body_<seed>_<i>.fbx and, with --preview, a PNG.
Deterministic: the same seed gives the same bodies. No asset files go into git (ADR-0009).
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sys

import bpy

try:
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
except ImportError as e:  # pragma: no cover - depends on the Blender install
    raise SystemExit(f"MPFB extension not installed in this Blender: {e}")


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rig", default="game_engine", choices=("game_engine", "cmu_mb", "mixamo"))
    ap.add_argument("--female-share", type=float, default=0.15,
                    help="share of women among generated soldiers (modern armies: roughly 5-20%%)")
    ap.add_argument("--preview", action="store_true")
    return ap.parse_args(argv)


def soldier_macros(rng: random.Random, female: bool) -> dict:
    """Body parameters for a serving soldier: fit, 19-40 years old, a realistic spread of heights."""
    mix = [rng.random() ** 2 for _ in range(3)]  # skewed mixtures give a wide range of appearances
    total = sum(mix) or 1.0
    return {
        "gender": rng.uniform(0.0, 0.15) if female else rng.uniform(0.9, 1.0),
        "age": rng.uniform(0.47, 0.6),        # MakeHuman: 0.5 = 25 years
        "muscle": rng.uniform(0.55, 0.78),
        "weight": rng.uniform(0.42, 0.62),
        "proportions": rng.uniform(0.45, 0.7),
        "height": rng.uniform(0.35, 0.75),
        "cupsize": 0.5,
        "firmness": 0.5,
        "race": {"asian": mix[0] / total, "caucasian": mix[1] / total, "african": mix[2] / total},
    }


def mpfb_data() -> pathlib.Path:
    """MPFB's user data folder, where asset packs (skins, eyes, eyebrows) are installed."""
    from bl_ext.user_default.mpfb.services.locationservice import LocationService
    return pathlib.Path(LocationService.get_user_data())


def skin_for(macros: dict, female: bool) -> str:
    """Pick the CC0 skin matching the body's dominant ancestry, sex and age (0.5 = 25 years)."""
    race = max(macros["race"], key=macros["race"].get)
    age = "young" if macros["age"] < 0.56 else "middleage"
    return f"{age}_{race}_{'female' if female else 'male'}"


def dress_body(body, macros: dict, female: bool, rng: random.Random) -> dict:
    """Skin, eyes and eyebrows from the MakeHuman system asset pack (CC0), if installed. Returns what was used."""
    data = mpfb_data()
    used: dict = {}
    skin = data / "skins" / skin_for(macros, female) / f"{skin_for(macros, female)}.mhmat"
    if not skin.exists():
        print(f"[body] no skin pack at {skin.parent}; leaving the default material", flush=True)
        return used
    HumanService.set_character_skin(str(skin), body, skin_type="GAMEENGINE")
    used["skin"] = skin.stem
    eyes = data / "eyes" / "low-poly" / "low-poly.mhclo"
    if eyes.exists():
        HumanService.add_mhclo_asset(str(eyes), body, asset_type="Eyes", subdiv_levels=0, material_type="GAMEENGINE")
        used["eyes"] = "low-poly"
    brows = sorted((data / "eyebrows").glob("*/*.mhclo"))
    if brows:
        b = brows[rng.randrange(len(brows))]
        HumanService.add_mhclo_asset(str(b), body, asset_type="Eyebrows", subdiv_levels=0, material_type="GAMEENGINE")
        used["eyebrows"] = b.stem
    return used


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def preview(path: pathlib.Path) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in \
        bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 512, 768
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    cam.location = (0, -4.2, 1.0)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.lens = 50
    scene.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("w")
    world.color = (0.25, 0.27, 0.3)
    scene.world = world
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    a = args()
    out = pathlib.Path(a.out).resolve()  # Blender resolves relative render paths against the .blend, not cwd
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)
    records = []
    for i in range(a.count):
        clear_scene()
        female = rng.random() < a.female_share
        macros = soldier_macros(rng, female)
        body = HumanService.create_human(macro_detail_dict=macros, scale=0.1)
        HumanService.add_builtin_rig(body, a.rig)  # the armature joins the scene; exported with the body below
        used = dress_body(body, macros, female, rng)
        name = f"body_{a.seed}_{i}"
        bpy.ops.object.select_all(action="DESELECT")
        for o in bpy.context.scene.objects:  # body, rig, eyes and eyebrows
            if o.type in ("MESH", "ARMATURE"):
                o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=str(out / f"{name}.fbx"), use_selection=True,
                                 add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_UNITS")
        if a.preview:
            preview(out / f"{name}.png")
        records.append({"name": name, "female": female, "macros": macros, "rig": a.rig, "assets": used})
        print(f"[body] {name} female={female} height={macros['height']:.2f} muscle={macros['muscle']:.2f}", flush=True)
    (out / f"bodies_{a.seed}.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
