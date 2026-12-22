#include "ContentionVfxComponent.h"

#include "RHIStats.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionBore.h"
#include "ContentionBuildingMesh.h"
#include "ContentionBuildingModel.h"
#include "ContentionCameraPawn.h"
#include "ContentionCoords.h"
#include "ContentionEject.h"
#include "ContentionFactions.h"
#include "ContentionFog.h"
#include "ContentionGarrisonWindows.h"
#include "ContentionGroundDamage.h"
#include "ContentionHudSettings.h"
#include "ContentionMapMesh.h"
#include "ContentionMapView.h"
#include "ContentionHearth.h"
#include "ContentionBrew.h"
#include "ContentionHullFire.h"
#include "ContentionRoofColumn.h"
#include "ContentionRuinFire.h"
#include "ContentionSimSubsystem.h"
#include "ContentionSmoke.h"
#include "ContentionWeather.h"
#include "Components/LightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Containers/Ticker.h"
#include "DynamicRHI.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMemory.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "RenderTimer.h" // GGameThreadTime, GRenderThreadTime: "extern RENDERCORE_API uint32 ..." (RenderCore is a private dependency)
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/world.h"

#include <type_traits>

namespace
{
using namespace ContentionVfx;
using ContentionCoords::CmPerMetre;
using simcore::CombatEvent;
using simcore::CombatEventType;

const TCHAR* const PlanePath = TEXT("/Engine/BasicShapes/Plane.Plane"); // 100 x 100 cm, normal +Z
const TCHAR* const BoreCubePath = TEXT("/Engine/BasicShapes/Cube.Cube"); // 100 cm, centred on its origin (#1081, MUZZLE.md)
const TCHAR* const PuffPath = TEXT("/Game/Vfx/M_VfxPuff.M_VfxPuff");
const TCHAR* const GlowPath = TEXT("/Game/Vfx/MI_VfxGlow.MI_VfxGlow");
const TCHAR* const FlashPath = TEXT("/Game/Vfx/MI_VfxFlash.MI_VfxFlash");
const TCHAR* const StreakPath = TEXT("/Game/Vfx/MI_VfxStreak.MI_VfxStreak");
const TCHAR* const ScorchPath = TEXT("/Game/Vfx/M_VfxScorch.M_VfxScorch");
const TCHAR* const ShellImpactPath = TEXT("/Game/Fx/NS_FxShellImpact.NS_FxShellImpact"); // #904, build_vfx.py
// The dirt column (vfx.json column_m) the shell impact is built at: build_vfx.py sizes it for the 81 mm mortar (column_m 8).
constexpr float NiagaraBuiltColumnM = 8.f;
// #1116: the shell impact's emitters (tools/unreal/build_vfx.py build_system: Emitter("Column"), Emitter("Debris"), Emitter("Dust"))
// that a surface burst replaces; Flash, Fireball and Smoke stay.
const TCHAR* const EjectReplacedEmitters[] = {TEXT("Column"), TEXT("Debris"), TEXT("Dust")};
// Queued Niagara impacts at most (one per shell until its impact time): far above any barrage the sim can fire.
constexpr int32 MaxPendingFx = 512;

// Look tuning (not balance: nothing here is in vfx.json because it is about the renderer, not the design). The
// additive sprites' material divides by the eye adaptation (setup_vfx.py), so these are screen brightness: 1 is about
// white whatever the exposure. The lights are physical (candela), against the overcast map's 1 lux sun (#221).
constexpr float TracerGlow = 1.6f;
constexpr float FlashGlow = 1.4f;
// #1344: the muzzle afterglow's share of FlashGlow (0.3 before: gone against daylit ground at 40 m), and the hot core under a
// flipbook flash.
constexpr float MuzzleAfterglowGlow = 0.6f;
constexpr float FlashCoreGlow = 0.8f;
constexpr float FireballGlow = 1.2f;
constexpr float SparkGlow = 1.2f;
// A brewed-up vehicle's fire (#151): where on the vehicle it sits (cm above the ground), and its cosmetic seed's salt.
constexpr float BurningRoofCm = 200.f;
constexpr uint32 BurningSalt = 15485863u;
constexpr uint32 BrewUpFireballSalt = 0xB12E0Fu; // #907 step 5: the brew-up fireball's own stream, apart from the wreck's fire
constexpr float MuzzleLightCandela = 0.06f;
constexpr float BlastLightCandela = 2.f;
// #1345, BlastBurst: the flash, its afterglow and its light (seconds, candela at a 3 m flash; the overcast sun is 1 lux, #221), the
// jets' drag (1/s) and the share of the surface's colour the thrown soil has (subsoil is darker), and how long chunks lie.
constexpr uint32 BurstSalt = 0x1345B0u;
constexpr float BurstFlashS = 0.16f;
constexpr float BurstFireS = 0.4f;
constexpr float BurstLightS = 0.3f;
constexpr float BurstLightCandela = 35.f;
constexpr float BurstJetDrag = 3.5f;
constexpr float BurstSoilShade = 0.4f;
constexpr float BurstSmokeAlpha = 0.18f; // #1371: thin enough to count the men under it
constexpr float BurstChunkLieS = 5.f;
constexpr float BurstChunkMinPx = 2.f;
const FLinearColor BurstSubsoil(0.085f, 0.058f, 0.036f);
const FLinearColor BrickChunk(0.24f, 0.075f, 0.04f);
const FLinearColor TileChunk(0.3f, 0.06f, 0.03f);
constexpr int32 MuzzleLightPool = 16; // vfx.json budget.muzzle_lights caps the ones used
constexpr int32 BlastLightPool = 8;
constexpr int32 FireLightPool = 6; // #907: the burning wrecks nearest the camera's focus light the ground
constexpr float FireLightRadiusCm = 1800.f;
constexpr float FireLightCandela = 1.5f; // beside BlastLightCandela: this scale's exposure (a blast flash is about 2)
constexpr uint32 MuzzleSalt = 0x4D5A4Cu; // a muzzle's cosmetic stream, apart from its event's other effects
constexpr float PuffLift = 0.35f;    // puff centre above its point, x its size
constexpr float BurstGapS = 0.07f;   // 3.5: flashes of one Shot's visual rounds
constexpr float MuzzleUpCm[2] = {145.f, 210.f}; // soldier, vehicle (1: muzzle)
// #1081: a tank gun with no measured barrel (another model, the placeholder): its blast's lip this far along the line of fire from
// the hull's muzzle point, about where the run-13 MBTs' lips are (6.2 m ahead of the hull's origin).
constexpr float BoreFallbackLipCm = 600.f;
constexpr float AimUpCm[2] = {110.f, 120.f};    // soldier, vehicle (1: aim point)
// #819: a rocket's or missile's motor, a hot point riding the head of its streak (cm; never under MotorMinPx on screen).
constexpr float MotorCm = 70.f;
constexpr float MotorMinPx = 3.f;
const FLinearColor MotorColour(1.f, 0.72f, 0.4f);
// #819: lingering smoke puffs live at once (blast smoke that hangs, rocket and missile streaks). Past it no new ones are
// left; the live ones play out.
constexpr int32 LingerCap = 1200;
constexpr float LingerFadeInS = 0.25f;
const FLinearColor StreakSmoke(0.55f, 0.55f, 0.53f);
constexpr float VehicleHalfCm = 180.f;          // the placeholder hull's half width: the aim point is on its side
// Reading at RTS distance (#341): soldier-scale effects are drawn larger with camera distance (ContentionVfx::ReadScale,
// real size within the close band, up to vfx.json distance.max_scale), tracers leave a fading afterglow, muzzles a
// lingering haze. Sizes, weights and times are data (vfx.json readability, combat-vfx.md 7.5, #355); only the shading
// below stays in the renderer (7.5 "Not in data").
constexpr float TracerCoreWhite = 0.8f; // white added to the core (screen brightness), so it burns hot
constexpr float ImpactAlpha = 1.3f;     // > 1 thickens the sprite's soft edge (opacity is clamped at 1)
constexpr float ColumnAlpha = 1.4f;     // a blast's dirt column: dense enough to read as a solid plume
const FLinearColor WarmFlash(1.f, 0.55f, 0.22f);
const FLinearColor Fireball(1.f, 0.62f, 0.3f);
const FLinearColor SparkColour(1.f, 0.58f, 0.22f);
const FLinearColor MuzzleSmoke(0.42f, 0.42f, 0.40f);

bool IsVehicleUnit(const simcore::DataTables& Data, uint32 Type)
{
	return Type < Data.units.size() && Data.units[Type].unitClass != simcore::UnitClass::Infantry
		&& Data.units[Type].unitClass != simcore::UnitClass::Engineer;
}

FVector RandomUnit(FRandomStream& R)
{
	return R.GetUnitVector();
}

float Ease(float T) { return 1.f - FMath::Square(1.f - FMath::Clamp(T, 0.f, 1.f)); }

// For before/after screenshots in one run (camera framing is not repeatable between runs): 0 hides every effect
// (they keep playing unseen, so turning it back on shows the fight as it is).
#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithWorld VfxTestCommand(TEXT("Contention.VfxTest"),
	TEXT("Contention.VfxTest: look-dev only, one of each combat effect at the camera focus (no sim event behind it)."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		for (TObjectIterator<UContentionVfxComponent> It; It; ++It)
		{
			if (It->GetWorld() == World)
			{
				It->DebugBurst(World->GetTimeSeconds());
			}
		}
	}));
#endif

#if !UE_BUILD_SHIPPING
// #819: frame time over a window of the run, for measuring a barrage against a quiet spell in the same session (runs minutes
// apart on the shared server differ by 30 %). Wall clock, so it is only meaningful in a run without -UseFixedTimeStep.
struct FFrameWindow
{
	FString Label;
	double End = 0.0;
	double Last = 0.0;
	TArray<float> Ms;
	TArray<float> GpuMs; // #1081: the GPU's time of the latest frame it finished, each frame
	TArray<float> GameMs; // #1186: the game thread's busy time of the latest drawn frame (GGameThreadTime, stat unit's "Game")
	TArray<float> RenderMs; // #1251: the render thread's, the same way (GRenderThreadTime, stat unit's "Draw")
	TArray<float> Draws; // #1187: the RHI's draw calls and primitives of the latest frame the GPU finished (stat rhi's counts)
	TArray<float> Prims;
	// #1186: the process's physical memory in use at the window's first frame, and its peak over the window. Like every field here,
	// zero again when a window opens (the command assigns a fresh FFrameWindow()).
	uint64 FirstUsedBytes = 0;
	uint64 PeakUsedBytes = 0;
	int32 PeakParticles = 0;
	int32 PeakBore = 0; // #1081: tank gun blasts live at once
	int32 PeakEject = 0; // #1116: surface bursts drawn at once
	bool bActive = false;
};

// Mean, p95 and worst of a window's times (ms).
void FrameStats(TArray<float> Ms, float& OutMean, float& OutP95, float& OutWorst)
{
	Ms.Sort();
	double Sum = 0.0;
	for (const float M : Ms)
	{
		Sum += M;
	}
	const int32 N = Ms.Num();
	OutMean = N > 0 ? static_cast<float>(Sum / N) : 0.f;
	OutP95 = N > 0 ? Ms[FMath::Min(N - 1, FMath::FloorToInt(N * 0.95f))] : 0.f;
	OutWorst = N > 0 ? Ms.Last() : 0.f;
}
// #1251: the frame time the slowest 1 % of a window's frames take or exceed (its "1 % low" is 1000 / this): the 99th percentile.
float FrameP99(TArray<float> Ms)
{
	Ms.Sort();
	const int32 N = Ms.Num();
	return N > 0 ? Ms[FMath::Min(N - 1, FMath::FloorToInt(N * 0.99f))] : 0.f;
}
FFrameWindow GFrameWindow;

bool TickFrameWindow(float)
{
	FFrameWindow& W = GFrameWindow;
	const double Now = FPlatformTime::Seconds();
	if (W.Last > 0.0)
	{
		W.Ms.Add(static_cast<float>((Now - W.Last) * 1000.0));
	}
	W.Last = Now;
	W.GpuMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0))));
	W.GameMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(GGameThreadTime)));
	W.RenderMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(GRenderThreadTime)));
	W.Draws.Add(static_cast<float>(GNumDrawCallsRHI[0]));
	W.Prims.Add(static_cast<float>(GNumPrimitivesDrawnRHI[0]));
	const uint64 Used = FPlatformMemory::GetStats().UsedPhysical;
	W.FirstUsedBytes = W.FirstUsedBytes > 0 ? W.FirstUsedBytes : Used;
	W.PeakUsedBytes = FMath::Max(W.PeakUsedBytes, Used);
	for (TObjectIterator<UContentionVfxComponent> It; It; ++It)
	{
		W.PeakParticles = FMath::Max(W.PeakParticles, It->LiveParticles());
		W.PeakBore = FMath::Max(W.PeakBore, It->LiveBore());
		W.PeakEject = FMath::Max(W.PeakEject, It->LiveEject());
	}
	if (Now < W.End)
	{
		return true;
	}
	float Mean, P95, Worst, GpuMean, GpuP95, GpuWorst, GameMean, GameP95, GameWorst, DrawMean, DrawP95, DrawWorst, PrimMean, PrimP95,
		PrimWorst;
	FrameStats(W.Ms, Mean, P95, Worst);
	FrameStats(W.Draws, DrawMean, DrawP95, DrawWorst);
	FrameStats(W.Prims, PrimMean, PrimP95, PrimWorst);
	FrameStats(W.GpuMs, GpuMean, GpuP95, GpuWorst);
	FrameStats(W.GameMs, GameMean, GameP95, GameWorst);
	float RenderMean, RenderP95, RenderWorst;
	FrameStats(W.RenderMs, RenderMean, RenderP95, RenderWorst);
	const float P99 = FrameP99(W.Ms);
	constexpr double MiB = 1024.0 * 1024.0;
	// No GPU timing (-nullrhi, or an RHI without timestamps): every sample is 0, logged as n/a rather than a 0 ms mean.
	const FString Gpu = GpuWorst > 0.f ? FString::Printf(TEXT("GPU mean %.2f ms, p95 %.2f ms"), GpuMean, GpuP95) : FString(TEXT("GPU n/a"));
	// The same for the game thread: GGameThreadTime is set where a viewport draws, so a run that draws none logs n/a.
	const FString Game = GameWorst > 0.f ? FString::Printf(TEXT("game thread mean %.2f ms, p95 %.2f ms"), GameMean, GameP95)
										 : FString(TEXT("game thread n/a"));
	const FString Render = RenderWorst > 0.f ? FString::Printf(TEXT("render thread mean %.2f ms, p95 %.2f ms"), RenderMean, RenderP95)
											 : FString(TEXT("render thread n/a"));
	// #1186: the game thread and memory go last, so every runner's pattern over the earlier fields still matches; #1187's draw calls
	// after them for the same reason, and #1251's 1 % low and render thread after those.
	UE_LOG(LogContention, Display, TEXT("Frame window %s: %d frames, mean %.2f ms (%.1f fps), p95 %.2f ms, worst %.2f ms; %s; peak %d effect "
		"particles, %d tank gun blasts, %d surface bursts; %s; memory %.0f MiB at the start, peak %.0f MiB; draw calls mean %.0f, worst %.0f, "
		"primitives mean %.0f; 1%% low %.1f fps (p99 %.2f ms); %s"),
		*W.Label, W.Ms.Num(), Mean, Mean > 0.f ? 1000.f / Mean : 0.f, P95, Worst, *Gpu, W.PeakParticles, W.PeakBore, W.PeakEject, *Game,
		W.FirstUsedBytes / MiB, W.PeakUsedBytes / MiB, DrawMean, DrawWorst, PrimMean, P99 > 0.f ? 1000.f / P99 : 0.f, P99, *Render);
	W.bActive = false;
	return false;
}

FAutoConsoleCommandWithWorldAndArgs FrameWindowCommand(TEXT("Contention.FrameWindow"),
	TEXT("Contention.FrameWindow <seconds> <label>: logs the wall-clock frame times of the next <seconds> (mean, p95, worst), the GPU and game "
		 "thread times, the memory in use and the peak of live combat-effect particles (#819). One window at a time."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld*) {
		if (Args.Num() < 2 || GFrameWindow.bActive)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.FrameWindow <seconds> <label> (%s)"),
				GFrameWindow.bActive ? TEXT("a window is already open") : TEXT("usage"));
			return;
		}
		GFrameWindow = FFrameWindow(); // every field back to its default, the #1186 game thread and memory ones included
		GFrameWindow.Label = Args[1];
		GFrameWindow.End = FPlatformTime::Seconds() + FMath::Max(0.1, FCString::Atod(*Args[0]));
		GFrameWindow.bActive = true;
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateStatic(&TickFrameWindow));
	}));
#endif

TAutoConsoleVariable<float> CVarGlowScale(TEXT("Contention.VfxGlowScale"), 1.f,
	TEXT("Look-dev: multiplies the brightness of every glowing effect (flashes, fireballs, tracers, sparks)."));

// #904: 1 = blasts on open ground play the layered Niagara shell impact; 0 = the old quad blast (for before/after shots).
TAutoConsoleVariable<int32> CVarFxNiagara(TEXT("Contention.FxNiagara"), 1,
	TEXT("1: blasts on open ground use the Niagara shell impact (/Game/Fx, tools/unreal/build_vfx.py); 0: the old sprite blast."));

// #904: 1 = muzzle flashes and bullet impact puffs play Codex's flipbooks (EKind::Flip); 0 = the old quads (before/after shots).
TAutoConsoleVariable<int32> CVarFxFlip(TEXT("Contention.FxFlip"), 1,
	TEXT("1: muzzle flashes and impact puffs use Codex's flipbooks (/Game/Fx/M_FxFlip_*, build_vfx.py); 0: the old quads."));

// #1046: 1 = a round on open ground (and, #1344, on masonry or paving) kicks up Codex's dust_burst clip (DustKick); 0 = the old
// puff_dirt or puff_brick ball (before/after shots).
TAutoConsoleVariable<int32> CVarFxDust(TEXT("Contention.FxDust"), 1,
	TEXT("1: rounds on soil, mud, dirt tracks (#1046), stone, concrete, asphalt and plaster (#1344) kick up the dust_burst clip; 0: "
		 "the old puff_dirt and puff_brick clips."));
// #1062: 1 = a rocket's or missile's trail is overlapping puffs stretched along its line, widening and wind-sheared; 0 = the
// #819 streak of round puffs 4 m apart (before/after shots). Read when a puff is laid: puffs already hanging keep their look.
TAutoConsoleVariable<int32> CVarFxTrail(TEXT("Contention.FxTrail"), 1,
	TEXT("1: rocket and missile trails are one wind-sheared line (#1062); 0: the #819 streak of round puffs."));
// #1104: 1 = the trail's line segments draw with Codex's wake strip (M_Wake, its own batch, 55 ms fade-in, thinned by the
// distance enlargement) and a guided missile's new segments are laid in the frame its head crosses them; 0 = as #1062 (before/after
// shots, frame cost A/B). Read every frame: segments already hanging switch with it.
TAutoConsoleVariable<int32> CVarFxWake(TEXT("Contention.FxWake"), 1,
	TEXT("1: rocket and missile trail segments use Codex's wake strip (/Game/Fx/Wake, setup_wake.py, #1104); 0: the #1062 puffs."));
// #1104 trial: 1 = a wake segment's opacity is divided by its distance enlargement (WAKE.md's Real / Size); 0 = not (A/B of how
// the trail reads from 150 m). Read every frame.
TAutoConsoleVariable<int32> CVarFxWakeThin(TEXT("Contention.FxWakeThin"), 1,
	TEXT("1: wake segments thin out with their distance enlargement (Real / Size, #1104); 0: they keep their opacity."));
// #1081: 1 = a tank main gun shot lays Codex's dust ring and muzzle gas (ContentionBore) and fires from the drawn barrel's lip;
// 0 = the #904 dust domes and puffs from the hull's centre (before/after shots). Read at the shot.
TAutoConsoleVariable<int32> CVarFxBore(TEXT("Contention.FxBore"), 1,
	TEXT("1: tank gun shots lay the ground dust ring and muzzle gas volumes from the barrel's lip (#1081); 0: the #904 domes and puffs."));
// #1116: 1 = a qualifying HE hit on dry soil or asphalt draws Codex's surface burst (ContentionEject) in place of the Niagara impact's
// dirt column, debris and ground dust; 0 = the Niagara impact whole (the before shots), and the bursts still live are dropped, so a
// cost window in one session after a switch to 0 has none left over from an earlier one. Read at each hit and each frame.
TAutoConsoleVariable<int32> CVarFxEject(TEXT("Contention.FxEject"), 1,
	TEXT("1: HE hits on dry soil and asphalt draw Codex's surface burst (/Game/Fx/Eject, setup_eject.py, #1116); 0: the Niagara impact's "
		 "dirt, debris and dust, and the live bursts dropped."));
// #1116 look-dev: 0 = a hit the plane checks refuse (EJECT.md's 4 m and 8 m rings, the landings) takes the burst anyway, its misses
// logged, so the fit tolerances can be judged on the map's real ground; 1 (default) = they refuse. Read at each hit.
TAutoConsoleVariable<int32> CVarFxEjectPlane(TEXT("Contention.FxEjectPlane"), 1,
	TEXT("1: the plane checks refuse a surface burst on uneven ground (#1116); 0: look-dev, a refused fit draws the burst anyway."));

// Codex's follow-up flipbooks (Saved/Court/Combat/Followup/followup.json), in EBook order: material, clip length (s), sort priority.
struct FBookArt
{
	const TCHAR* Material;
	float ClipS;
	int32 Sort;
};
const FBookArt BookArt[] = {
	{TEXT("/Game/Fx/M_FxFlip_flash_rifle.M_FxFlip_flash_rifle"), 0.10f, 3},
	{TEXT("/Game/Fx/M_FxFlip_flash_mg.M_FxFlip_flash_mg"), 0.09f, 3},
	{TEXT("/Game/Fx/M_FxFlip_flash_tank.M_FxFlip_flash_tank"), 0.24f, 3},
	{TEXT("/Game/Fx/M_FxFlip_puff_dirt.M_FxFlip_puff_dirt"), 0.59f, 1},
	{TEXT("/Game/Fx/M_FxFlip_puff_brick.M_FxFlip_puff_brick"), 0.64f, 1},
	{TEXT("/Game/Fx/M_FxFlip_puff_wood.M_FxFlip_puff_wood"), 0.56f, 1},
	{TEXT("/Game/Fx/M_FxFlip_puff_metal.M_FxFlip_puff_metal"), 0.38f, 1},
	// #907, the wreck: over the smoke the fire, over the fire the cook-off jets.
	{TEXT("/Game/Fx/M_FxFlip_cookoff_jet.M_FxFlip_cookoff_jet"), 0.68f, 3},
	{TEXT("/Game/Fx/M_FxFlip_building_fire.M_FxFlip_building_fire"), 2.5f, 2},
	{TEXT("/Game/Fx/M_FxFlip_oil_column.M_FxFlip_oil_column"), 5.0f, 1},
	{TEXT("/Game/Fx/M_FxFlip_building_smoke.M_FxFlip_building_smoke"), 5.0f, 1},
	// #904, the tank gun's blast: the muzzle gas, and the dust lifted round the hull (Codex's collapse_dust clip).
	{TEXT("/Game/Fx/M_FxFlip_puff_dust.M_FxFlip_puff_dust"), 0.66f, 1},
	{TEXT("/Game/Fx/M_FxFlip_collapse_dust.M_FxFlip_collapse_dust"), 3.8f, 1},
	// #1046: a round's dust kick on open ground (Codex's dust_burst clip, COMBAT.md): soft, low and wide, thinning out.
	{TEXT("/Game/Fx/M_FxFlip_dust_burst.M_FxFlip_dust_burst"), ContentionVfx::DustClipS, 1},
};
// The clips' foot (ground pivot) sits this far below the tile's centre, as a fraction of the tile (pivot v 0.9609375).
constexpr float FlipFootDrop = 0.4609375f;
// An impact puff is held a little longer than its clip so a burst's fall of shot reads in a still (the clip is 0.4-0.6 s).
constexpr float FlipPuffHoldX = 1.6f;
// #904: the linear mean colour of the lit smoke atlases (measured over alpha > 0.5). The clip's tint is the matching puffs' colour
// divided by this, so the clip's base and the puffs carrying it up are one colour on average; the six-way maps then shade it.
// Codex's oil column averages 0.005: tinted white it was 14x darker than its puffs, one flat black shape whatever the sun did.
constexpr float OilAtlasMean = 0.0048f;
constexpr float GreyAtlasMean = 0.038f;
// #1220: a smoke screen's clip loops this many times slower than a building's plume (a screen billows, it does not rise in a column).
constexpr float ScreenClipSlow = 2.f;
// #904, the tank gun's blast dust: this many domes (Codex's collapse_dust) round the hull, this far out, each tile this wide.
// A 120 mm blast lifts dust some 15-20 m across round the vehicle; five 9 m domes 3.5 m out cover about that.
constexpr int32 BlastDomes = 5;
constexpr float BlastDomeRingCm = 350.f;
constexpr float BlastDomeCm = 900.f;
// HDR gain on the flash clips (linear emissive atlases, already flash-coloured).
constexpr float FlipFlashGain = 0.3f; // 3 and 1 burnt the tank flash to a white triangle (fire2, fire4)
// #1075: HDR gain on Codex's MG burst atlas (linear emissive, added weighted by its alpha), at the #950 MG flash's level to start.
constexpr float MgBurstGain = FlipFlashGain;

#if !UE_BUILD_SHIPPING
// Look-dev: turns every flipbook quad about the camera axis, to find which way the tile's up lies on the plane mesh.
TAutoConsoleVariable<float> CVarFlipRoll(TEXT("Contention.FxFlipRoll"), 0.f, TEXT("Look-dev: extra roll (degrees) of flipbook quads."));
// Look-dev: plays flipbook clips this many times slower, so a still catches a 0.1 s muzzle flash.
TAutoConsoleVariable<float> CVarFlipSlow(TEXT("Contention.FxFlipSlow"), 1.f, TEXT("Look-dev: muzzle flash clips play this many times slower."));
#endif

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithWorldAndArgs FxImpactCommand(TEXT("Contention.FxImpact"),
	TEXT("Contention.FxImpact <weapon id> <x> <y>: look-dev only, that weapon's blast at the sim point (metres), now (#904)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		FVector2f At;
		if (Args.Num() != 3 || !LexTryParseString(At.X, *Args[1]) || !LexTryParseString(At.Y, *Args[2]))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.FxImpact <weapon id> <x> <y>"));
			return;
		}
		for (TObjectIterator<UContentionVfxComponent> It; It; ++It)
		{
			if (It->GetWorld() == World)
			{
				It->DebugBlast(Args[0], At, World->GetTimeSeconds());
			}
		}
	}));
FAutoConsoleCommandWithWorldAndArgs FxFireCommand(TEXT("Contention.FxFire"),
	TEXT("Contention.FxFire <weapon id> <x> <y> <tx> <ty>: look-dev only, that weapon's muzzle at (x, y) firing at (tx, ty) and its "
		 "impact there, now (sim metres, #904)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		FVector2f From, To;
		if (Args.Num() != 5 || !LexTryParseString(From.X, *Args[1]) || !LexTryParseString(From.Y, *Args[2])
			|| !LexTryParseString(To.X, *Args[3]) || !LexTryParseString(To.Y, *Args[4]))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.FxFire <weapon id> <x> <y> <tx> <ty>"));
			return;
		}
		for (TObjectIterator<UContentionVfxComponent> It; It; ++It)
		{
			if (It->GetWorld() == World)
			{
				It->DebugFire(Args[0], From, To, World->GetTimeSeconds());
			}
		}
	}));
FAutoConsoleCommandWithWorldAndArgs FxWreckCommand(TEXT("Contention.FxWreck"),
	TEXT("Contention.FxWreck <brew|ko> <x> <y> [catch_s]: look-dev only, a wreck at the sim point (metres), now (#907): brewed up, or "
		 "knocked out and catching fire after catch_s (default: never)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		FVector2f At;
		float CatchS = -1.f;
		const bool bBrew = Args.Num() > 0 && Args[0] == TEXT("brew");
		if (Args.Num() < 3 || Args.Num() > 4 || !(bBrew || Args[0] == TEXT("ko")) || !LexTryParseString(At.X, *Args[1])
			|| !LexTryParseString(At.Y, *Args[2]) || (Args.Num() == 4 && !LexTryParseString(CatchS, *Args[3])))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.FxWreck <brew|ko> <x> <y> [catch_s]"));
			return;
		}
		for (TObjectIterator<UContentionVfxComponent> It; It; ++It)
		{
			if (It->GetWorld() == World)
			{
				It->DebugWreck(At, bBrew, CatchS, World->GetTimeSeconds());
			}
		}
	}));
#endif

TAutoConsoleVariable<int32> CVarVfx(TEXT("Contention.Vfx"), 1,
	TEXT("Combat effects (#223): 1 draws them (default), 0 hides them. The debug lines are `Contention.Overlay shots`."));

// #1344: the A/B of what shot effects put on screen (run_film.ps1 -NoShots, film_diff.py): 0 hides the muzzle flashes, gun smoke,
// impacts, tracers and muzzle lights only; smoke clouds, blasts, fires and the rest still draw.
TAutoConsoleVariable<int32> CVarFxShots(TEXT("Contention.FxShots"), 1,
	TEXT("#1344: 1 draws the shot effects (default); 0 hides muzzle flashes, gun smoke, impacts, tracers and muzzle lights only."));

// #1035: 1 draws the burning buildings' flames, smoke, column, embers and light (default); 0 hides them (the frame-time A/B of
// the slice's fire budget). The sim's fire and its ground-level smoke cloud are not affected.
TAutoConsoleVariable<int32> CVarBuildingFireFx(TEXT("Contention.BuildingFireFx"), 1,
	TEXT("Building fire (#1035): 1 draws the flames, smoke, column, embers and light of burning buildings; 0 hides them (frame-time A/B)."));

// #1106: the burning building's column. Read every frame, so an in-session A/B swaps it at once.
TAutoConsoleVariable<int32> CVarRoofColumn(TEXT("Contention.RoofColumn"), 1,
	TEXT("Burning building column (#1106): 1 Codex's volume with M_RoofPlume (default), 2 the same volume with M_RoofSmoke (PLUME.md's "
		 "comparison), 0 the #1035 column puffs (also drawn when the chosen material is not built), -1 no column at all (the cost "
		 "baseline of an A/B)."));
// #907 step 6: a burning Wreck13 wreck's flame and black column base. Read every frame, so an in-session A/B swaps it at once.
TAutoConsoleVariable<int32> CVarHullFire(TEXT("Contention.HullFire"), 1,
	TEXT("Burning wreck (#907 step 6): 1 Codex's hull fire volume on Wreck13 wrecks (default; other wrecks keep the flame cards); 0 "
		 "every wreck draws the twin flame cards and the oil column base (also when M_HullFire is not built: the A/B). #1207: a burning "
		 "building's flames over its footprint use the same volume, and the flame clips with 0."));
// #1207: a burning building's flames over its footprint (ContentionBuildingFire::FlameCoverAt). Read every frame, so an in-session
// A/B swaps it at once.
TAutoConsoleVariable<int32> CVarBuildingFlames(TEXT("Contention.BuildingFlames"), 1,
	TEXT("Burning building's flames over its footprint (#1207): 1 drawn from the sim's fire state alone (default: Codex's hull fire "
		 "volumes, or the flame clips with Contention.HullFire 0 or M_HullFire not built); 0 none (the cost baseline of an A/B; the "
		 "windows' fire, the gable bays, the smoke and the column stay, and still die down with the sim's fire once the roof is in)."));
// #1227: a building's damage dust. Read at each damage event, so an in-session A/B takes effect at the next one.
TAutoConsoleVariable<int32> CVarCollapseDust(TEXT("Contention.CollapseDust"), 1,
	TEXT("A building's damage dust (#1227): 1 low rolls out of the failed wall spans (the sim's fallen half at state 3, every face at "
		 "4, the holed faces at 1 and 2) in the puff sprite (default); 2 the same rolls in the lit grey smoke clip of the smoke "
		 "screens (#1220; needs the flip materials, else 1); 3 the same rolls in Codex's low rolling screen clip (#1249 trial; needs "
		 "setup_screen_bank.py, else 2); 0 the old ring of puffs over the whole footprint (the A/B)."));
