# Unit models: sources and licences (#360, ADR-0009)

The slice unit models are **made by script on the build machine and never committed**: only the scripts
below are in git. The generated files (`Saved/Units/*.fbx`, camo PNGs) and the Unreal assets
(`Content/Units/**`) live outside git (`Content/` is Perforce).

| Output | Made by | Inputs | Licence of inputs |
|---|---|---|---|
| `SK_Soldier_<faction>_<n>` (body, uniform, boots, helmet, vest, pouches, ID marks) | `tools/unreal/soldier_meshes.py` (Blender) reusing `tools/art/soldier/soldier.py` | MPFB 2 body (MakeHuman base mesh), MakeHuman system asset pack: `male_casualsuit05`, `shoes03`; helmet, vest, pouches, tape built from primitives in script | MakeHuman / MPFB assets: **CC0**. Script-built parts: self-made (project licence) |
| `SM_Rifle_<faction>` | same script (split out of the soldier) | primitives in `soldier.py` | self-made |
| Soldier camouflage textures | `tools/art/camo.py` | procedural (seeded noise) | self-made |
| `SM_<unit>_Hull`, `SM_<unit>_Turret` (MBT, IFV, APC 8x8, LTV per faction) | `tools/unreal/vehicle_meshes.py` (Blender) | primitives only; fictional shapes (ADR-0008, no real vehicle copied) | self-made |
| `T_VehicleCamo_edp` | `tools/unreal/vehicle_camo.py` → `tools/art/camo.py` | procedural | self-made |
| `M_Vehicle`, `MI_Vehicle_<faction>`, `T_<id>_Color`/`_NormalDX` (#379: grime, dust, chipped paint, burnt wrecks, metal relief) | `tools/unreal/setup_units.py` | ambientCG `Concrete034`, `MetalPlates013`, `Metal064`, `Ground054`, `Metal027` from `CONTENTION_CC0` (fetched by `tools/assets/fetch_cc0.py`, provenance in its `manifest.json`) | **CC0 1.0** |
| `M_Unit`, `MI_*` | `tools/unreal/setup_units.py` (Unreal Python) | engine material expressions, engine `WhiteSquareTexture` | engine content |
| `Anims_<faction>_<n>/A_Idle`, `A_Death0..4` | `setup_units.py` (IK retarget batch) | the template mannequin animations already in the project's `Content/` (`MF_Rifle_Idle_ADS`, `MM_Death_*`) | Epic Games content, licensed for use in Unreal Engine projects; retargeted copies stay in `Content/` (Perforce), never in git |
| `SourceAnims/SRC_*` and their retargeted `A_Walk`, `A_Run`, `A_Fire`, `A_Hit`, `A_Kneel*`, `A_Prone*`, `A_Crawl` (#378) | `tools/unreal/soldier_anims.py` (Unreal Python: poses built by script with two-bone IK), then `setup_units.py` | the same template animations (`MF_Rifle_Idle_ADS`, `MF_Rifle_Walk_Fwd`, `MF_Rifle_Jog_Fwd`, `MM_Rifle_Fire`, `MM_HitReact_Front_Lgt_01`); the kneeling, prone and crawl poses are self-made on top of the idle | Epic Games content as above, plus self-made pose edits; nothing downloaded; stays in `Content/`, never in git |
| `SRC_CrouchWalk`, `SRC_Dive`, `SRC_TurnLeft`, `SRC_TurnRight` and their `A_*` (#818) | `soldier_anims.py`, then `setup_units.py` | the same template set (`MF_Rifle_Walk_Fwd`, `MF_Rifle_Walk_Left`, `MF_Rifle_Walk_Right`, `MF_Rifle_Idle_ADS`); the crouch-walk and the drop are self-made pose edits on top of them | Epic Games content as above |
| Ragdoll deaths (#818) | `Source/Contention/Private/ContentionRagdoll.cpp` (code, no asset) | none | self-made |

### Motion-capture sources for infantry (#818)

The template rifle set above is Epic's own motion capture. Larger free captured sets were looked at on 2026-12-13;
none could be fetched without the PO (no purchase; Fab "Unreal Engine" listings install only through the Epic launcher,
which is not signed in on the build machine; Mixamo needs an Adobe sign-in). Nothing from them is in the project yet.

| Source | What it adds | Licence (as listed) | How to get it |
|---|---|---|---|
| Game Animation Sample (Epic, Fab `880e319a-a59e-4ed2-b268-b32dac7fa016`, UE 5.8 build) | hundreds of captured locomotion clips (walk, run, crouch, turns, starts and stops), motion matching | Fab Standard License, Personal and Professional tiers free; Epic content | Epic Games Launcher → Fab → "Game Animation Sample" → Create Project (5.8) into `D:\Contention\tools\assets\gasp`; the unreal lane migrates the clips it needs |
| MoCap Online Free Animation Pack (Fab `64c53af0-dcb7-4483-9d65-5cbc84bd9a93`) | idles, talking, basic movement and transitions (captured) | Fab Standard License, Professional tier free; tagged NoAI | Launcher → Fab → Add to Project |
| MC Sample Animation Pack (MoCap Central, Fab `fba58a40-dc18-475a-b726-b04345f39697`) | 126 captured clips (varied: falls, staggers, gestures) | Fab Standard License, Professional tier free; tagged NoAI | Launcher → Fab → Add to Project |
| Mixamo (Adobe) rifle and military clips | crouch-walk, prone, crawl, rifle-ready runs, hit reactions, deaths | royalty-free for commercial projects per Adobe's Mixamo FAQ (not re-read for #818: check at download) | an Adobe account sign-in at mixamo.com; download FBX "without skin" at 30 fps |

Rejected: Motifect Locomotion Motion Pack (FBX, free, but marked AI-generated, not captured); voxel vision "Free Crawl
Animation" (its Professional licence is paid).

No marketplace/Fab assets, Megascans, real trademarks or logos are used. Faction names and markings come
from `data/factions.json` (fictional, ADR-0008).

## Rebuild

```powershell
python tools/art/camo.py --out Saved/Units/camo
python tools/unreal/vehicle_camo.py --out Saved/Units/camo
blender -b -P tools/unreal/soldier_meshes.py -- --out Saved/Units --camo Saved/Units/camo
blender -b -P tools/unreal/vehicle_meshes.py -- --out Saved/Units
D:\UE\5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe <checkout>\Contention.uproject -run=pythonscript `
    -script="<checkout>\tools\unreal\soldier_anims.py" -unattended -nosplash
D:\UE\5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe <checkout>\Contention.uproject -run=pythonscript `
    -script="<checkout>\tools\unreal\setup_units.py" -unattended -nosplash
```

After changing a pose in `soldier_anims.py`, run it and then `setup_units.py` with `CONTENTION_UNITS_ONLY=anims`
(retargets the animations onto the existing soldier meshes; no FBX files needed).

The game falls back to the template mannequins and box placeholders for any faction or vehicle whose
assets are missing, so a checkout without them still runs.
