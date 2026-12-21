#include "Camera/PlayerCameraManager.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionCoords.h"
#include "ContentionFog.h"
#include "ContentionMapView.h"
#include "ContentionPlates.h"
#include "ContentionSimSubsystem.h"
#include "ContentionTread.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "ProfilingDebugging/CsvProfiler.h"
#include "simcore/grid.h"
#include "simcore/world.h"

#include <cmath>
#include <limits>

// The battle view's side of Codex's Ardent track contact (#1235, ContentionTread; tools/art/court/TREAD.md, RIDE.md): the hull's
// ride fit on the drawn ground, the observed poses into the track layer, the window, the upload and the pressed grass. Presentation
// only (rule 3): every pose is one the sim already decided and the local player saw; nothing goes back.

CSV_DEFINE_CATEGORY(ContentionTread, true);

namespace
{
using ContentionCoords::CmPerMetre;

// The layer's switch (TREAD.md: "Default strength is zero" is the material's; the switch is ours): 1 (default) the hull is fitted to
// the drawn ground and the belts leave prints and press the grass; 2 the fit only; 0 neither: the hull is drawn level, no prints,
// the pressed grass stands up and the layer is cleared. Read every frame; a change takes effect at once.
TAutoConsoleVariable<int32> CVarTread(TEXT("Contention.Tread"), 1,
	TEXT("Codex's Ardent track contact (#1235): 1 (default) ride fit, track prints and pressed grass; 2 the ride fit only; 0 off "
		 "(level hulls, no prints, the layer cleared)."),
	ECVF_Default);
// The page pool (TREAD.md: "Test dispersed vehicles, ... before choosing a shipping budget"): 24, 48, 96 (default) or 192 pages of
// 16 m; another value takes the default. A change clears the layer and makes it again with the new pool.
TAutoConsoleVariable<int32> CVarTreadPages(TEXT("Contention.TreadPages"), ContentionTread::DefaultPageBudget,
	TEXT("Pages of 16 m the track layer keeps (#1235): 24, 48, 96 (default) or 192. A change clears the layer."), ECVF_Default);

// #1279: ablation bits for profiling the layer (run_tread_shots.ps1 -Set profile): 1 sends nothing to the GPU (the CPU still packs
// the window and its mips, the material draws what was sent before), 2 presses no grass. Read every frame; 0 (default) is the game.
TAutoConsoleVariable<int32> CVarTreadDiag(TEXT("Contention.TreadDiag"), 0,
	TEXT("Profiling ablations for the track layer (#1279), bits: 1 no texture upload, 2 no grass presses. 0 (default): neither."), ECVF_Default);

// #1285: Codex's Strike study as a trial (tools/art/court/STRIKE.md; ContentionTread::Strike*), bits: 1 the stems (the projected belt
// and belly brush the grass and rush clumps near an observed hull, even over a hollow with no print; the Strike clump shape, laid
// along the belt), 2 the soil (the Alloy trial's fine strip sinks up to 26 mm under the retained, support-gated pressure; needs
// Contention.Alloy 1 and the camera near the strip). 0 (default): neither. A change clears the layer and makes it again.
TAutoConsoleVariable<int32> CVarTreadStrike(TEXT("Contention.TreadStrike"), 0,
	TEXT("Codex's Strike trial on the track layer (#1285), bits: 1 belt-brushed stems, 2 the Alloy fine strip sunk under the retained "
		 "pressure. 0 (default): neither. A change clears the layer."),
	ECVF_Default);

int32 StrikeMode()
{
	return CVarTreadStrike.GetValueOnGameThread() & 3;
}

int32 PageBudget()
{
	const int32 Want = CVarTreadPages.GetValueOnGameThread();
	for (const int32 B : ContentionTread::PageBudgets)
	{
		if (B == Want)
		{
			return B;
		}
	}
	return ContentionTread::DefaultPageBudget;
}

// The drawn ground under a map point in metres (GroundAt's, through the one function it uses) and NaN off the grid (RIDE.md:
// "return NaN for unknown samples"). The grid and map view are given, so the thousands of samples a tick need no subsystem lookups.
double DrawnHeightM(const AContentionMapView& Map, const simcore::GameplayGrid& Grid, double X, double Y)
{
	const FVector2f At(static_cast<float>(X), static_cast<float>(Y));
	const simcore::CellXY C = simcore::cellOf({At.X, At.Y});
	return Grid.inBounds(C.x, C.y) ? static_cast<double>(AContentionBattleView::GroundOnMapCm(&Map, Grid, At)) / CmPerMetre
								   : std::numeric_limits<double>::quiet_NaN();
}

static_assert(static_cast<uint8>(simcore::TerrainClass::Open) == 0 && static_cast<uint8>(simcore::TerrainClass::Road) == 1
		&& static_cast<uint8>(simcore::TerrainClass::Track) == 2 && static_cast<uint8>(simcore::TerrainClass::Field) == 3
		&& static_cast<uint8>(simcore::TerrainClass::Forest) == 4 && static_cast<uint8>(simcore::TerrainClass::Urban) == 5,
	"ContentionTread::BedFor's class numbers");

FAutoConsoleCommandWithWorld TreadReportCommand(TEXT("Contention.TreadReport"),
	TEXT("Contention.TreadReport: the track layer's state and counts (#1235), one log line."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		for (TActorIterator<AContentionBattleView> It(World); It; ++It)
		{
			UE_LOG(LogContention, Display, TEXT("Contention.TreadReport: %s"), *It->TreadSummary());
		}
	}));
} // namespace

