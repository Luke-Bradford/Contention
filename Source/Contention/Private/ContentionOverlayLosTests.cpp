// The LOS overlay reads height in sight (#1325, U-HLOS; docs/design/height-sight.md 14 item 4 and 8.3), on map 01's
// crossing, along the main road (x 513, every metre of y 618-742, the road between the hedge rows). Two halves:
// - from a fixed point, 8.3's worked example on the ridge's south flank (RidgeFlank below), with the Kordan tank's and
//   the Bulwark's sight heights: the overlay's ray is the same from either end, is the 2D sum or exactly 1, and the ridge
//   closes road that the 2D ray leaves clear. The point is fixed so that moving the scenario's tank cannot empty this
//   check: its site is picked for a lane the ground leaves open (#1326, #1376);
// - from the tank's own position, wherever the scenario puts it: the overlay's ray is clear wherever the approach cue
//   (#1257, World::knownEnemySees) is red.

#include "Contention.h"
#include "ContentionOverlay.h"
#include "ContentionSimSubsystem.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/command.h"
#include "simcore/data.h"
#include "simcore/los.h"
#include "simcore/types.h" // simcore::length
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
// height-sight.md 8.3's worked example: a point on the ridge's south flank from which the ridge's west end hides part of
// the main road. A point of the map, not the crossing tank's position (see the top of the file).
constexpr simcore::Vec2 RidgeFlank{900.f, 680.f};