// #1220: smoke screens in Codex's six-way lit grey clip. Read every frame, so an in-session A/B swaps it at once.
TAutoConsoleVariable<int32> CVarSmokeScreen(TEXT("Contention.SmokeScreen"), 1,
	TEXT("Smoke screens (#1220): 1 grenade, discharger and mortar smoke clouds and blast dust clouds drawn as overlapping puffs of "
		 "the lit grey smoke clip, drifting with the wreck smoke's breeze and kept inside the sim's footprint (default; needs the flip "
		 "materials and Contention.FxFlip 1); 0 the old round sprites (the A/B). A burning building's ground cloud keeps the sprites."));
// #1220: the screens' look, read every frame (an in-session A/B of values): the clip's colour is the look's x this over the atlas's
// mean, and its six-way shadow side keeps this share of the light (the wrecks' grey smoke keeps the material's 0.3).
TAutoConsoleVariable<float> CVarSmokeScreenTint(TEXT("Contention.SmokeScreenTint"), 0.9f,
	TEXT("Smoke screens (#1220): the lit clip's colour, x the vfx.json smoke look's over the atlas's mean colour (default 0.9)."));
TAutoConsoleVariable<float> CVarSmokeScreenOverlap(TEXT("Contention.SmokeScreenOverlap"), ContentionSmoke::ScreenOverlap,
	TEXT("Smoke screens (#1220): how many deep a cloud's puffs overlap at full size (ContentionSmoke::ScreenPuffCount; default 4). "
		 "Fewer read as separate columns (the clip's own shape), more as a denser wall."));
TAutoConsoleVariable<float> CVarSmokeScreenHeight(TEXT("Contention.SmokeScreenHeight"), 1.5f,
	TEXT("Smoke screens (#1220): the wall's height at its middle over the vfx.json smoke look's top_m (default 1.5: top_m was the "
		 "old sprites' dome, which their own size rose above). Taller puffs are also wider, so fewer of them make the wall."));
TAutoConsoleVariable<float> CVarSmokeScreenShadow(TEXT("Contention.SmokeScreenShadow"), 0.7f,
	TEXT("Smoke screens (#1220): the share of the light the clip's shadow side keeps (SixWayShadow of the screens' own material "
		 "instance; default 0.7, the wrecks' grey smoke 0.3)."));
// #1249: which clip the screens play. Read every frame, so an in-session A/B swaps it at once (both instances stay built).
TAutoConsoleVariable<int32> CVarSmokeScreenClip(TEXT("Contention.SmokeScreenClip"), 1,
	TEXT("Smoke screens (#1249): 1 grenade, discharger and mortar smoke screens play Codex's low rolling screen clip (Bank916Kit, "
		 "tools/unreal/setup_screen_bank.py; default; the grey clip if any of its three sheets is missing); 0 the grey clip of #1220 "
		 "(the A/B). Blast dust clouds and every other smoke keep the grey clip."));
#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithWorld SmokeReportCommand(TEXT("Contention.SmokeReport"),
	TEXT("Contention.SmokeReport: the next frame logs each smoke screen drawn with the lit clip against the sim's cells (#1220): "
		 "its r and covered cells, footprint, puffs, farthest reach, cells under a puff's core, alpha and d."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		for (TObjectIterator<UContentionVfxComponent> It; It; ++It)
		{
			if (It->GetWorld() == World)
			{
				It->RequestScreenReport();
			}
		}
	}));
#endif
// #1173: a brew-up's ammunition gas on the hull fire volume. Read when each brew-up's death plays (FBurning::bGasBurst), so an
// in-session A/B swaps it from the next brew-up on.
TAutoConsoleVariable<int32> CVarBrew(TEXT("Contention.Brew"), 1,
	TEXT("Brew-up ammunition fire (#1173): 1 Codex's Brew907 gas for the first 2.25 s of a brew-up the hull fire volume draws, in "
		 "place of #1159's round fireball glows (default); 0 the round glows and sooty puffs (also when M_Brew is not built: the "
		 "A/B). Read when a brew-up's death plays: that wreck keeps the choice for its whole burst."));
TAutoConsoleVariable<int32> CVarRoofColumnNearFade(TEXT("Contention.RoofColumnNearFade"), 1,
	TEXT("Roof column near fade (#1106): 1 thins a column within 28 m of the eye to a tenth by 12 m (default); 0 draws it full (A/B)."));
} // namespace

UContentionVfxComponent::UContentionVfxComponent()
{
	PrimaryComponentTick.bCanEverTick = false; // the battle view drives it
}

bool UContentionVfxComponent::Init(UContentionSimSubsystem* InSubsystem, AContentionBattleView* InView)
{
	Subsystem = InSubsystem;
	BattleView = InView;
	if (!Subsystem || !Subsystem->GetSim() || !Subsystem->GetData() || !ContentionVfx::LoadConfig(Config))
	{
		return false;
	}
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, PlanePath);
	UMaterialInterface* PuffMat = LoadObject<UMaterialInterface>(nullptr, PuffPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* GlowMat = LoadObject<UMaterialInterface>(nullptr, GlowPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* FlashMat = LoadObject<UMaterialInterface>(nullptr, FlashPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* StreakMat = LoadObject<UMaterialInterface>(nullptr, StreakPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	ScorchMaterial = LoadObject<UMaterialInterface>(nullptr, ScorchPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	ShellImpactFx = LoadObject<UNiagaraSystem>(nullptr, ShellImpactPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
#if WITH_EDITORONLY_DATA
	// Uncooked runs compile the system's scripts on load; wait here, or the first blast plays late (0.65 s on 2026-12-15).
	if (ShellImpactFx)
	{
		ShellImpactFx->WaitForCompilationComplete(true, false);
	}
#endif
	if (!ShellImpactFx)
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/build_vfx.py); blasts use the old sprites"),
			ShellImpactPath);
	}
	if (!Plane || !PuffMat || !GlowMat || !FlashMat || !StreakMat || !ScorchMaterial)
	{
		UE_LOG(LogContention, Error,
			TEXT("Combat effects: /Game/Vfx assets missing (run tools/unreal/vfx_textures.py, then setup_vfx.py); no "
				 "effects are drawn"));
		return false;
	}
	// #1382: the scorch's shaders and each batch's (MakeIsm) are finished before their first draw. The battle's first round drew its
	// scorch as an opaque square and no flash for a frame.
	double ReadyS = ContentionVfx::ReadyMaterial(ScorchMaterial);
	auto MakeIsm = [&](UMaterialInterface* Mat, int32 Floats, int32 SortPriority) {
		ReadyS += ContentionVfx::ReadyMaterial(Mat);
		UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(GetOwner());
		Ism->SetStaticMesh(Plane);
		Ism->SetMaterial(0, Mat);
		Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Ism->SetCastShadow(false);
		Ism->SetCanEverAffectNavigation(false);
		Ism->bAffectDistanceFieldLighting = false;
		Ism->SetTranslucentSortPriority(SortPriority);
		Ism->SetNumCustomDataFloats(Floats);
		Ism->SetupAttachment(this);
		Ism->SetUsingAbsoluteLocation(true);
		Ism->SetUsingAbsoluteRotation(true);
		Ism->SetUsingAbsoluteScale(true);
		Ism->RegisterComponent();
		return Ism;
	};
	Puffs = MakeIsm(PuffMat, 6, 1);
	Glows = MakeIsm(GlowMat, 3, 2);
	Flashes = MakeIsm(FlashMat, 3, 3);
	Streaks = MakeIsm(StreakMat, 3, 2);
	// Codex's flipbooks (#904): all or none, so a half-built set never mixes looks. Custom data: R, G, B, alpha, age 0-1.
	static_assert(UE_ARRAY_COUNT(BookArt) == static_cast<int32>(EBook::Num), "one BookArt row per EBook");
	TArray<UMaterialInterface*> BookMats;
	for (const FBookArt& B : BookArt)
	{
		if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, B.Material, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			BookMats.Add(M);
		}
	}
	if (BookMats.Num() == UE_ARRAY_COUNT(BookArt))
	{
		for (int32 I = 0; I < BookMats.Num(); ++I)
		{
			Flips.Add(MakeIsm(BookMats[I], 5, BookArt[I].Sort));
		}
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %d of %d flipbook materials (run tools/unreal/build_vfx.py --flip-only); "
			"muzzle flashes and impact puffs use the old quads"), BookMats.Num(), UE_ARRAY_COUNT(BookArt));
	}
	// #1220: smoke screens draw the grey clip on an instanced mesh of their own, its six-way shadow side lifted (a wall of overlapping
	// puffs each lit like a lone column reads as popcorn: bright rims round dark cores), sorted far to near on their own.
	if (!Flips.IsEmpty())
	{
		const int32 G = static_cast<int32>(EBook::GreySmoke);
		ScreenSmokeMid = UMaterialInstanceDynamic::Create(BookMats[G], this);
		ScreenSmokeMid->SetScalarParameterValue(TEXT("SixWayShadow"), CVarSmokeScreenShadow.GetValueOnGameThread());
		ScreenSmoke = MakeIsm(ScreenSmokeMid, 5, BookArt[G].Sort);
		// #1249: Codex's low rolling screen clip, all three sheets or none (a half set would light one clip with another's maps).
		TArray<UTexture*, TInlineAllocator<3>> Bank;
		for (const TCHAR* Path : ContentionVfx::ScreenBankTextures)
		{
			if (UTexture* T = LoadObject<UTexture>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet))
			{
				Bank.Add(T);
			}
		}
		// The grey clip's material must take all three (a parameter it lacks would be set silently and never drawn).
		bool bParams = true;
		for (const TCHAR* Param : ContentionVfx::ScreenBankParams)
		{
			UTexture* Current = nullptr;
			bParams &= BookMats[G]->GetTextureParameterValue(FHashedMaterialParameterInfo(Param), Current);
		}
		if (Bank.Num() == UE_ARRAY_COUNT(ContentionVfx::ScreenBankTextures) && bParams)
		{
			BankSmokeMid = UMaterialInstanceDynamic::Create(BookMats[G], this);
			BankSmokeMid->SetScalarParameterValue(TEXT("SixWayShadow"), CVarSmokeScreenShadow.GetValueOnGameThread());
			for (int32 I = 0; I < Bank.Num(); ++I)
			{
				BankSmokeMid->SetTextureParameterValue(ContentionVfx::ScreenBankParams[I], Bank[I]);
			}
			BankSmoke = MakeIsm(BankSmokeMid, 5, BookArt[G].Sort);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Combat effects: %d of %d screen clip sheets%s (run tools/unreal/setup_screen_bank.py); "
				"smoke screens play the grey clip"), Bank.Num(), UE_ARRAY_COUNT(ContentionVfx::ScreenBankTextures),
				bParams ? TEXT("") : TEXT(", and the grey clip's material lacks Atlas, SixWayRLT or SixWayBBF"));
		}
	}
	// #1075: Codex's MG burst; missing = MG fire draws as before (the #950 flipbook flash, the old streaks).
	if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, MgBurstMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		MgBurst = MakeIsm(M, 5, 3);
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/setup_mg_burst.py); MG flashes and tracers "
			"draw as before"), MgBurstMaterialPath);
	}
	// #1104: Codex's wake strip; missing = the trail draws as #1062 did. Sort priority 0, under the puffs (1): the two batches
	// are sorted apart, so blast dust and smoke clouds always cover a trail they cross (a trail drawn over them would show
	// through a smoke screen); the motor and tracer (2) stay over both.
	if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, WakeMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Wake = MakeIsm(M, WakeFloats, 0);
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/setup_wake.py); rocket and missile trails "
			"draw as before"), WakeMaterialPath);
	}
	// #1081: Codex's tank gun dust and gas, both or neither; missing = tank shots draw the #904 domes and puffs.
	UMaterialInterface* LiftMat = LoadObject<UMaterialInterface>(nullptr, ContentionBore::LiftMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* JetMat = LoadObject<UMaterialInterface>(nullptr, ContentionBore::JetMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, BoreCubePath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	// The materials march the cube's own [-50, 50] cm box: a cube of another size would put the dust in the wrong place.
	const bool bUnitCube = Cube && Cube->GetBounds().Origin.Equals(FVector::ZeroVector, 0.5)
		&& Cube->GetBounds().BoxExtent.Equals(FVector(50.0), 0.5);
	if (LiftMat && JetMat && bUnitCube)
	{
		// The shared ground atlas for rough-ground shots: linear R8, bilinear, no mips, all slots flat until used.
		BoreAtlas = UTexture2D::CreateTransient(ContentionBore::AtlasSide, ContentionBore::AtlasSide, PF_G8, TEXT("BoreGroundAtlas"));
		if (BoreAtlas)
		{
			BoreAtlas->SRGB = false;
			BoreAtlas->Filter = TF_Bilinear;
			BoreAtlas->AddressX = TA_Clamp;
			BoreAtlas->AddressY = TA_Clamp;
			BoreAtlas->NeverStream = true;
			FTexture2DMipMap& Mip = BoreAtlas->GetPlatformData()->Mips[0];
			FMemory::Memzero(Mip.BulkData.Lock(LOCK_READ_WRITE), ContentionBore::AtlasSide * ContentionBore::AtlasSide);
			Mip.BulkData.Unlock();
			BoreAtlas->UpdateResource();
		}
		UMaterialInstanceDynamic* LiftMid = UMaterialInstanceDynamic::Create(LiftMat, this);
		if (BoreAtlas)
		{
			LiftMid->SetTextureParameterValue(ContentionBore::GroundAtlasParameter, BoreAtlas);
		}
		// The dust under the gas, both under the flash; Codex's materials test opaque depth themselves (no depth test).
		BoreLift = MakeIsm(LiftMid, ContentionBore::LiftFloats, 1);
		BoreJet = MakeIsm(JetMat, ContentionBore::JetFloats, 2);
		for (UInstancedStaticMeshComponent* Ism : {BoreLift.Get(), BoreJet.Get()})
		{
			Ism->SetStaticMesh(Cube);
		}
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s or %s missing (run tools/unreal/setup_bore.py); tank gun shots draw the "
			"#904 dust domes"), ContentionBore::LiftMaterialPath, ContentionBore::JetMaterialPath);
	}
	// #1116: Codex's surface bursts, both cues' volumes and fragments or none; missing = every hit keeps the Niagara impact whole. The
	// volumes under the puffs and flashes (1), like the tank gun's dust; the fragments are opaque.
	{
		UMaterialInterface* Vol[2] = {
			LoadObject<UMaterialInterface>(nullptr, ContentionEject::RoadMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet),
			LoadObject<UMaterialInterface>(nullptr, ContentionEject::VergeMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet)};
		UStaticMesh* Chips[2] = {LoadObject<UStaticMesh>(nullptr, ContentionEject::RoadChipsPath, nullptr, LOAD_NoWarn | LOAD_Quiet),
			LoadObject<UStaticMesh>(nullptr, ContentionEject::VergeChipsPath, nullptr, LOAD_NoWarn | LOAD_Quiet)};
		static_assert(static_cast<int32>(ContentionEject::ECue::Road) == 0 && static_cast<int32>(ContentionEject::ECue::Verge) == 1,
			"EjectVolume / EjectChips are indexed by ECue");
		if (Vol[0] && Vol[1] && Chips[0] && Chips[1] && bUnitCube)
		{
			for (int32 C = 0; C < 2; ++C)
			{
				EjectVolume[C] = MakeIsm(Vol[C], ContentionEject::Floats, 1);
				EjectVolume[C]->SetStaticMesh(Cube);
				// The fragments wear the mesh's own M_Chip_<cue> (eject_import.import_chips set it): no override material.
				EjectChips[C] = MakeIsm(nullptr, ContentionEject::ChipFloats, 0);
				EjectChips[C]->SetStaticMesh(Chips[C]);
				EjectChips[C]->EmptyOverrideMaterials();
			}
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Combat effects: %s, %s or their fragments missing (run tools/unreal/setup_eject.py); HE hits "
				"keep the Niagara impact's dirt, debris and dust"), ContentionEject::RoadMaterialPath, ContentionEject::VergeMaterialPath);
		}
	}
	// #1106: Codex's roof column, made now (before any view) and kept: its material is swapped by Contention.RoofColumn. Sort
	// priority 0, under the puffs and flames (1+): the window smoke and the flames in front of the column stay over it.
	RoofPlumeMaterial = LoadObject<UMaterialInterface>(nullptr, ContentionRoofColumn::PlumeMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	RoofSmokeMaterial = LoadObject<UMaterialInterface>(nullptr, ContentionRoofColumn::SmokeMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if ((RoofPlumeMaterial || RoofSmokeMaterial) && bUnitCube)
	{
		RoofColumn = MakeIsm(RoofPlumeMaterial ? RoofPlumeMaterial.Get() : RoofSmokeMaterial.Get(), ContentionRoofColumn::Floats, 0);
		RoofColumn->SetStaticMesh(Cube);
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/setup_roof_column.py); burning buildings' "
			"columns draw as #1035's puffs"), ContentionRoofColumn::PlumeMaterialPath);
	}
	// #907 step 6: Codex's hull fire, made now (before any view) and kept. Sort priority 0, under the puffs (1+): the black puffs
	// released over it stay in front.
	UMaterialInterface* HullMat = LoadObject<UMaterialInterface>(nullptr, ContentionHullFire::MaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (HullMat && bUnitCube)
	{
		HullFire = MakeIsm(HullMat, ContentionHullFire::Floats, 0);
		HullFire->SetStaticMesh(Cube);
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/setup_hull_fire.py); burning wrecks draw the "
			"flame cards and oil column"), ContentionHullFire::MaterialPath);
	}
	// #1173: Codex's ammunition gas, made now beside the hull fire (a batch made after other draws reads zero per-instance values:
	// ROOF_SMOKE.md) and kept. Only drawn with the hull fire volume, so it needs that too.
	UMaterialInterface* BrewMat =
		HullFire ? LoadObject<UMaterialInterface>(nullptr, ContentionBrew::MaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet) : nullptr;
	if (BrewMat)
	{
		Brew = MakeIsm(BrewMat, ContentionBrew::Floats, 0);
		Brew->SetStaticMesh(Cube);
	}
	else if (HullFire)
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/setup_brew.py); brew-ups draw #1159's round "
			"fireball"), ContentionBrew::MaterialPath);
	}
	// #1105: Codex's window fire and fallen-roof fire, one batch per material, made now and kept (a batch made after other draws reads
	// zero per-instance values: ROOF_SMOKE.md). Under the puffs (1): window smoke passes in front of the flames. Each missing material
	// leaves its part on the #1073 flipbooks.
	if (bUnitCube)
	{
		auto Batch = [&](const TCHAR* Path, int32 Floats) -> UInstancedStaticMeshComponent* {
			UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!M)
			{
				UE_LOG(LogContention, Warning, TEXT("Combat effects: %s missing (run tools/unreal/setup_hearth.py); that part of the "
					"building fire draws as #1073 did"), Path);
				return nullptr;
			}
			UInstancedStaticMeshComponent* Ism = MakeIsm(M, Floats, 0);
			Ism->SetStaticMesh(Cube);
			return Ism;
		};
		HearthHoles = Batch(ContentionHearth::HoleMaterialPath, ContentionHearth::HoleFloats);
		HearthPanes = Batch(ContentionHearth::PaneMaterialPath, ContentionHearth::PaneFloats);
		Gables = Batch(ContentionHearth::GableMaterialPath, ContentionHearth::GableFloats);
	}
	for (int32 I = 0; I < MuzzleLightPool + BlastLightPool + FireLightPool; ++I)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(GetOwner());
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetCastShadows(false);
		L->SetLightColor(FLinearColor(1.f, 0.69f, 0.38f)); // #FFB060 (3.5)
		L->SetVisibility(false);
		L->SetupAttachment(this);
		L->SetUsingAbsoluteLocation(true);
		L->RegisterComponent();
		Lights.Add(L);
	}

	const simcore::DataTables& Data = *Subsystem->GetData();
	for (const simcore::WeaponDef& W : Data.weapons)
	{
		WeaponClass.Add(&Config.ClassOf(UTF8_TO_TCHAR(W.id.c_str())));
	}
	const TArray<FString> Unmapped = UnmappedWeapons(Config, Data);
	if (Unmapped.Num() > 0)
	{
		UE_LOG(LogContention, Warning, TEXT("Combat effects: weapons with no class in vfx.json draw nothing: %s"),
			*FString::Join(Unmapped, TEXT(", ")));
	}
	const TArray<FString> Factions = ContentionFactions::PlayerFactions(*Subsystem->GetSim(), &Data, Subsystem->GetScenario());
	for (int32 P = 0; P < FMath::Max(2, Factions.Num()); ++P)
	{
		const FLinearColor* C = Factions.IsValidIndex(P) ? Config.TracerColours.Find(Factions[P]) : nullptr;
		// Unknown faction: red-orange for player 0, green for the rest (the realistic pair, 7.2).
		PlayerTracer.Add(C ? *C : (P == 0 ? FLinearColor(1.f, 0.07f, 0.02f) : FLinearColor(0.2f, 1.f, 0.1f)));
	}
	bReady = true;
	bReadStats = FParse::Param(FCommandLine::Get(), TEXT("ContentionFxRead")); // #1344: the film's readability measure
	UE_LOG(LogContention, Display, TEXT("Combat effects: ready (%d weapon classes, %d weapons; materials readied in %.0f ms)"), Config.Classes.Num(),
		Config.Weapons.Num(), ReadyS * 1000.0);
	return true;
}

// --- Budget ---

uint32 UContentionVfxComponent::Admit(EPool Pool, ERung Rung, const FVector& At, float End, float Now)
{
	TArray<FLive>& L = Live[static_cast<int32>(Pool)];
	L.RemoveAll([Now](const FLive& X) { return X.End < Now; }); // stable: L[0] stays the oldest
	if (Pool == EPool::Impacts && Rung != ERung::Never)
	{
		ImpactTimes.RemoveAll([Now](float T) { return T < Now - 1.f; });
		if (ImpactTimes.Num() >= Config.ImpactsPerS)
		{
			++NumDropped;
			return 0;
		}
		ImpactTimes.Add(Now);
	}
	const int32 Cap = Pool == EPool::Tracers ? Config.TracersLive
		: Pool == EPool::Flashes			 ? Config.MuzzleFlashesLive
		: Pool == EPool::Impacts			 ? Config.ImpactsLive
											 : Config.BlastsLive;
	if (L.Num() >= FMath::Max(1, Cap))
	{
		if (Pool == EPool::Tracers || Pool == EPool::Blasts)
		{
			// A new tracer replaces the oldest; a new blast always spawns and the oldest blast ends early (7.4).
			Evict(L[0].Id);
			L.RemoveAt(0);
		}
		else
		{
			TArray<FLiveKey> Keys;
			Keys.Reserve(L.Num());
			for (const FLive& X : L)
			{
				Keys.Add({X.Rung, OnScreen(X.At), static_cast<float>(FVector::Dist(X.At, CameraView.Focus) / CmPerMetre)});
			}
			const int32 Victim = PickVictim(Keys, {Rung, OnScreen(At), static_cast<float>(FVector::Dist(At, CameraView.Focus) / CmPerMetre)});
			if (Victim == INDEX_NONE)
			{
				++NumDropped;
				return 0;
			}
			if (Victim >= 0)
			{
				Evict(L[Victim].Id);
				L.RemoveAt(Victim);
			}
		}
	}
	const uint32 Id = NextEffect++;
	L.Add({Id, Rung, At, End});
	return Id;
}

void UContentionVfxComponent::Evict(uint32 Id)
{
	++NumDropped;
	for (FParticle& P : Particles)
	{
		if (P.Effect == Id)
		{
			P.Life = 0.f;
			P.Born = -1.f;
		}
	}
	Tracers.RemoveAllSwap([Id](const FTracer& T) { return T.Effect == Id; });
	BoreShots.RemoveAll([this, Id](const FBoreShot& S) {
		if (S.Effect != Id)
		{
			return false;
		}
		ContentionBore::FreeSlot(BoreSlots, S.Slot);
		return true;
	});
}

// --- Spawning ---

TArray<FString> UContentionVfxComponent::FlipMaterialPaths()
{
	TArray<FString> Out;
	for (const FBookArt& B : BookArt)
	{
		Out.Add(B.Material);
	}
	return Out;
}

FString UContentionVfxComponent::DustKickMaterialPath() { return BookArt[static_cast<int32>(EBook::DustBurst)].Material; }
FString UContentionVfxComponent::ScreenSmokeMaterialPath() { return BookArt[static_cast<int32>(EBook::GreySmoke)].Material; }

bool UContentionVfxComponent::FlipsReady() const { return Flips.Num() > 0 && CVarFxFlip.GetValueOnGameThread() != 0; }

bool UContentionVfxComponent::MgBurstReady() const { return MgBurst != nullptr && MgBurstOn(); }

bool UContentionVfxComponent::BoreReady() const
{
	return BoreLift != nullptr && BoreJet != nullptr && CVarFxBore.GetValueOnGameThread() != 0;
}

bool UContentionVfxComponent::EjectReady() const
{
	return EjectVolume[0] && EjectVolume[1] && EjectChips[0] && EjectChips[1] && CVarFxEject.GetValueOnGameThread() != 0;
}

UContentionVfxComponent::FParticle& UContentionVfxComponent::AddFlip(EBook Book, const FVector& At, const FVector& Axis, float Time,
	float Life, float Size0, float Size1, const FLinearColor& Colour, uint32 Effect)
{
#if !UE_BUILD_SHIPPING
	if (Book < EBook::PuffDirt) // flashes only: the puffs read at their own pace
	{
		Life *= FMath::Max(1.f, CVarFlipSlow.GetValueOnGameThread());
	}
#endif
	FParticle& P = Add(EKind::Flip, At, Time, Life, Size0, Size1, Colour, Effect);
	P.Book = Book;
	P.Axis = Axis.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	return P;
}

UContentionVfxComponent::FParticle& UContentionVfxComponent::Add(EKind Kind, const FVector& Pos, float Born, float Life,
	float Size0, float Size1, const FLinearColor& Colour, uint32 Effect)
{
	FParticle& P = Particles.AddDefaulted_GetRef();
	P.Kind = Kind;
	P.Pos = Pos;
	P.Born = Born;
	P.Life = FMath::Max(0.01f, Life);
	P.Size0 = Size0;
	P.Size1 = Size1;
	P.Colour = Colour;
	P.Effect = Effect;
	P.ShotFx = ReadTag;
	return P;
}

void UContentionVfxComponent::AddTracer(const FVector& From, const FVector& To, float Born, float Arrive, float LengthCm,
	float WidthCm, const FLinearColor& Colour, uint32 Effect)
{
	FTracer& T = Tracers.AddDefaulted_GetRef();
	T.From = From;
	T.To = To;
	T.Born = Born;
	T.Arrive = FMath::Max(Arrive, Born + 0.02f);
	T.Linger = Config.TracerDrainS;
	T.LengthCm = LengthCm;
	T.WidthCm = WidthCm;
	T.Colour = Colour;
	T.Effect = Effect;
	++NumTracers;
}

void UContentionVfxComponent::Sparks(const FVector& At, int32 Count, float SpeedCm, float SizeCm, float Time, uint32 Effect,
	FRandomStream& R)
{
	for (int32 I = 0; I < Count; ++I)
	{
		FVector Dir = RandomUnit(R);
		Dir.Z = FMath::Abs(Dir.Z) * 0.8f + 0.2f;
		FParticle& P = Add(EKind::Glow, At, Time, R.FRandRange(0.15f, 0.35f), SizeCm, SizeCm * 0.5f, SparkColour * SparkGlow, Effect);
		P.Vel = Dir.GetSafeNormal() * SpeedCm * R.FRandRange(0.5f, 1.f);
		P.Gravity = 980.f;
		P.MinPx = 1.f;
		P.Read = Config.ReadSecondary;
	}
}