bool AContentionBattleView::SeatVehicle(FSoldierView& V, FVector2f Drawn)
{
	const AContentionMapView* Map = Subsystem ? Subsystem->GetMapView() : nullptr;
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr;
	if (CVarTread.GetValueOnGameThread() <= 0 || !V.Vehicle || !V.Hull || !ContentionPlates::HasKit(V.UnitId) || !Map || !Grid
		|| !Map->HasTreadPass())
	{
		V.bSeated = false;
		return false;
	}
	// Refit only when the drawn pose moved (a parked or dead hull keeps its fit; a wreck keeps the seat it died on).
	if (!V.bSeated || FVector2f::DistSquared(Drawn, V.SeatAt) > 1e-4f || FMath::Abs(FMath::FindDeltaAngleDegrees(V.Yaw, V.SeatYaw)) > 0.02f)
	{
		const double Start = FPlatformTime::Seconds();
		const auto Height = [Map, Grid](double X, double Y) { return DrawnHeightM(*Map, *Grid, X, Y); };
		ContentionTread::FSeat Seat;
		++TreadSeatFits;
		if (ContentionTread::Seat(Drawn.X, Drawn.Y, ContentionTread::MapYaw(V.Yaw), Height, Seat))
		{
			V.Seat = Seat;
			V.bSeated = true;
		}
		else
		{
			++TreadSeatFailed; // RIDE.md: "on failure discard the result and use the prior vehicle path"
		}
		V.SeatAt = Drawn;
		V.SeatYaw = V.Yaw;
		TreadSeatSeconds += FPlatformTime::Seconds() - Start;
	}
	if (!V.bSeated)
	{
		return false;
	}
	V.Vehicle->SetWorldLocationAndRotation(ContentionCoords::ToWorld(Drawn, V.Seat.HeightM * CmPerMetre),
		ContentionTread::SeatRotation(V.Yaw, V.Seat.PitchRad, V.Seat.RollRad));
	return true;
}

