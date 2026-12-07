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
1. Build the editor target from a terminal in the repo root:
   `D:\UE\5.8\Engine\Build\BatchFiles\Build.bat ContentionEditor Win64 Development -Project="D:\Repos\Contention\Contention.uproject" -WaitMutex`
   It should end with `Result: Succeeded`.
2. Double-click `Contention.uproject`. If Windows asks which engine to use, pick the source build at
   `D:\UE\5.8`. (`EngineAssociation` holds the home server's registration id; another machine
   re-associates once and Unreal may rewrite that line locally: do not commit that change.)
3. The editor opens on the OpenWorld template map.
4. Check simcore runs inside Unreal: open the console (backtick key) and type `Contention.SimSelfTest`.
   The Output Log shows `SimSelfTest seed 1 squads 250 size 8 ticks 2400: soldiers 2000, final hash
   6c22d025bcad9a2d`. That hash must match `simcli --seed 1 --squads 250 --size 8 --ticks 2400` and CI.

## Headless check (what Claude runs)
```
UnrealEditor-Cmd.exe D:\Repos\Contention\Contention.uproject /Engine/Maps/Templates/OpenWorld -game -nullrhi -unattended -nosplash -nosound -ExecCmds="Contention.SimSelfTest,quit" -log
```