// "618-627, 640" for the rows of Ys whose flag is set: runs of consecutive metres joined.
FString Stretches(const TArray<int32>& Ys, const TArray<bool>& Flags)
{
	FString Out;
	for (int32 I = 0; I < Ys.Num(); ++I)
	{
		if (!Flags[I] || (I > 0 && Flags[I - 1]))
		{
			continue;
		}
		int32 J = I;
		while (J + 1 < Ys.Num() && Flags[J + 1])
		{
			++J;
		}
		Out += FString::Printf(TEXT("%s%d"), Out.IsEmpty() ? TEXT("") : TEXT(", "), Ys[I]);
		if (J > I)
		{
			Out += FString::Printf(TEXT("-%d"), Ys[J]);
		}
	}
	return Out.IsEmpty() ? FString(TEXT("none")) : Out;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayLosReliefTest, "Contention.Overlay.LosRelief",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayLosReliefTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 crossing starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("crossing"))))
	{
		return false;
	}
	const simcore::World& World = *Subsystem->GetSim();
	Subsystem->Tick(static_cast<float>(simcore::kTickSeconds)); // the scenario's squads spawn in the first step
	const simcore::DataTables* Data = Subsystem->GetData();
	const simcore::GameplayGrid* Grid = Subsystem->GetLiveGrid();
	if (!TestTrue(TEXT("combat rules and a grid"), Data && Data->combat && Grid) || !TestTrue(TEXT("five squads"), World.squads().size() == 5))
	{
		return false;
	}
	const simcore::CombatRules& Rules = *Data->combat;
	TestTrue(TEXT("the shipped rules turn height in sight on"), Rules.heightSight.enabled);
	constexpr uint32 BulwarkSquad = 3;
	constexpr uint32 TankSquad = 4;
	constexpr uint8 Side = 0;
	const uint32 Tank = World.squads()[TankSquad].members[0];
	const uint32 V = World.squads()[BulwarkSquad].members[0];
	if (!TestTrue(TEXT("the tank and the Bulwark are vehicles"), World.soldierIsVehicle(Tank) && World.soldierIsVehicle(V)))
	{
		return false;
	}
	TestTrue(TEXT("both have a sight height (h(s) >= 0)"), World.sightHeight(Tank) >= 0.f && World.sightHeight(V) >= 0.f);
	const simcore::Vec2 TankAt = World.soldierPosition(Tank);

	// The road as 8.3 samples it: x 513, every metre of y 618-742.
	TArray<int32> Ys;
	TArray<simcore::Vec2> Road;
	for (int32 Y = 618; Y <= 742; ++Y)
	{
		Ys.Add(Y);
		Road.Add(simcore::Vec2{513.f, static_cast<float>(Y)});
	}
	// From the fixed point, at the tank's and the Bulwark's sight heights.
	TArray<bool> OverlayClear;
	TArray<bool> FlatClear;
	bool bSymmetric = true;
	bool bBuiltOrOne = true;
	int32 Shut = 0; // clear in 2D, blocked by the ground
	for (const simcore::Vec2& P : Road)
	{
		const float Ray = ContentionOverlay::LosRayOpacity(World, Grid, Rules, Tank, RidgeFlank, V, P);
		const float Back = ContentionOverlay::LosRayOpacity(World, Grid, Rules, V, P, Tank, RidgeFlank);
		const float Flat = simcore::losOpacity(Grid, Rules, simcore::cellOf(RidgeFlank), simcore::cellOf(P));
		bSymmetric &= Ray == Back;
		// height-sight.md 2.3: a ray the ground does not block is the built sum, bit for bit; one it does is exactly 1.
		bBuiltOrOne &= Ray == Flat || Ray == 1.f;
		OverlayClear.Add(Ray < 1.f);
		FlatClear.Add(Flat < 1.f);
		Shut += Flat < 1.f && !(Ray < 1.f);
	}
	TestTrue(TEXT("the ray is the same drawn from either end"), bSymmetric);
	TestTrue(TEXT("each ray is the 2D sum or relief-blocked (exactly 1)"), bBuiltOrOne);
	TestTrue(TEXT("the ridge's west end closes road the 2D ray left clear (8.3)"), Shut > 0);

	// From here on the tank's own position. The cue needs the tank spotted: stage it as ContentionApproachCueTests.cpp does
	// (#1343), with one soldier of side 0 spawned 10 m from the tank toward the Bulwark, and the sim's own spotting deciding.
	const simcore::Vec2 Toward = World.soldierPosition(V) - TankAt;
	const float TowardLen = simcore::length(Toward);
	if (!TestTrue(TEXT("the tank and the Bulwark stand apart"), TowardLen > 10.f))
	{
		return false;
	}
	simcore::Command Spot;
	Spot.player = Side;
	Spot.type = simcore::CommandType::SpawnSquad;
	Spot.target = TankAt + Toward * (10.f / TowardLen);
	Spot.count = 1;
	TestTrue(TEXT("the spotter's spawn is queued"), Subsystem->SubmitOrder(Spot, 1) != 0);
	for (int32 Frames = 0; Frames < 20 && !World.spottedBy(Side, Tank); ++Frames)
	{
		Subsystem->Tick(0.5f);
	}
	if (!TestTrue(TEXT("side 0 has spotted the tank"), World.spottedBy(Side, Tank) && World.soldierAlive(V)))
	{
		return false;
	}
	// The cue judges the Bulwark at the normal pace: a vehicle's h(T) is its sight_m whatever its pace, the height the
	// overlay's ray reads. The cue is the stronger test (range, concealment and the ray's opacity as a range factor), so
	// red => the overlay's ray is clear, and not the reverse.
	TArray<bool> CueSeen;
	bool bAgree = true;
	for (const simcore::Vec2& P : Road)
	{
		const bool bSeen = World.knownEnemySees(Side, V, P, simcore::MovePace::Normal);
		CueSeen.Add(bSeen);
		bAgree &= !bSeen || ContentionOverlay::LosRayOpacity(World, Grid, Rules, Tank, TankAt, V, P) < 1.f;
	}
	TestTrue(TEXT("the cue is red somewhere on the road"), CueSeen.Contains(true));
	TestTrue(TEXT("wherever the cue is red, the overlay's ray is clear"), bAgree);
	// Evidence for the PR (AddInfo lines of a passing test do not reach the log).
	UE_LOG(LogContention, Display, TEXT("LosRelief: tank h %.2f m, Bulwark h %.2f m; road x 513 y 618-742:"),
		World.sightHeight(Tank), World.sightHeight(V));
	UE_LOG(LogContention, Display, TEXT("LosRelief:   from (%.0f, %.0f), 2D clear: %s"), RidgeFlank.x, RidgeFlank.y,
		*Stretches(Ys, FlatClear));
	UE_LOG(LogContention, Display, TEXT("LosRelief:   from (%.0f, %.0f), overlay clear: %s (%d m closed by the ground)"), RidgeFlank.x,
		RidgeFlank.y, *Stretches(Ys, OverlayClear), Shut);
	UE_LOG(LogContention, Display, TEXT("LosRelief:   from the tank (%.0f, %.0f), cue red (normal pace): %s"), TankAt.x, TankAt.y,
		*Stretches(Ys, CueSeen));
	return true;
}

#endif