void AContentionBattleView::UpdateTread()
{
	CSV_SCOPED_TIMING_STAT(ContentionTread, Update);
	const double FrameStart = FPlatformTime::Seconds();
	AContentionMapView* Map = Subsystem ? Subsystem->GetMapViewForPresentation() : nullptr;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr;
	const bool bOn = CVarTread.GetValueOnGameThread() == 1 && Map && Sim && Grid && Map->HasTreadPass();
	if (!bOn || (Tread && (Tread->PageBudget() != PageBudget() || TreadStrikeMode != StrikeMode())))
	{
		if (Tread)
		{
			const int32 Stood = Map ? Map->StandTreadPlants() : 0;
			if (Map)
			{
				Map->SetTreadPass(nullptr, TreadArea, 0.f);
			}
			UE_LOG(LogContention, Display, TEXT("Track contact: layer %s (%d pages); %d grass clumps stood up; %s"),
				!bOn ? TEXT("off") : Tread->PageBudget() != PageBudget() ? TEXT("made again for a new page pool")
					: TEXT("made again for a new Strike trial mode"), Tread->PageBudget(), Stood, *TreadSummary());
			const bool bWasSinking = (TreadStrikeMode & 2) != 0;
			Tread.Reset();
			bTreadPassSet = false;
			if (bWasSinking && Map)
			{
				// The sunk fine tiles drawn level again: every tile the layer's field can reach (CourtTread::Field, MapTexels).
				const float FieldM = static_cast<float>(ContentionTread::MapTexels) / ContentionTread::TexelsPerM;
				Map->QueueTreadTiles({}, {FBox2f(FVector2f(0.f), FVector2f(FieldM))});
			}
		}
		if (!bOn)
		{
			return;
		}
	}
	if (!Tread)
	{
		Tread = MakeUnique<ContentionTread::FLayer>(PageBudget());
		TreadTexture = Tread->Texture(this);
		TreadStrikeMode = StrikeMode();
		// A new layer is empty: it belongs to this battle, viewer and fog switch from now on.
		TreadSim = Sim;
		TreadViewer = static_cast<int32>(UContentionSimSubsystem::GetLocalPlayer());
		bTreadFog = ContentionFog::IsFogOn();
		TreadTick = -1;
		TreadLastAt.Reset(); // the motion log starts again with the layer: a fresh battle reuses soldier indices
		TreadMotion.Reset();
		UE_LOG(LogContention, Display, TEXT("Track contact: layer on, %d pages of 16 m (%.1f MiB of ink), a %d x %d window of %.0f m; Strike trial %d"),
			Tread->PageBudget(), Tread->PageBudget() * ContentionTread::PageTexels * ContentionTread::PageTexels * 3.0 / (1024.0 * 1024.0),
			ContentionTread::WindowTexels, ContentionTread::WindowTexels, ContentionTread::WindowM, TreadStrikeMode);
	}
	// Display-time permission (TREAD.md 2): the layer is the viewer's it was observed for. A new viewer, the fog switched, another sim
	// (a fresh battle) or a tick that went back (a rewind) clears it.
	const int32 Viewer = static_cast<int32>(UContentionSimSubsystem::GetLocalPlayer());
	const bool bFog = ContentionFog::IsFogOn();
	const int64 Tick = static_cast<int64>(Sim->tick());
	if (Sim != TreadSim || Viewer != TreadViewer || bFog != bTreadFog || Tick < TreadTick)
	{
		const TCHAR* Why = Sim != TreadSim ? TEXT("a new battle") : Viewer != TreadViewer ? TEXT("a new viewer")
			: bFog != bTreadFog ? TEXT("the fog switched") : TEXT("a rewind");
		Tread->Reset();
		if (Map)
		{
			Map->ClearTreadBrushes(); // #1285: Reset clears only the held pages; a brush on any other page goes too
		}
		UE_LOG(LogContention, Display, TEXT("Track contact: layer cleared for %s (player %d, fog %s, tick %lld)"), Why, Viewer,
			bFog ? TEXT("on") : TEXT("off"), static_cast<long long>(Tick));
		TreadSim = Sim;
		TreadViewer = Viewer;
		bTreadFog = bFog;
		TreadTick = -1;
		TreadLastAt.Reset();
		TreadMotion.Reset();
	}
	TreadPoses.Reset();
	if (Tick != TreadTick)
	{
		// Each ADC tank's pose on this tick, as the sim has it and the local player sees it (a tick hidden from him resets its trail).
		// What a print lands on, asked once per metre square this tick: TreadBed is constant over one (the 2 m cell, and the
		// dressing paint's nearest corner, which changes only at odd metres), and the trails ask it for every texel they print.
		TMap<int64, ContentionTread::EBed> Beds;
		const auto Bed = [Map, &Beds](double X, double Y) {
			if (!FMath::IsFinite(X) || !FMath::IsFinite(Y) || FMath::Abs(X) > 1e6 || FMath::Abs(Y) > 1e6)
			{
				return ContentionTread::EBed::None;
			}
			// Both fields are 32 bits (|X|, |Y| <= 1e6 above); packed unsigned, so a negative Y is never shifted.
			const int64 Key = static_cast<int64>((static_cast<uint64>(static_cast<uint32>(FMath::FloorToInt32(Y))) << 32)
				| static_cast<uint32>(FMath::FloorToInt32(X)));
			if (const ContentionTread::EBed* Known = Beds.Find(Key))
			{
				return *Known;
			}
			return Beds.Add(Key, Map->TreadBed(static_cast<float>(X), static_cast<float>(Y)));
		};
		const auto Height = [Map, Grid](double X, double Y) { return DrawnHeightM(*Map, *Grid, X, Y); };
		for (int32 I = 0; I < Views.Num(); ++I)
		{
			const FSoldierView& V = Views[I];
			if (!V.Vehicle || !ContentionPlates::HasKit(V.UnitId))
			{
				continue;
			}
			const simcore::Vec2 At = Sim->soldierPosition(static_cast<uint32>(I));
			const simcore::Vec2 H = Sim->soldierHeading(static_cast<uint32>(I));
			// How it moves (still, rolling, reversing: the sim's back-off leg, vehicles.md 9.7; pivoting: turning in place) is logged where
			// it changes, with the tick, for timing the shot lists.
			const FVector2f Now(At.x, At.y);
			const double YawRad = std::atan2(static_cast<double>(H.y), static_cast<double>(H.x)); // the trail's heading; the log's is the same
			const float Yaw = static_cast<float>(YawRad);
			if (const FVector4f* Was = TreadLastAt.Find(I); Was && Tick == TreadTick + 1)
			{
				const FVector2f Step = Now - FVector2f(Was->X, Was->Y);
				const float Along = FVector2f::DotProduct(Step, FVector2f(H.x, H.y));
				const float Turn = FMath::Abs(FMath::FindDeltaAngleRadians(Was->Z, Yaw));
				const uint8 Motion = Along < -0.01f ? 3 : Step.Size() < 0.02f ? (Turn > 0.005f ? 2 : 0) : 1;
				uint8& Last = TreadMotion.FindOrAdd(I);
				if (Motion != Last)
				{
					static const TCHAR* const Names[] = {TEXT("still"), TEXT("rolling"), TEXT("pivoting"), TEXT("reversing")};
					UE_LOG(LogContention, Display, TEXT("Track contact: tank %d %s at (%.1f, %.1f) m heading %.0f deg, tick %lld (%.2f s)"), I,
						Names[Motion], Now.X, Now.Y, FMath::RadiansToDegrees(Yaw), static_cast<long long>(Tick), Tick * simcore::kTickSeconds);
					Last = Motion;
				}
			}
			TreadLastAt.Add(I, FVector4f(Now.X, Now.Y, Yaw, 0.f));
			Tread->Observe(static_cast<uint32>(I), Tick, At.x, At.y, YawRad, V.bShown && V.bPlaced, Bed, Height);
			if (V.bShown && V.bPlaced)
			{
				TreadPoses.Emplace(At.x, At.y, YawRad); // #1285: what the Strike stems brush from (seen ticks only, as the prints)
			}
		}
		Tread->EndTick();
		TreadTick = Tick;
		CSV_CUSTOM_STAT(ContentionTread, Observed, 1, ECsvCustomStatOp::Set);
	}
	// The window round the camera's ground focus: where the view's centre ray meets the ground under the camera.
	if (const APlayerController* Player = GetWorld()->GetFirstPlayerController(); Player && Player->PlayerCameraManager)
	{
		const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
		const FVector Ray = Player->PlayerCameraManager->GetCameraRotation().Vector();
		const float GroundCm = GroundAt(ContentionCoords::ToSim(Eye));
		const FVector Focus = Ray.Z < -0.05 ? Eye + Ray * ((GroundCm - Eye.Z) / Ray.Z) : Eye;
		Tread->Recentre(ContentionCoords::ToSim(Focus));
	}
	const int64 UploadsBefore = Tread->Stats().Uploads;
	const int64 Sent = (CVarTreadDiag.GetValueOnGameThread() & 1) ? 0 : Tread->Upload();
	CSV_CUSTOM_STAT(ContentionTread, UploadKB, static_cast<float>(Sent / 1024.0), ECsvCustomStatOp::Set);
	CSV_CUSTOM_STAT(ContentionTread, UploadRegions, static_cast<int32>(Tread->Stats().Uploads - UploadsBefore), ECsvCustomStatOp::Set);
	const FLinearColor Area = Tread->Area();
	if (!bTreadPassSet || Area != TreadArea)
	{
		Map->SetTreadPass(TreadTexture, Area, 1.f);
		TreadArea = Area;
		bTreadPassSet = true;
	}
	TArray<FBox2f> Inked, Cleared, Ink;
	Tread->TakeChanges(Inked, Cleared, (TreadStrikeMode & 2) ? &Ink : nullptr);
	const bool bStems = (TreadStrikeMode & 1) != 0;
	if ((!Inked.IsEmpty() || !Cleared.IsEmpty() || (bStems && !TreadPoses.IsEmpty())) && !(CVarTreadDiag.GetValueOnGameThread() & 2))
	{
		const double PlantStart = FPlatformTime::Seconds();
		const ContentionTread::FLayer& Layer = *Tread;
		const auto HasPage = [&Layer](FVector2f AtM) { return Layer.HasPage(AtM); };
		const AContentionMapView::FTreadStems Stems{TreadPoses, HasPage};
		TreadPlantsMoved += Map->PressTreadPlants([&Layer](FVector2f AtM) { return Layer.Pressure(AtM); }, Inked, Cleared, bStems ? &Stems : nullptr);
		TreadPlantSeconds += FPlatformTime::Seconds() - PlantStart;
	}
	if ((TreadStrikeMode & 2) && (!Ink.IsEmpty() || !Cleared.IsEmpty()))
	{
		Map->QueueTreadTiles(Ink, Cleared);
	}
	TreadWorstFrameMs = FMath::Max(TreadWorstFrameMs, (FPlatformTime::Seconds() - FrameStart) * 1000.0);
}