void UContentionVfxComponent::Muzzle(const FWeaponClass& Class, const FVector& At, const FVector& Dir, float Time, uint32 Seed,
	int32 Anchor, const FVector* BarrelPivot)
{
	if (!Class.Muzzle.IsSet())
	{
		return;
	}
	const FMuzzleSpec& M = *Class.Muzzle;
	if (IsFar() && !M.bFar)
	{
		return;
	}
	const ERung Rung = M.bFar ? ERung::OtherFlash : ERung::LightFlash;
	const float BurstEnd = Time + BurstGapS * (Class.VisualRounds - 1) + M.FlashS;
	const uint32 Id = Admit(EPool::Flashes, Rung, At, BurstEnd, Time);
	if (Id == 0)
	{
		return;
	}
	++NumFlashes;
	TGuardValue<uint8> Tag(ReadTag, ReadFlash);
	FRandomStream R(static_cast<int32>(Seed));
	const FVector Tip = At + Dir * M.FlashM * 40.f;
	// Codex's flash clips (#904): the rifle's, the machine gun's, or the big gun's star of jets. Rockets, missiles and rocket
	// artillery keep the round flash (their look is the motor and the backblast).
	const FString& C = Class.Name;
	const bool bRifle = C == TEXT("rifle") || C == TEXT("agl");
	const bool bMg = C == TEXT("mg") || C == TEXT("hmg");
	const bool bBig = C == TEXT("autocannon") || C == TEXT("tank_gun") || C == TEXT("mortar") || C == TEXT("howitzer");
	const bool bFlip = FlipsReady() && (bRifle || bMg || bBig);
	const EBook Book = bRifle ? EBook::FlashRifle : bMg ? EBook::FlashMg : EBook::FlashTank;
	// #1075: Codex's MG burst (the crew and squad MGs; the HMG keeps its flipbook). The view is chosen once for the Shot: the
	// front view when the line of fire is near end-on to the camera, the side view otherwise.
	const bool bBurst = C == TEXT("mg") && MgBurstReady();
	const float ScreenX = static_cast<float>(FVector::DotProduct(Dir, CameraView.Right));
	const float ScreenY = static_cast<float>(FVector::DotProduct(Dir, CameraView.Up));
	const bool bFront = MgEndOn(FMath::Sqrt(ScreenX * ScreenX + ScreenY * ScreenY));
	for (int32 K = 0; K < Class.VisualRounds; ++K)
	{
		const float T = Time + BurstGapS * K;
		const float Size = M.FlashM * CmPerMetre * R.FRandRange(0.8f, 1.2f);
		if (bBurst)
		{
			// One six-cell clip per round: 60 ms, no fade, no slow motion (look-dev Contention.FxFlipSlow aside); its foot on the
			// muzzle (a crew gun's socket, followed while it plays), the flame along the line of fire. Sized as the flipbook flash.
			float Life = MgBurstExposures * MgBurstExposureS;
#if !UE_BUILD_SHIPPING
			Life *= FMath::Max(1.f, CVarFlipSlow.GetValueOnGameThread());
#endif
			FParticle& F = Add(EKind::MgBurst, At, T, Life, Size * 1.1f, Size * 1.1f, FLinearColor(MgBurstGain, MgBurstGain, MgBurstGain), Id);
			F.Cell = static_cast<uint8>(MgBurstTake(Seed, K));
			F.bFront = bFront;
			F.Axis = Dir.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
			F.Anchor = Anchor;
			F.MinPx = Config.FlashMinPx;
			F.Read = Config.ReadPrimary;
			++NumMgPulses;
			NumMgAnchored += Anchor != INDEX_NONE ? 1 : 0;
			continue;
		}
		if (bFlip)
		{
			// The clip's tile is a little longer than the flame (its foot sits near the bottom edge): flash_m is the flame.
			FParticle& F = AddFlip(Book, At, Dir, T, BookArt[static_cast<int32>(Book)].ClipS, Size * 1.1f, Size * 1.1f,
				FLinearColor(FlipFlashGain, FlipFlashGain, FlipFlashGain), Id);
			F.MinPx = Config.FlashMinPx;
			F.Read = Config.ReadPrimary;
			// #1344: a hot core at the clip's foot, so the flame reads as a point of light at 40-80 m (the clip's flame is a few
			// pixels of a tile that has a margin).
			FParticle& Hot = Add(EKind::Glow, Tip, T, M.FlashS, Size * 0.8f, Size * 0.5f, WarmFlash * (FlashGlow * FlashCoreGlow), Id);
			Hot.MinPx = Config.FlashMinPx * 0.7f;
			Hot.Read = Config.ReadPrimary;
			continue;
		}
		FParticle& F = Add(EKind::Flash, Tip, T, M.FlashS, Size, Size * 0.7f, WarmFlash * FlashGlow, Id);
		F.Roll = R.FRandRange(0.f, 360.f);
		F.MinPx = Config.FlashMinPx;
		F.Read = Config.ReadPrimary;
		FParticle& Core = Add(EKind::Glow, Tip, T, M.FlashS, Size * 0.6f, Size * 0.4f, WarmFlash * FlashGlow * 0.6f, Id);
		Core.MinPx = Config.FlashMinPx * 0.6f;
		Core.Read = Config.ReadPrimary;
	}
	// One dim glow over the whole burst and a moment after it (#341): a 0.05 s flash is 3 frames, the afterglow makes
	// the firing position read in a still.
	FParticle& After = Add(EKind::Glow, Tip, Time, BurstEnd - Time + Config.MuzzleAfterglowS, M.FlashM * CmPerMetre * 0.8f,
		M.FlashM * CmPerMetre * 0.5f, WarmFlash * (FlashGlow * MuzzleAfterglowGlow), Id);
	After.MinPx = Config.FlashMinPx * 0.6f;
	After.Read = Config.ReadPrimary;
	if (M.bLight && !IsFar())
	{
		LightRequests.Add({Tip, Time, BurstEnd - Time, 4.f * M.FlashM * CmPerMetre, MuzzleLightCandela * M.FlashM, false});
	}
	const float Smoke = M.SmokeM * CmPerMetre;
	ReadTag = ReadSmoke;
	if (Class.Name == TEXT("tank_gun"))
	{
		if (BoreReady())
		{
			// #1081: Codex's ground dust ring and muzzle gas in place of the domes and puffs below, once per shot, laid along the
			// barrel as drawn. A tank with no measured barrel blasts from a lip BoreFallbackLipCm along the line of fire.
			NumBoreBarrel += BarrelPivot ? 1 : 0;
			Bore(BarrelPivot ? *BarrelPivot : At, BarrelPivot ? At : At + Dir * BoreFallbackLipCm, Time, Seed, Id);
			return;
		}
		// The blast lifts a low dust ring around the vehicle (3.5), fading over 3 s.
		const FVector Base(At.X, At.Y, At.Z - MuzzleUpCm[1] + 60.f);
		if (FlipsReady())
		{
			// #904: from above, the dust the blast throws up round the hull is what says a tank fired (#957's frames showed
			// nothing once the flash had gone). Codex's ground-hugging dust dome, BlastDomes of them round the hull and one
			// pushed out under the muzzle, and the muzzle gas: two dust bursts down the line of fire.
			const FVector Ground0(At.X, At.Y, At.Z - MuzzleUpCm[1]);
			const FVector Flat = FVector(Dir.X, Dir.Y, 0.f).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
			const float DomeClipS = BookArt[static_cast<int32>(EBook::BlastDust)].ClipS;
			for (int32 K = 0; K <= BlastDomes; ++K)
			{
				const float A = K * UE_TWO_PI / BlastDomes + R.FRandRange(-0.3f, 0.3f);
				const FVector Off = K == BlastDomes ? Flat * BlastDomeRingCm * 2.f
					: FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * BlastDomeRingCm * R.FRandRange(0.8f, 1.2f);
				const float Across = BlastDomeCm * R.FRandRange(0.85f, 1.15f);
				FParticle& D = AddFlip(EBook::BlastDust, Ground0 + Off, FVector::UpVector, Time, DomeClipS * R.FRandRange(0.9f, 1.1f),
					Across, Across, FLinearColor::White, Id);
				D.Read = Config.ReadBlast;
				D.bFastStart = true; // the clip's dome grows over most of 3.8 s; a blast's dust is out in a fraction of one
			}
			for (int32 K = 0; K < 2; ++K)
			{
				const float Across = Smoke * (K == 0 ? 0.6f : 0.85f);
				FParticle& G = AddFlip(EBook::PuffDust, Tip + Dir * (Smoke * (0.35f + 0.5f * K)) - FVector(0, 0, Across * 0.3f),
					FVector::UpVector, Time + 0.03f * K, BookArt[static_cast<int32>(EBook::PuffDust)].ClipS * FlipPuffHoldX * 1.5f,
					Across, Across, FLinearColor(0.9f, 0.9f, 0.88f), Id);
				G.Read = Config.ReadBlast;
			}
			return;
		}
		for (int32 K = 0; K < 10; ++K)
		{
			const FVector Out = FVector(FMath::Cos(K * UE_TWO_PI / 10.f), FMath::Sin(K * UE_TWO_PI / 10.f), 0.f);
			FParticle& P = Add(EKind::Puff, Base + Out * 150.f, Time, 3.f * R.FRandRange(0.8f, 1.1f), 200.f, Smoke * 0.6f,
				FLinearColor(0.30f, 0.26f, 0.2f), Id);
			P.Vel = Out * Smoke * 2.f + Dir * 250.f;
			P.Drag = 2.5f;
			P.Alpha0 = 0.6f;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
			P.Read = Config.ReadBlast; // 7.5: the tank gun's dust ring is sized by 3.5 already
		}
		return;
	}
	if (HasMotor(Class.Name))
	{
		Backblast(At, Dir, Time, Seed); // #819
	}
	const bool bBack = Class.Name == TEXT("rocket");
	const int32 Count = Class.Name == TEXT("rocket") || Class.Name == TEXT("missile") ? 5 : 1;
	for (int32 K = 0; K < Count; ++K)
	{
		const FVector Start = bBack ? At - Dir * (50.f + 60.f * K) : Tip;
		// Small-arms smoke hangs (muzzle_haze.life_s) and spreads: a squad that keeps firing sits in a thin haze (#341).
		// Rocket and missile clouds are combat-vfx.md 3.5's fixed exception (5 puffs, 55 % alpha, full smoke_m, 1.5 s),
		// not readability data.
		const float Life = Count > 1 ? 1.5f : Config.HazeLifeS;
		FParticle& P = Add(EKind::Puff, Start, Time, Life * R.FRandRange(0.8f, 1.2f), Smoke * 0.3f, Smoke * (Count > 1 ? 1.f : Config.HazeGrowX),
			MuzzleSmoke, Id);
		P.Vel = (bBack ? -Dir * 600.f : Dir * 120.f) + RandomUnit(R) * 40.f + FVector(0, 0, 25.f);
		P.Drag = 2.f;
		P.Alpha0 = Count > 1 ? 0.55f : Config.HazeAlpha;
		P.FadeIn = Count > 1 ? 0.05f : 0.02f;
		P.Cell = static_cast<uint8>(R.RandRange(0, 3));
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-8.f, 8.f);
		P.Read = Count > 1 ? Config.ReadSecondary : Config.ReadPrimary;
	}
	if (Count == 1 && Config.MuzzlePuffLifeS > 0.f)
	{
		// #1344: the gun smoke puff over the thin haze (muzzle_puff): denser, pushed out along the line of fire and gone in about a
		// second, so a man who fired a moment ago still shows it in a still.
		FParticle& P = Add(EKind::Puff, Tip, Time + 0.01f, Config.MuzzlePuffLifeS * R.FRandRange(0.85f, 1.15f), Smoke * 0.5f,
			Smoke * Config.MuzzlePuffGrowX, MuzzleSmoke * 1.4f, Id);
		P.Vel = Dir * 220.f + FVector(0, 0, 30.f);
		P.Drag = 3.f;
		P.Alpha0 = Config.MuzzlePuffAlpha;
		P.FadeIn = 0.05f;
		P.Cell = static_cast<uint8>(R.RandRange(0, 3));
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-20.f, 20.f);
		P.Read = Config.ReadPrimary;
	}
}

void UContentionVfxComponent::ImpactPuff(const FString& Surface, float Scale, const FVector& At, float Time, ERung Rung, uint32 Seed)
{
	const FPuffLook& S = Config.SurfaceOf(Surface);
	const float SizeM = S.PuffM * Scale;
	if (IsFar() && SizeM < 1.f)
	{
		return; // soldier-level detail, under a pixel there (4.4)
	}
	const uint32 Id = Admit(EPool::Impacts, Rung, At, Time + S.LifeS, Time);
	if (Id == 0)
	{
		return;
	}
	++NumImpacts;
	TGuardValue<uint8> Tag(ReadTag, ReadImpact);
	FRandomStream R(static_cast<int32>(Seed));
	const float Size = SizeM * CmPerMetre;
	// Codex's impact clips (#904) by the surface's look; the tint shifts the brick clip toward grey stone and concrete.
	const bool bFlip = FlipsReady() && S.Look != TEXT("water");
	// #1046: open ground (soil, mud, a dirt track) kicks up Codex's dust_burst: soft, low and wide, thinning out within about a
	// second, leaned and carried by the wind, no two the same. puff_dirt there was a dense round ball, the same every hit.
	// #1344: masonry and paving do too, in their own grey: the brick clip there is red whatever its tint, so rounds on a cobbled
	// verge left red balls.
	const bool bMasonry = S.Look == TEXT("stone") || S.Look == TEXT("concrete") || S.Look == TEXT("asphalt") || S.Look == TEXT("plaster");
	const bool bDustBurst = (bMasonry || S.Look == TEXT("soil") || S.Look == TEXT("mud") || S.Look == TEXT("dust"))
		&& CVarFxDust.GetValueOnGameThread() != 0;
	const FVector Wind = WindCmps();
	if (bFlip && bDustBurst)
	{
		const FDustKick K = DustKick(R, Size, Wind);
		// The surface's colour, lifted a little toward pale dust, over the atlas's cream (clamped); the material darkens the foot.
		FParticle& P = AddFlip(EBook::DustBurst, At, K.Axis, Time, K.LifeS, K.TileCm, K.TileCm, DustKickTint(S.Colour, K.Shade, Config), Id);
		P.FlipX = K.FlipX;
		P.Vel = K.Drift;
		P.bFastStart = true; // bursts out, then hangs and thins
		P.FadeIn = 0.03f;
		P.Read = Config.ReadPrimary;
	}
	else if (bFlip)
	{
		const FString& L = S.Look;
		const bool bMetal = L == TEXT("metal");
		const bool bLeaf = L == TEXT("foliage");
		const EBook Book = bMetal ? EBook::PuffMetal : bLeaf ? EBook::PuffWood : bMasonry ? EBook::PuffBrick
			: L == TEXT("dust") ? EBook::PuffDust : EBook::PuffDirt;
		const FLinearColor Tint = bLeaf ? FLinearColor(0.85f, 0.95f, 0.7f)
			: L == TEXT("plaster")     ? FLinearColor(1.f, 0.95f, 0.9f)
			: bMasonry                 ? FLinearColor(0.75f, 0.82f, 0.9f)
									   : FLinearColor::White;
		// The clip's tile holds the whole puff with a margin: twice the data's puff size across.
		const float Across = Size * 2.f * R.FRandRange(0.85f, 1.15f);
		FParticle& P = AddFlip(Book, At, FVector::UpVector, Time, BookArt[static_cast<int32>(Book)].ClipS * FlipPuffHoldX, Across,
			Across, Tint, Id);
		P.Read = Config.ReadPrimary;
	}
	if (S.Look == TEXT("metal"))
	{
		Sparks(At, 6 + static_cast<int32>(Scale * 2.f), 700.f, 6.f * FMath::Sqrt(Scale), Time, Id, R);
		return;
	}
	if (S.Look == TEXT("water"))
	{
		for (int32 K = 0; K < 3; ++K)
		{
			FParticle& P = Add(EKind::Puff, At, Time, S.LifeS * R.FRandRange(0.7f, 1.f), Size * 0.4f, Size * 1.2f, S.Colour, Id);
			P.Vel = FVector(R.FRandRange(-0.3f, 0.3f), R.FRandRange(-0.3f, 0.3f), 1.f) * Size * 3.f / 0.35f * R.FRandRange(0.6f, 1.f);
			P.Gravity = 980.f;
			P.Alpha0 = 0.8f;
			P.Cell = static_cast<uint8>(K);
			P.Read = Config.ReadPrimary;
		}
		return;
	}
	// The puff grows with its drawn size (ReadScale), so it is thrown up as far in proportion (#341).
	const float Spread = FMath::Sqrt(ReadScaleAt(At));
	const FLinearColor Dust = ImpactDust(S.Colour, Config);
	if (Config.ImpactKickLifeS > 0.f)
	{
		// #1344: the kick (impact_kick): a dense spurt of the surface's pale dust thrown up where the round strikes and gone in
		// under half a second, sized by the calibre (Scale). The clip and the linger below carry the dust that hangs.
		FParticle& P = Add(EKind::Puff, At, Time, Config.ImpactKickLifeS * R.FRandRange(0.85f, 1.15f), Size * 0.5f,
			Size * Config.ImpactKickGrowX, Dust * R.FRandRange(0.95f, 1.1f), Id);
		P.Vel = FVector(R.FRandRange(-0.2f, 0.2f), R.FRandRange(-0.2f, 0.2f), 1.f) * Size * 2.5f * Spread + Wind * 0.3f;
		P.Drag = 4.f;
		P.Alpha0 = Config.ImpactKickAlpha;
		P.FadeIn = 0.03f;
		P.Cell = static_cast<uint8>(R.RandRange(0, 3));
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-30.f, 30.f);
		P.Read = Config.ReadPrimary;
	}
	const int32 PuffCount = bFlip ? 0 : Scale >= 3.f ? 5 : 3; // the clip is the puff
	for (int32 K = 0; K < PuffCount; ++K)
	{
		FParticle& P = Add(EKind::Puff, At + RandomUnit(R) * Size * 0.15f, Time, S.LifeS * R.FRandRange(0.8f, 1.2f),
			Size * 0.3f, Size * R.FRandRange(1.f, 1.5f), Dust * R.FRandRange(0.85f, 1.1f), Id);
		P.Vel = FVector(R.FRandRange(-0.5f, 0.5f), R.FRandRange(-0.5f, 0.5f), R.FRandRange(0.6f, 1.f)) * Size * 3.5f * Spread;
		P.Drag = 3.f;
		P.Gravity = 40.f;
		P.Alpha0 = ImpactAlpha;
		P.FadeIn = 0.04f;
		P.Cell = static_cast<uint8>(R.RandRange(0, 3));
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-30.f, 30.f);
		P.Read = Config.ReadPrimary;
	}
	// Thin dust left hanging where the rounds land, so a burst's fall of shot stays readable for a few seconds (#341).
	{
		FParticle& P = Add(EKind::Puff, At, Time + 0.1f, S.LifeS * Config.LingerLifeX, Size * 0.8f, Size * Config.LingerGrowX, Dust, Id);
		P.Vel = FVector(R.FRandRange(-0.3f, 0.3f), R.FRandRange(-0.3f, 0.3f), 0.4f) * Size * Spread + Wind * 0.5f; // drifts off (#1046)
		P.Drag = 1.f;
		P.Alpha0 = Config.LingerAlpha;
		P.FadeIn = 0.15f;
		P.Cell = static_cast<uint8>(R.RandRange(0, 3));
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-6.f, 6.f);
		P.Read = Config.ReadPrimary;
	}
	// Bits thrown out: soil clods, stone chips, leaves.
	const bool bBits = S.Look == TEXT("soil") || S.Look == TEXT("mud") || S.Look == TEXT("stone") || S.Look == TEXT("plaster")
		|| S.Look == TEXT("concrete") || S.Look == TEXT("foliage");
	if (bBits && !IsFar())
	{
		const FLinearColor Bit = S.Look == TEXT("foliage") ? S.Colour : S.Colour * 0.55f;
		for (int32 K = 0; K < 4 + static_cast<int32>(Scale); ++K)
		{
			const float B = R.FRandRange(4.f, 9.f) * FMath::Sqrt(Scale);
			FParticle& P = Add(EKind::Puff, At, Time, R.FRandRange(0.4f, 0.8f) * Spread, B, B, Bit, Id);
			P.Vel = FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), R.FRandRange(1.2f, 2.2f)) * 220.f * FMath::Sqrt(Scale) * Spread;
			P.Gravity = 980.f;
			P.Cell = static_cast<uint8>(R.RandRange(0, 3));
			P.Read = Config.ReadPrimary;
		}
	}
	if (S.Sparks > 0.f && R.FRand() < S.Sparks)
	{
		Sparks(At, R.RandRange(3, 6), 600.f, 5.f, Time, Id, R);
	}
}

void UContentionVfxComponent::Chip(const FVector& At, float Scale, float Time)
{
	// A spark of stone or plaster off the face (#1344: cover_chip, read-scaled and never under ChipMinPx).
	TGuardValue<uint8> Tag(ReadTag, ReadImpact);
	FParticle& P = Add(EKind::Glow, At, Time, Config.ChipLifeS, 30.f * Scale, 10.f, SparkColour * SparkGlow, 0);
	P.MinPx = Config.ChipMinPx;
	P.Read = Config.ReadPrimary;
}

void UContentionVfxComponent::SoftHit(const FVector& At, float Time, uint32 Seed)
{
	if (IsFar())
	{
		return;
	}
	const uint32 Id = Admit(EPool::Impacts, ERung::HitPuff, At, Time + Config.Soft.LifeS, Time);
	if (Id == 0)
	{
		return;
	}
	++NumImpacts;
	TGuardValue<uint8> Tag(ReadTag, ReadImpact);
	FRandomStream R(static_cast<int32>(Seed));
	const float Size = Config.Soft.PuffM * CmPerMetre;
	for (int32 K = 0; K < 2; ++K)
	{
		FParticle& P = Add(EKind::Puff, At, Time, Config.Soft.LifeS, Size * 0.4f, Size * 1.3f, Config.Soft.Colour, Id);
		P.Vel = RandomUnit(R) * 60.f + FVector(0, 0, 30.f);
		P.Drag = 3.f;
		P.Alpha0 = 0.6f;
		P.Cell = static_cast<uint8>(R.RandRange(0, 3));
		P.Read = Config.ReadPrimary;
	}
}

void UContentionVfxComponent::Bounce(const FVector& At, const FVector& ShotDir, float Scale, float Time, uint32 Seed)
{
	if (IsFar())
	{
		return; // ricochets and small sparks are close / tactical detail (7.1)
	}
	const uint32 Id = Admit(EPool::Impacts, ERung::HitPuff, At, Time + Config.Bounce.LifeS + 0.3f, Time);
	if (Id == 0)
	{
		return;
	}
	++NumImpacts;
	TGuardValue<uint8> Tag(ReadTag, ReadImpact);
	FRandomStream R(static_cast<int32>(Seed));
	const float Size = Config.Bounce.PuffM * Scale * CmPerMetre;
	FParticle& Spark = Add(EKind::Glow, At, Time, Config.Bounce.LifeS, Size, Size * 0.3f, Config.Bounce.Colour * SparkGlow, Id);
	Spark.MinPx = 2.f;
	Spark.Read = Config.ReadPrimary;
	Sparks(At, 8, 900.f, 6.f, Time, Id, R);
	if (R.FRand() < Config.Bounce.Ricochet)
	{
		// 3.3: 20-60 m, deflected 20-60 degrees off the shot line and 5-30 degrees up, half bright, 0.3 s.
		const float Side = R.FRandRange(20.f, 60.f) * (R.FRand() < 0.5f ? -1.f : 1.f);
		const FVector Flat = FVector(ShotDir.X, ShotDir.Y, 0.f).GetSafeNormal().RotateAngleAxis(Side, FVector::UpVector);
		const FVector Dir = Flat.RotateAngleAxis(-R.FRandRange(5.f, 30.f), FVector::CrossProduct(Flat, FVector::UpVector).GetSafeNormal());
		const float Len = R.FRandRange(20.f, 60.f) * CmPerMetre;
		AddTracer(At, At + Dir.GetSafeNormal() * Len, Time, Time + 0.3f, 400.f, 5.f, SparkColour * (TracerGlow * 0.5f), Id);
	}
}

namespace
{
// A penetration's smoke puff (4.2): dark, rising out of the hole and spreading. Its random draws in a fixed order (#1059).
constexpr float VentPuffLifeS = 2.f;
constexpr float VentPuffCm[2] = {80.f, 300.f}; // at birth, at death
const FLinearColor VentSmoke(0.06f, 0.06f, 0.06f);
constexpr float VentOutCm = 20.f; // a vent puff starts this far off the plate, away from the hull's centre, and VentLiftCm up
constexpr float VentLiftCm = 20.f;
constexpr uint32 VentSalt = 0x5E17u; // the vent's own stream, apart from the strike's flash and sparks
FVector VentPuffVelocity(FRandomStream& R)
{
	const float X = R.FRandRange(-20.f, 20.f);
	const float Y = R.FRandRange(-20.f, 20.f);
	const float Z = R.FRandRange(120.f, 200.f);
	return FVector(X, Y, Z);
}
} // namespace

void UContentionVfxComponent::Penetration(const FVector& At, float Scale, float Time, uint32 Seed, uint32 Target)
{
	const uint32 Id = Admit(EPool::Impacts, ERung::Never, At, Time + Config.Penetration.SmokeS, Time);
	++NumImpacts;
	FRandomStream R(static_cast<int32>(Seed));
	const float Size = Config.Penetration.PuffM * Scale * CmPerMetre;
	FParticle& F = Add(EKind::Glow, At, Time, Config.Penetration.LifeS, Size, Size * 0.5f, Config.Penetration.Colour * FireballGlow, Id);
	F.MinPx = Config.FlashMinPx * 2.f;
	F.Read = Config.ReadSecondary;
	Sparks(At, 10, 1200.f, 8.f, Time, Id, R);
	// A wisp of dark smoke out of the hull for smoke_s (4.2). #907 step 5: out of the hole on the vehicle as it is drawn when each
	// puff is let out (EmitVents), so a vehicle that drives on does not leave its smoke standing where it was struck.
	FTransform Frame;
	FBox Hull;
	if (Target != UINT32_MAX && BattleView && BattleView->GetVehicleHull(Target, Frame, Hull))
	{
		FVent& V = Vents.AddDefaulted_GetRef();
		V.Target = Target;
		V.Local = Frame.InverseTransformPosition(At);
		const FVector Away = FVector(V.Local.X - Hull.GetCenter().X, V.Local.Y - Hull.GetCenter().Y, 0.0).GetSafeNormal();
		V.Out = Away * VentOutCm + FVector(0.f, 0.f, VentLiftCm);
		V.Start = Time;
		V.Effect = Id;
		V.Random.Initialize(static_cast<int32>(HashCombine(Seed, VentSalt)));
		++NumVents;
	}
	else
	{
		for (int32 K = 0; K < VentPuffs; ++K)
		{
			FParticle& P = Add(EKind::Puff, At + FVector(0, 0, 60.f), Time + VentPuffDueS(K, Config.Penetration.SmokeS), VentPuffLifeS,
				VentPuffCm[0], VentPuffCm[1], VentSmoke, Id);
			P.Vel = VentPuffVelocity(R);
			P.Drag = 0.5f;
			P.Alpha0 = 0.7f;
			P.FadeIn = 0.1f;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
			P.Read = Config.ReadSecondary;
		}
	}
	LightRequests.Add({At, Time, 0.2f, 6.f * Scale * CmPerMetre, BlastLightCandela * 0.3f, true});
}

void UContentionVfxComponent::EmitVents(float Now)
{
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	for (int32 I = Vents.Num() - 1; I >= 0; --I)
	{
		FVent& V = Vents[I];
		if (Now < V.Start + VentPuffDueS(V.Emitted, Config.Penetration.SmokeS))
		{
			continue; // not due yet (a round still in flight, or between puffs)
		}
		// Never sample a vehicle the player does not see (its smoke would show where it went); one no longer drawn has no hole.
		FTransform Frame;
		FBox Hull;
		if (!Sim || V.Target >= Sim->soldierCount()
			|| !ContentionFog::IsShown(*Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), V.Target)
			|| !BattleView->GetVehicleHull(V.Target, Frame, Hull))
		{
			++NumVentsStopped;
			Vents.RemoveAtSwap(I);
			continue;
		}
		const FVector Hole = Frame.TransformPosition(V.Local + V.Out);
		for (; V.Emitted < VentPuffs && Now >= V.Start + VentPuffDueS(V.Emitted, Config.Penetration.SmokeS); ++V.Emitted)
		{
			FParticle& P = Add(EKind::Puff, Hole, Now, VentPuffLifeS, VentPuffCm[0], VentPuffCm[1], VentSmoke, V.Effect);
			P.Vel = VentPuffVelocity(V.Random);
			P.Drag = 0.5f;
			P.Alpha0 = 0.7f;
			P.FadeIn = 0.1f;
			P.Cell = static_cast<uint8>(V.Emitted % 4);
			P.Roll = V.Random.FRandRange(0.f, 360.f);
			P.Read = Config.ReadSecondary;
			++NumVentPuffs;
		}
		if (V.Emitted >= VentPuffs)
		{
			Vents.RemoveAtSwap(I);
		}
	}
}

TOptional<FVector> UContentionVfxComponent::HullHit(TConstArrayView<CombatEvent> Events, int32 HitIndex, const FVector& From,
	FVector* OutNormal) const
{
	const int32 A = SimArmourIndex(Events, HitIndex);
	FTransform Frame;
	FBox Hull;
	const simcore::World& Sim = *Subsystem->GetSim();
	if (A == INDEX_NONE || !Events[A].contact.hit || !BattleView
		|| !ContentionFog::IsShown(Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), Events[A].target)
		|| !BattleView->GetVehicleHull(Events[A].target, Frame, Hull))
	{
		return {}; // a hidden vehicle's hits stay at the aim point: its drawn heading is not shown
	}
	const simcore::HullContact Contact = Events[A].contact;
	// The aim height (AimUpCm) is above the drawn ground, the vehicle frame's origin.
	const TOptional<FVector> Local = HullContactLocal(Hull, Contact.facing, Contact.side, Frame.InverseTransformPosition(From), AimUpCm[1]);
	if (!Local)
	{
		return {};
	}
	if (OutNormal)
	{
		// The frame is the view's Vehicle scene component (MakeVehicle: NewObject<USceneComponent>, never scaled), so its
		// rotation alone carries the face normal; no mirrored axis to correct for.
		*OutNormal = Frame.TransformVectorNoScale(HullFaceNormalLocal(Contact.facing, Contact.side));
	}
	return Frame.TransformPosition(*Local);
}

TOptional<FVector> UContentionVfxComponent::PlateHit(TConstArrayView<CombatEvent> Events, int32 HitIndex, const FVector& From,
	const FVector& Wear, const FVector& WearNormal, float At)
{
	const int32 A = SimArmourIndex(Events, HitIndex);
	if (A == INDEX_NONE || !BattleView || WearNormal.IsNearlyZero())
	{
		return {};
	}
	// HullHit already required a confirmed contact on a vehicle the local player sees.
	return BattleView->QueuePlateHit(Events[A].target, From, Wear, WearNormal, Events[A].type == CombatEventType::Penetration,
		PlateLossAdmitted(Events, A), At);
}

bool UContentionVfxComponent::Linger(const FVector& At, float Time, float LifeS, float Size0, float Size1,
	const FLinearColor& Colour, float Alpha, float RiseCmps, float Read, FRandomStream& R)
{
	if (LingerLive >= LingerCap)
	{
		return false;
	}
	++LingerLive; // counted again from the live list every frame (Render)
	// Effect 0: outside the pools, so the eviction of an old blast does not wipe the smoke it left.
	FParticle& P = Add(EKind::Puff, At, Time, LifeS * R.FRandRange(0.8f, 1.2f), Size0, Size1, Colour * R.FRandRange(0.85f, 1.1f), 0);
	const FVector Drift = ContentionCoords::ToWorld(SmokeDriftXMps, SmokeDriftYMps) - ContentionCoords::ToWorld(0.f, 0.f);
	P.Vel = Drift * R.FRandRange(0.7f, 1.3f) + FVector(R.FRandRange(-15.f, 15.f), R.FRandRange(-15.f, 15.f), RiseCmps);
	P.Alpha0 = Alpha;
	P.FadeIn = FMath::Min(0.15f, LingerFadeInS / P.Life); // a fraction of the life: a 9 s streak puff is there within 0.25 s
	P.Cell = static_cast<uint8>(R.RandRange(0, 3));
	P.Roll = R.FRandRange(0.f, 360.f);
	P.Spin = R.FRandRange(-4.f, 4.f);
	P.Read = Read;
	P.bLinger = true;
	return true;
}

bool UContentionVfxComponent::LayTrail(const FVector& At, const FVector& Dir, float Time, float SpacingCm, FRandomStream& R)
{
	if (LingerLive >= LingerCap)
	{
		return false;
	}
	++LingerLive; // counted again from the live list every frame (Render)
	const FTrailPuff T = TrailPuff(R, SpacingCm, WindCmps());
	FParticle& P = Add(EKind::Puff, At, Time, T.LifeS, T.Width0Cm, T.Width1Cm, StreakSmoke * T.Shade, 0);
	P.Vel = T.Drift;
	P.Alpha0 = T.Alpha;
	P.FadeIn = FMath::Min(0.15f, LingerFadeInS / P.Life);
	P.Cell = static_cast<uint8>(R.RandRange(0, 3));
	P.Roll = R.FRandRange(0.f, 360.f); // seen end on only
	P.Read = Config.ReadSecondary;
	P.bLinger = true;
	P.bTrail = true;
	P.ExtraCm = T.ExtraCm;
	P.Along = Dir.RotateAngleAxis(T.YawDeg, FVector::UpVector).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	return true;
}

void UContentionVfxComponent::Backblast(const FVector& At, const FVector& Dir, float Time, uint32 Seed)
{
	// The motor lights in the tube: a flash out of the back, a cone of dust and grit blown along the ground behind, and the
	// launch cloud left hanging over the firing point, which gives the position away for a while.
	FRandomStream R(static_cast<int32>(HashCombine(Seed, 0xB4C6u)));
	const FVector Back = -FVector(Dir.X, Dir.Y, 0.f).GetSafeNormal();
	const FVector Rear = At + Back * 80.f;
	FParticle& F = Add(EKind::Glow, Rear, Time, 0.12f, 220.f, 320.f, WarmFlash * FireballGlow, 0);
	F.MinPx = Config.FlashMinPx;
	F.Read = Config.ReadSecondary;
	const FVector Low(At.X, At.Y, Ground(ContentionCoords::ToSim(At)).Z + 40.f);
	for (int32 K = 0; K < 8; ++K)
	{
		const FVector Out = Back.RotateAngleAxis(R.FRandRange(-25.f, 25.f), FVector::UpVector);
		FParticle& P = Add(EKind::Puff, Low + Back * 120.f, Time + 0.02f * K, R.FRandRange(1.5f, 2.5f), 80.f, 420.f,
			FLinearColor(0.34f, 0.30f, 0.24f), 0);
		P.Vel = Out * R.FRandRange(900.f, 1600.f) + FVector(0, 0, R.FRandRange(40.f, 160.f));
		P.Drag = 2.5f;
		P.Alpha0 = 0.75f;
		P.FadeIn = 0.03f;
		P.Cell = static_cast<uint8>(K % 4);
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Read = Config.ReadSecondary;
	}
	for (int32 K = 0; K < 3; ++K)
	{
		Linger(Low + Back * R.FRandRange(150.f, 450.f), Time + 0.3f, 10.f, 250.f, 700.f, StreakSmoke, 0.35f, 25.f, Config.ReadSecondary, R);
	}
}

void UContentionVfxComponent::WindowPuff(const FString& WeaponId, const FVector& At, float Time, uint32 Seed)
{
	const FBlast& B = Config.BlastOf(WeaponId);
	const uint32 Id = Admit(EPool::Blasts, ERung::Never, At, Time + B.ColumnS, Time);
	++NumBlasts;
	FRandomStream R(static_cast<int32>(Seed));
	const FLinearColor Dust = ColumnSoil(Config.SurfaceOf(TEXT("building")).Colour, true, Config);
	const FVector Base = At + FVector(0, 0, 30.f);
	const float FlashCm = FMath::Max(B.FlashM * CmPerMetre * 0.6f, PxToCm(At, Config.BlastFlashMinPx));
	Add(EKind::Glow, Base, Time, 0.1f, FlashCm * 1.2f, FlashCm * 1.5f, FLinearColor(1.f, 0.7f, 0.4f) * FireballGlow, Id);
	const float Width = B.ColumnM * CmPerMetre * 0.4f;
	for (int32 K = 0; K < 8; ++K)
	{
		FParticle& P = Add(EKind::Puff, Base + FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), 0.f) * 20.f,
			Time + R.FRandRange(0.f, 0.05f), B.ColumnS * R.FRandRange(0.7f, 1.2f), Width * 0.3f, Width, Dust * R.FRandRange(0.7f, 1.1f), Id);
		P.Vel = FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), R.FRandRange(0.2f, 0.8f)) * Width * 2.f;
		P.Drag = 2.5f;
		P.Gravity = 30.f;
		P.Alpha0 = ColumnAlpha;
		P.Read = Config.ReadBlast;
		P.FadeIn = 0.02f;
		P.Cell = static_cast<uint8>(K % 4);
		P.Roll = R.FRandRange(0.f, 360.f);
	}
	Linger(Base, Time + 0.2f, 6.f, Width * 0.6f, Width * 1.6f, StreakSmoke, 0.3f, 25.f, Config.ReadSecondary, R);
}

