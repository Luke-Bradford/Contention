// Tests for ContentionApproachCue (crossing.md 7, #1257): the sampling and runs, then the shipped crossing scenario run
// through the game's own subsystem: no red while the tank is unspotted, red on the route once side 0 has spotted it, every
// verdict the sim's own, none in the start zone, and no cue once the vehicle is stopped.

#include "ContentionApproachCue.h"
#include "ContentionSimSubsystem.h"
#include "HAL/PlatformTime.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/command.h"
#include "simcore/map.h"
#include "simcore/types.h" // simcore::length
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

using namespace ContentionApproachCue;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionApproachCueSamplingTest, "Contention.ApproachCue.Sampling",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionApproachCueSamplingTest::RunTest(const FString&)
{
	TestEqual(TEXT("no route, no samples"), SampleRoute({}).Num(), 0);
	TestEqual(TEXT("one point, one sample"), SampleRoute({FVector2f(3.f, 4.f)}).Num(), 1);

	// An L of 5 m then 4 m: samples every 2 m along each leg, and the corner and the end.
	const TArray<FVector2f> L = {FVector2f(0.f, 0.f), FVector2f(5.f, 0.f), FVector2f(5.f, 4.f)};
	const TArray<FVector2f> S = SampleRoute(L, 2.f);
	const TArray<FVector2f> Want = {FVector2f(0.f, 0.f), FVector2f(2.f, 0.f), FVector2f(4.f, 0.f), FVector2f(5.f, 0.f),
		FVector2f(5.f, 2.f), FVector2f(5.f, 4.f)};
	if (TestEqual(TEXT("samples on the L"), S.Num(), Want.Num()))
	{
		for (int32 I = 0; I < Want.Num(); ++I)
		{
			TestTrue(*FString::Printf(TEXT("sample %d at (%.1f, %.1f)"), I, Want[I].X, Want[I].Y), S[I].Equals(Want[I], 1e-4f));
		}
	}
	TestEqual(TEXT("the polyline's length is kept (no corner cut)"), RouteMetres(S), 9.f, 1e-4f);
	TestEqual(TEXT("a repeated point adds no sample"),
		SampleRoute({FVector2f(0.f, 0.f), FVector2f(0.f, 0.f), FVector2f(4.f, 0.f)}, 2.f).Num(), 3);

	// Runs: a segment is seen when either end is.
	const TArray<bool> Seen = {false, false, true, false, false, false};
	const TArray<FCueRun> R = Runs(Seen);
	if (TestEqual(TEXT("clear, seen, clear"), R.Num(), 3))
	{
		TestTrue(TEXT("clear 0-1"), !R[0].bSeen && R[0].First == 0 && R[0].Last == 1);
		TestTrue(TEXT("seen 1-3: both segments touching the seen sample"), R[1].bSeen && R[1].First == 1 && R[1].Last == 3);
		TestTrue(TEXT("clear 3-5"), !R[2].bSeen && R[2].First == 3 && R[2].Last == 5);
	}
	TestEqual(TEXT("one sample: no segment"), Runs({true}).Num(), 0);
	const TArray<FVector2f> Line = {FVector2f(0.f, 0.f), FVector2f(2.f, 0.f), FVector2f(4.f, 0.f), FVector2f(6.f, 0.f),
		FVector2f(8.f, 0.f), FVector2f(10.f, 0.f)};
	TestEqual(TEXT("seen metres: the two segments by the seen sample"), SeenMetres(Line, Seen), 4.f, 1e-4f);
	TestEqual(TEXT("log line"), CueLine(3, FVector2f(510.f, 500.f), ContentionHud::EPace::Careful, Line, Seen),
		FString(TEXT("Cue: squad 3 to (510.0, 500.0) m at careful pace: route 10 m, seen 4 m in 1 stretch: (2, 0)-(6, 0)")));
	TestEqual(TEXT("log line, no route"), CueLine(3, FVector2f(510.f, 500.f), ContentionHud::EPace::Normal, {}, {}),
		FString(TEXT("Cue: squad 3 to (510.0, 500.0) m at normal pace: no route")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionApproachCueCrossingTest, "Contention.ApproachCue.Crossing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The shipped crossing scenario (crossing.md 3): the Bulwark (squad 3) previews the road south to the village while the
// Kordan tank (squad 4) watches it from the ridge copse.
bool FContentionApproachCueCrossingTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 crossing starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("crossing"))))
	{
		return false;
	}
	const simcore::World& World = *Subsystem->GetSim();
	Subsystem->Tick(static_cast<float>(simcore::kTickSeconds)); // the scenario's squads spawn in the first step
	constexpr uint32 Bulwark = 3;
	constexpr uint32 TankSquad = 4;
	constexpr uint8 Side = 0;
	const FVector2f Village(510.f, 500.f);
	if (!TestTrue(TEXT("five squads"), World.squads().size() == 5))
	{
		return false;
	}
	const uint32 Tank = World.squads()[TankSquad].members[0];

	TestEqual(TEXT("an infantry squad has no cue"), CueVehicle(World, 0), static_cast<int64>(INDEX_NONE));
	TestTrue(TEXT("CueRoute is empty for it"), CueRoute(World, 0, Village).IsEmpty());
	TestEqual(TEXT("nor has a bad index"), CueVehicle(World, 99), static_cast<int64>(INDEX_NONE));
	const int64 Vehicle = CueVehicle(World, Bulwark);
	if (!TestTrue(TEXT("the Bulwark is its squad's one vehicle"), Vehicle != INDEX_NONE && World.soldierIsVehicle(static_cast<uint32>(Vehicle))))
	{
		return false;
	}
	const uint32 V = static_cast<uint32>(Vehicle);

	// The route: the vehicle where it stands, then previewRoute()'s waypoints as they are.
	double T0 = FPlatformTime::Seconds();
	const TArray<FVector2f> Route = CueRoute(World, Bulwark, Village);
	const double RouteMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	const std::vector<simcore::Vec2> Way = World.previewRoute(Bulwark, {Village.X, Village.Y});
	if (!TestEqual(TEXT("the route is the vehicle, then previewRoute()"), Route.Num(), static_cast<int32>(Way.size()) + 1) || Way.empty())
	{
		return false;
	}
	const simcore::Vec2 At = World.soldierPosition(V);
	TestTrue(TEXT("it starts at the vehicle"), Route[0].Equals(FVector2f(At.x, At.y)));
	TestTrue(TEXT("it ends at the sim's last waypoint"), Route.Last().Equals(FVector2f(Way.back().x, Way.back().y)));
	const TArray<FVector2f> Samples = SampleRoute(Route);

	// Nobody has spotted the tank yet: the cue never shows an unspotted enemy.
	TestFalse(TEXT("the tank is not spotted at the start"), World.spottedBy(Side, Tank));
	TArray<bool> Seen = SeenAt(World, Side, V, Samples, ContentionHud::EPace::Normal);
	TestFalse(TEXT("no red while the tank is unspotted"), Seen.Contains(true));

	// Stage the spotting, not a lane (#1343). Since relief blocks sight (#1340), where the tank can be seen from is the
	// ground's answer and moves with the tank (#1326 re-sites it), so the test names no point: a lone soldier of side 0 is
	// spawned 10 m from wherever the tank stands, toward the Bulwark, and the sim's own spotting (updateSpotting())
	// decides. Walking a squad up to the tank is no stand-in: of five squad and pace runs sent at it in a probe for #1343,
	// three lost men to its fire and two never saw it within 3600 ticks. Spotting is all knownEnemySees() reads of the
	// tank; the spotter's own position never enters the cue.
	const simcore::Vec2 TankAt = World.soldierPosition(Tank);
	const simcore::Vec2 Toward = At - TankAt;
	const float TowardLen = simcore::length(Toward);
	if (!TestTrue(TEXT("the tank and the Bulwark stand apart"), TowardLen > 10.f))
	{
		return false;
	}
	const int32 SquadsBefore = static_cast<int32>(World.squads().size());
	simcore::Command Spot;
	Spot.player = Side;
	Spot.type = simcore::CommandType::SpawnSquad;
	Spot.target = TankAt + Toward * (10.f / TowardLen);
	Spot.count = 1; // unitType stays kNoUnitType: a generic soldier, who sees as infantry (World::classOf)
	TestTrue(TEXT("the spotter's spawn is queued"), Subsystem->SubmitOrder(Spot, 1) != 0);
	for (int32 Frames = 0; Frames < 20 && !World.spottedBy(Side, Tank); ++Frames)
	{
		Subsystem->Tick(0.5f); // ten sim steps each
	}
	if (!TestEqual(TEXT("the spawn adds exactly one squad"), static_cast<int32>(World.squads().size()), SquadsBefore + 1))
	{
		return false;
	}
	const simcore::Squad& Spotter = World.squads()[SquadsBefore];
	TestTrue(TEXT("it is one man of side 0, on foot"), Spotter.owner == Side && Spotter.members.size() == 1 &&
		!World.soldierIsVehicle(Spotter.members[0]));
	if (!TestTrue(TEXT("a soldier 10 m from the tank spots it"), World.spottedBy(Side, Tank)))
	{
		AddInfo(FString::Printf(TEXT("tank at (%.0f, %.0f), spotter spawned at (%.0f, %.0f), tick %u"), TankAt.x, TankAt.y,
			Spot.target.x, Spot.target.y, World.tick()));
		return false;
	}
	AddInfo(FString::Printf(TEXT("tank spotted on tick %u"), World.tick()));
	TestTrue(TEXT("the Bulwark is still alive"), World.soldierAlive(V));

	const TArray<FVector2f> Now = SampleRoute(CueRoute(World, Bulwark, Village));
	T0 = FPlatformTime::Seconds();
	Seen = SeenAt(World, Side, V, Now, ContentionHud::EPace::Normal);
	const double SeenMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	AddInfo(CueLine(Bulwark, Village, ContentionHud::EPace::Normal, Now, Seen));
	AddInfo(FString::Printf(TEXT("cost: route %.2f ms, %d sight samples %.2f ms"), RouteMs, Now.Num(), SeenMs));
	if (!TestTrue(TEXT("red on the route once the tank is known"), Seen.Contains(true)))
	{
		return false;
	}
	// Each verdict is the sim's projected query at the previewed pace, and nothing else.
	bool bSame = true;
	for (int32 I = 0; I < Now.Num(); ++I)
	{
		bSame &= Seen[I] == World.knownEnemySees(Side, V, {Now[I].X, Now[I].Y}, simcore::MovePace::Normal);
	}
	TestTrue(TEXT("every verdict is World::knownEnemySees at that point"), bSame);
	// Where the red falls is the sim's answer, not this test's (#1343: how much of the road the tank watches changed with
	// #1340 and changes again with #1326), so no metres are pinned. One design rule is checked, read from the scenario:
	// side 0's start zone (crossing.md 2: hidden by the road copses) shows no red. The zone's bounding box is tested, which
	// is the zone itself for the rectangles scenarios use and stricter for any other shape.
	const simcore::LoadedScenario* Scenario = Subsystem->GetScenario();
	if (!TestNotNull(TEXT("the crossing has a scenario"), Scenario))
	{
		return false;
	}
	FBox2f StartZone(ForceInit);
	for (const simcore::ScenarioSide& S : Scenario->sides)
	{
		if (S.player != Side)
		{
			continue;
		}
		for (const simcore::MapPoint& P : S.startZone)
		{
			StartZone += FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
		}
	}
	if (!TestTrue(TEXT("the scenario gives side 0 a start zone"), StartZone.bIsValid != 0))
	{
		return false;
	}
	bool bStartHidden = true;
	for (int32 I = 0; I < Now.Num(); ++I)
	{
		bStartHidden &= !Seen[I] || !StartZone.IsInsideOrOn(Now[I]);
	}
	TestTrue(TEXT("nothing red in side 0's start zone"), bStartHidden);
	// A slower pace is harder to see (combat_rules.json move_paces posture_mult 0.6 / 1.0 / 1.2): red careful => normal
	// => fast, point by point.
	const TArray<bool> Careful = SeenAt(World, Side, V, Now, ContentionHud::EPace::Careful);
	const TArray<bool> Fast = SeenAt(World, Side, V, Now, ContentionHud::EPace::Fast);
	bool bOrdered = true;
	for (int32 I = 0; I < Now.Num(); ++I)
	{
		bOrdered &= (!Careful[I] || Seen[I]) && (!Seen[I] || Fast[I]);
	}
	TestTrue(TEXT("careful red within normal red within fast red"), bOrdered);
	AddInfo(FString::Printf(TEXT("seen metres careful %.0f, normal %.0f, fast %.0f"), SeenMetres(Now, Careful),
		SeenMetres(Now, Seen), SeenMetres(Now, Fast)));

	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionApproachCueLostTest, "Contention.ApproachCue.Lost",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The dash of run_crossing_shots.ps1 -Set dash (every squad of both sides ordered to the village on the first tick, as
// simcli --advance-to 510,500): the Bulwark drives the lane alone and the tank stops it. A stopped vehicle has no cue.
bool FContentionApproachCueLostTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 crossing starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("crossing"))))
	{
		return false;
	}
	const simcore::World& World = *Subsystem->GetSim();
	Subsystem->Tick(static_cast<float>(simcore::kTickSeconds));
	constexpr uint32 Bulwark = 3;
	const FVector2f Village(510.f, 500.f);
	if (!TestTrue(TEXT("five squads"), World.squads().size() == 5))
	{
		return false;
	}
	const uint32 V = World.squads()[Bulwark].members[0];
	TestFalse(TEXT("a route before the dash"), CueRoute(World, Bulwark, Village).IsEmpty());
	for (uint32 Q = 0; Q < World.squads().size(); ++Q)
	{
		simcore::Command Go;
		Go.player = World.squads()[Q].owner;
		Go.type = simcore::CommandType::Move;
		Go.squad = Q;
		Go.target = {Village.X, Village.Y};
		Subsystem->SubmitOrder(Go, 1);
	}
	const auto Lost = [&World] { return World.crossingVehicleState(0) == simcore::World::CrossingVehicle::Lost; };
	for (int32 Frame = 0; Frame < 240 && !Lost() && !Subsystem->IsMatchOver(); ++Frame)
	{
		Subsystem->Tick(0.5f); // ten sim steps each
	}
	if (TestTrue(TEXT("the tank stops the Bulwark"), Lost()))
	{
		AddInfo(FString::Printf(TEXT("Bulwark lost on tick %u, %s"), World.tick(), World.soldierAlive(V) ? TEXT("immobilised") : TEXT("destroyed")));
		// Destroyed: no living vehicle, no cue (the dead-leader case, review lesson 82). Immobilised: its Move is dropped
		// (vehicles.md 8.5), so previewRoute() is empty.
		TestEqual(TEXT("a destroyed vehicle has no cue vehicle"), CueVehicle(World, Bulwark) == INDEX_NONE, !World.soldierAlive(V));
		TestTrue(TEXT("and either way no route"), CueRoute(World, Bulwark, Village).IsEmpty());
	}
	return true;
}

#endif
