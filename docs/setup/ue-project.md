# Opening the Unreal project (#2)

The Unreal project lives at the repo root: `Contention.uproject`, `Source/`, `Config/`. `Content/` (maps,
assets) is **not** in git; it comes from Perforce (ADR-0006, ADR-0009). Until the first map is checked in,
the project opens the engine's `OpenWorld` template map.

## Toolchain (important)
UE 5.8 is tested with **MSVC 14.50** (VS 2026 18.0 LTSC toolset), not the newest one. MSVC 14.52 builds
the engine, but the editor then crashes at startup in the renderer (`Assertion failed: Offset ==
Field->Offset ... TMobileBasePassVSPolicyParamType::BASE Calculated Offset = 496, Real Offset = 495`).
Install the 14.50 toolset next to the newer one: in the Visual Studio Installer → Modify → Individual
components, tick **MSVC v14.50 (VS 2026 18.0 LTSC) x64/x86 build tools** and its **ATL** component.
UnrealBuildTool picks 14.50 by itself (it is listed in `Engine/Config/Windows/Windows_SDK.json` →
`PreferredVisualCppVersions`).

The engine on the home server also carries one local patch, needed only for 14.52 (harmless with 14.50):
`Engine/Source/ThirdParty/nvtesslib/inc/nvtess.h` includes `<unordered_map>` instead of the removed
`<hash_map>`.

## Build and open (home server, or the gaming PC once the engine is installed there)
1. From a terminal in the repo root run `pwsh tools/ue/editor.ps1`. It builds the `ContentionEditor`
   target (ends with `Result: Succeeded`) and opens the editor. Pass `-Engine <path>` if the engine is not
   at `D:\UE\5.8`.
2. The editor opens on the OpenWorld template map. `Contention.uproject` keeps `EngineAssociation` empty
   on purpose so it is identical on every machine: open it with the script, not by double-clicking. If a
   double-click makes Unreal rewrite that line, do not commit the change.
3. Check simcore runs inside Unreal: open the console (backtick key) and type `Contention.SimSelfTest`.
   The Output Log shows `SimSelfTest seed 1 squads 250 size 8 ticks 2400: soldiers 2000, final hash <h>`.
   `<h>` must match `simcli --seed 1 --squads 250 --size 8 --ticks 2400` and the movement hash in STATUS.md's
   determinism row (the one place reference hashes are kept; CI compares them across platforms).

## Headless check (what Claude runs)
`pwsh tools/ue/editor.ps1 -SelfTest`: builds, loads the map headless (`-game -nullrhi`), runs
`Contention.SimSelfTest`, prints its log line, and exits 1 if it did not run.