bool UContentionVfxComponent::BlastFace(TConstArrayView<CombatEvent> Events, int32 ImpactIndex, FVector& OutAt, FVector& OutFace) const
{
	const int32 Hit = BuildingHitOf(Events, ImpactIndex);
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const AContentionMapView* Map = Subsystem ? Subsystem->GetMapView() : nullptr;
	if (Hit == INDEX_NONE || !Sim || !Map || Events[Hit].building >= Sim->buildingCount())
	{
		return false;
	}
	const CombatEvent& E = Events[Hit];
	const bool bRoof = E.sectionKind == simcore::HitKind::Roof;
	if (!Map->BuildingSurfacePoint(E.building, bRoof, FVector2f(E.at.x, E.at.y), E.storey, OutAt))
	{
		return false;
	}
	OutFace = FVector::UpVector;
	const simcore::BuildingInfo& Info = Sim->buildingInfo(E.building);
	if (!bRoof && E.face < Info.faceNormal.size())
	{
		const simcore::Vec2 N = Info.faceNormal[E.face];
		OutFace = FVector(static_cast<double>(N.x), -static_cast<double>(N.y), 0.0).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector); // sim y is world -Y
	}
	return true;
}

void UContentionVfxComponent::BlastBurst(const FBlast& B, const FBlastWeight& W, const FString& Surface, const FVector& At, float Time,
	uint32 Effect, uint32 Seed, const FVector* Face, bool bNiagara)
{
	FRandomStream R(static_cast<int32>(HashCombine(Seed, BurstSalt)));
	const FPuffLook& Look = Config.SurfaceOf(Surface.IsEmpty() ? FString(TEXT("open")) : Surface);
	// Only a building or a wall throws masonry: under grass, a road or the village's "urban" cells (concrete, for small arms) is earth.
	const bool bMasonry = Face || Surface == TEXT("building") || Surface == TEXT("wall");
	const FVector Up = Face ? (*Face + FVector(0, 0, 0.7f)).GetSafeNormal() : FVector::UpVector; // off a wall: out and up
	const FVector Base = At + (Face ? *Face * 40.f : FVector(0, 0, 30.f));
	const float FlashCm = FMath::Max(B.FlashM * CmPerMetre, PxToCm(At, Config.BlastFlashMinPx));
	const float ColumnCm = B.ColumnM * CmPerMetre;
	const FLinearColor Dust = ImpactDust(Look.Colour, Config);

	// 1. The flash: a white core and a wide orange glow for a tenth of a second or two, then a short fire-coloured afterglow; the light
	// it throws on the ground, the walls and the men.
	{
		TGuardValue<uint8> Tag(ReadTag, ReadBlastFlash);
		const FVector Mid = Base + Up * FlashCm * 0.35f;
		Add(EKind::Glow, Mid, Time, BurstFlashS, FlashCm * 2.f, FlashCm * 2.8f, Fireball * (FireballGlow * 1.6f), Effect).Read = Config.ReadBlast;
		Add(EKind::Glow, Mid, Time, BurstFlashS, FlashCm * 1.1f, FlashCm * 1.3f, FLinearColor(1.f, 0.9f, 0.7f) * (FireballGlow * 2.5f), Effect).Read =
			Config.ReadBlast;
		FParticle& Star = Add(EKind::Flash, Mid, Time, BurstFlashS * 0.7f, FlashCm * 2.6f, FlashCm * 3.4f, Fireball * (FireballGlow * 1.5f), Effect);
		Star.Roll = R.FRandRange(0.f, 360.f);
		Star.Read = Config.ReadBlast;
		for (int32 K = 0; K < 4; ++K)
		{
			const FVector From = Mid + RandomUnit(R) * FlashCm * 0.35f; // one draw a line here: the order in an argument list is open (#1059)
			const float Life = BurstFireS * R.FRandRange(0.7f, 1.2f);
			const float Swell = FlashCm * R.FRandRange(0.8f, 1.2f);
			FParticle& P = Add(EKind::Glow, From, Time + 0.03f, Life, FlashCm * 0.5f, Swell, FLinearColor(1.f, 0.42f, 0.12f) * FireballGlow, Effect);
			P.Vel = (Up + RandomUnit(R) * 0.6f) * FlashCm * 1.5f;
			P.Drag = 3.f;
			P.Read = Config.ReadBlast;
		}
		LightRequests.Add({Base + Up * 200.f, Time, BurstLightS, 8.f * B.FlashM * CmPerMetre, BurstLightCandela * FMath::Square(B.FlashM / 3.f), true});
	}

	// 2. Jets of thrown earth: dense dark streaks up and out, up to column_m, which slow, sag and thin within the column's first half.
	{
		TGuardValue<uint8> Tag(ReadTag, ReadBlastDirt);
		constexpr int32 PerJet = 11; // enough to overlap: a jet reads as one streak, not as beads
		const FLinearColor Thrown = bMasonry ? ColumnSoil(Look.Colour, true, Config)
			: FMath::Lerp(Look.Colour * BurstSoilShade, BurstSubsoil, 0.7f); // under any surface, a paved road too, there is earth
		for (int32 J = 0; J < W.Jets; ++J)
		{
			const float Lean = J == 0 ? 0.1f : R.FRandRange(0.3f, 0.75f);
			const FVector Dir = (Up + RandomUnit(R) * Lean).GetSafeNormal();
			const float Reach = ColumnCm * (J == 0 ? 1.f : R.FRandRange(0.45f, 0.9f));
			const float Shade = R.FRandRange(0.75f, 1.2f);
			for (int32 K = 0; K < PerJet; ++K)
			{
				const float Along = (K + 1.f) / PerJet;
				const float Width = ColumnCm * FMath::Lerp(0.34f, 0.14f, Along); // broad at the foot, thin at the tip
				FParticle& P = Add(EKind::Puff, Base, Time + 0.02f, B.ColumnS * R.FRandRange(0.35f, 0.6f), Width * 0.4f, Width * 1.5f,
					Thrown * Shade, Effect);
				P.Vel = Dir * Reach * Along * BurstJetDrag; // v0 / drag = the reach
				P.Drag = BurstJetDrag;
				P.Gravity = 350.f;
				P.Alpha0 = 0.8f;
				P.Read = Config.ReadBlast;
				P.Cell = static_cast<uint8>(R.RandRange(0, 3));
				P.Roll = R.FRandRange(0.f, 360.f);
				P.Spin = R.FRandRange(-40.f, 40.f);
			}
		}
	}

	// 3. Chunks thrown out that land and lie: clods, or brick, plaster and tile off a building or a wall.
	if (!IsFar())
	{
		TGuardValue<uint8> Tag(ReadTag, ReadBlastChunks);
		for (int32 K = 0; K < W.Debris * 2; ++K)
		{
			FVector Dir = (Up + RandomUnit(R) * 0.8f).GetSafeNormal();
			Dir.Z = FMath::Max(Dir.Z, 0.15);
			const FVector Vel = Dir * W.DebrisMps * CmPerMetre * R.FRandRange(0.35f, 1.f);
			const float Size = R.FRandRange(12.f, 30.f) * FMath::Sqrt(B.FlashM / 3.f);
			// Where it comes down: the drawn ground there (one step: the flight to the blast's own ground picks the point).
			const float FootZ = static_cast<float>(Ground(ContentionCoords::ToSim(At)).Z);
			const FVector Down = Base + Vel * ChunkFlightS(static_cast<float>(Base.Z), static_cast<float>(Vel.Z), FootZ);
			const float RestZ = static_cast<float>(Ground(ContentionCoords::ToSim(Down)).Z);
			const float Flight = ChunkFlightS(static_cast<float>(Base.Z), static_cast<float>(Vel.Z), RestZ);
			const float Pick = R.FRand();
			const FLinearColor Chunk = !bMasonry ? FMath::Lerp(Look.Colour * 0.3f, BurstSubsoil, 0.5f) : Pick < 0.45f ? BrickChunk : Pick < 0.7f ? TileChunk : Dust * 0.8f;
			FParticle& P = Add(EKind::Puff, Base, Time, Flight + BurstChunkLieS * R.FRandRange(0.7f, 1.3f), Size, Size, Chunk, Effect);
			P.Vel = Vel;
			P.Gravity = 980.f;
			P.Alpha0 = 3.f; // solid until the last third of its life (opacity is clamped at 1)
			P.bLands = true;
			P.RestZ = RestZ;
			P.Read = Config.ReadBlast;
			P.MinPx = BurstChunkMinPx;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
			P.Spin = R.FRandRange(-300.f, 300.f);
		}
	}

	// 4. The ground shock ring: pale dust jumping off the ground in a circle that runs out ahead of everything else.
	if (bNiagara && !Face && W.ShockRingM > 0.f && W.ShockRingS > 0.f)
	{
		TGuardValue<uint8> Tag(ReadTag, ReadBlastRing);
		const float RingCm = W.ShockRingM * CmPerMetre;
		constexpr int32 Shock = 72; // overlapping and thin: one skirt of dust, not a circle of puffs
		for (int32 K = 0; K < Shock; ++K)
		{
			const float A = (K + R.FRandRange(-0.3f, 0.3f)) * UE_TWO_PI / Shock;
			const FVector Out(FMath::Cos(A), FMath::Sin(A), 0.f);
			const float Life = W.ShockRingS * R.FRandRange(2.f, 4.f);
			const float Wide = RingCm * R.FRandRange(0.18f, 0.28f);
			FParticle& P = Add(EKind::Puff, At + FVector(0, 0, 5.f) + Out * FlashCm * 0.3f, Time, Life, RingCm * 0.08f, Wide, FMath::Lerp(Dust, FLinearColor::White, 0.25f), Effect);
			// v0 / drag = the radius, 95 % of it by 3 x ring_s.
			P.Vel = Out * RingCm * R.FRandRange(0.55f, 0.9f) / W.ShockRingS;
			P.Drag = 1.f / W.ShockRingS;
			P.Alpha0 = 0.24f;
			P.Read = Config.ReadBlast;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
		}
	}

	// 5. Smoke that hangs over the strike and drifts off with the wind (the sprites' look lays its own).
	if (bNiagara)
	{
		TGuardValue<uint8> Tag(ReadTag, ReadBlastSmoke);
		const float LingerCm = W.LingerM * CmPerMetre;
		const FLinearColor Smoke = FMath::Lerp(LingerSmoke, Look.Colour * BurstSoilShade, 0.4f);
		for (int32 K = 0; K < W.LingerPuffs; ++K)
		{
			const float OffX = R.FRandRange(-0.3f, 0.3f);
			const float OffY = R.FRandRange(-0.3f, 0.3f);
			const float OffZ = R.FRandRange(0.05f, 0.4f);
			const float From = Time + R.FRandRange(0.15f, 0.8f);
			const float Rise = R.FRandRange(30.f, 70.f);
			Linger(Base + FVector(OffX, OffY, OffZ) * LingerCm, From, W.LingerS, LingerCm * 0.4f, LingerCm, Smoke, BurstSmokeAlpha, Rise, Config.ReadBlast, R);
		}
	}
}

void UContentionVfxComponent::Blast(const FString& WeaponId, const FVector& At, float Time, uint32 Seed, const FVector* Face)
{
	const FBlast& B = Config.BlastOf(WeaponId);
	const FBlastWeight W = BlastWeightOf(BlastSizeOf(WeaponId, Config.ClassOf(WeaponId).Name)); // #819
	const uint32 Id = Admit(EPool::Blasts, ERung::Never, At, Time + B.ColumnS, Time);
	++NumBlasts;
	FRandomStream R(static_cast<int32>(Seed));
	const FString Surface = SurfaceHere(ContentionCoords::ToSim(At));
	const FPuffLook& Ground = Config.SurfaceOf(Surface.IsEmpty() ? FString(TEXT("open")) : Surface); // off the map: open
	const bool bWater = Surface == TEXT("water") && !Face;
	const bool bBuilding = Face || Surface == TEXT("building");
	const float ColumnMul = Surface == TEXT("marsh") ? 0.7f : 1.f;
	// Readable at every height (7.1): flash >= 6 px, column >= 12 px tall.
	const float FlashCm = FMath::Max(B.FlashM * CmPerMetre, PxToCm(At, Config.BlastFlashMinPx));
	const float ColumnCm = B.ColumnM * CmPerMetre * ColumnMul;
	const float Grow = FMath::Max(1.f, PxToCm(At, Config.BlastColumnMinPx) / FMath::Max(1.f, ColumnCm));
	const FVector Base = At + FVector(0, 0, 30.f);

	if (!bWater)
	{
		BlastBurst(B, W, bBuilding ? FString(TEXT("building")) : Surface, At, Time, Id, Seed, Face, ShellImpactActive() && !bBuilding); // #1345
	}

	// #904: on open ground the layered Niagara impact replaces layers 1-3c below (flash, light, fireball, column, debris, dust,
	// lingering smoke); the scorch decal and the camera shake stay. Water and buildings keep the old look for now.
	if (ShellImpactActive() && !bWater && !bBuilding)
	{
		// #1116: on dry soil or asphalt that fits a plane, Codex's surface burst takes the system's dirt column, debris and ground
		// dust (its flash, fireball and lingering smoke stay); it lives as long as the scorch decal.
		const uint32 Eject = TryEject(WeaponId, B, At, Time, Seed);
		// Thrown-up subsoil is darker and wetter than the surface it came through (reference stills: brown-black columns), so the
		// surface colour is darkened here rather than lifted toward pale dust as the old sprites needed (#341).
		constexpr float SubsoilShade = 0.45f;
		FLinearColor Subsoil = Ground.Colour * SubsoilShade;
		Subsoil.A = 1.f; // FLinearColor * float scales alpha too
		// The system is built at the 81 mm mortar's size (build_vfx.py); every weapon scales it by its own column (vfx.json column_m).
		// Drained by Render; bounded so a stopped Render (Contention.Vfx 0) cannot grow it without limit. A dropped entry is an
		// effect not shown, nothing more.
		if (PendingFx.Num() < MaxPendingFx)
		{
			PendingFx.Add({Time, At, Subsoil, ColumnCm / (NiagaraBuiltColumnM * CmPerMetre), Eject != 0});
		}
		PendingDecals.Add({Time, At, B.DecalM, B.DecalS, Seed, Eject});
		if (B.Shake > 0.f)
		{
			Shakes.Add({Time, At, B});
		}
		return;
	}

	// 1. Flash: a white-orange fireball, 0.1 s, then a dull orange glow fading; a light of 8 x flash_m.
	Add(EKind::Glow, Base + FVector(0, 0, FlashCm * 0.3f), Time, 0.1f, FlashCm * 1.3f, FlashCm * 1.6f, FLinearColor(1.f, 0.7f, 0.4f) * FireballGlow, Id);
	FParticle& Star = Add(EKind::Flash, Base + FVector(0, 0, FlashCm * 0.3f), Time, 0.08f, FlashCm * 2.f, FlashCm * 2.4f, Fireball * FireballGlow, Id);
	Star.Roll = R.FRandRange(0.f, 360.f);
	Add(EKind::Glow, Base + FVector(0, 0, FlashCm * 0.4f), Time, 0.3f, FlashCm * 1.4f, FlashCm * 1.8f, Fireball * (FireballGlow * 0.25f), Id);
	LightRequests.Add({Base + FVector(0, 0, 150.f), Time, FMath::Max(0.15f, W.FireballS), 8.f * B.FlashM * CmPerMetre,
		BlastLightCandela * B.FlashM / 3.f, true});

	// 1b (#819). Fireball: a few rolling orange glows that swell and rise for fireball_s and burn out, with a sooty shell
	// born around them as they go. Not on water (a spout, not a fireball).
	if (W.FireballM > 0.f && !bWater)
	{
		++NumFireballs;
		const float BallCm = FMath::Max(W.FireballM * CmPerMetre, PxToCm(At, Config.BlastFlashMinPx));
		for (int32 K = 0; K < 5; ++K)
		{
			const FVector Off = FVector(R.FRandRange(-0.3f, 0.3f), R.FRandRange(-0.3f, 0.3f), R.FRandRange(0.1f, 0.5f)) * BallCm;
			FParticle& P = Add(EKind::Glow, Base + Off, Time + 0.02f * K, W.FireballS * R.FRandRange(0.7f, 1.2f), BallCm * 0.35f,
				BallCm * R.FRandRange(0.6f, 0.9f), FLinearColor(1.f, 0.48f, 0.16f) * FireballGlow, Id);
			P.Vel = FVector(R.FRandRange(-60.f, 60.f), R.FRandRange(-60.f, 60.f), R.FRandRange(200.f, 450.f)) * (BallCm / 300.f);
			P.Drag = 3.f;
			P.Read = Config.ReadBlast;
			P.MinPx = Config.FlashMinPx;
		}
		for (int32 K = 0; K < 4; ++K)
		{
			const FVector Off = FVector(R.FRandRange(-0.4f, 0.4f), R.FRandRange(-0.4f, 0.4f), R.FRandRange(0.3f, 0.7f)) * BallCm;
			FParticle& P = Add(EKind::Puff, Base + Off, Time + W.FireballS * 0.5f, B.ColumnS * 1.3f, BallCm * 0.5f, BallCm * 1.4f,
				FLinearColor(0.07f, 0.065f, 0.06f), Id);
			P.Vel = FVector(0, 0, R.FRandRange(150.f, 350.f)) * (BallCm / 300.f);
			P.Drag = 1.5f;
			P.Alpha0 = 0.85f;
			P.FadeIn = 0.1f;
			P.Read = Config.ReadBlast;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
			P.Spin = R.FRandRange(-15.f, 15.f);
		}
	}

	// 2. Dirt column: soil and smoke thrown up to column_m in the first 0.4 s, hanging and thinning over column_s,
	// coloured from the surface lifted toward pale dust (#341: the spec's darkened soil vanished against the grass at 100 m).
	// Water: a white spout. Buildings: grey plaster dust.
	const FLinearColor Soil = bWater ? Config.SurfaceOf(TEXT("water")).Colour
		: ColumnSoil(Ground.Colour, bBuilding, Config); // a building cell's surface is `building`
	const int32 Column = 24;
	for (int32 K = 0; K < Column; ++K)
	{
		const float Frac = R.FRandRange(0.35f, 1.f);
		const float Life = B.ColumnS * R.FRandRange(0.65f, 1.f);
		const float Width = ColumnCm * R.FRandRange(0.45f, 0.8f) * Grow;
		FParticle& P = Add(EKind::Puff, Base + FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), 0.f) * FlashCm * 0.3f,
			Time + R.FRandRange(0.f, 0.05f), Life, Width * 0.3f, Width, Soil * R.FRandRange(0.7f, 1.1f), Id);
		// v0 / drag = the height reached: drag 2.5/s gets 63 % of it by 0.4 s.
		P.Vel = FVector(R.FRandRange(-0.18f, 0.18f), R.FRandRange(-0.18f, 0.18f), 1.f) * ColumnCm * Grow * Frac * 2.5f;
		P.Drag = 2.5f;
		P.Gravity = bWater ? 400.f : 30.f;
		P.Alpha0 = ColumnAlpha;
		P.Read = Config.ReadBlast;
		P.FadeIn = 0.02f;
		P.Cell = static_cast<uint8>(K % 4);
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-20.f, 20.f);
	}
	if (!bWater)
	{
		// Smoke at the heart of the column, darker and longer.
		for (int32 K = 0; K < 3; ++K)
		{
			const float Width = ColumnCm * 0.5f * Grow;
			FParticle& P = Add(EKind::Puff, Base, Time + 0.05f, B.ColumnS * 1.2f, Width * 0.3f, Width * 1.1f,
				FLinearColor(0.16f, 0.15f, 0.14f), Id);
			P.Vel = FVector(0, 0, 1.f) * ColumnCm * Grow * (0.3f + 0.2f * K) * 2.5f;
			P.Drag = 2.5f;
			P.Alpha0 = 0.7f;
			P.Read = Config.ReadBlast;
			P.Cell = static_cast<uint8>(K);
			P.Roll = R.FRandRange(0.f, 360.f);
		}
		// Clods falling back.
		if (!IsFar())
		{
			// #819: count and top speed by size class.
			const float TopCmps = W.DebrisMps > 0.f ? W.DebrisMps * CmPerMetre : 1300.f * FMath::Sqrt(B.ColumnM / 8.f);
			for (int32 K = 0; K < (W.Debris > 0 ? W.Debris : 14); ++K)
			{
				const float Vz = R.FRandRange(0.4f, 1.f) * TopCmps;
				const float Size = R.FRandRange(10.f, 25.f) * FMath::Sqrt(B.FlashM / 3.f);
				FParticle& P = Add(EKind::Puff, Base, Time, 2.f * Vz / 980.f, Size, Size, Soil * 0.5f, Id);
				P.Vel = FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), 0.f) * 0.35f * TopCmps + FVector(0, 0, Vz);
				P.Gravity = 980.f;
				P.Cell = static_cast<uint8>(K % 4);
				P.Read = Config.ReadPrimary; // debris: a 20 cm clod is 3 px at 100 m
				P.Spin = R.FRandRange(-200.f, 200.f);
			}
		}
	}
	if (!bWater && !Face) // #1345: a round on a wall or a roof raises no ring on the ground
	{
		// 3. Dust ring: low and spreading to ring_m over 1 s, fading by column_s. None on water.
		const FLinearColor Dust = ImpactDust(Ground.Colour, Config);
		const int32 Ring = 18; // #341: overlapping, so the ring reads as one skirt of dust rather than separate blobs
		for (int32 K = 0; K < Ring; ++K)
		{
			const float A = (K + R.FRandRange(-0.3f, 0.3f)) * UE_TWO_PI / Ring;
			const FVector Out(FMath::Cos(A), FMath::Sin(A), 0.f);
			FParticle& P = Add(EKind::Puff, Base + Out * FlashCm * 0.3f, Time, B.ColumnS, 250.f * Grow,
				B.RingM * CmPerMetre * 0.6f * Grow, Dust, Id);
			P.Vel = Out * B.RingM * CmPerMetre * R.FRandRange(0.6f, 0.9f) * 2.5f * Grow + FVector(0, 0, 60.f);
			P.Drag = 2.5f;
			P.Alpha0 = 1.1f;
			P.Read = Config.ReadBlast;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
		}
		// 3b (#819). Shock ring: a thin pale ring racing out along the ground in the first fraction of a second, ahead of
		// the slow dust skirt: the overpressure lifting the dust it passes over.
		if (W.ShockRingM > 0.f && W.ShockRingS > 0.f)
		{
			const float RingCm = W.ShockRingM * CmPerMetre * Grow;
			constexpr int32 Shock = 28;
			for (int32 K = 0; K < Shock; ++K)
			{
				const float A = (K + R.FRandRange(-0.2f, 0.2f)) * UE_TWO_PI / Shock;
				const FVector Out(FMath::Cos(A), FMath::Sin(A), 0.f);
				FParticle& P = Add(EKind::Puff, Base + Out * FlashCm * 0.2f, Time, W.ShockRingS * 3.f, RingCm * 0.08f, RingCm * 0.22f,
					FMath::Lerp(Dust, FLinearColor::White, 0.35f), Id);
				// v0 = radius / ring_s with drag 1 / ring_s: it reaches ~95 % of the radius by 3 x ring_s.
				P.Vel = Out * RingCm / W.ShockRingS;
				P.Drag = 1.f / W.ShockRingS;
				P.Alpha0 = 0.55f;
				P.FadeIn = 0.02f;
				P.Read = Config.ReadBlast;
				P.Cell = static_cast<uint8>(K % 4);
				P.Roll = R.FRandRange(0.f, 360.f);
			}
		}
	}
	// 3c (#819). Lingering smoke: what is left once the column has thinned, hanging over the strike and leaning with the
	// breeze for linger_s. It outlives the blast's budget record (Linger: effect 0), so a barrage leaves a haze behind it.
	if (W.LingerPuffs > 0 && !bWater)
	{
		const float LingerCm = W.LingerM * CmPerMetre * Grow;
		const FLinearColor Smoke = bBuilding ? FMath::Lerp(LingerSmoke, ColumnSoil(Ground.Colour, true, Config), 0.5f) : LingerSmoke;
		for (int32 K = 0; K < W.LingerPuffs; ++K)
		{
			const FVector Off = FVector(R.FRandRange(-0.25f, 0.25f), R.FRandRange(-0.25f, 0.25f), R.FRandRange(0.05f, 0.4f)) * LingerCm;
			Linger(Base + Off, Time + B.ColumnS * R.FRandRange(0.3f, 0.6f), W.LingerS, LingerCm * 0.4f, LingerCm, Smoke, 0.45f,
				R.FRandRange(20.f, 50.f), Config.ReadBlast, R);
		}
	}
	// 4. Scorch decal (not on water or a building).
	if (!bWater && !bBuilding)
	{
		PendingDecals.Add({Time, At, B.DecalM, B.DecalS, Seed});
	}
	// 5. Camera shake (5.2), its amplitude measured from wherever the camera is while it plays.
	if (B.Shake > 0.f)
	{
		Shakes.Add({Time, At, B});
	}
}

namespace
{
// A building's damage dust per state 1..4 (#297): how long it hangs, and the old ring's puffs and reach (a share of the half diagonal).
constexpr int32 DiscPuffs[] = {0, 10, 26, 44, 64};
constexpr float DamageLifeS[] = {0.f, 3.5f, 5.f, 6.5f, 8.f};
constexpr float DiscReach[] = {0.f, 0.45f, 0.7f, 0.9f, 1.f};
} // namespace

int32 UContentionVfxComponent::DiscDust(const FVector& At, float RadiusCm, int32 State, float Time, FRandomStream& R,
	const FLinearColor& First, const FLinearColor& Then, int32 FirstPuffs, uint32 Effect)
{
	State = FMath::Clamp(State, 1, 4);
	const FVector Base = At + FVector(0, 0, 100.f);
	const float Grow = FMath::Max(1.f, PxToCm(At, Config.BlastColumnMinPx) / FMath::Max(1.f, RadiusCm * 0.5f));
	for (int32 K = 0; K < DiscPuffs[State]; ++K)
	{
		const float A = R.FRandRange(0.f, UE_TWO_PI);
		const float D = RadiusCm * FMath::Sqrt(R.FRand());
		const float Size = RadiusCm * R.FRandRange(0.35f, 0.7f) * Grow;
		const bool bFirst = K < FirstPuffs;
		FParticle& P = Add(EKind::Puff, Base + FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * D, Time + R.FRandRange(0.f, 0.4f) + (bFirst ? 0.f : 0.5f),
			DamageLifeS[State] * R.FRandRange(0.7f, 1.3f), Size * 0.4f, Size, (bFirst ? First : Then) * R.FRandRange(0.85f, 1.1f), Effect);
		P.Vel = FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * RadiusCm * 0.25f + FVector(0, 0, R.FRandRange(150.f, 450.f) * (0.5f + 0.25f * State));
		P.Drag = 0.9f;
		P.Gravity = 0.f;
		P.Alpha0 = 0.85f;
		P.FadeIn = 0.05f;
		P.Read = Config.ReadBlast;
		P.Cell = static_cast<uint8>(K % 4);
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-15.f, 15.f);
	}
	return DiscPuffs[State];
}

int32 UContentionVfxComponent::BuildingDamaged(const FVector& At, float RadiusM, int32 State, float Time, uint32 Seed,
	TConstArrayView<FLinearColor> DustColours, TConstArrayView<ContentionCollapseDust::FRoll> Rolls)
{
	// A building reaching damage state `State` (1..4, #297): dust rolling out of its failed walls, more of it, further and longer
	// for each state, the dark core of what burns in it from state 3 and falling plaster and brick from state 2. Cosmetic; the
	// sim's state change is the cause, and the sim's faces say which walls failed (#1227, ContentionCollapseDust).
	State = FMath::Clamp(State, 1, 4);
	const float LifeS = DamageLifeS[State];
	const float EndTime = Time + LifeS * 1.3f;
	const uint32 Id = Admit(EPool::Blasts, ERung::Never, At, EndTime, Time);
	++NumBlasts;
	FRandomStream R(static_cast<int32>(Seed));
	const FVector Base = At + FVector(0, 0, 100.f);
	const float RadiusCm = RadiusM * DiscReach[State] * CmPerMetre;
	// #713: the skin's dust first, then the structure's (one colour: all of it); vfx.json's building plaster without a record.
	const FLinearColor First = ImpactDust(DustColours.IsEmpty() ? Config.SurfaceOf(TEXT("building")).Colour : DustColours[0], Config);
	const FLinearColor Then = DustColours.IsEmpty() ? First : ImpactDust(DustColours.Last(), Config);
	const FLinearColor Dust = Then; // what falls
	const bool bTwo = DustColours.Num() > 1;
	const int32 Mode = CVarCollapseDust.GetValueOnGameThread();
	int32 Laid = 0;
	if (Mode == 0)
	{
		Laid = DiscDust(At, RadiusCm, State, Time, R, First, Then, bTwo ? DiscPuffs[State] / 2 : DiscPuffs[State], Id);
	}
	else
	{
		// #1227: low overlapping rolls along the failed spans, each rolling out along its wall's normal and slowing on the ground
		// (about Push x 2 m out); with two colours each site rolls the skin's, then half a second later and further the structure's.
		// Mode 2 draws them in the smoke screens' lit grey clip, leaning out from the wall.
		// Mode 3 (#1249 trial): in Codex's low rolling screen clip, when it is built (else as mode 2).
		const bool bClip = (Mode == 2 || Mode == 3) && FlipsReady() && ScreenSmoke;
		const bool bBank = bClip && Mode == 3 && BankSmoke;
		const float Push = 0.6f + 0.2f * State;
		const float ClipTint = CVarSmokeScreenTint.GetValueOnGameThread() / GreyAtlasMean;
		for (int32 K = 0; K < Rolls.Num(); ++K)
		{
			const ContentionCollapseDust::FRoll& Roll = Rolls[K];
			for (int32 Pass = 0; Pass < (bTwo ? 2 : 1); ++Pass)
			{
				const bool bThen = Pass == 1;
				const float Size = ContentionCollapseDust::RollSizeM(Roll.StepCm / CmPerMetre, State) * CmPerMetre * R.FRandRange(0.85f, 1.15f)
					* (bThen ? 1.15f : 1.f);
				const float Born = Time + R.FRandRange(0.f, 0.3f) + (bThen ? 0.5f : 0.f);
				const float Life = LifeS * R.FRandRange(0.75f, 1.15f);
				const FLinearColor Colour = (bThen ? Then : First) * R.FRandRange(0.88f, 1.08f);
				// Not a string of beads: each roll starts up to a third of a step along its wall and up to 0.5 m further out.
				const FVector Along = FVector::CrossProduct(FVector::UpVector, Roll.Out);
				const FVector Foot = Roll.Foot + Along * (Roll.StepCm * R.FRandRange(-0.33f, 0.33f)) + Roll.Out * R.FRandRange(0.f, 50.f);
				FParticle* P = nullptr;
				if (bClip)
				{
					// The clip grows along its axis on screen: mostly up, leaning out from the wall (an axis laid toward the camera would
					// grow down the screen, into the ground).
					const FVector Axis = (FVector::UpVector + Roll.Out * 0.35f).GetSafeNormal();
					P = &AddFlip(EBook::GreySmoke, Foot, Axis, Born, Life, Size * 0.45f, Size, Colour * ClipTint, Id);
					P->bScreenMid = true;
					P->bBankMid = bBank;
				}
				else
				{
					P = &Add(EKind::Puff, Foot, Born, Life, Size * 0.4f, Size, Colour, Id);
					P->Cell = static_cast<uint8>((K + Pass) % 4);
					P->Roll = R.FRandRange(0.f, 360.f);
					P->Spin = R.FRandRange(-15.f, 15.f);
				}
				P->Vel = Roll.Out * (R.FRandRange(180.f, 300.f) * Push * (bThen ? 1.25f : 1.f)) + FVector(0, 0, R.FRandRange(20.f, 60.f));
				P->Drag = 1.2f;
				P->Gravity = 0.f;
				P->Alpha0 = 0.85f;
				P->FadeIn = 0.08f;
				P->Read = Config.ReadBlast;
				++Laid;
			}
		}
	}
	if (State >= 3)
	{
		// The dark core: smoke from what burns in it.
		const float Grow = FMath::Max(1.f, PxToCm(At, Config.BlastColumnMinPx) / FMath::Max(1.f, RadiusCm * 0.5f));
		for (int32 K = 0; K < 6; ++K)
		{
			const float Size = RadiusCm * R.FRandRange(0.4f, 0.7f) * Grow;
			FParticle& P = Add(EKind::Puff, Base + FVector(R.FRandRange(-0.4f, 0.4f), R.FRandRange(-0.4f, 0.4f), 0.f) * RadiusCm,
				Time + 0.1f * K, LifeS * 1.3f, Size * 0.3f, Size, FLinearColor(0.12f, 0.115f, 0.11f), Id);
			P.Vel = FVector(0, 0, R.FRandRange(300.f, 600.f));
			P.Drag = 0.8f;
			P.Alpha0 = 0.7f;
			P.Read = Config.ReadBlast;
			P.Cell = static_cast<uint8>(K % 4);
			P.Roll = R.FRandRange(0.f, 360.f);
		}
	}
	if (State >= 2 && !IsFar())
	{
		// Plaster and brick coming down.
		for (int32 K = 0; K < 8 + 4 * State; ++K)
		{
			const float Vz = R.FRandRange(300.f, 900.f);
			const float Size = R.FRandRange(12.f, 30.f);
			const float A = R.FRandRange(0.f, UE_TWO_PI);
			FParticle& P = Add(EKind::Puff, Base + FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * RadiusCm * 0.5f, Time,
				2.f * Vz / 980.f, Size, Size, Dust * 0.45f, Id);
			P.Vel = FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * R.FRandRange(150.f, 450.f) + FVector(0, 0, Vz);
			P.Gravity = 980.f;
			P.Cell = static_cast<uint8>(K % 4);
			P.Read = Config.ReadPrimary;
			P.Spin = R.FRandRange(-200.f, 200.f);
		}
	}
	return Laid;
}