FString AContentionBattleView::TreadSummary() const
{
	const AContentionMapView* Map = Subsystem ? Subsystem->GetMapView() : nullptr;
	FString Out = FString::Printf(TEXT("mode %d; ride fits %lld (%lld refused), %.3f ms"), CVarTread.GetValueOnGameThread(), TreadSeatFits,
		TreadSeatFailed, TreadSeatSeconds * 1000.0);
	if (Tread)
	{
		const ContentionTread::FStats& S = Tread->Stats();
		Out += FString::Printf(TEXT("; pages %d of %d, %lld reused; %lld tank ticks observed (%lld hidden), %lld printed: %lld texels inked, "
			"%lld kept under a shoe; %lld support fits (%lld refused); %.3f ms observing (trail %.3f, support %.3f, retain %.3f, prune %.3f; "
			"worst tick %.3f ms); window at (%d, %d) m, %lld moves; "
			"%lld uploads, %.2f MiB; %.3f ms packing; %lld clears"),
			S.PagesUsed, S.PageBudget, S.Evicted, S.Observed, S.Hidden, S.Printed, S.InkTexels, S.KeptTexels, S.Fits, S.FitsFailed,
			S.ObserveSeconds * 1000.0, S.TrailSeconds * 1000.0, S.SupportSeconds * 1000.0, S.RetainSeconds * 1000.0, S.PruneSeconds * 1000.0,
			S.WorstTickMs, Tread->WindowOrigin().X / ContentionTread::TexelsPerM,
			Tread->WindowOrigin().Y / ContentionTread::TexelsPerM, S.Recentres, S.Uploads, S.UploadBytes / (1024.0 * 1024.0),
			S.PackSeconds * 1000.0, S.Resets);
	}
	else
	{
		Out += TEXT("; no layer");
	}
	Out += FString::Printf(TEXT("; grass: %d of %d clumps pressed now, %lld moves, %.3f ms; worst frame %.3f ms"),
		Map ? Map->TreadPlantsPressed() : 0, Map ? Map->TreadPlantsTracked() : 0, TreadPlantsMoved, TreadPlantSeconds * 1000.0,
		TreadWorstFrameMs);
	if (Tread)
	{
		Out += FString::Printf(TEXT("; Strike trial %d (stems %s, %lld brushes; soil %s)"), TreadStrikeMode, (TreadStrikeMode & 1) ? TEXT("on") : TEXT("off"),
			Map ? Map->TreadPlantBrushes() : 0, (TreadStrikeMode & 2) ? TEXT("on") : TEXT("off"));
		if ((TreadStrikeMode & 2) && Map)
		{
			Out += FString::Printf(TEXT(", %s; Alloy %s"), *Map->TreadTileSummary(), *Map->DescribeValeAlloy());
		}
	}
	return Out;
}

const ContentionTread::FLayer* AContentionBattleView::TreadDepthLayer() const
{
	return Tread && (TreadStrikeMode & 2) ? Tread.Get() : nullptr;
}