void UContentionVfxComponent::AddFire(const FVector& At, float Now, uint32 Seed)
{
	FBurning& B = Burning.AddDefaulted_GetRef();
	B.At = At;
	B.Start = Now;
	B.Random.Initialize(static_cast<int32>(Seed));
}

void UContentionVfxComponent::SwapDust(const FVector& At, float RadiusM, float Time, uint32 Seed)
{
	// The grey plaster dust a building's first damage state threw up before #1227 (the ring of puffs), over the swapped thing's
	// footprint: a prop or a tree has no walls to roll out of.
	const float RadiusCm = FMath::Max(1.f, RadiusM) * DiscReach[1] * CmPerMetre;
	const uint32 Id = Admit(EPool::Blasts, ERung::Never, At, Time + DamageLifeS[1] * 1.3f, Time);
	++NumBlasts;
	FRandomStream R(static_cast<int32>(Seed));
	const FLinearColor Plaster = ImpactDust(Config.SurfaceOf(TEXT("building")).Colour, Config);
	DiscDust(At, RadiusCm, 1, Time, R, Plaster, Plaster, DiscPuffs[1], Id);
}

void UContentionVfxComponent::GroundContact(const FString& Surface, float SizeM, const FVector& At, float Time, uint32 Seed)
{
	// The surface's bullet-strike puff, scaled from its data size (vfx.json surfaces puff_m) to SizeM.
	const float PuffM = Config.SurfaceOf(Surface).PuffM;
	if (PuffM > 0.f && SizeM > 0.f)
	{
		ImpactPuff(Surface, SizeM / PuffM, At, Time, ERung::Never, Seed);
	}
}

bool UContentionVfxComponent::ShellImpactActive() const { return ShellImpactFx && CVarFxNiagara.GetValueOnGameThread() != 0; }

void UContentionVfxComponent::SmokeRound(const FString& WeaponId, const FVector& At, float Time, uint32 Seed)
{
	// A smoke shell bursting (vfx.json smoke.<weapon>.burst "streamers"): a dull pop and a few white streamers thrown
	// out and falling, under the cloud the sim builds at the same point.
	const FSmokeLook* Look = Config.Smoke.Find(WeaponId);
	const FLinearColor Colour = Look ? Look->Colour : FLinearColor(0.85f, 0.85f, 0.82f);
	const uint32 Id = Admit(EPool::Blasts, ERung::Never, At, Time + 2.5f, Time);
	FRandomStream R(static_cast<int32>(Seed));
	const FVector Base = At + FVector(0, 0, 50.f);
	Add(EKind::Glow, Base, Time, 0.08f, 150.f, 220.f, Fireball * (FireballGlow * 0.5f), Id);
	for (int32 K = 0; K < 8; ++K)
	{
		const float A = (K + R.FRandRange(-0.3f, 0.3f)) * UE_TWO_PI / 8.f;
		FParticle& P = Add(EKind::Puff, Base, Time, R.FRandRange(1.8f, 2.5f), 60.f, 260.f, Colour * R.FRandRange(0.8f, 0.95f), Id);
		P.Vel = FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * R.FRandRange(700.f, 1100.f) + FVector(0, 0, R.FRandRange(600.f, 1000.f));
		P.Gravity = 600.f;
		P.Drag = 1.2f;
		P.Alpha0 = 0.7f;
		P.Cell = static_cast<uint8>(K % 4);
		P.Roll = R.FRandRange(0.f, 360.f);
	}
}

// --- Reading a step ---

FVector UContentionVfxComponent::AimPoint(uint32 Shooter, uint32 Target, FVector2f* OutEnd2) const
{
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables& Data = *Subsystem->GetData();
	const simcore::Vec2 S = Sim.soldierPosition(Shooter);
	const simcore::Vec2 T = Sim.soldierPosition(Target);
	const FVector2f T2(T.x, T.y);
	const bool bVehicle = IsVehicleUnit(Data, Sim.soldierUnitType(Target));
	const FVector2f Toward = (FVector2f(S.x, S.y) - T2).GetSafeNormal();
	const FVector2f End2 = bVehicle ? T2 + Toward * (VehicleHalfCm / CmPerMetre) : T2;
	if (OutEnd2)
	{
		*OutEnd2 = End2;
	}
	return ContentionCoords::ToWorld(End2, Ground(T2).Z
			+ (bVehicle || !BattleView ? AimUpCm[bVehicle ? 1 : 0] : BattleView->GetSoldierChestCm(Target)));
}

TOptional<FVector> UContentionVfxComponent::DoorHit(TConstArrayView<CombatEvent> Events, int32 HitIndex, const FVector& From,
	const FVector& To, float At)
{
	const int32 A = SimArmourIndex(Events, HitIndex);
	if (A == INDEX_NONE || !BattleView)
	{
		return {};
	}
	const CombatEvent& Verdict = Events[A];
	const simcore::HullContact Contact = Verdict.contact;
	// Only an observed side contact picks a door (#1110: hit false on a near miss, facing the armour the roll used); a front,
	// rear or top hit, or none, leaves the doors as they are.
	if (!Contact.hit || Contact.facing != simcore::ArmourSide || Contact.side == 0)
	{
		return {};
	}
	const simcore::World& Sim = *Subsystem->GetSim();
	if (!ContentionFog::IsShown(Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), Verdict.target))
	{
		return {}; // a hidden vehicle's hits stay on their existing path
	}
	const simcore::DataTables& Data = *Subsystem->GetData();
	const bool bHeavy = Verdict.weapon < Data.weapons.size() && Data.weapons[Verdict.weapon].damage >= ContentionLtvDoors::HeavyDamage;
	return BattleView->QueueDoorHit(Verdict.target, From, To, Contact.side, Verdict.type == CombatEventType::Penetration, bHeavy, At);
}

void UContentionVfxComponent::EndMissile(int32 TracerIndex, const FVector& End, float Now)
{
	FTracer& T = Tracers[TracerIndex];
	T.bResolved = true;
	T.To = End;
	T.Arrive = FMath::Max(Now, T.Born + 0.02f); // the head is there: it reached its target on the sim's tick
}

void UContentionVfxComponent::VeerMissile(FTracer& T, FVector2f Target2, float Now, uint32 Seed, const FWeaponClass& Class)
{
	// The head is where the flight put it; from there it swings off and strikes the ground near the target (cosmetic: the
	// sim decided on its own tick that this missile did not strike, vehicles.md 10.5 step 3).
	const float Span = FMath::Max(0.02f, T.Arrive - T.Born);
	const FVector Head = T.From + (T.To - T.From) * FMath::Clamp((Now - T.Born) / Span, 0.f, 1.f);
	FRandomStream R(static_cast<int32>(Seed));
	const FVector2f End2 = MissileVeerPoint(R, Target2);
	const FString Surface = SurfaceHere(End2);
	const bool bImpact = !Surface.IsEmpty(); // off the map: it flies on, no strike
	const FVector End = bImpact ? Ground(End2) : ContentionCoords::ToWorld(End2, Ground(Target2).Z);
	T.bResolved = true;
	T.From = Head;
	T.To = End;
	T.Born = Now;
	T.Arrive = Now + MissileVeerSeconds;
	T.TrailA = 0.f;
	if (bImpact)
	{
		ImpactPuff(Surface, Class.ImpactScale, End, T.Arrive, ERung::HitPuff, Seed);
	}
}

void UContentionVfxComponent::ExpireMissiles(float Now)
{
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables& Data = *Subsystem->GetData();
	for (FTracer& T : Tracers)
	{
		if (!T.bMissile || T.bResolved)
		{
			continue;
		}
		bool bFlying = false;
		for (const simcore::MissileInFlight& M : Sim.missiles())
		{
			bFlying |= M.shooter == T.Shooter && M.target == T.Target && M.weapon == T.Weapon && M.impactTick == T.ImpactTick;
		}
		if (bFlying)
		{
			T.Arrive = FMath::Max(T.Arrive, Now); // the sim has not resolved it yet: the head waits at its target
		}
		else if (T.Weapon < Data.weapons.size())
		{
			// Gone with no Hit, CoverHit or MissileLost on its tick: it missed (the sim emits nothing for a miss).
			++NumMissilesMissed;
			UE_LOG(LogContention, Display, TEXT("Missile ends: soldier %u -> %u, missed, game time %.2f s"), T.Shooter, T.Target, Now);
			const simcore::Vec2 At = Sim.soldierPosition(T.Target);
			VeerMissile(T, FVector2f(At.x, At.y), Now, HashCombine(T.ImpactTick, T.Shooter * 31u + T.Target), *WeaponClass[T.Weapon]);
		}
	}
}

void UContentionVfxComponent::TrailMissiles(float Now, float StepS, bool bWake)
{
	for (FTracer& T : Tracers)
	{
		if (!T.bMissile)
		{
			continue;
		}
		if (!T.bResolved)
		{
			T.To = AimPoint(T.Shooter, T.Target); // guided: the head follows its target
		}
		if (Now < T.Born)
		{
			continue;
		}
		// A grey smoke streak behind the head along the path it really flew (the head follows its target), hanging and
		// widening for StreakLingerS (combat-vfx.md 3.3, #819).
		const float Along = static_cast<float>(FVector::Dist(T.From, T.To));
		const float Span = FMath::Max(0.02f, T.Arrive - T.Born);
		const float A = FMath::Clamp((Now - T.Born) / Span, 0.f, 1.f);
		if (Along < 1.f)
		{
			continue;
		}
		// #1062: the trail's puffs overlap along the line (one per spacing, each centred on the stretch just flown); 0: the
		// #819 streak's round puffs.
		const bool bTrail = CVarFxTrail.GetValueOnGameThread() != 0;
		const float Spacing = bTrail ? TrailSpacingCm(Along) : StreakSpacingCm(Along);
		const float Step = Spacing / Along;
		const FVector Dir = (T.To - T.From) / Along;
		for (float At = T.TrailA + Step; At <= A; At += Step)
		{
			FRandomStream R(static_cast<int32>(HashCombine(HashCombine(T.ImpactTick, T.Shooter * 31u + T.Target),
				static_cast<uint32>(At * 65536.f))));
			if (bTrail)
			{
				// #1104: born when the head crossed At (WAKE.md "Guided timing"), so the trail reaches back to the motor in the
				// frame it is laid instead of trailing it by a frame's flight (8 m at 30 Hz).
				const float Born = bWake ? Now - WakeCrossedAgo(A, At, Span, StepS) : Now;
				LayTrail(FMath::Lerp(T.From, T.To, At - 0.5f * Step), Dir, Born, Spacing, R);
			}
			else
			{
				Linger(FMath::Lerp(T.From, T.To, At), Now, StreakLingerS, StreakPuffCm, StreakPuffCm * StreakGrowX, StreakSmoke, 0.5f,
					10.f, Config.ReadSecondary, R);
			}
			T.TrailA = At;
		}
	}
}

void UContentionVfxComponent::PresentStep(TConstArrayView<CombatEvent> Events, TConstArrayView<bool> ShooterSeen, uint32 Step,
	float Now, TMap<uint32, float>& OutDeathDelay, TMap<uint32, float>& OutTrackDelay)
{
	if (!bReady)
	{
		return;
	}
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables& Data = *Subsystem->GetData();
	const simcore::GameplayGrid* Grid = Subsystem->GetLiveGrid();
	const uint32 Soldiers = static_cast<uint32>(Sim.soldierCount());
	while (ShotCounter.Num() < static_cast<int32>(Soldiers))
	{
		ShotCounter.Add(0);
		LastShotAt.Add(-1.f);
	}
	// A guided missile's Shot is its launch: the sim resolves it on a later tick (#388).
	const FStepPairing Pair = PairStep(Events, [&](uint32 W) { return W < Data.weapons.size() && Sim.weaponMissile(W) != nullptr; });
	TArray<const simcore::MissileInFlight*> ClaimedMissiles; // launches of this step already matched to their entry
	const bool bFog = ContentionFog::IsFogOn();
	const float Clip = FMath::Max(0.f, GetDefault<UContentionHudSettings>()->TracerClipMetres);
	auto Valid = [&](uint32 S) { return S < Soldiers; };
	auto IsVehicle = [&](uint32 S) { return IsVehicleUnit(Data, Sim.soldierUnitType(S)); };
	auto Pos = [&](uint32 S) {
		const simcore::Vec2 P = Sim.soldierPosition(S);
		return FVector2f(P.x, P.y);
	};
	auto UnitOf = [&](uint32 S) -> const simcore::UnitDef* {
		const uint32 Type = Sim.soldierUnitType(S);
		return Type < Data.units.size() ? &Data.units[Type] : nullptr;
	};
	auto SeenShooter = [&](int32 I) { return !bFog || (ShooterSeen.IsValidIndex(I) && ShooterSeen[I]); };
	// When each event's effect plays: a Shot's end (its CoverHit, direct Impact or Hit) at the Shot's arrival time,
	// everything else at once (2.1).
	TArray<float> PlayAt;
	PlayAt.Init(Now, Events.Num());
	TArray<bool> Ended;
	Ended.Init(false, Events.Num());

	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const CombatEvent& E = Events[I];
		if (Pair.Outcome[I] == EOutcome::NotAShot || !Valid(E.shooter) || !Valid(E.target) || E.weapon >= Data.weapons.size())
		{
			continue;
		}
		const FWeaponClass& Class = *WeaponClass[E.weapon];
		// #1344: a burst opens with a tracer (BurstShotCounter), then one in tracer_every Shots (3.2).
		const float Last = LastShotAt[E.shooter];
		const int32 Counter = BurstShotCounter(ShotCounter[E.shooter], Last < 0.f ? -1.f : Now - Last);
		ShotCounter[E.shooter] = Counter + 1;
		LastShotAt[E.shooter] = Now;
		if (Pair.End[I] != INDEX_NONE)
		{
			Ended[Pair.End[I]] = true;
		}
		if (Class.IsNone())
		{
			continue; // 3.1: a `none` Shot is skipped after pairing
		}
		FRandomStream R = CosmeticStream(Step, I);
		const uint32 Seed = HashCombine(Step, static_cast<uint32>(I) + 7919u);
		const FVector2f S2 = Pos(E.shooter);
		const FVector2f T2 = Pos(E.target);
		const bool bShooterVehicle = IsVehicle(E.shooter);
		// A man's muzzle and the point a round strikes him follow the pose he is drawn in (#378: kneeling, prone).
		FVector MuzzleAt = Ground(S2, bShooterVehicle || !BattleView ? MuzzleUpCm[bShooterVehicle ? 1 : 0]
																	  : BattleView->GetSoldierMuzzleCm(E.shooter));
		// A crew weapon in action: its own muzzle (#1031), which the MG burst stays on (#1075).
		const bool bCrewMuzzle = !bShooterVehicle && BattleView && BattleView->GetCrewMuzzle(E.shooter, MuzzleAt);
		// A tank's main gun with a measured barrel (#1081): the flash, tracer and blast start at the lip as drawn.
		FVector BarrelPivot;
		const bool bBarrel = bShooterVehicle && BattleView && Class.Name == TEXT("tank_gun") && BoreReady()
			&& BattleView->GetVehicleBarrel(E.shooter, BarrelPivot, MuzzleAt);
		FVector2f End2 = T2;
		FVector End;
		FString Surface;
		bool bImpact = true;
		bool bNearFace = false; // #1344: a near miss that strikes a wall or building face (a chip as a CoverHit has)
		switch (Pair.Outcome[I])
		{
		case EOutcome::Cover:
			End2 = Data.combat.has_value() ? ContentionImpacts::CoverImpactPoint(Grid, *Data.combat, S2, T2) : T2;
			End = Ground(End2, 100.f);
			Surface = SurfaceHere(End2);
			break;
		case EOutcome::DirectHe:
		{
			const simcore::Vec2 At = Events[Pair.End[I]].at;
			End2 = FVector2f(At.x, At.y);
			End = Ground(End2);
			break;
		}
		case EOutcome::Hit:
		case EOutcome::Missile: // a missile flies at where its target is now; the head follows the target as it moves
			End = AimPoint(E.shooter, E.target, &End2);
			break;
		default: // Miss
		{
			// #1344: half the misses at a man strike beside him (his cover, or the ground just short), so the fire on him reads.
			bool bNear = false;
			End2 = MissEnd(R, S2, T2, Class.ImpactScale, static_cast<float>(Data.weapons[E.weapon].rangeM), UnitOf(E.target), Config,
				[&] { return Data.combat.has_value() ? ContentionImpacts::CoverImpactPoint(Grid, *Data.combat, S2, T2) : T2; }, &bNear);
			Surface = SurfaceHere(End2);
			bImpact = !Surface.IsEmpty(); // off the map: the tracer still goes there, no impact (2.2)
			// A near miss on a wall, a building or a hull strikes its face at chest height, as a CoverHit does; on the ground, the ground.
			bNearFace = bNear && (Surface == TEXT("wall") || Surface == TEXT("building"));
			const bool bFace = bNearFace || (bNear && (Surface == TEXT("hedge") || Surface == HulkSurface));
			End = bImpact ? Ground(End2, bFace ? 100.f : 0.f) : ContentionCoords::ToWorld(End2, Ground(T2).Z);
			NumNearMisses += bNear ? 1 : 0;
			break;
		}
		}
		// A missile flies for the sim's own time from this Shot's tick to its impact tick, not the class's capped time.
		const simcore::MissileInFlight* Missile = nullptr;
		if (Pair.Outcome[I] == EOutcome::Missile)
		{
			for (const simcore::MissileInFlight& M : Sim.missiles())
			{
				if (M.shooter != E.shooter || M.target != E.target || M.weapon != E.weapon || M.impactTick <= Step)
				{
					continue;
				}
				const bool bTaken = ClaimedMissiles.Contains(&M) || Tracers.ContainsByPredicate([&](const FTracer& T) {
					return T.bMissile && T.Shooter == M.shooter && T.Target == M.target && T.Weapon == M.weapon
						&& T.ImpactTick == M.impactTick;
				});
				if (!bTaken)
				{
					Missile = &M;
					ClaimedMissiles.Add(&M);
					break;
				}
			}
		}
		const float Flight = Missile ? MissileFlightSeconds(Step, Missile->impactTick, simcore::kTicksPerSecond)
									 : ArrivalTime(Class, FVector2f::Distance(S2, End2));
		const float Arrive = Now + Flight;
		PlayAt[I] = Arrive;
		if (Pair.End[I] != INDEX_NONE)
		{
			PlayAt[Pair.End[I]] = Arrive;
		}
		// #907 step 4: a side hit on a split-door vehicle changes the door it strikes when it arrives; the tracer and the impact
		// end on that door's skin, not at the placeholder aim point in front of it.
		bool bOnHull = false;
		FVector Normal = FVector::ZeroVector; // the hull face's, when HullHit gives one
		if (Pair.Outcome[I] == EOutcome::Hit)
		{
			if (const TOptional<FVector> OnDoor = DoorHit(Events, Pair.End[I], MuzzleAt, End, Arrive))
			{
				End = *OnDoor;
			}
			else if (const TOptional<FVector> OnHull = HullHit(Events, Pair.End[I], MuzzleAt, &Normal)) // #907 step 5: on the plate the sim hit
			{
				End = *OnHull;
				bOnHull = true;
				++NumHullContacts;
				// #1187: a moving side plate in front of that contact takes the round there instead.
				if (const TOptional<FVector> OnPlate = PlateHit(Events, Pair.End[I], MuzzleAt, End, Normal, Arrive))
				{
					End = *OnPlate;
				}
			}
		}
		const bool bShown = SeenShooter(I);
		const FVector Dir = (End - MuzzleAt).GetSafeNormal();
		if (bShown)
		{
			Muzzle(Class, MuzzleAt, Dir, Now, HashCombine(Seed, MuzzleSalt), // own stream, apart from the impact's
				bCrewMuzzle ? static_cast<int32>(E.shooter) : INDEX_NONE, bBarrel ? &BarrelPivot : nullptr);
			if (Class.Name == TEXT("tank_gun"))
			{
				// For timing stills on real shots (`log LogContention Verbose`, tools/unreal/run_bore_shots.ps1).
				const FVector2f Lip2 = ContentionCoords::ToSim(MuzzleAt);
				UE_LOG(LogContention, Verbose, TEXT("Tank gun: soldier %u fires at tick %u, game time %.3f s, lip at (%.1f, %.1f), %s"),
					E.shooter, Step, Now, Lip2.X, Lip2.Y, bBarrel ? TEXT("from the drawn barrel") : TEXT("from the hull"));
			}
			if (Class.Name == TEXT("mg") && MgBurstReady())
			{
				// For timing stills on real shots (`log LogContention Verbose`, tools/unreal/run_mg_burst_shots.ps1).
				UE_LOG(LogContention, Verbose, TEXT("MG burst: soldier %u fires at tick %u, game time %.3f s, %s"), E.shooter, Step,
					Now, bCrewMuzzle ? TEXT("from the crew gun's muzzle") : TEXT("from his pose"));
			}
		}
		// 3.4: from a hidden shooter only the last TracerClipMetres before the end point are drawn.
		FVector From = MuzzleAt;
		float FromFrac = 0.f;
		if (!bShown)
		{
			const FVector2f M2 = ContentionCoords::ToSim(MuzzleAt);
			const FVector2f E2 = ContentionCoords::ToSim(End);
			const float Along = FVector2f::Distance(M2, E2);
			FromFrac = Along > 0.f ? FVector2f::Distance(M2, ContentionFog::TracerStart(M2, E2, false, Clip)) / Along : 1.f;
			From = FMath::Lerp(MuzzleAt, End, FromFrac);
		}
		if (Pair.Outcome[I] == EOutcome::Missile)
		{
			++NumMissilesLaunched;
			// No missile in World::missiles(): it was resolved before this frame (several steps in one frame); the launch
			// flash is all that is left to show.
			const uint32 Id = Missile && DrawsTracer(Class, Counter) ? Admit(EPool::Tracers, ERung::Never, End, Arrive, Now) : 0;
			if (Id != 0)
			{
				const int32 Owner = static_cast<int32>(Sim.soldierOwner(E.shooter));
				const FLinearColor Colour = PlayerTracer.IsValidIndex(Owner) ? PlayerTracer[Owner] : PlayerTracer[0];
				AddTracer(From, End, Now + Flight * FromFrac, Arrive, Class.Tracer->LengthM * CmPerMetre, Class.Tracer->WidthCm,
					Colour * TracerGlow, Id);
				FTracer& T = Tracers.Last();
				T.bMissile = true;
				T.bMotor = true;
				T.Shooter = E.shooter;
				T.Target = E.target;
				T.Weapon = E.weapon;
				T.ImpactTick = Missile->impactTick;
				// #1104: where it flies (sim metres), to aim stills at the flying head.
				const FVector2f LaunchAt = ContentionCoords::ToSim(From), AimAt = ContentionCoords::ToSim(End);
				UE_LOG(LogContention, Display, TEXT("Missile launched: soldier %u -> %u, tick %u, impact tick %u, game time %.2f s, flight %.2f s, "
					"from (%.1f, %.1f) at (%.1f, %.1f)"),
					E.shooter, E.target, Step, Missile->impactTick, Now, Flight, LaunchAt.X, LaunchAt.Y, AimAt.X, AimAt.Y);
			}
		}
		else if (DrawsTracer(Class, Counter))
		{
			const FTracerSpec& Spec = *Class.Tracer;
			const uint32 Id = Admit(EPool::Tracers, ERung::Tracer, End, Arrive, Now);
			const int32 Owner = static_cast<int32>(Sim.soldierOwner(E.shooter));
			const FLinearColor Colour = PlayerTracer.IsValidIndex(Owner) ? PlayerTracer[Owner] : PlayerTracer[0];
			const float Born = Now + Flight * FromFrac;
			if (Id != 0)
			{
				AddTracer(From, End, Born, Arrive, Spec.LengthM * CmPerMetre, Spec.WidthCm, Colour * TracerGlow, Id);
				Tracers.Last().bMotor = HasMotor(Class.Name); // #819: an unguided rocket's motor glow
				FTracer& Added = Tracers.Last();
				Added.bMgAtlas = Class.Name == TEXT("mg") && MgBurstReady(); // #1075: the burst atlas's masks
				if (Added.bMgAtlas && BattleView && Grid)
				{
					// #1098: the straight line can pass under a rise (a prone gun's 65 cm muzzle, convex ground): keep the
					// clearance it has at each end, so the drawn streak stays over the ground (Render).
					Added.bOverGround = true;
					Added.ClearFromCm = static_cast<float>(From.Z) - BattleView->GroundAt(ContentionCoords::ToSim(From));
					Added.ClearToCm = static_cast<float>(End.Z) - BattleView->GroundAt(ContentionCoords::ToSim(End));
				}
				NumMgTracers += Tracers.Last().bMgAtlas ? 1 : 0;
				const float Path = static_cast<float>(FVector::Dist(From, End));
				if (Spec.bTrail && CVarFxTrail.GetValueOnGameThread() != 0 && Path > 1.f)
				{
					// #1062: the trail, one overlapping puff per stretch of the path, each laid as the head leaves its stretch.
					const int32 K = TrailPuffCount(Path);
					const FVector Line = (End - From) / Path;
					for (int32 J = 0; J < K; ++J)
					{
						LayTrail(FMath::Lerp(From, End, (J + 0.5f) / K), Line, FMath::Lerp(Born, Arrive, (J + 1.f) / K), Path / K, R);
					}
				}
				else if (Spec.bTrail)
				{
					// A grey smoke streak left along the path it flew, each puff laid as the head passes, hanging and widening
					// for StreakLingerS (3.3, #819).
					const int32 K = StreakIntervals(Path);
					for (int32 J = 0; J <= K; ++J) // K + 1 puffs, both ends included: at most StreakMaxPuffs
					{
						const float A = static_cast<float>(J) / K;
						Linger(FMath::Lerp(From, End, A), FMath::Lerp(Born, Arrive, A), StreakLingerS, StreakPuffCm, StreakPuffCm * StreakGrowX,
							StreakSmoke, 0.5f, 10.f, Config.ReadSecondary, R);
					}
				}
			}
		}
		else if (!bShown && FromFrac < 1.f)
		{
			// The unseen streak (3.4): the bearing of hidden fire, never dropped.
			FTracer& T = Tracers.AddDefaulted_GetRef();
			T.From = From;
			T.To = End;
			T.Born = FMath::Max(Now, Arrive - Config.UnseenLifeS);
			T.Arrive = T.Born + 0.01f;
			T.Linger = Config.UnseenLifeS;
			T.LengthCm = static_cast<float>(FVector::Dist(From, End));
			T.WidthCm = Config.UnseenWidthCm;
			T.Colour = Config.UnseenColour * (Config.UnseenAlpha * TracerGlow * 0.4f);
			T.bStatic = true;
		}
		switch (Pair.Outcome[I])
		{
		case EOutcome::Missile:
			break; // its impact is drawn when the sim resolves it (EndMissile / ExpireMissiles)
		case EOutcome::Cover:
			ImpactPuff(Surface.IsEmpty() ? FString(TEXT("wall")) : Surface, Class.ImpactScale, End, Arrive, ERung::HitPuff, Seed);
			if (Surface.IsEmpty() || Surface == TEXT("wall") || Surface == TEXT("hulk") || Surface == TEXT("building"))
			{
				Chip(End, Class.ImpactScale, Arrive);
			}
			break;
		case EOutcome::DirectHe:
		{
			FVector FaceAt, Face;
			const bool bFace = BlastFace(Events, Pair.End[I], FaceAt, Face);
			Blast(UTF8_TO_TCHAR(Data.weapons[E.weapon].id.c_str()), bFace ? FaceAt : End, Arrive, Seed, bFace ? &Face : nullptr);
			BlastsLaid.Add({End2, Arrive, E.weapon});
			break;
		}
		case EOutcome::Hit:
		{
			// The sim's Bounce or Penetration for this Hit (#151); the armour guess only for a sim without the rules.
			const EHitLook Look = SimHitLook(Events, Pair.End[I], HitLook(Data.weapons[E.weapon], UnitOf(E.target)));
			if (Look != EHitLook::Soft)
			{
				// For framing stills on real hits (`log LogContention Verbose`, tools/unreal/run_kill_sequence_shots.ps1).
				const FVector2f At2 = ContentionCoords::ToSim(End);
				UE_LOG(LogContention, Verbose, TEXT("Armour hit: %s on soldier %u at (%.1f, %.1f), %s, game time %.2f s"),
					Look == EHitLook::Bounce ? TEXT("bounce") : TEXT("penetration"), E.target, At2.X, At2.Y,
					bOnHull ? TEXT("on the contact's hull face") : TEXT("at the aim point"), Arrive);
			}
			switch (Look)
			{
			case EHitLook::Bounce:
				++NumBounces;
				Bounce(End, Dir, Class.ImpactScale, Arrive, Seed);
				break;
			case EHitLook::Penetration:
				++NumPenetrations;
				Penetration(End, Class.ImpactScale, Arrive, Seed, E.target);
				break;
			default:
				if (ContentionFog::IsShown(Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), E.target))
				{
					SoftHit(End, Arrive, Seed);
				}
				break;
			}
			break;
		}
		default:
			if (bImpact)
			{
				ImpactPuff(Surface, Class.ImpactScale, End, Arrive, ERung::MissPuff, Seed);
				if (bNearFace)
				{
					Chip(End, Class.ImpactScale, Arrive); // #1344: a near miss struck the wall or building face beside him
				}
			}
			break;
		}
	}

	// How long after now the latest of the rounds that strike Target in this step lands (0: none in flight): the shots that hit
	// it and the blasts that caught it.
	const auto ArrivalDelay = [&](uint32 Target)
	{
		float Delay = 0.f;
		for (int32 J = 0; J < Events.Num(); ++J)
		{
			const int32 EndJ = Pair.End[J];
			if (Pair.Outcome[J] == EOutcome::Hit && EndJ != INDEX_NONE && Events[EndJ].target == Target)
			{
				Delay = FMath::Max(Delay, PlayAt[J] - Now);
			}
			else if (Events[J].type == CombatEventType::Hit && Pair.BlastVictim[J] && Events[J].target == Target)
			{
				for (int32 K = 0; K < Events.Num(); ++K)
				{
					if (Events[K].type == CombatEventType::Impact && Events[K].shooter == Events[J].shooter
						&& Events[K].weapon == Events[J].weapon)
					{
						Delay = FMath::Max(Delay, PlayAt[K] - Now);
						break;
					}
				}
			}
		}
		return Delay;
	};
	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const CombatEvent& E = Events[I];
		const uint32 Seed = HashCombine(Step, static_cast<uint32>(I) + 104729u);
		switch (E.type)
		{
		case CombatEventType::Impact:
			// Indirect rounds blast at once (the sim already flew the shell); a direct one no Shot claimed, too.
			if (!Ended[I] && E.weapon < Data.weapons.size())
			{
				const FString Weapon = UTF8_TO_TCHAR(Data.weapons[E.weapon].id.c_str());
				const FVector At = Ground(FVector2f(E.at.x, E.at.y));
				if (E.shell == simcore::Shell::Smoke)
				{
					SmokeRound(Weapon, At, Now, Seed); // no blast and no Hit (combat.md 6.5); the cloud comes from the sim
				}
				else if (E.interior)
				{
					WindowPuff(Weapon, At, Now, Seed); // #888: a grenade in a window shows smoke from the window only
				}
				else
				{
					FVector FaceAt, Face;
					const bool bFace = BlastFace(Events, I, FaceAt, Face);
					Blast(Weapon, bFace ? FaceAt : At, Now, Seed, bFace ? &Face : nullptr);
					BlastsLaid.Add({FVector2f(E.at.x, E.at.y), Now, E.weapon});
				}
			}
			break;
		case CombatEventType::Hit:
			if (Pair.BlastVictim[I] && Valid(E.target) && IsVehicle(E.target) && E.weapon < Data.weapons.size())
			{
				// 5.3: a vehicle caught by a blast shows the bounce or penetration look on its roof, at the blast time.
				float When = Now;
				for (int32 J = 0; J < Events.Num(); ++J)
				{
					if (Events[J].type == CombatEventType::Impact && Events[J].shooter == E.shooter && Events[J].weapon == E.weapon)
					{
						When = PlayAt[J];
						break;
					}
				}
				const FVector Roof = Ground(Pos(E.target), 260.f);
				const float Scale = FMath::Max(1.f, WeaponClass[E.weapon]->ImpactScale);
				if (SimHitLook(Events, I, HitLook(Data.weapons[E.weapon], UnitOf(E.target))) == EHitLook::Penetration)
				{
					++NumPenetrations;
					Penetration(Roof, Scale, When, Seed, E.target);
				}
				else
				{
					++NumBounces;
					Bounce(Roof, FVector::DownVector, Scale, When, Seed);
				}
			}
			break;
		case CombatEventType::Kill:
			// 4.5: a man killed by a round in flight falls when it arrives.
			OutDeathDelay.Add(E.target, ArrivalDelay(E.target));
			break;
		case CombatEventType::VehicleDamaged:
			// #1258: a track shot off comes off when the round that did it lands.
			if (E.outcome == simcore::VehicleOutcome::Mobility)
			{
				OutTrackDelay.Add(E.target, ArrivalDelay(E.target));
			}
			break;
		case CombatEventType::RoundLaunched:
			// 3.6: the tube's flash and smoke, pointing up, from a shown tube.
			if (Valid(E.shooter) && E.weapon < Data.weapons.size() && SeenShooter(I))
			{
				Muzzle(*WeaponClass[E.weapon], Ground(Pos(E.shooter), 100.f), FVector::UpVector, Now, HashCombine(Seed, MuzzleSalt));
			}
			break;
		case CombatEventType::SmokeLaunched:
			if (E.smokeSource == simcore::SmokeSource::Grenade && Valid(E.shooter) && SeenShooter(I))
			{
				// combat.md 6.8: the grenade's arc from the thrower to P over the throw delay (20 steps), only for a thrower who
				// is ours or spotted. The cloud itself is the sim's (DrawSmoke): it starts at the end of this arc.
				const float FlightS = Data.combat ? FMath::Max(0.1f, static_cast<float>(Data.combat->smoke.source(simcore::SmokeSource::Grenade).delayS)) : 1.f;
				const FVector From = Ground(Pos(E.shooter), 160.f);
				const FVector To = Ground(FVector2f(E.at.x, E.at.y), 15.f);
				constexpr float ArcGravity = 3200.f; // cm/s^2: an apex about 4 m up for a one second throw (a lob that reads from the camera)
				const FVector Vel = (To - From) / FlightS + FVector(0.f, 0.f, 0.5f * ArcGravity * FlightS);
				FParticle& Body = Add(EKind::Puff, From, Now, FlightS, 22.f, 22.f, FLinearColor(0.12f, 0.13f, 0.1f), 0);
				Body.Vel = Vel;
				Body.Gravity = ArcGravity;
				Body.Alpha0 = 1.f;
				Body.MinPx = 4.f;
				// A thin grey trail: puffs left at the points the grenade passes, fading as it goes.
				for (int32 K = 1; K <= 5; ++K)
				{
					const float T = FlightS * K / 6.f;
					const FVector At = From + Vel * T + FVector(0.f, 0.f, -0.5f * ArcGravity * T * T);
					FParticle& Trail = Add(EKind::Puff, At, Now + T, 0.5f, 18.f, 60.f, FLinearColor(0.6f, 0.6f, 0.58f), 0);
					Trail.Alpha0 = 0.35f;
					Trail.Cell = static_cast<uint8>(K % 4);
				}
				FParticle& Land = Add(EKind::Puff, To + FVector(0.f, 0.f, 20.f), Now + FlightS, 0.6f, 40.f, 140.f, FLinearColor(0.7f, 0.7f, 0.68f), 0);
				Land.Alpha0 = 0.5f; // the canister's first hiss, as the cloud starts
			}
			else if (E.smokeSource == simcore::SmokeSource::Discharger && Valid(E.shooter) && SeenShooter(I))
			{
				// A pop and a short grey streak from the vehicle toward the screen point (6, burst: pop).
				const FVector From = Ground(Pos(E.shooter), 250.f);
				const FVector Toward = (Ground(FVector2f(E.at.x, E.at.y), 250.f) - From).GetSafeNormal();
				FRandomStream R(static_cast<int32>(Seed));
				for (int32 K = 0; K < 4; ++K)
				{
					FParticle& P = Add(EKind::Puff, From, Now + 0.05f * K, 1.2f, 60.f, 250.f, FLinearColor(0.6f, 0.6f, 0.58f), 0);
					P.Vel = (Toward + RandomUnit(R) * 0.4f + FVector(0, 0, 0.5f)).GetSafeNormal() * 900.f;
					P.Drag = 3.f;
					P.Gravity = 300.f;
					P.Alpha0 = 0.7f;
					P.Cell = static_cast<uint8>(K);
				}
			}
			break;
		default: break;
		}
	}
	// Guided missiles the sim resolved on this tick (#388, vehicles.md 10.5): a Hit or CoverHit of a missile weapon with no
	// Shot of its own in this step, or a MissileLost. Each ends the flying missile that carries its shooter, target and
	// weapon (the head is already at the target: the flight took the sim's own time), and draws the strike where the sim
	// put it. A missile that misses gives no event: ExpireMissiles sees it gone from World::missiles().
	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const CombatEvent& E = Events[I];
		const bool bStrike = E.type == CombatEventType::Hit || E.type == CombatEventType::CoverHit;
		if (!(bStrike || E.type == CombatEventType::MissileLost) || !Valid(E.shooter) || !Valid(E.target)
			|| E.weapon >= Data.weapons.size() || !Sim.weaponMissile(E.weapon))
		{
			continue;
		}
		const FWeaponClass& Class = *WeaponClass[E.weapon];
		const int32 Ti = Tracers.IndexOfByPredicate([&](const FTracer& T) {
			return T.bMissile && !T.bResolved && T.Shooter == E.shooter && T.Target == E.target && T.Weapon == E.weapon
				&& T.ImpactTick <= Step;
		});
		const uint32 Seed = HashCombine(Step, static_cast<uint32>(I) + 15485863u);
		UE_LOG(LogContention, Display, TEXT("Missile ends: soldier %u -> %u, %s (lost reason %d), tick %u, game time %.2f s"), E.shooter, E.target,
			E.type == CombatEventType::MissileLost ? TEXT("lost") : (E.type == CombatEventType::CoverHit ? TEXT("cover") : TEXT("hit")),
			static_cast<int32>(E.missileLost), Step, Now);
		if (E.type == CombatEventType::MissileLost)
		{
			++NumMissilesLost;
			if (Ti != INDEX_NONE)
			{
				VeerMissile(Tracers[Ti], Pos(E.target), Now, Seed, Class);
			}
			continue;
		}
		++NumMissilesStruck;
		FVector End;
		if (E.type == CombatEventType::CoverHit)
		{
			const FVector2f End2 = Data.combat.has_value() ? ContentionImpacts::CoverImpactPoint(Grid, *Data.combat, Pos(E.shooter), Pos(E.target))
														   : Pos(E.target);
			End = Ground(End2, 100.f);
			const FString Surface = SurfaceHere(End2);
			ImpactPuff(Surface.IsEmpty() ? FString(TEXT("wall")) : Surface, Class.ImpactScale, End, Now, ERung::HitPuff, Seed);
		}
		else
		{
			End = AimPoint(E.shooter, E.target);
			const FVector From = Ti != INDEX_NONE ? Tracers[Ti].From : Ground(Pos(E.shooter));
			FVector Normal = FVector::ZeroVector;
			if (const TOptional<FVector> OnDoor = DoorHit(Events, I, From, End, Now)) // #907 step 4, as a direct-fire Hit
			{
				End = *OnDoor;
			}
			else if (const TOptional<FVector> OnHull = HullHit(Events, I, From, &Normal)) // #907 step 5
			{
				End = *OnHull;
				++NumHullContacts;
				if (const TOptional<FVector> OnPlate = PlateHit(Events, I, From, End, Normal, Now)) // #1187
				{
					End = *OnPlate;
				}
			}
			const FVector Dir = (End - From).GetSafeNormal();
			switch (SimHitLook(Events, I, HitLook(Data.weapons[E.weapon], UnitOf(E.target))))
			{
			case EHitLook::Bounce:
				++NumBounces;
				Bounce(End, Dir, Class.ImpactScale, Now, Seed);
				break;
			case EHitLook::Penetration:
				++NumPenetrations;
				Penetration(End, Class.ImpactScale, Now, Seed, E.target);
				break;
			default:
				if (ContentionFog::IsShown(Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), E.target))
				{
					SoftHit(End, Now, Seed);
				}
				break;
			}
		}
		if (Ti != INDEX_NONE)
		{
			EndMissile(Ti, End, Now);
		}
	}
	// A vehicle that brewed up (#151, vehicles.md 8.5) or was knocked out (#907) burns or smokes from the moment its death
	// plays: after the Kill loop above, so a round still in flight sets it alight when it lands. Shown whoever can see the vehicle: a burning tank's
	// smoke stands over the fog of war as a penetration's flash does.
	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const CombatEvent& E = Events[I];
		const bool bBrewUp = E.outcome == simcore::VehicleOutcome::BrewedUp;
		if (E.type != CombatEventType::VehicleDamaged || !(bBrewUp || E.outcome == simcore::VehicleOutcome::KnockedOut)
			|| !Valid(E.target))
		{
			continue;
		}
		const float* Delay = OutDeathDelay.Find(E.target);
		FBurning& B = AddWreck(Ground(Pos(E.target), BurningRoofCm), Now + (Delay ? *Delay : 0.f), bBrewUp,
			HashCombine(Step, static_cast<uint32>(I) + BurningSalt));
		if (bBrewUp)
		{
			B.Vehicle = static_cast<int32>(E.target);
			B.DelayS = Delay ? *Delay : 0.f;
		}
		ContentionUnitArt::FWreckAnchors Anchors;
		if (BattleView->WreckAnchors(E.target, bBrewUp, Anchors))
		{
			Anchor(B, Anchors); // the fire, smoke and jets where Codex's burnt model puts them
		}
		if (bBrewUp)
		{
			BrewUpFireball(B, HashCombine(Step, static_cast<uint32>(I) + BrewUpFireballSalt)); // as its death plays, before the fire
		}
		++(bBrewUp ? NumBrewUps : NumKnockouts);
	}
}

UContentionVfxComponent::FBurning& UContentionVfxComponent::AddWreck(const FVector& Roof, float Start, bool bBrewUp, uint32 Seed)
{
	FBurning& B = Burning.AddDefaulted_GetRef();
	B.At = Roof;
	B.Start = Start;
	B.bBrewUp = bBrewUp;
	B.Random.Initialize(static_cast<int32>(Seed));
	B.Phase = B.Random.FRand();
	B.FireFromS = bBrewUp ? 0.f : -1.f; // a knocked-out vehicle never burns: the sim says it is cold cover (wrecks.md 9)
	B.SmokeAt = Roof;
	return B;
}

void UContentionVfxComponent::BrewUpFireball(FBurning& B, uint32 Seed)
{
	// The ammunition and fuel going up at the moment of the kill (#907 step 5), drawn as #819's blast fireball at the wreck's fire
	// point: a flash, rolling orange balls that swell and rise, and a sooty shell born round them as they burn out. Effect 0, as the
	// fire after it (never dropped). Every draw in a fixed order from the wreck's own seed (#1059).
	// #1173: on a wreck the Brew907 gas draws, the gas is the fireball (BREW.md: "This replaces the round glow lobes and their
	// follow-on puffs"); the first flash and the light stay on the timeline. The stream is this call's own, so skipping its draws
	// moves no other random number. The choice is kept on the wreck: EmitHullFires draws the gas from it, never asks again.
	B.bGasBurst = BrewOn(B);
	const bool bGas = B.bGasBurst;
	FRandomStream R(static_cast<int32>(Seed));
	const float BallCm = FMath::Max(BrewUpFireballM * CmPerMetre, PxToCm(B.At, Config.BlastFlashMinPx));
	FParticle& Flash = Add(EKind::Glow, B.At + FVector(0.f, 0.f, BallCm * 0.15f), B.Start, 0.15f, BallCm * 0.4f, BallCm * 0.7f,
		FLinearColor(1.f, 0.7f, 0.4f) * FireballGlow, 0);
	Flash.MinPx = Config.BlastFlashMinPx;
	Flash.Read = Config.ReadBlast;
	for (int32 K = 0; K < (bGas ? 0 : BrewUpBalls); ++K)
	{
		const float X = R.FRandRange(-0.25f, 0.25f);
		const float Y = R.FRandRange(-0.25f, 0.25f);
		const float Z = R.FRandRange(0.05f, 0.4f);
		const float Life = BrewUpFireballS * R.FRandRange(0.7f, 1.2f);
		const float Grow = R.FRandRange(0.6f, 0.9f);
		const float VX = R.FRandRange(-60.f, 60.f);
		const float VY = R.FRandRange(-60.f, 60.f);
		const float VZ = R.FRandRange(200.f, 450.f);
		FParticle& P = Add(EKind::Glow, B.At + FVector(X, Y, Z) * BallCm, B.Start + 0.03f * K, Life, BallCm * 0.3f, BallCm * Grow,
			FLinearColor(1.f, 0.48f, 0.16f) * FireballGlow, 0);
		P.Vel = FVector(VX, VY, VZ) * (BallCm / 300.f);
		P.Drag = 3.f;
		P.Read = Config.ReadBlast;
		P.MinPx = Config.FlashMinPx;
	}
	for (int32 K = 0; K < (bGas ? 0 : BrewUpBalls); ++K)
	{
		const float X = R.FRandRange(-0.35f, 0.35f);
		const float Y = R.FRandRange(-0.35f, 0.35f);
		const float Z = R.FRandRange(0.3f, 0.7f);
		const float VZ = R.FRandRange(150.f, 350.f);
		const float Roll = R.FRandRange(0.f, 360.f);
		const float Spin = R.FRandRange(-15.f, 15.f);
		FParticle& P = Add(EKind::Puff, B.At + FVector(X, Y, Z) * BallCm, B.Start + BrewUpFireballS * 0.5f, 4.f, BallCm * 0.5f,
			BallCm * 1.3f, Config.BrewUp.SmokeColour, 0);
		P.Vel = FVector(0.f, 0.f, VZ) * (BallCm / 300.f);
		P.Drag = 1.5f;
		P.Alpha0 = 0.8f;
		P.FadeIn = 0.1f;
		P.Read = Config.ReadBlast;
		P.Cell = static_cast<uint8>(K % 4);
		P.Roll = Roll;
		P.Spin = Spin;
	}
	LightRequests.Add({B.At + FVector(0.f, 0.f, BallCm * 0.3f), B.Start, BrewUpFireballS, 3.f * BallCm, BlastLightCandela * 2.f, true});
	if (bGas)
	{
		++NumBrewGlowsLeft;
		return;
	}
	++NumFireballs;
	++NumBrewUpFireballs;
}

bool UContentionVfxComponent::BrewOn(const FBurning& B) const
{
	return B.bBrewUp && Brew && HullFireOn(B) && CVarBrew.GetValueOnGameThread() != 0;
}

bool UContentionVfxComponent::HullFireOn(const FBurning& B) const
{
	return B.bHullFire && HullFire && CVarHullFire.GetValueOnGameThread() != 0;
}

FVector2f UContentionVfxComponent::HullSunXY()
{
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::WeatherConfig* Schedule = Subsystem ? Subsystem->GetWeather() : nullptr;
	const float SunDim = Schedule && Sim
		? FMath::Clamp(ContentionWeather::LookAt(*Schedule, Sim->tick(), Config.Weather, Config.WeatherDefault).SunDim, 0.f, 1.f)
		: 0.f;
	const FVector ToSun = BoreSunDir() * (1.f - SunDim);
	return FVector2f(static_cast<float>(ToSun.X), static_cast<float>(ToSun.Y));
}

void UContentionVfxComponent::EmitHullFires(float Now)
{
	// One cube per burning Wreck13 wreck (HULL_FIRE.md "Presenter contract"): its age and phase are the wreck's own (FBurning keeps
	// them through culling), so a redraw picks up where it was. Toward the sun as the roof column (dimmed to nothing as the weather
	// dims the sun); the wind and the rise are the wreck smoke's own (WindCmps, SmokeRiseMps).
	HullXf.Reset();
	HullData.Reset();
	BrewXf.Reset();
	BrewData.Reset();
	HullLamps.Reset();
	if (!HullFire || CVarHullFire.GetValueOnGameThread() == 0)
	{
		return;
	}
	const FBrewUp& Look = Config.BrewUp;
	const FVector Wind = WindCmps() / CmPerMetre;
	bool bSun = false;
	FVector2f Sun = FVector2f::ZeroVector;
	for (FBurning& B : Burning)
	{
		if (!HullFireOn(B))
		{
			continue;
		}
		const float Age = Now - B.Start;
		const ContentionHullFire::FLevels L = ContentionHullFire::LevelsAt(Age, B.FireFromS, Look.SmokeRiseMps, LookOf(B));
		if (L.IsEmpty())
		{
			continue;
		}
		if (!bSun)
		{
			Sun = HullSunXY();
			bSun = true;
		}
		ContentionHullFire::FCue Gas;
		if (!ContentionHullFire::Cue(B.At, Age, B.Phase, L, FVector2f(Wind.X, Wind.Y), Look.SmokeRiseMps, Sun, Gas))
		{
			continue;
		}
		// #1173: the first EndS of a brew-up the same cube with M_Brew and the gas's three floats (BREW.md: the same cube, socket,
		// shear, heat and age), then back in the hull fire batch at the same age. Age is from the wreck's Start, so a seek or a
		// wreck drawn again mid-burst resumes the burst where it is, and it never loops. B is non-const here (the loop above binds
		// FBurning&, as bHullDrawn's write below needs). Event cannot refuse: Age >= 0 (LevelsAt is empty before Start) and Phase is
		// AddWreck's FRand(), in [0, 1). Nothing here is culled by the camera (every burning wreck is visited each frame; the engine
		// culls the drawn cube), so NumBrewGas below NumBrewGlowsLeft means a burst never drawn at all: Contention.HullFire 0 for
		// its whole 2.25 s (the A/B: the flame cards draw instead), or a refusal by Cue or Event.
		ContentionBrew::FBurst Burst;
		if (B.bGasBurst && Brew && ContentionBrew::Event(Age, B.Phase, true, Burst) && Burst.IsOn())
		{
			BrewXf.Add(ContentionHullFire::CubeTransform(Gas));
			ContentionBrew::Pack(Gas, Burst, BrewData);
			if (!B.bBrewDrawn)
			{
				B.bBrewDrawn = true;
				++NumBrewGas;
			}
		}
		else
		{
			HullXf.Add(ContentionHullFire::CubeTransform(Gas));
			ContentionHullFire::Pack(Gas, HullData);
		}
		HullLamps.Add({Gas.LampCm, Gas.Power});
		if (!B.bHullDrawn)
		{
			B.bHullDrawn = true;
			++NumHullFires;
		}
	}
	PeakHullFires = FMath::Max(PeakHullFires, HullXf.Num() + BrewXf.Num());
	PeakBrewGas = FMath::Max(PeakBrewGas, BrewXf.Num());
}

void UContentionVfxComponent::Anchor(FBurning& B, const ContentionUnitArt::FWreckAnchors& A) const
{
	B.At = A.Fire;
	B.SmokeAt = A.Smoke;
	B.Hatches = A.Hatches;
	B.bHullFire = A.bWreck13;
}

FVector UContentionVfxComponent::WindCmps() const
{
	const FBrewUp& Look = Config.BrewUp;
	const float Rad = FMath::DegreesToRadians(Look.WindToDeg);
	return ContentionCoords::ToWorld(FMath::Sin(Rad), FMath::Cos(Rad)) * Look.WindMps; // ToWorld is linear: a direction in cm
}

FBrewUp UContentionVfxComponent::LookOf(const FBurning& B) const
{
	// A plain copy of FBrewUp (floats and colours, nothing on the heap), a few times per live wreck per frame.
	static_assert(std::is_trivially_copyable_v<FBrewUp> && sizeof(FBrewUp) <= 256);
	FBrewUp Look = Config.BrewUp;
	if (B.BurnS >= 0.f)
	{
		Look.BurnS = B.BurnS;
		Look.FadeS = FMath::Min(B.FadeS, B.BurnS);
	}
	return Look;
}

void UContentionVfxComponent::SyncWrecks(float Now)
{
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	if (!Sim || !Data || !Data->combat || !Sim->hulksOn() || Subsystem->IsMatchOver())
	{
		return; // once play has stopped the sim's clock stands still: the fires burn on by the view's
	}
	for (FBurning& B : Burning)
	{
		if (B.Vehicle == INDEX_NONE)
		{
			continue;
		}
		const simcore::Hulk* Hulk = nullptr;
		for (const simcore::Hulk& K : Sim->hulks())
		{
			if (static_cast<int32>(K.vehicle) == B.Vehicle)
			{
				Hulk = &K;
				break;
			}
		}
		if (!Hulk)
		{
			// Never for a hulk seen before: wrecks.md 8.3, "Nothing removes a hulk", and World::hulksOn_ is set once, in initHulks().
			continue;
		}
		const FHulkFire Fire = HulkFireAt(*Hulk, static_cast<int64>(Sim->tick()), Subsystem->GetAlpha(),
			static_cast<int64>(Sim->hulkBurnTicks()), B.DelayS);
		const bool bFirst = B.BurnS < 0.f;
		B.Start = Now - Fire.AgeS;
		B.BurnS = Fire.BurnS;
		B.FadeS = static_cast<float>(Data->combat->hulks.smokeFadeS);
		const bool bCold = Hulk->stage == simcore::HulkStage::Cold;
		if (bFirst || (bCold && !B.bCooled))
		{
			const simcore::Vec2 At = Sim->soldierPosition(Hulk->vehicle);
			UE_LOG(LogContention, Display, TEXT("Hulk fire (#1337): vehicle %d at (%.1f, %.1f) %s at tick %lld, age %.2f of %.2f s, flames %.2f"),
				B.Vehicle, At.x, At.y, bCold ? TEXT("cold") : TEXT("burning"), static_cast<int64>(Hulk->stageTick), Fire.AgeS, Fire.BurnS,
				WreckLevels(Fire.AgeS, B.FireFromS, LookOf(B)).Fire);
		}
		B.bCooled = bCold;
	}
}

void UContentionVfxComponent::EmitBurning(float Now)
{
	SyncWrecks(Now);
	Burning.RemoveAllSwap([&](const FBurning& B) { return Now - B.Start >= WreckEndS(B.FireFromS, LookOf(B)); });
	const bool bFlips = FlipsReady();
	const FVector Wind = WindCmps();
	for (FBurning& B : Burning)
	{
		const FBrewUp Look = LookOf(B);
		const float Age = Now - B.Start;
		if (Age <= B.EmittedTo)
		{
			continue; // not alight yet (the round is in flight), or no time has passed
		}
		const FWreckLevels Level = WreckLevels(Age, B.FireFromS, Look);
		FRandomStream& R = B.Random;
		// Cook-off (#907): jets of flame from the hatches, tilted a little, for the first CookoffS of a brew-up. Codex's clip
		// is the whole jet; Effect 0 as the fire below.
		if (bFlips && B.bBrewUp)
		{
			const float To = FMath::Min(Age, Look.CookoffS);
			const int32 First = B.EmittedTo == 0.f && Look.JetsPerS > 0.f ? 1 : 0; // the first goes with the blast
			for (int32 K = B.EmittedTo < Look.CookoffS ? First + BrewUpDue(B.EmittedTo, To, Look.JetsPerS, 1.f) : 0; K > 0; --K)
			{
				// Out of one of the model's hatches (#907 step 2), else anywhere over the roof.
				const FVector Hatch = B.Hatches.Num() > 0
					? B.Hatches[R.RandRange(0, B.Hatches.Num() - 1)] - B.At + FVector(0, 0, R.FRandRange(0.f, 15.f))
					: FVector(R.FRandRange(-120.f, 120.f), R.FRandRange(-120.f, 120.f), R.FRandRange(0.f, 40.f));
				const FVector Axis(R.FRandRange(-0.35f, 0.35f), R.FRandRange(-0.35f, 0.35f), 1.f);
				const float Size = Look.JetM * CmPerMetre * R.FRandRange(0.7f, 1.15f);
				FParticle& J = AddFlip(EBook::CookoffJet, B.At + Hatch, Axis, Now, BookArt[static_cast<int32>(EBook::CookoffJet)].ClipS,
					Size, Size, FLinearColor(FlipFlashGain, FlipFlashGain, FlipFlashGain), 0);
				J.MinPx = Config.FlashMinPx;
				J.Read = Config.ReadSecondary;
			}
		}
		// Flames: without the flipbooks, short-lived glows low on the hull, licking upward (Render draws the clip otherwise).
		// Effect 0: the fire is outside the impact budget (it is one long effect, capped by the rates), and never dropped.
		// #907 step 6: none on a wreck the hull fire volume draws (its flame is the volume's).
		const bool bVolume = HullFireOn(B);
		for (int32 K = bFlips || bVolume ? 0 : BrewUpDue(B.EmittedTo, Age, Look.FlamesPerS, Level.Fire); K > 0; --K)
		{
			const FVector Off(R.FRandRange(-90.f, 90.f), R.FRandRange(-90.f, 90.f), R.FRandRange(-60.f, 30.f));
			const float Size = Look.FlameM * CmPerMetre * R.FRandRange(0.6f, 1.f) * FMath::Lerp(0.5f, 1.f, Level.Fire);
			FParticle& F = Add(EKind::Glow, B.At + Off, Now, Look.FlameLifeS * R.FRandRange(0.7f, 1.2f), Size, Size * 0.4f,
				Look.FlameColour * FireballGlow, 0);
			F.Vel = FVector(0, 0, R.FRandRange(150.f, 320.f));
			F.MinPx = Config.FlashMinPx;
			F.Read = Config.ReadSecondary;
		}
		// Smoke: dark puffs that rise, spread and thin into a column over the fire, drifting with the breeze; grey ones,
		// fewer and paler, over a smoking deck or a smoulder. The clip (Render) is the column's dense base; these carry it up.
		// #907 step 6: over a hull fire volume the black ones are let out at the volume's leaning top, once its smoke has reached
		// it (HULL_FIRE.md: no fresh black puffs inside the volume). Puffs already let out finish as they were.
		const float Rate = Look.SmokePerS * Level.Fire + Look.SmokePerS * 0.5f * Level.Grey;
		const ContentionHullFire::FLevels Gas = bVolume
			? ContentionHullFire::LevelsAt(Age, B.FireFromS, Look.SmokeRiseMps, Look)
			: ContentionHullFire::FLevels();
		const FVector2f Lean = ContentionHullFire::LeanFor(FVector2f(Wind.X, Wind.Y) / CmPerMetre, Look.SmokeRiseMps);
		const float VolumeTopCm = (ContentionHullFire::HeightM - ContentionHullFire::DropM) * CmPerMetre;
		const FVector VolumeTop = B.At + FVector(Lean.X * VolumeTopCm, Lean.Y * VolumeTopCm, VolumeTopCm);
		for (int32 K = BrewUpDue(B.EmittedTo, Age, Rate, 1.f); K > 0; --K)
		{
			const bool bBlack = R.FRand() * (Level.Fire + 0.5f * Level.Grey) < Level.Fire;
			const bool bAtTop = bBlack && bVolume;
			if (bAtTop && Gas.TopM < ContentionHullFire::HeightM)
			{
				continue; // the volume's own smoke has not reached its top yet: nothing is let out over it
			}
			const float Size = Look.SmokeM * CmPerMetre * R.FRandRange(0.8f, 1.2f) * (bBlack ? 1.f : 0.7f);
			const float Lift = bBlack && bFlips ? Look.OilClipM * CmPerMetre * 0.6f : 40.f; // from the top of the clip's column
			const FLinearColor Colour = bBlack ? Look.SmokeColour : Look.GreySmokeColour;
			const FVector Jitter(R.FRandRange(-60.f, 60.f), R.FRandRange(-60.f, 60.f), 0.f);
			const float Life = Look.SmokeLifeS * R.FRandRange(0.8f, 1.2f);
			FParticle& P = Add(EKind::Puff, (bAtTop ? VolumeTop : (bBlack ? B.At : B.SmokeAt) + FVector(0.f, 0.f, Lift)) + Jitter, Now,
				Life, Size, Size * Look.SmokeGrow, Colour, 0);
			P.Vel = Wind + FVector(R.FRandRange(-60.f, 60.f), R.FRandRange(-60.f, 60.f), Look.SmokeRiseMps * CmPerMetre * (bBlack ? 1.f : 0.5f));
			P.Alpha0 = bBlack ? 0.55f : 0.45f; // 0.8 over near-black made one flat black blob (w1)
			P.FadeIn = 0.08f;
			P.Cell = static_cast<uint8>(R.RandRange(0, 3));
			P.Roll = R.FRandRange(0.f, 360.f);
			P.Spin = R.FRandRange(-12.f, 12.f);
			P.Read = Config.ReadSecondary;
		}
		B.EmittedTo = Age;
	}
}

// --- Per frame ---

FString UContentionVfxComponent::SurfaceHere(FVector2f Metres) const
{
	const simcore::DataTables* Data = Subsystem->GetData();
	return SurfaceAt(Subsystem->GetLiveGrid(), Metres, Data && Data->combat ? &*Data->combat : nullptr);
}

FVector UContentionVfxComponent::Ground(FVector2f Metres, float AboveCm) const
{
	return ContentionCoords::ToWorld(Metres, BattleView->GroundAt(Metres) + AboveCm);
}

void UContentionVfxComponent::UpdateView()
{
	FView& V = CameraView;
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager)
	{
		V.bValid = false;
		return;
	}
	V.Location = PC->PlayerCameraManager->GetCameraLocation();
	const FRotationMatrix M(PC->PlayerCameraManager->GetCameraRotation());
	V.Forward = M.GetUnitAxis(EAxis::X);
	V.Right = M.GetUnitAxis(EAxis::Y);
	V.Up = M.GetUnitAxis(EAxis::Z);
	FVector2D Size(1920.0, 1080.0);
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport())
	{
		Viewport->GetViewportSize(Size);
	}
	Size.X = FMath::Max(Size.X, 1.0);
	Size.Y = FMath::Max(Size.Y, 1.0);
	V.ViewPx = FVector2f(static_cast<float>(Size.X), static_cast<float>(Size.Y));
	const float TanHalf = FMath::Tan(FMath::DegreesToRadians(PC->PlayerCameraManager->GetFOVAngle() * 0.5f));
	V.CmPerPxAt1Cm = 2.f * TanHalf / static_cast<float>(Size.X);
	V.CosHalfFov = FMath::Cos(FMath::Atan(TanHalf * FMath::Sqrt(1.f + FMath::Square(static_cast<float>(Size.Y / Size.X)))));
	if (const AContentionCameraPawn* Pawn = Cast<AContentionCameraPawn>(PC->GetPawn()))
	{
		V.HeightM = Pawn->GetHeightMetres();
		V.Focus = Pawn->GetFocus();
	}
	else
	{
		V.HeightM = 90.f;
		V.Focus = V.Location + V.Forward * 9000.0;
	}
	V.bValid = true;
}

float UContentionVfxComponent::ReadOpacity(const FParticle& P, float T, float GlowScale)
{
	// As Render draws it: a puff's or clip's alpha with its fade-in and the fade over its life; a glow's brightness (opaque at 1).
	const float In = P.FadeIn > 0.f ? FMath::Min(1.f, T / P.FadeIn) : 1.f;
	switch (P.Kind)
	{
	case EKind::Puff:
	case EKind::Flip: return P.Alpha0 * In * (1.f - T);
	case EKind::MgBurst: return 1.f;
	default: return FMath::Min(1.f, P.Colour.GetMax() * GlowScale * FMath::Pow(FMath::Max(0.f, 1.f - T), 1.5f));
	}
}

bool UContentionVfxComponent::ScreenPx(const FVector& At, FVector2f& Out) const
{
	if (!CameraView.bValid)
	{
		return false;
	}
	const FVector D = At - CameraView.Location;
	const double Depth = FVector::DotProduct(D, CameraView.Forward);
	if (Depth <= 1.0)
	{
		return false;
	}
	const double PerPx = Depth * CameraView.CmPerPxAt1Cm;
	Out = FVector2f(static_cast<float>(FVector::DotProduct(D, CameraView.Right) / PerPx),
		static_cast<float>(FVector::DotProduct(D, CameraView.Up) / PerPx));
	return FMath::Abs(Out.X) <= CameraView.ViewPx.X * 0.5f && FMath::Abs(Out.Y) <= CameraView.ViewPx.Y * 0.5f;
}

FString UContentionVfxComponent::ReadLine() const
{
	if (!bReadStats)
	{
		return FString();
	}
	auto Count = [this](int32 K) { return ReadNow.Seen[K].Num() + ReadNow.Unnamed[K]; };
	// #1345: a blast's layers: how many blasts show one (lingering smoke has no budget record: its puffs), and its extent on screen.
	FString Blasts;
	const TCHAR* const Names[] = {TEXT("flash"), TEXT("dirt"), TEXT("chunks"), TEXT("ring"), TEXT("smoke")};
	for (int32 K = ReadBlastFlash; K < ReadKinds; ++K)
	{
		const FVector2f Size = Count(K) > 0 ? ReadNow.Extent[K].GetSize() : FVector2f::ZeroVector;
		Blasts += FString::Printf(TEXT("; blast %s %d %.0f x %.0f px"), Names[K - ReadBlastFlash], Count(K), Size.X, Size.Y);
	}
	return FString::Printf(TEXT("flash %d %.1f px; smoke %d %.1f px; impact %d %.1f px; tracer %d %.1f x %.1f px; spawned flashes %d, "
								"impacts %d, tracers %d%s"),
		Count(ReadFlash), ReadNow.MaxPx[ReadFlash], Count(ReadSmoke), ReadNow.MaxPx[ReadSmoke], Count(ReadImpact),
		ReadNow.MaxPx[ReadImpact], ReadNow.Tracers, ReadNow.TracerLenPx, ReadNow.TracerWidthPx, NumFlashes, NumImpacts, NumTracers, *Blasts);
}

float UContentionVfxComponent::PxToCm(const FVector& At, float Px) const
{
	return CameraView.bValid ? Px * CameraView.CmPerPxAt1Cm * static_cast<float>(FVector::Dist(At, CameraView.Location)) : 0.f;
}

float UContentionVfxComponent::ReadScaleAt(const FVector& At) const
{
	return CameraView.bValid
		? ReadScale(static_cast<float>(FVector::Dist(At, CameraView.Location) / CmPerMetre), Config.CloseMaxM, Config.MaxReadScale)
		: 1.f;
}

bool UContentionVfxComponent::OnScreen(const FVector& At) const
{
	return !CameraView.bValid
		|| FVector::DotProduct((At - CameraView.Location).GetSafeNormal(), CameraView.Forward) >= CameraView.CosHalfFov;
}

FTransform UContentionVfxComponent::Billboard(const FVector& At, float SizeCm, float RollDeg) const
{
	const float Rad = FMath::DegreesToRadians(RollDeg);
	const FVector X = CameraView.Right * FMath::Cos(Rad) + CameraView.Up * FMath::Sin(Rad);
	const FQuat Q = FRotationMatrix::MakeFromXZ(X, -CameraView.Forward).ToQuat();
	const float S = SizeCm / 100.f;
	return FTransform(Q, At, FVector(S, S, 1.f));
}

void UContentionVfxComponent::DrawSmoke(float Now, float DeltaSeconds, TArray<FTransform>& Xf, TArray<float>& Data,
	TArray<float>& Dist, TArray<FScreenFlip>& Screens)
{
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables& Tables = *Subsystem->GetData();
	const std::vector<simcore::SmokeCloudView> Clouds = Sim.smokeClouds();
	PeakClouds = FMath::Max(PeakClouds, static_cast<int32>(Clouds.size()));
	TSet<uint32> Seen;
	// #1220: screens in the lit grey clip when it is built and switched on. They lean and creep with the wreck smoke's breeze.
	const bool bScreenClip = FlipsReady() && ScreenSmoke && CVarSmokeScreen.GetValueOnGameThread() != 0;
	// #1249: the smoke screens (not blast dust) in Codex's low rolling screen clip when it is built and switched on.
	const bool bBankClip = bScreenClip && BankSmoke && CVarSmokeScreenClip.GetValueOnGameThread() != 0;
	const bool bReport = bReportScreens;
	bReportScreens = false;
	const float WindRad = FMath::DegreesToRadians(Config.BrewUp.WindToDeg);
	// The breeze in the sim's metres, as WindCmps() reads it (ToWorld(sin, cos)). ScreenPuffs bounds each puff's drift and lean
	// along it; the drawn lean (ScreenAxis) and the drawn foot (Ground(C2 + P.Foot) = ContentionCoords::ToWorld(C2 + P.Foot, ..))
	// both go through the one ContentionCoords::ToWorld, so they point the way the bound assumed (pinned in Contention.Smoke.Screen).
	const FVector2f SimWind(FMath::Sin(WindRad), FMath::Cos(WindRad));
	const float ScreenLean = FMath::Min(ContentionSmoke::ScreenMaxLean,
		Config.BrewUp.SmokeRiseMps > 0.f ? Config.BrewUp.WindMps / Config.BrewUp.SmokeRiseMps : 0.f);
	const FVector ScreenAxis = ContentionSmoke::ScreenAxisWorld(SimWind, ScreenLean);
	const float GreyClipS = BookArt[static_cast<int32>(EBook::GreySmoke)].ClipS;
	TArray<ContentionSmoke::FScreenPuff> ScreenPuffs;
	int32 ScreenPuffsDrawn = 0;
	const FSmokeLook DustLook = BlastDustLook(Config.Dust);
	for (const simcore::SmokeCloudView& C : Clouds)
	{
		if (C.density <= 0)
		{
			continue; // waiting to start: not drawn (combat.md 6.8); the launch is the throw arc or the discharger pop
		}
		Seen.Add(C.id);
		// vfx.json smoke looks are keyed by source, and by weapon id for mortar shells (mortar_81, mortar_120).
		FString Key = C.source == simcore::SmokeSource::Discharger ? TEXT("discharger") : TEXT("grenade");
		if (C.source == simcore::SmokeSource::Shell && C.weapon < Tables.weapons.size())
		{
			Key = UTF8_TO_TCHAR(Tables.weapons[C.weapon].id.c_str());
		}
		// A burning building's cloud (#1035, building-fire.md 12): drawn over exactly its cells like the rest, darker. vfx.json
		// smoke.fire when the design lane adds it, else ContentionBuildingFire::FLook's.
		FSmokeLook FireSmoke;
		FireSmoke.Colour = FireLook.GroundSmokeColour;
		FireSmoke.TopM = FireLook.GroundSmokeTopM;
		FireSmoke.MaxAlpha = FireLook.GroundSmokeMaxAlpha;
		const bool bFire = C.source == simcore::SmokeSource::Fire;
		if (bFire)
		{
			Key = TEXT("fire");
		}
		// A blast dust cloud (#939, weather.md 5 and 7.3): drawn like smoke over exactly its footprint, in the dust look
		// (vfx.json weather.dust through BlastDustLook, #1371). Its density already peaks at blast_dust.density, so its opacity does too.
		const bool bDust = C.source == simcore::SmokeSource::Dust;
		const FSmokeLook* Look = bDust ? &DustLook : Config.Smoke.Find(Key);
		if (!Look)
		{
			Look = bFire ? &FireSmoke : Config.Smoke.Find(TEXT("grenade"));
		}
		const FSmokeLook L = Look ? *Look : FSmokeLook();
		const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(FMath::Max(0, C.centre.x)),
			static_cast<uint32>(FMath::Max(0, C.centre.y)));
		const FVector2f C2(Centre.x, Centre.y);
		// combat.md 6.8: footprint radius 2 r + 1 m (r in cells) for the sim's current r. A cloud first seen is drawn at its
		// size at once; each later step of r is eased in at 2 m per 0.5 s (a cell step), never past the sim's radius, so
		// no dense smoke is drawn outside the footprint.
		const float Want = ContentionSmoke::FootprintRadiusMetres(C.radius);
		float* Known = CloudRadius.Find(C.id);
		float& Drawn = Known ? *Known : CloudRadius.Add(C.id, Want);
		Drawn = FMath::FInterpConstantTo(Drawn, Want, DeltaSeconds, static_cast<float>(simcore::kCellSizeM) / 0.5f);
		const float Density = static_cast<float>(C.density);
		// The fire's ground cloud keeps the dark sprites (a burning building's own smoke is the roof column and the clips).
		const bool bScreen = C.source == simcore::SmokeSource::Grenade || C.source == simcore::SmokeSource::Discharger
			|| C.source == simcore::SmokeSource::Shell || bDust;
		if (bScreen && bScreenClip)
		{
			ContentionSmoke::FScreenCloud Cloud;
			Cloud.Id = C.id;
			Cloud.FullM = ContentionSmoke::FullFootprintMetres(Sim, Tables, C);
			Cloud.DrawnM = Drawn;
			Cloud.Density = Density;
			Cloud.MaxAlpha = L.MaxAlpha;
			Cloud.TopM = L.TopM * CVarSmokeScreenHeight.GetValueOnGameThread();
			Cloud.AgeS = static_cast<float>(Sim.tick() - FMath::Min(Sim.tick(), C.startTick)) / static_cast<float>(simcore::kTicksPerSecond);
			Cloud.NowS = Now;
			Cloud.Wind = SimWind;
			Cloud.Lean = ScreenLean;
			Cloud.Overlap = CVarSmokeScreenOverlap.GetValueOnGameThread();
			ContentionSmoke::ScreenPuffs(Cloud, ScreenPuffs);
			// The clip's colour is the look's divided by the atlas's mean, as the wreck's grey smoke (#965): on average the puffs are
			// the look's colour, and the six-way maps shade them light on the sun side and grey on the other.
			const FLinearColor Tint = L.Colour * (CVarSmokeScreenTint.GetValueOnGameThread() / GreyAtlasMean);
			float Reach = 0.f;
			for (const ContentionSmoke::FScreenPuff& P : ScreenPuffs)
			{
				Reach = FMath::Max(Reach, ContentionSmoke::ScreenReachM(P, Cloud.Wind, Cloud.Lean));
				if (P.Alpha <= 0.f)
				{
					continue;
				}
				FScreenFlip& F = Screens.AddDefaulted_GetRef();
				F.Foot = Ground(C2 + P.Foot);
				F.Axis = ScreenAxis;
				F.SizeCm = P.SizeM * CmPerMetre;
				F.Colour = Tint;
				F.Alpha = P.Alpha;
				F.Age = LoopAge(Now, GreyClipS * ScreenClipSlow, P.Phase); // a screen churns slower than a building's plume
				F.bBank = bBankClip && !bDust; // blast dust keeps the grey clip (BANK.md)
				++ScreenPuffsDrawn;
			}
			if (bReport)
			{
				// The drawn screen against the sim's cells: every puff inside the footprint (reach <= footprint), and how many of
				// the cells the sim covers lie under a puff's dense core.
				int32 Cells = 0;
				const float Core =
					ContentionSmoke::ScreenCoverage(ScreenPuffs, C.radius, ContentionSmoke::ScreenClipCoreHalfWidth, &Cells);
				const float Any = ContentionSmoke::ScreenCoverage(ScreenPuffs, C.radius, ContentionSmoke::ScreenClipHalfWidth);
				UE_LOG(LogContention, Display,
					TEXT("Contention.SmokeReport: cloud %u (%s) at cell (%d, %d): r %u (%d cells), footprint %.1f m (full %.1f, drawn %.1f), "
						 "%d puffs, farthest reach %.2f m (%s), cell centres under a puff's dense core %.0f%%, under any of its smoke %.0f%%, "
						 "alpha %.2f, d %.3f, lean %.2f, drift <= %.1f m from home"),
					C.id, bDust ? TEXT("dust") : *Key, C.centre.x, C.centre.y, C.radius, Cells, ContentionSmoke::FootprintRadiusMetres(C.radius), Cloud.FullM,
					Drawn, ScreenPuffs.Num(), Reach, Reach <= Drawn + 0.01f ? TEXT("inside") : TEXT("OUTSIDE"), Core * 100.f, Any * 100.f,
					ContentionSmoke::CloudAlpha(Density, L.MaxAlpha), Density, ScreenLean, ContentionSmoke::ScreenDriftM * 0.5f);
			}
			continue;
		}
		FRandomStream R(static_cast<int32>(HashCombine(C.id, 0x5A0Bu)));
		const int32 N = FMath::Clamp(FMath::RoundToInt(Drawn * 2.5f), 12, FMath::Max(12, Config.SmokeSpritesPerCloud));
		const float Grown = FMath::Min(1.f, Drawn / 8.f); // the dome rises to `top` as the cloud reaches full size
		// A sprite never reaches past the footprint: its size is at most the footprint's diameter and its centre sits at
		// most (footprint - half its size) from the cloud's centre.
		const float SpriteM = FMath::Min(FMath::Max(2.f * Drawn * 1.6f / FMath::Sqrt(static_cast<float>(N)), 3.f), 2.f * Drawn);
		const float Sprite = SpriteM * CmPerMetre;
		const float MaxOffset = ContentionSmoke::MaxSpriteOffsetMetres(Drawn, SpriteM * 0.5f);
		// Many overlapping, partly transparent sprites rather than a few opaque ones: the cloud thickens toward its
		// heart and stays see-through at the rim (a few opaque lobes read as cotton wool).
		const float Alpha = ContentionSmoke::CloudAlpha(Density, L.MaxAlpha) * 0.55f;
		for (int32 K = 0; K < N; ++K)
		{
			const float A = R.FRandRange(0.f, UE_TWO_PI);
			const float Rad = FMath::Sqrt(R.FRand()) * MaxOffset;
			const float Edge = Rad / FMath::Max(Drawn, 0.01f);
			const float Up = L.TopM * Grown * (0.2f + 0.6f * (1.f - Edge * Edge)) * R.FRandRange(0.7f, 1.2f);
			const FVector2f P2 = C2 + FVector2f(FMath::Cos(A), FMath::Sin(A)) * Rad;
			const FVector At = Ground(P2, Up * CmPerMetre + 0.125f * Sprite);
			const float Roll = R.FRandRange(0.f, 360.f) + Now * R.FRandRange(-4.f, 4.f);
			// Self-shadowed: the low and inner sprites darker than the sunlit top.
			const float Shade = R.FRandRange(0.65f, 0.8f) * FMath::Lerp(0.5f, 1.05f, FMath::Clamp(Up / FMath::Max(1.f, L.TopM), 0.f, 1.f)); // #341: stronger, for volume
			Xf.Add(Billboard(At, Sprite * R.FRandRange(0.85f, 1.15f), Roll));
			const uint8 Cell = static_cast<uint8>(R.RandRange(0, 3));
			Data.Append({L.Colour.R * Shade, L.Colour.G * Shade, L.Colour.B * Shade, Alpha, (Cell % 2) * 0.5f, (Cell / 2) * 0.5f});
			Dist.Add(static_cast<float>(FVector::Dist(At, CameraView.Location)));
		}
	}
	PeakScreenPuffs = FMath::Max(PeakScreenPuffs, ScreenPuffsDrawn);
	if (bReport)
	{
		UE_LOG(LogContention, Display, TEXT("Contention.SmokeReport: %d clouds, %d screen puffs drawn (lit clip %s)"),
			static_cast<int32>(Clouds.size()), ScreenPuffsDrawn,
			bBankClip ? TEXT("on, screens in the bank clip") : bScreenClip ? TEXT("on, grey") : TEXT("off"));
	}
	for (auto It = CloudRadius.CreateIterator(); It; ++It)
	{
		if (!Seen.Contains(It.Key()))
		{
			It.RemoveCurrent();
		}
	}
}

void UContentionVfxComponent::DebugBurst(float Now)
{
	if (!CameraView.bValid || Config.Classes.IsEmpty())
	{
		return;
	}
	const FVector F = CameraView.Focus;
	const FVector Side = CameraView.Right * 2000.0;
	UE_LOG(LogContention, Display, TEXT("Contention.VfxTest at %s (camera %.0f m up)"), *F.ToString(), CameraView.HeightM);
	Blast(TEXT("mortar_81"), F + Side, Now, 1);
	ImpactPuff(TEXT("open"), 1.f, F - Side, Now, ContentionVfx::ERung::MissPuff, 2);
	SoftHit(F - Side * 0.5, Now, 3);
	const FVector Gun = F - Side + FVector(0, 0, 150);
	Muzzle(Config.ClassOf(TEXT("rifle_556")), Gun, Side.GetSafeNormal(), Now, 4);
	AddTracer(Gun, F + Side * 0.5 + FVector(0, 0, 100), Now, Now + 0.3f, 900.f, 6.f, FLinearColor(1.f, 0.25f, 0.1f) * TracerGlow, 0);
}

void UContentionVfxComponent::DebugFire(const FString& WeaponId, FVector2f From, FVector2f To, float Now)
{
	if (!bReady)
	{
		return;
	}
	const FWeaponClass& Class = Config.ClassOf(WeaponId);
	const FVector Muzzle0 = Ground(From, 120.f);
	const FVector End = Ground(To, 20.f);
	const FString Surface = SurfaceHere(To);
	UE_LOG(LogContention, Display, TEXT("Contention.FxFire %s (%s) from (%.1f, %.1f) at (%.1f, %.1f) on %s"), *WeaponId, *Class.Name, From.X,
		From.Y, To.X, To.Y, Surface.IsEmpty() ? TEXT("open") : *Surface);
	const uint32 Seed = HashCombine(GetTypeHash(WeaponId), HashCombine(GetTypeHash(From), GetTypeHash(To)));
	Muzzle(Class, Muzzle0, (End - Muzzle0).GetSafeNormal(), Now, Seed);
	ImpactPuff(Surface.IsEmpty() ? FString(TEXT("open")) : Surface, Class.ImpactScale, End, Now, ContentionVfx::ERung::HitPuff, Seed);
}

void UContentionVfxComponent::DebugBlast(const FString& WeaponId, FVector2f At, float Now)
{
	if (!bReady)
	{
		return;
	}
	UE_LOG(LogContention, Display, TEXT("Contention.FxImpact %s at (%.1f, %.1f)"), *WeaponId, At.X, At.Y);
	Blast(WeaponId, Ground(At), Now, HashCombine(GetTypeHash(WeaponId), GetTypeHash(At)));
}

void UContentionVfxComponent::DebugWreck(FVector2f At, bool bBrewUp, float CatchAfterS, float Now)
{
	if (!bReady)
	{
		return;
	}
	UE_LOG(LogContention, Display, TEXT("Contention.FxWreck %s at (%.1f, %.1f)"), bBrewUp ? TEXT("brew") : TEXT("ko"), At.X, At.Y);
	FBurning& B = AddWreck(Ground(At, BurningRoofCm), Now, bBrewUp, GetTypeHash(At));
	if (!bBrewUp)
	{
		B.FireFromS = CatchAfterS < 0.f ? -1.f : FMath::Max(0.1f, CatchAfterS);
	}
	ContentionUnitArt::FWreckAnchors Anchors;
	if (BattleView->WreckAnchorsNear(At, Anchors))
	{
		Anchor(B, Anchors); // on a drawn wreck (the look-dev lineup's): its model's fire, smoke and hatches (#907 step 2)
	}
	if (bBrewUp)
	{
		BrewUpFireball(B, HashCombine(GetTypeHash(At), BrewUpFireballSalt));
	}
}

void UContentionVfxComponent::SpawnPendingFx(float Now)
{
	// Deliberately not cleared when Contention.FxNiagara turns off: an entry is a blast already in flight that took the Niagara
	// path in Blast(), whose old layers were never added, so dropping it would erase the blast. The array dies with the component.
	for (int32 I = PendingFx.Num() - 1; I >= 0; --I)
	{
		const FPendingFx P = PendingFx[I];
		if (Now < P.Time)
		{
			continue;
		}
		PendingFx.RemoveAtSwap(I);
		// Pooled, auto-released: the component returns to the world's pool when the system finishes. #1116: a hit with a surface burst
		// gets a component of its own (not pooled, destroyed when done), so its emitter switches are applied when its system instance is
		// made (UNiagaraComponent::InitializeSystem reads them); a pooled one reuses an instance made earlier.
		UNiagaraComponent* C = UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), ShellImpactFx, P.At, FRotator::ZeroRotator,
			FVector::OneVector, true, false, P.bEject ? ENCPoolMethod::None : ENCPoolMethod::AutoRelease);
		if (C)
		{
			if (P.bEject)
			{
				for (const TCHAR* Part : EjectReplacedEmitters)
				{
					C->SetEmitterEnable(Part, false);
				}
			}
			C->SetVariableLinearColor(TEXT("User.SoilColour"), P.Soil);
			// Size and reach: the weapon's size times #341's distance read (the blast's share of ReadScale at the camera's distance
			// now, 1 close up).
			C->SetVariableFloat(TEXT("User.Scale"), P.Size * FMath::Lerp(1.f, ReadScaleAt(P.At), Config.ReadBlast));
			C->Activate(true);
		}
	}
}

void UContentionVfxComponent::FlushInstances(UInstancedStaticMeshComponent* Ism, TArray<FTransform>& Xf, TArray<float>& Data,
	int32 Floats)
{
	const int32 N = Xf.Num();
	int32 Have = Ism->GetInstanceCount();
	// Instances are never removed: the unused ones are parked as specks behind the camera (no per-frame reallocation).
	const FTransform Parked(FQuat::Identity, CameraView.Location - CameraView.Forward * 1000.0, FVector(0.001f));
	if (N > Have)
	{
		TArray<FTransform> More;
		More.Init(Parked, N - Have);
		Ism->AddInstances(More, false, true, false);
		Have = N;
	}
	for (int32 I = N; I < Have; ++I)
	{
		Xf.Add(Parked);
		Data.AddZeroed(Floats);
	}
	if (Have == 0)
	{
		return;
	}
	Ism->BatchUpdateInstancesTransforms(0, Xf, true, true, true);
	Ism->SetCustomData(0, Have - 1, Data, true);
}

void UContentionVfxComponent::UpdateLights(float Now)
{
	LightRequests.RemoveAll([Now](const FLight& L) { return Now > L.Born + L.Life; });
	TArray<const FLight*> Muzzles;
	TArray<const FLight*> BlastLights;
	for (const FLight& L : LightRequests)
	{
		if (Now >= L.Born && (L.bBlast || CVarFxShots.GetValueOnGameThread() != 0)) // #1344: Contention.FxShots 0 hides muzzle lights
		{
			(L.bBlast ? BlastLights : Muzzles).Add(&L);
		}
	}
	const FVector Focus = CameraView.Focus;
	Muzzles.Sort([&Focus](const FLight& A, const FLight& B) {
		return FVector::DistSquared(A.Pos, Focus) < FVector::DistSquared(B.Pos, Focus);
	});
	const int32 UseMuzzle = IsFar() ? 0 : FMath::Min3(Muzzles.Num(), Config.MuzzleLights, MuzzleLightPool);
	const int32 UseBlast = FMath::Min(BlastLights.Num(), BlastLightPool);
	auto Light = [&](int32 Slot, const FLight& L, float Flicker) {
		UPointLightComponent* C = Lights[Slot];
		const float Age = (Now - L.Born) / FMath::Max(0.01f, L.Life);
		C->SetWorldLocation(L.Pos);
		C->SetAttenuationRadius(L.RadiusCm);
		C->SetIntensity(L.Intensity * CVarGlowScale.GetValueOnGameThread() * Flicker * (1.f - 0.6f * Age));
		C->SetVisibility(true);
	};
	for (int32 I = 0; I < UseMuzzle; ++I)
	{
		Light(I, *Muzzles[I], FMath::FRandRange(0.5f, 1.f)); // flicker: cosmetic, frame to frame
	}
	for (int32 I = 0; I < UseBlast; ++I)
	{
		Light(MuzzleLightPool + I, *BlastLights[I], 1.f);
	}
	// #907: the burning wrecks nearest the focus light the hull and the ground round it, flickering (at dusk and night most).
	// #1035: burning buildings share the pool, their light over the fire cloud's centre, stronger as the fire grows.
	// #907 step 6: a wreck the hull fire volume draws lights from the volume's own light track (HullLamps: the luminous centroid and
	// its power, Heat included), with no +150 cm offset and no random flicker: the track is the flicker.
	struct FFireLight
	{
		FVector At;
		float Level;
		bool bTrack;
	};
	TArray<FFireLight> Fires;
	if (CVarVfx.GetValueOnGameThread() != 0)
	{
		for (const FBurning& W : Burning)
		{
			const float Fire = WreckLevels(Now - W.Start, W.FireFromS, LookOf(W)).Fire;
			if (Fire > 0.f && !HullFireOn(W))
			{
				Fires.Add({W.At, Fire, false});
			}
		}
		for (const TPair<FVector, float>& Lamp : HullLamps)
		{
			if (Lamp.Value > 0.f)
			{
				Fires.Add({Lamp.Key, Lamp.Value, true});
			}
		}
		for (const FBuildingFireFx& F : BuildingFires)
		{
			if (F.Light > 0.f)
			{
				Fires.Add({F.Column, F.Light * FireLook.LightScale, false});
			}
		}
	}
	Fires.Sort([&Focus](const FFireLight& A, const FFireLight& B) {
		return FVector::DistSquared(A.At, Focus) < FVector::DistSquared(B.At, Focus);
	});
	const int32 UseFire = FMath::Min(Fires.Num(), FireLightPool);
	for (int32 I = 0; I < UseFire; ++I)
	{
		// Every field set on every reuse: a light last used by another fire keeps nothing of it.
		UPointLightComponent* C = Lights[MuzzleLightPool + BlastLightPool + I];
		const FFireLight& F = Fires[I];
		C->SetWorldLocation(F.bTrack ? F.At : F.At + FVector(0, 0, 150.f));
		C->SetAttenuationRadius(FireLightRadiusCm);
		C->SetIntensity(FireLightCandela * F.Level * CVarGlowScale.GetValueOnGameThread() * (F.bTrack ? 1.f : FMath::FRandRange(0.75f, 1.f)));
		C->SetVisibility(true);
	}
	for (int32 I = 0; I < Lights.Num(); ++I)
	{
		const bool bUsed = I < MuzzleLightPool			   ? I < UseMuzzle
			: I < MuzzleLightPool + BlastLightPool ? I - MuzzleLightPool < UseBlast
												   : I - MuzzleLightPool - BlastLightPool < UseFire;
		if (!bUsed && Lights[I]->IsVisible())
		{
			Lights[I]->SetVisibility(false);
		}
	}
}

void UContentionVfxComponent::UpdateDecals(float Now)
{
	Decals.RemoveAll([](const TObjectPtr<UDecalComponent>& D) { return !IsValid(D) || D->IsBeingDestroyed(); });
	for (int32 I = PendingDecals.Num() - 1; I >= 0; --I)
	{
		const FScheduledDecal S = PendingDecals[I];
		if (S.Time > Now)
		{
			continue;
		}
		PendingDecals.RemoveAtSwap(I);
		while (Decals.Num() >= FMath::Max(1, Config.DecalsLive))
		{
			Decals[0]->DestroyComponent(); // the oldest goes first (5.1)
			Decals.RemoveAt(0);
		}
		UDecalComponent* D = NewObject<UDecalComponent>(GetOwner());
		D->SetDecalMaterial(ScorchMaterial);
		const float R = S.RadiusM * CmPerMetre;
		D->DecalSize = FVector(200.f, R, R); // projects along X: pitched straight down, Y and Z span the ground
		D->SetupAttachment(this);
		D->SetUsingAbsoluteLocation(true);
		D->SetUsingAbsoluteRotation(true);
		D->SetWorldLocationAndRotation(S.At, FRotator(-90.f, static_cast<float>(S.Seed % 360u), 0.f));
		D->FadeScreenSize = 0.f;
		D->RegisterComponent();
		D->SetFadeOut(S.LifeS * 0.8f, S.LifeS * 0.2f, false); // fades over the last 20 % of decal_s, then goes
		Decals.Add(D);
		if (S.Eject != 0)
		{
			// #1116: the surface burst goes when this decal does (faded out, or the oldest dropped at decals_live).
			if (FEjectShot* Shot = EjectShots.FindByPredicate([&S](const FEjectShot& E) { return E.Id == S.Eject; }))
			{
				Shot->Decal = D;
				Shot->bDecalSpawned = true;
			}
		}
	}
}

float UContentionVfxComponent::GetShake(float Now) const
{
	float Best = 0.f;
	for (const FShake& S : Shakes)
	{
		const float T = (Now - S.Start) / S.Blast.ShakeS;
		if (T < 0.f || T > 1.f)
		{
			continue;
		}
		const float A = ShakeAmplitude(S.Blast, static_cast<float>(FVector::Dist(S.At, CameraView.Focus) / CmPerMetre),
			CameraView.HeightM, Config);
		Best = FMath::Max(Best, A * (1.f - T)); // the largest, never the sum (5.2)
	}
	return Best;
}

void UContentionVfxComponent::Render(float Now, float DeltaSeconds)
{
	if (!bReady)
	{
		return;
	}
	UpdateView();
	if (bReadStats)
	{
		ReadNow = FReadFrame();
	}
	EmitBurning(Now);
	EmitHullFires(Now);
	EmitVents(Now);
	EmitBuildingFires(Now);
	SpawnPendingFx(Now);
	const float GlowScale = CVarGlowScale.GetValueOnGameThread();
	TArray<FTransform> PuffXf, GlowXf, FlashXf, StreakXf, BurstXf;
	TArray<float> PuffData, GlowData, FlashData, StreakData, BurstData, PuffDist;
	TArray<FTransform> FlipXf[static_cast<int32>(EBook::Num)];
	TArray<float> FlipData[static_cast<int32>(EBook::Num)];
#if !UE_BUILD_SHIPPING
	const float FlipRoll = CVarFlipRoll.GetValueOnGameThread();
#else
	const float FlipRoll = 0.f;
#endif
	// A flipbook quad: the clip grows from its foot along Axis, so the quad is turned for the tile's up to follow Axis on screen
	// and slid for the foot to sit on Foot (Drop = FlipFootDrop; 0 centres the tile on Foot: the MG burst's front view, #1075).
	// Axis seen end-on (straight at the camera) falls back to screen up. Age: 0..1 through the clip.
	auto AxisQuad = [&](const FVector& Foot, const FVector& Axis, float Size, float Drop, float Pull = 0.5f) {
		const float Sx = static_cast<float>(FVector::DotProduct(Axis, CameraView.Right));
		const float Sy = static_cast<float>(FVector::DotProduct(Axis, CameraView.Up));
		const float Len2 = Sx * Sx + Sy * Sy;
		const bool bSide = Len2 > 0.01f;
		const float Cos = bSide ? Sx * FMath::InvSqrt(Len2) : 0.f;
		const float Sin = bSide ? Sy * FMath::InvSqrt(Len2) : 1.f;
		const FVector OnScreen = CameraView.Right * Cos + CameraView.Up * Sin;
		// Slid toward the camera by half its size: a quad turned down the screen (a shot toward the camera) otherwise reaches
		// below the ground, which cuts it off in a straight line (calib2: flat-bottomed flashes).
		const FVector Centre = Foot + OnScreen * (Size * Drop) - CameraView.Forward * (Size * Pull);
		return Billboard(Centre, Size, FMath::RadiansToDegrees(FMath::Atan2(Sin, Cos)) - 90.f + FlipRoll);
	};
	auto PushFlip = [&](EBook Book, const FVector& Foot, const FVector& Axis, float Size, const FLinearColor& Colour, float Alpha,
						float Age, float FlipX = 1.f, bool bPull = true) {
		const int32 B = static_cast<int32>(Book);
		FTransform Xf = AxisQuad(Foot, Axis, Size, FlipFootDrop, bPull ? 0.5f : 0.f);
		if (FlipX != 1.f)
		{
			// Wider or narrower, or mirrored (negative): the quad's X runs across the clip. A mirrored quad shows its back to the
			// camera, so a book drawn mirrored has a two-sided material (build_vfx.py: dust_burst).
			const FVector S = Xf.GetScale3D();
			Xf.SetScale3D(FVector(S.X * FlipX, S.Y, S.Z));
		}
		FlipXf[B].Add(Xf);
		FlipData[B].Append({Colour.R, Colour.G, Colour.B, Alpha, Age});
	};
	Particles.RemoveAllSwap([Now](const FParticle& P) { return P.Born < 0.f || Now > P.Born + P.Life; });
	PeakParticles = FMath::Max(PeakParticles, Particles.Num());
	LingerLive = 0;
	for (const FParticle& P : Particles)
	{
		LingerLive += P.bLinger ? 1 : 0;
	}
	PeakLinger = FMath::Max(PeakLinger, LingerLive);
	// #1104: with the wake strip, guided missiles are resolved and their new trail laid before the draw loop, so a segment shows
	// in the frame its head crosses it (WAKE.md "Guided timing"); otherwise after it, as #1062 did (the segment shows a frame late).
	const bool bWake = Wake && CVarFxWake.GetValueOnGameThread() != 0;
	const bool bWakeThin = CVarFxWakeThin.GetValueOnGameThread() != 0;
	const bool bMissiles = Subsystem && Subsystem->GetSim();
	if (bWake && bMissiles)
	{
		ExpireMissiles(Now);
		TrailMissiles(Now, DeltaSeconds, true);
		PeakLinger = FMath::Max(PeakLinger, LingerLive); // LayTrail counted this frame's new segments into LingerLive
	}
	TArray<FTransform> WakeXf;
	TArray<float> WakeData, WakeDist;
	TArray<FScreenFlip> Screens; // the smoke screens' lit clip: #1227's collapse rolls here, then DrawSmoke's screens (#1220)
	const bool bShots = CVarFxShots.GetValueOnGameThread() != 0;
	for (FParticle& P : Particles)
	{
		if (Now < P.Born)
		{
			continue; // not yet: a round still in flight, a later flash of a burst
		}
		if (!bShots && IsShotRead(P.ShotFx))
		{
			continue; // #1344: Contention.FxShots 0
		}
		if (P.Anchor != INDEX_NONE && BattleView)
		{
			BattleView->GetCrewMuzzle(static_cast<uint32>(P.Anchor), P.Pos); // #1075: on the gun's muzzle while it plays
		}
		const float Dt = FMath::Min(DeltaSeconds, Now - P.Born);
		P.Vel *= FMath::Exp(-P.Drag * Dt);
		P.Vel.Z -= P.Gravity * Dt;
		P.Pos += P.Vel * Dt;
		if (P.bLands && P.Vel.Z <= 0.f && P.Pos.Z <= P.RestZ)
		{
			// #1345: a chunk is down: it stops where it lands and lies there.
			P.Pos.Z = P.RestZ;
			P.Vel = FVector::ZeroVector;
			P.Gravity = P.Spin = 0.f;
			P.bLands = false;
		}
		const float T = (Now - P.Born) / P.Life;
		const float Real = FMath::Lerp(P.Size0, P.Size1, Ease(T));
		const float Size = FMath::Max(P.Read > 0.f ? ReadSize(Real, ReadScaleAt(P.Pos), P.Read) : Real, PxToCm(P.Pos, P.MinPx));
		FVector2f OnPx;
		if (bReadStats && P.ShotFx != ReadNone && P.ShotFx < ReadKinds && ReadOpacity(P, T, GlowScale) >= ReadMinOpacity
			&& ScreenPx(P.Pos, OnPx))
		{
			// #1344: the quad's size across on screen (a clip's tile holds its flame or puff with a margin), while it is drawn at
			// ReadMinOpacity or more (the muzzle haze's 20 % never counts).
			if (P.Effect != 0)
			{
				ReadNow.Seen[P.ShotFx].Add(P.Effect);
			}
			else
			{
				++ReadNow.Unnamed[P.ShotFx];
			}
			const float Px = Size / FMath::Max(UE_KINDA_SMALL_NUMBER, PxToCm(P.Pos, 1.f));
			ReadNow.MaxPx[P.ShotFx] = FMath::Max(ReadNow.MaxPx[P.ShotFx], Px);
			ReadNow.Extent[P.ShotFx] += FBox2f(OnPx - FVector2f(Px * 0.5f), OnPx + FVector2f(Px * 0.5f));
		}
		// A puff's billboard stands on its point rather than straddling it: a cloud born on the ground would otherwise
		// be half under it (and the soft-depth fade eats the rest).
		if (P.Kind == EKind::MgBurst)
		{
			// T runs over the clip's 60 ms (stretched by look-dev slow motion), so the exposure is the unstretched one.
			const int32 Cell = MgBurstCell(P.Cell, P.bFront, T * MgBurstExposures * MgBurstExposureS);
			if (Cell != INDEX_NONE)
			{
				BurstXf.Add(AxisQuad(P.Pos, P.Axis, Size, P.bFront ? 0.f : FlipFootDrop));
				BurstData.Append({P.Colour.R, P.Colour.G, P.Colour.B, 1.f, MgBurstPick(Cell)});
			}
			continue;
		}
		if (P.Kind == EKind::Flip && P.bScreenMid && ScreenSmoke)
		{
			// #1227: a collapse roll in the screens' clip, played once over its life and fading out as it settles.
			const float In = P.FadeIn > 0.f ? FMath::Min(1.f, T / P.FadeIn) : 1.f;
			Screens.Add({P.Pos, P.Axis, Size, P.Colour, P.Alpha0 * In * (1.f - T * T), T, P.bBankMid && BankSmoke});
			continue;
		}
		if (P.Kind == EKind::Flip)
		{
			const float In = P.FadeIn > 0.f ? FMath::Min(1.f, T / P.FadeIn) : 1.f;
			PushFlip(P.Book, P.Pos, P.Axis, Size, P.Colour, P.Alpha0 * In, P.bFastStart ? FastStartAge(T) : T, P.FlipX, !P.bNoPull);
			continue;
		}
		const bool bLine = P.Kind == EKind::Puff && P.ExtraCm > 0.f;
		const FVector Draw = P.Kind == EKind::Puff && !bLine ? P.Pos + FVector(0, 0, Size * PuffLift) : P.Pos;
		FTransform Xf;
		if (bLine)
		{
			// #1062: a trail puff, stretched along its line as the eye sees it (end on, it is round), its extra length enlarged
			// with its width at distance.
			const float Sx = static_cast<float>(FVector::DotProduct(P.Along, CameraView.Right));
			const float Sy = static_cast<float>(FVector::DotProduct(P.Along, CameraView.Up));
			const float Side = FMath::Min(1.f, FMath::Sqrt(Sx * Sx + Sy * Sy));
			Xf = Billboard(Draw, Size, Side > 0.05f ? FMath::RadiansToDegrees(FMath::Atan2(Sy, Sx)) : P.Roll);
			const float Long = Size + P.ExtraCm * (Size / FMath::Max(1.f, Real)) * Side;
			Xf.SetScale3D(FVector(Long / 100.f, Size / 100.f, 1.f));
		}
		else
		{
			Xf = Billboard(Draw, Size, P.Roll + P.Spin * (Now - P.Born));
		}
		if (bWake && bLine && P.bTrail)
		{
			// #1104: Codex's wake strip, the quad's X (the line) down the atlas column; its own fade-in and overlap thinning.
			// The atlas column must be 0..3: Cell is unsigned, so the remainder cannot go negative.
			static_assert(std::is_unsigned_v<decltype(P.Cell)>, "FParticle::Cell must stay unsigned for the wake atlas column");
			WakeXf.Add(Xf);
			WakeData.Append({P.Colour.R, P.Colour.G, P.Colour.B, WakeAlpha(P.Alpha0, Now - P.Born, T, Real, bWakeThin ? Size : Real),
				static_cast<float>(P.Cell % 4), T});
			WakeDist.Add(static_cast<float>(FVector::Dist(P.Pos, CameraView.Location)));
		}
		else if (P.Kind == EKind::Puff)
		{
			const float In = P.FadeIn > 0.f ? FMath::Min(1.f, T / P.FadeIn) : 1.f;
			const float Alpha = P.Alpha0 * In * (1.f - T);
			PuffXf.Add(Xf);
			PuffData.Append({P.Colour.R, P.Colour.G, P.Colour.B, Alpha, (P.Cell % 2) * 0.5f, (P.Cell / 2) * 0.5f});
			PuffDist.Add(static_cast<float>(FVector::Dist(P.Pos, CameraView.Location)));
		}
		else
		{
			const FLinearColor C = P.Colour * (GlowScale * FMath::Pow(1.f - T, 1.5f));
			TArray<FTransform>& X = P.Kind == EKind::Flash ? FlashXf : GlowXf;
			TArray<float>& D = P.Kind == EKind::Flash ? FlashData : GlowData;
			X.Add(Xf);
			D.Append({C.R, C.G, C.B});
		}
	}
	// The wrecks' looping clips (#907): the deck fire, the black oil column's base over it leaning with the breeze, and the
	// grey smoke of a knocked-out deck or a smoulder. Each fades and shrinks with its level; EmitBurning's puffs carry the
	// smoke on up.
	if (FlipsReady())
	{
		const FBrewUp& Look = Config.BrewUp;
		const FVector Lean = FVector(0, 0, 1) + WindCmps() / FMath::Max(1.f, Look.SmokeRiseMps * CmPerMetre);
		for (const FBurning& W : Burning)
		{
			const float Age = Now - W.Start;
			const FWreckLevels L = WreckLevels(Age, W.FireFromS, LookOf(W));
			const float Read = ReadScaleAt(W.At);
			if (L.Fire > 0.f && !HullFireOn(W)) // #907 step 6: the hull fire volume replaces both flames and the column base together
			{
				const float Fire = Look.FireClipM * CmPerMetre * FMath::Lerp(0.5f, 1.f, L.Fire);
				// Codex's fire atlas is already flame-coloured and bright: 0.6 burnt it white (w1); a little warmer than the atlas.
				const FLinearColor Gain = FLinearColor(1.f, 0.8f, 0.6f) * (FlipFlashGain * 0.8f);
				for (int32 K = 0; K < 2; ++K) // two flames out of step, side by side on the deck
				{
					const FVector Off(K == 0 ? -60.f : 70.f, K == 0 ? 30.f : -40.f, 0.f);
					PushFlip(EBook::WreckFire, W.At + Off - FVector(0, 0, 40.f), FVector::UpVector, Fire * (K == 0 ? 1.f : 0.8f),
						Gain, FMath::Min(1.f, L.Fire * 1.5f),
						LoopAge(Age, BookArt[static_cast<int32>(EBook::WreckFire)].ClipS, W.Phase + 0.5f * K));
				}
				const float Oil = Look.OilClipM * CmPerMetre * FMath::Lerp(0.6f, 1.f, L.Fire) * FMath::Max(1.f, Read * 0.5f + 0.5f);
				PushFlip(EBook::OilColumn, W.At + FVector(0, 0, 60.f), Lean, Oil, Look.SmokeColour * (1.f / OilAtlasMean), 0.85f * L.Fire,
					LoopAge(Age, BookArt[static_cast<int32>(EBook::OilColumn)].ClipS, W.Phase));
			}
			if (L.Grey > 0.f)
			{
				const float Grey = Look.GreyClipM * CmPerMetre * FMath::Lerp(0.6f, 1.f, L.Grey) * FMath::Max(1.f, Read * 0.5f + 0.5f);
				PushFlip(EBook::GreySmoke, W.SmokeAt, Lean, Grey, Look.GreySmokeColour * (1.f / GreyAtlasMean), 0.85f * L.Grey,
					LoopAge(Age, BookArt[static_cast<int32>(EBook::GreySmoke)].ClipS, W.Phase + 0.3f));
			}
		}
	}
	if (!bWake && bMissiles)
	{
		ExpireMissiles(Now);
		TrailMissiles(Now, DeltaSeconds, false);
	}
	Tracers.RemoveAllSwap([Now](const FTracer& T) { return Now > T.Arrive + T.Linger; });
	for (const FTracer& T : Tracers)
	{
		if (Now < T.Born || (!bShots && !T.bMissile))
		{
			continue;
		}
		const FVector Line = T.To - T.From;
		const FVector Dir = Line.GetSafeNormal();
		// Axial billboard: the quad's X runs tail to head (the sprite's bright end is U = 1), its face turned to the eye.
		// Mask (#1075, an MG round's tracer): one of the burst atlas's streak masks instead, drawn in the MgBurst batch.
		auto Streak = [&](const FVector& Tail, const FVector& Head, float WidthCm, const FLinearColor& Colour, int32 Mask) {
			const FVector Mid = (Head + Tail) * 0.5;
			const float Len = static_cast<float>(FVector::Dist(Head, Tail));
			if (Len < 1.f || Colour.GetMax() <= 0.f)
			{
				return;
			}
			const FVector ToEye = (CameraView.Location - Mid).GetSafeNormal();
			if (Mask != INDEX_NONE)
			{
				// The segment's own direction: an MG streak lifted over a rise (#1098) is not quite along the line.
				const FVector Along = (Head - Tail) / Len;
				const float Sx = static_cast<float>(FVector::DotProduct(Along, CameraView.Right));
				const float Sy = static_cast<float>(FVector::DotProduct(Along, CameraView.Up));
				if (MgEndOn(FMath::Sqrt(Sx * Sx + Sy * Sy)))
				{
					// Seen end-on the line is a point: the atlas's round dot at the head instead of the core.
					BurstXf.Add(Billboard(Head, WidthCm, 0.f));
					BurstData.Append({Colour.R, Colour.G, Colour.B, 1.f, MgBurstPick(MgStreakEndOn)});
					return;
				}
				// The mask runs along +V toward the head at the tile's foot (V 0.5 + FlipFootDrop): the quad's Y follows the line,
				// length and width swapped, still facing the eye (Y x Z keeps the old winding); the tile's tail end on Tail.
				const float Quad = Len / (0.5f + FlipFootDrop);
				const FQuat Q = FRotationMatrix::MakeFromYZ(Along, ToEye).ToQuat();
				BurstXf.Add(FTransform(Q, Head - Along * (Quad * FlipFootDrop), FVector(WidthCm / 100.f, Quad / 100.f, 1.f)));
				BurstData.Append({Colour.R, Colour.G, Colour.B, 1.f, MgBurstPick(Mask)});
				return;
			}
			const FQuat Q = FRotationMatrix::MakeFromXZ(Dir, ToEye).ToQuat();
			StreakXf.Add(FTransform(Q, Mid, FVector(Len / 100.f, WidthCm / 100.f, 1.f)));
			StreakData.Append({Colour.R, Colour.G, Colour.B});
		};
		if (T.bStatic)
		{
			// The unseen streak (3.4) keeps its spec size, not ReadScale: it is meant as a faint hint of hidden fire (35 %
			// alpha, 2 cm), with its own px floor (unseen_streak.min_width_px) to keep it on screen at any height.
			const float Fade = 1.f - FMath::Clamp((Now - T.Arrive) / FMath::Max(0.01f, T.Linger), 0.f, 1.f);
			const FVector Mid = (T.From + T.To) * 0.5;
			Streak(T.From, T.To, FMath::Max(T.WidthCm, PxToCm(Mid, Config.UnseenMinWidthPx)), T.Colour * (GlowScale * Fade), INDEX_NONE);
			continue;
		}
		// The head flies from the muzzle to the end point; the streak behind it is enlarged with distance like the other
		// soldier-scale effects (#341). After arriving, the tail drains into the end point over the linger time.
		const float A = FMath::Clamp((Now - T.Born) / (T.Arrive - T.Born), 0.f, 1.f);
		const FVector Head = T.From + Line * A;
		const float Scale = ReadScaleAt(Head);
		const float Flown = static_cast<float>(FVector::Dist(T.From, Head));
		// #1098: an MG round's mask streak is a fixed-length moving segment (tracer_mask), not read-scaled; the rest grow.
		const float Len = T.bMgAtlas
			? MgMaskStreakCm(Config.TracerMaskLengthM * CmPerMetre, PxToCm(Head, Config.TracerMinLengthPx),
				Config.TracerMaskMaxLengthM * CmPerMetre, Flown)
			: FMath::Max(T.LengthCm * Scale, PxToCm(Head, Config.TracerMinLengthPx));
		FVector Tail = Head - Dir * FMath::Min(Len, Flown);
		float Fade = 1.f;
		if (Now > T.Arrive)
		{
			const float K = FMath::Clamp((Now - T.Arrive) / FMath::Max(0.01f, T.Linger), 0.f, 1.f);
			Tail = FMath::Lerp(Tail, Head, K);
			Fade = 1.f - K;
		}
		const float Width = FMath::Max(T.WidthCm * Scale,
			PxToCm((Head + Tail) * 0.5, Config.TracerMinWidthPx));
		FVector2f HeadPx, TailPx;
		const bool bHeadOn = bReadStats && ScreenPx(Head, HeadPx);
		const bool bTailOn = bReadStats && ScreenPx(Tail, TailPx);
		if (bHeadOn || bTailOn)
		{
			// #1344: the core streak as drawn (the MG mask's own width multiplier aside), with both ends in front of the camera.
			++ReadNow.Tracers;
			if (bHeadOn && bTailOn)
			{
				ReadNow.TracerLenPx = FMath::Max(ReadNow.TracerLenPx, FVector2f::Distance(HeadPx, TailPx));
			}
			const FVector Mid = (Head + Tail) * 0.5;
			ReadNow.TracerWidthPx = FMath::Max(ReadNow.TracerWidthPx,
				(T.bMgAtlas ? Width * Config.TracerMaskWidthX : Width) / FMath::Max(UE_KINDA_SMALL_NUMBER, PxToCm(Mid, 1.f)));
		}
		// A wide soft halo in the tracer colour under a hot, whiter core: a burning tracer reads as a glowing line.
		// The white scales with the tracer's own brightness, so a half-bright ricochet stays half bright.
		const float White = TracerCoreWhite * FMath::Min(1.f, T.Colour.GetMax() / TracerGlow);
		const FLinearColor Core = (T.Colour + FLinearColor(White, White, White)) * (GlowScale * Fade);
		if (T.bMgAtlas)
		{
			// #1098: one mask per admitted streak, the atlas's core (cell 60), whose own fall-off from head to tail is the
			// fading tail; no halo or afterglow quad, so nothing glows back toward the muzzle between tracers.
			FVector DrawTail = Tail, DrawHead = Head;
			if (T.bOverGround && BattleView)
			{
				const double Path = Line.Size();
				for (FVector* P : {&DrawTail, &DrawHead})
				{
					const float Along = Path > 0.0 ? static_cast<float>(FVector::DotProduct(*P - T.From, Dir) / Path) : 1.f;
					P->Z = MgOverGroundZ(P->Z, BattleView->GroundAt(ContentionCoords::ToSim(*P)), T.ClearFromCm, T.ClearToCm, Along);
				}
			}
			Streak(DrawTail, DrawHead, Width * Config.TracerMaskWidthX, Core * Config.TracerMaskGlow, MgStreakCore);
			continue;
		}
		Streak(Tail, Head, Width * Config.TracerHaloWidthX, T.Colour * (GlowScale * Fade * Config.TracerHaloGlow), INDEX_NONE);
		if (T.bMotor && Now <= T.Arrive)
		{
			// #819: the motor, a hot point at the head while it flies, flickering a little.
			const float Flicker = 0.85f + 0.15f * FMath::Sin(Now * 61.f + T.Born * 17.f);
			const float MotorSize = FMath::Max(MotorCm * Scale, PxToCm(Head, MotorMinPx));
			GlowXf.Add(Billboard(Head, MotorSize, 0.f));
			const FLinearColor C = MotorColour * (FireballGlow * GlowScale * Flicker);
			GlowData.Append({C.R, C.G, C.B});
		}
		Streak(Tail, Head, Width, Core, INDEX_NONE);
		// The afterglow: a dimmer streak behind the bright one, as the eye (and a camera) smears a fast light.
		const float Behind = static_cast<float>(FVector::Dist(T.From, Tail));
		const FVector GhostTail = Tail - Dir * FMath::Min(Len * Config.TracerAfterglowLengthX, Behind);
		Streak(GhostTail, Tail, Width * Config.TracerAfterglowWidthX, T.Colour * (GlowScale * Fade * Config.TracerAfterglowGlow),
			INDEX_NONE);
	}
	DrawSmoke(Now, DeltaSeconds, PuffXf, PuffData, PuffDist, Screens);
	TArray<FTransform> ScreenXf, BankXf;
	TArray<float> ScreenData, ScreenDist, BankData, BankDist;
	for (const FScreenFlip& F : Screens)
	{
		// Not slid toward the camera: a puff pulled half its size forward would paint over a soldier standing just in front of
		// the screen. The depth fade softens its foot on the ground instead. #1249: the bank clip's puffs on their own instance.
		const bool bBank = F.bBank && BankSmoke;
		(bBank ? BankXf : ScreenXf).Add(AxisQuad(F.Foot, F.Axis, F.SizeCm, FlipFootDrop, 0.f));
		(bBank ? BankData : ScreenData).Append({F.Colour.R, F.Colour.G, F.Colour.B, F.Alpha, F.Age});
		(bBank ? BankDist : ScreenDist).Add(static_cast<float>(FVector::Dist(F.Foot, CameraView.Location)));
	}
	// Translucent batches back to front (the puffs, the wake strip): each within itself; the batches by sort priority.
	auto SortFarToNear = [](TArray<FTransform>& Xf, TArray<float>& Data, const TArray<float>& Dist, int32 Floats) {
		if (Xf.Num() <= 1)
		{
			return;
		}
		TArray<int32> Order;
		Order.SetNumUninitialized(Xf.Num());
		for (int32 I = 0; I < Order.Num(); ++I)
		{
			Order[I] = I;
		}
		Order.Sort([&Dist](int32 A, int32 B) { return Dist[A] > Dist[B]; });
		TArray<FTransform> X;
		TArray<float> D;
		X.Reserve(Order.Num());
		D.Reserve(Data.Num());
		for (int32 I : Order)
		{
			X.Add(Xf[I]);
			D.Append(&Data[I * Floats], Floats);
		}
		Xf = MoveTemp(X);
		Data = MoveTemp(D);
	};
	SortFarToNear(PuffXf, PuffData, PuffDist, 6);
	SortFarToNear(ScreenXf, ScreenData, ScreenDist, 5); // #1220: a screen's puffs overlap many deep
	SortFarToNear(BankXf, BankData, BankDist, 5);
	SortFarToNear(WakeXf, WakeData, WakeDist, WakeFloats);
	PeakWake = FMath::Max(PeakWake, WakeXf.Num());
	const bool bOn = CVarVfx.GetValueOnGameThread() != 0;
	TArray<UInstancedStaticMeshComponent*> Isms = {Puffs.Get(), Glows.Get(), Flashes.Get(), Streaks.Get()};
	for (UInstancedStaticMeshComponent* Flip : Flips)
	{
		Isms.Add(Flip); // the flipbooks too (#907: a wreck's clips last minutes)
	}
	if (MgBurst)
	{
		Isms.Add(MgBurst);
	}
	if (ScreenSmoke)
	{
		Isms.Add(ScreenSmoke);
	}
	if (BankSmoke)
	{
		Isms.Add(BankSmoke);
	}
	if (Wake)
	{
		Isms.Add(Wake);
	}
	if (RoofColumn)
	{
		Isms.Add(RoofColumn);
	}
	if (HullFire)
	{
		Isms.Add(HullFire);
	}
	if (Brew)
	{
		Isms.Add(Brew);
	}
	for (UInstancedStaticMeshComponent* Ism : {HearthHoles.Get(), HearthPanes.Get(), Gables.Get()})
	{
		if (Ism)
		{
			Isms.Add(Ism);
		}
	}
	if (BoreLift && BoreJet)
	{
		Isms.Add(BoreLift);
		Isms.Add(BoreJet);
	}
	for (UInstancedStaticMeshComponent* Ism : Isms)
	{
		if (Ism->IsVisible() != bOn)
		{
			Ism->SetVisibility(bOn);
		}
	}
	// #1116: the surface bursts.
	for (UInstancedStaticMeshComponent* Ism : {EjectVolume[0].Get(), EjectVolume[1].Get(), EjectChips[0].Get(), EjectChips[1].Get()})
	{
		if (Ism && Ism->IsVisible() != bOn)
		{
			Ism->SetVisibility(bOn);
		}
	}
	FlushInstances(Puffs, PuffXf, PuffData, 6);
	FlushInstances(Glows, GlowXf, GlowData, 3);
	FlushInstances(Flashes, FlashXf, FlashData, 3);
	FlushInstances(Streaks, StreakXf, StreakData, 3);
	for (int32 B = 0; B < Flips.Num(); ++B)
	{
		FlushInstances(Flips[B], FlipXf[B], FlipData[B], 5);
	}
	if (MgBurst)
	{
		FlushInstances(MgBurst, BurstXf, BurstData, 5);
	}
	if (ScreenSmoke)
	{
		const float Shadow = CVarSmokeScreenShadow.GetValueOnGameThread();
		if (ScreenSmokeMid && Shadow != ScreenSmokeShadow)
		{
			ScreenSmokeMid->SetScalarParameterValue(TEXT("SixWayShadow"), Shadow); // look-dev: Contention.SmokeScreenShadow in session
			ScreenSmokeShadow = Shadow;
		}
		FlushInstances(ScreenSmoke, ScreenXf, ScreenData, 5); // empty with Contention.SmokeScreen 0: every instance parked
	}
	if (BankSmoke)
	{
		const float Shadow = CVarSmokeScreenShadow.GetValueOnGameThread();
		if (BankSmokeMid && Shadow != BankSmokeShadow)
		{
			BankSmokeMid->SetScalarParameterValue(TEXT("SixWayShadow"), Shadow);
			BankSmokeShadow = Shadow;
		}
		FlushInstances(BankSmoke, BankXf, BankData, 5); // empty with Contention.SmokeScreenClip 0 or Contention.SmokeScreen 0
	}
	if (Wake)
	{
		FlushInstances(Wake, WakeXf, WakeData, WakeFloats); // empty with Contention.FxWake 0: every instance parked
	}
	if (BoreLift && BoreJet)
	{
		TArray<FTransform> LiftXf, JetXf;
		TArray<float> LiftData, JetData;
		DrawBore(Now, LiftXf, LiftData, JetXf, JetData);
		FlushInstances(BoreLift, LiftXf, LiftData, ContentionBore::LiftFloats);
		FlushInstances(BoreJet, JetXf, JetData, ContentionBore::JetFloats);
	}
	if (EjectVolume[0] && EjectVolume[1] && EjectChips[0] && EjectChips[1])
	{
		TArray<FTransform> VolXf[2], ChipXf[2];
		TArray<float> VolData[2], ChipData[2];
		DrawEject(Now, VolXf, VolData, ChipXf, ChipData);
		for (int32 C = 0; C < 2; ++C)
		{
			FlushInstances(EjectVolume[C], VolXf[C], VolData[C], ContentionEject::Floats);
			FlushInstances(EjectChips[C], ChipXf[C], ChipData[C], ContentionEject::ChipFloats);
		}
	}
	if (RoofColumn)
	{
		// EmitBuildingFires filled this frame's columns (none with Contention.RoofColumn 0 or the fire hidden: every slot parked).
		if (UMaterialInterface* Mat = RoofColumnMaterial(); Mat && RoofColumn->GetMaterial(0) != Mat)
		{
			RoofColumn->SetMaterial(0, Mat);
		}
		FlushInstances(RoofColumn, ColumnXf, ColumnData, ContentionRoofColumn::Floats);
	}
	if (HullFire)
	{
		FlushInstances(HullFire, HullXf, HullData, ContentionHullFire::Floats); // EmitHullFires' cubes; the rest parked
	}
	if (Brew)
	{
		// #1173: all fourteen floats of every slot written each frame; a parked slot gets zeros (no heat, no oil, scale 0: no burst).
		FlushInstances(Brew, BrewXf, BrewData, ContentionBrew::Floats);
	}
	// #1105: EmitBuildingFires filled this frame's window fire and gable bays (none with Contention.Hearth 0: every slot parked).
	PeakHoles = FMath::Max(PeakHoles, HoleXf.Num());
	PeakPanes = FMath::Max(PeakPanes, PaneXf.Num());
	PeakGables = FMath::Max(PeakGables, GableXf.Num());
	if (HearthHoles)
	{
		FlushInstances(HearthHoles, HoleXf, HoleData, ContentionHearth::HoleFloats);
	}
	if (HearthPanes)
	{
		FlushInstances(HearthPanes, PaneXf, PaneData, ContentionHearth::PaneFloats);
	}
	if (Gables)
	{
		FlushInstances(Gables, GableXf, GableData, ContentionHearth::GableFloats);
	}
	if (!bOn)
	{
		LightRequests.Reset();
	}
	UpdateLights(Now);
	UpdateDecals(Now);
	for (UDecalComponent* D : Decals)
	{
		if (D->IsVisible() != bOn)
		{
			D->SetVisibility(bOn);
		}
	}
	Shakes.RemoveAll([Now](const FShake& S) { return Now > S.Start + S.Blast.ShakeS; });
}

FString UContentionVfxComponent::Summary() const
{
	// #1116: the hits that kept today's effect, by reason ("weapon 3, surface 2, ..."; "none" when every hit took the burst).
	FString EjectKept;
	for (int32 R = 1; R < static_cast<int32>(ContentionEject::EReject::Count); ++R)
	{
		if (NumEjectKept[R] > 0)
		{
			EjectKept += FString::Printf(TEXT("%s%s %d"), EjectKept.IsEmpty() ? TEXT("") : TEXT(", "),
				ContentionEject::RejectName(static_cast<ContentionEject::EReject>(R)), NumEjectKept[R]);
		}
	}
	if (EjectKept.IsEmpty())
	{
		EjectKept = TEXT("none");
	}
	return FString::Printf(TEXT("Combat effects: %d tracers, %d muzzle flashes, %d impacts, %d blasts, %d dropped (caps), "
								"peak %d particles, up to %d smoke clouds (up to %d lit screen puffs at once); armour: %d bounces, %d penetrations, %d brewed up, %d knocked out "
								"(#907: %d hits on the contact's hull face, %d hole vents letting out %d puffs, %d cut short, %d brew-up "
								"fireballs with round glows, %d left to the Brew907 gas); "
								"missiles: %d launched, %d struck, %d lost, %d missed; %d fireballs, peak %d lingering smoke puffs "
								"(up to %d trail segments on the wake strip); "
								"hull fire volumes: drawn on %d wrecks (battle deaths and Contention.FxWreck), up to %d at once; "
								"Brew907 ammunition gas: drawn on %d brew-ups (battle deaths and Contention.FxWreck), up to %d at once; "
								"buildings: up to %d burning at once, %d roofs fell in, up to %d hull fire volumes over their footprints at once (%d "
								"building-frames drawn by the flame clips instead), up to %d volume columns (%d on a measured root), "
								"up to %d opening fires, %d window panes and %d gable bays, up to %d kit groups sooted on one building; "
								"MG burst: %d rounds (%d on a crew gun's muzzle), %d tracers; near misses beside a man: %d; "
								"tank gun blasts: %d (%d from a drawn barrel; %d on rough ground with a profile, %d rough without one, %d on "
								"water), up to %d at once; surface bursts: %d road, %d verge (%d of them past a refused plane fit, look-dev), "
								"%d retired (ground changed), up to %d at once; kept the Niagara dirt: %s"),
		NumTracers, NumFlashes, NumImpacts, NumBlasts, NumDropped, PeakParticles, PeakClouds, PeakScreenPuffs, NumBounces, NumPenetrations,
		NumBrewUps, NumKnockouts, NumHullContacts, NumVents, NumVentPuffs, NumVentsStopped, NumBrewUpFireballs, NumBrewGlowsLeft, NumMissilesLaunched, NumMissilesStruck, NumMissilesLost, NumMissilesMissed, NumFireballs, PeakLinger, PeakWake,
		NumHullFires, PeakHullFires, NumBrewGas, PeakBrewGas, PeakBuildingFires, NumRoofFalls, PeakBodyVolumes, NumBodyClipFrames, PeakColumns, PeakColumnsMeasured, PeakHoles, PeakPanes, PeakGables, PeakStreakGroups, NumMgPulses, NumMgAnchored, NumMgTracers, NumNearMisses, NumBore, NumBoreBarrel,
		NumBoreProfiles, NumBoreNoSlot, NumBoreWater, PeakBoreLive, NumEject[0], NumEject[1], NumEjectPastPlane, NumEjectRetired, PeakEjectLive,
		*EjectKept);
}

#include "ContentionVfxBuildingFire.inl"
#include "ContentionVfxBore.inl"
#include "ContentionVfxEject.inl"
