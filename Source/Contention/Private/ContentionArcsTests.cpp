#include "ContentionArcs.h"
#include "ContentionSimSubsystem.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/command.h"
#include "simcore/world.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Arcs;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionArcs;

namespace
{
bool SpawnUnit(UContentionSimSubsystem& Subsystem, const char* UnitId, simcore::PlayerId Player, float X, float Y, uint32& OutSquad)
{
	const simcore::DataTables& Data = *Subsystem.GetData();
	simcore::Command Cmd;
	Cmd.type = simcore::CommandType::SpawnSquad;
	Cmd.player = Player;
	Cmd.unitType = simcore::kNoUnitType;
	for (uint32 U = 0; U < Data.units.size(); ++U)
	{
		if (Data.units[U].id == UnitId)
		{
			Cmd.unitType = U;
			break;
		}
	}
	Cmd.target = {X, Y};
	const size_t Before = Subsystem.GetSim()->squads().size();
	if (Cmd.unitType == simcore::kNoUnitType || Subsystem.SubmitOrder(Cmd, 1) == 0)
	{
		return false;
	}
	Subsystem.Tick(0.1f); // the spawn runs on the next step
	// The sim appends a spawned squad (World::spawnSquad, push_back). Exactly one new squad, of this unit type, or the index
	// could name someone else's spawn.
	const simcore::World& World = *Subsystem.GetSim();
	OutSquad = static_cast<uint32>(Before);
	return World.squads().size() == Before + 1 && !World.squads()[Before].members.empty()
		&& World.soldierUnitType(World.squads()[Before].members[0]) == Cmd.unitType;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionArcsGeometryTest, "Contention.Arcs.Geometry",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionArcsGeometryTest::RunTest(const FString&)
{
	// A 90 degree fan facing east: edges at +-45 degrees, Steps + 1 points at the radius.
	const TArray<FVector2f> Fan = ArcPoints(FVector2f(10.f, 20.f), FVector2f(1.f, 0.f), 90.f, 40.f, 6);
	TestEqual(TEXT("Steps + 1 points"), Fan.Num(), 7);
	if (Fan.Num() == 7)
	{
		TestTrue(TEXT("first edge: 45 degrees to the south of east"),
			Fan[0].Equals(FVector2f(10.f + 40.f * 0.70710678f, 20.f - 40.f * 0.70710678f), 1e-3f));
		TestTrue(TEXT("middle point: straight along the bearing"), Fan[3].Equals(FVector2f(50.f, 20.f), 1e-3f));
		TestTrue(TEXT("last edge: 45 degrees to the north of east"),
			Fan[6].Equals(FVector2f(10.f + 40.f * 0.70710678f, 20.f + 40.f * 0.70710678f), 1e-3f));
	}
	TestEqual(TEXT("360 is no cone: nothing to draw"), ArcPoints(FVector2f::ZeroVector, FVector2f(0.f, 1.f), 360.f, 40.f, 6).Num(), 0);
	TestEqual(TEXT("no bearing: nothing"), ArcPoints(FVector2f::ZeroVector, FVector2f::ZeroVector, 90.f, 40.f, 6).Num(), 0);
	TestEqual(TEXT("no radius: nothing"), ArcPoints(FVector2f::ZeroVector, FVector2f(1.f, 0.f), 90.f, 0.f, 6).Num(), 0);

	// arcs.md 5.1: the edge counts as inside; the MG's 90 degrees (T-ARC-5: 40 in, 50 out of a 45 half width).
	const FVector2f North(0.f, 1.f);
	const auto At = [](float BearingDegFromNorth) {
		return FVector2f(FMath::Sin(FMath::DegreesToRadians(BearingDegFromNorth)), FMath::Cos(FMath::DegreesToRadians(BearingDegFromNorth))) * 300.f;
	};
	TestTrue(TEXT("40 degrees off the bearing is inside a 90 degree arc"), InArc(FVector2f::ZeroVector, At(40.f), North, 90.f));
	TestFalse(TEXT("50 degrees off is outside"), InArc(FVector2f::ZeroVector, At(50.f), North, 90.f));
	TestTrue(TEXT("exactly on the edge counts"), InArc(FVector2f::ZeroVector, At(45.f), North, 90.f));
	TestTrue(TEXT("360 sees everything"), InArc(FVector2f::ZeroVector, At(180.f), North, 360.f));

	// The mortar's laid sector is the same test with the half width doubled (arcs.md 6): +-15 degrees.
	TestTrue(TEXT("5.9 degrees from the lay: inside +-15"), InLaySector(FVector2f::ZeroVector, At(5.9f), North, 15.f));
	TestFalse(TEXT("22.6 degrees from the lay: outside +-15"), InLaySector(FVector2f::ZeroVector, At(22.6f), North, 15.f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionArcsGunYawTest, "Contention.Arcs.GunYaw",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionArcsGunYawTest::RunTest(const FString&)
{
	TestEqual(TEXT("halfway 10 to 30"), LerpBearingDeg(10.f, 30.f, 0.5f), 20.f);
	TestEqual(TEXT("the short way across 180: 170 to -170 is 20 degrees"), ShortestTurnDeg(170.f, -170.f), 20.f);
	TestEqual(TEXT("and back"), ShortestTurnDeg(-170.f, 170.f), -20.f);
	TestEqual(TEXT("alpha 0 is the old tick"), LerpBearingDeg(10.f, 30.f, 0.f), 10.f);
	TestEqual(TEXT("alpha 1 is the new tick"), LerpBearingDeg(10.f, 30.f, 1.f), 30.f);
	TestEqual(TEXT("alpha is clamped"), LerpBearingDeg(10.f, 30.f, 3.f), 30.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionArcsRingTest, "Contention.Arcs.Ring",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionArcsRingTest::RunTest(const FString&)
{
	using simcore::SetUpState;
	// MG team: setup_s 3 s = 60 ticks, teardown 2 s = 40 ticks (illustrative: the ring reads the data's numbers).
	TestEqual(TEXT("just halted: empty"), RingFill(SetUpState::SettingUp, 60, 3.f, 2.f).Get(-1.f), 0.f);
	TestEqual(TEXT("half set up"), RingFill(SetUpState::SettingUp, 30, 3.f, 2.f).Get(-1.f), 0.5f);
	TestEqual(TEXT("ready: full"), RingFill(SetUpState::Ready, 0, 3.f, 2.f).Get(-1.f), 1.f);
	TestEqual(TEXT("just started packing: full"), RingFill(SetUpState::Packing, 40, 3.f, 2.f).Get(-1.f), 1.f);
	TestEqual(TEXT("half packed"), RingFill(SetUpState::Packing, 20, 3.f, 2.f).Get(-1.f), 0.5f);
	TestFalse(TEXT("moving: no ring"), RingFill(SetUpState::Moving, 0, 3.f, 2.f).IsSet());
	TestFalse(TEXT("unlisted: no ring"), RingFill(SetUpState::None, 0, 3.f, 2.f).IsSet());
	TestEqual(TEXT("past the end clamps"), RingFill(SetUpState::SettingUp, -5, 3.f, 2.f).Get(-1.f), 1.f);

	TestEqual(TEXT("2 s left, 40 ticks"), StateLine(SetUpState::SettingUp, 40), FString(TEXT("SETTING UP 2 s")));
	TestEqual(TEXT("rounds up: 1 tick left is 1 s"), StateLine(SetUpState::SettingUp, 1), FString(TEXT("SETTING UP 1 s")));
	TestEqual(TEXT("packing"), StateLine(SetUpState::Packing, 10), FString(TEXT("PACKING")));
	TestEqual(TEXT("ready"), StateLine(SetUpState::Ready, 0), FString(TEXT("READY")));
	TestTrue(TEXT("moving says nothing"), StateLine(SetUpState::Moving, 0).IsEmpty());
	TestTrue(TEXT("unlisted says nothing"), StateLine(SetUpState::None, 0).IsEmpty());
	TestEqual(TEXT("log name: setting up"), FString(SetUpStateName(SetUpState::SettingUp)), FString(TEXT("setting up")));
	TestEqual(TEXT("log name: ready"), FString(SetUpStateName(SetUpState::Ready)), FString(TEXT("ready")));
	TestEqual(TEXT("log name: packing"), FString(SetUpStateName(SetUpState::Packing)), FString(TEXT("packing")));
	TestEqual(TEXT("log name: moving"), FString(SetUpStateName(SetUpState::Moving)), FString(TEXT("moving")));
	TestEqual(TEXT("log name: none"), FString(SetUpStateName(SetUpState::None)), FString(TEXT("none")));
	using ContentionUnitArt::ECrewSetUp;
	TestTrue(TEXT("clips: setting up"), CrewSetUpOf(SetUpState::SettingUp) == ECrewSetUp::SettingUp);
	TestTrue(TEXT("clips: ready"), CrewSetUpOf(SetUpState::Ready) == ECrewSetUp::Ready);
	TestTrue(TEXT("clips: packing"), CrewSetUpOf(SetUpState::Packing) == ECrewSetUp::Packing);
	TestTrue(TEXT("clips: moving is no set-up"), CrewSetUpOf(SetUpState::Moving) == ECrewSetUp::None);
	TestTrue(TEXT("clips: unlisted is no set-up"), CrewSetUpOf(SetUpState::None) == ECrewSetUp::None);
	TestEqual(TEXT("re-lay words"), RelayText(15.f), FString(TEXT("RE-LAY 15 s")));
	TestEqual(TEXT("face words"), FaceSetUpText(3.f), FString(TEXT("SET UP 3 s")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionArcsLayBandTest, "Contention.Arcs.LayBand",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionArcsLayBandTest::RunTest(const FString&)
{
	// The guided 120 mm band, 200 m to 8 km: MinM first, MaxM last, each ring at least 1.25 times the last but the final one,
	// at most 24 rings.
	const TArray<float> R = BandRadii(200.f, 8000.f, 1.25f, 24);
	TestTrue(TEXT("at least the two ends"), R.Num() >= 2);
	TestTrue(TEXT("no more than 24 rings"), R.Num() <= 25);
	if (R.Num() >= 2)
	{
		TestEqual(TEXT("starts at the min range"), R[0], 200.f);
		TestEqual(TEXT("ends at the max range"), R.Last(), 8000.f);
		for (int32 I = 1; I + 1 < R.Num(); ++I)
		{
			TestTrue(TEXT("grows by the ratio"), R[I] >= R[I - 1] * 1.25f - 1e-3f);
		}
		TestTrue(TEXT("strictly outward"), R.Last() > R[R.Num() - 2]);
	}
	// Few rings allowed: the ratio grows to fit and the last ring still lands on the max.
	const TArray<float> Few = BandRadii(200.f, 8000.f, 1.25f, 4);
	TestEqual(TEXT("4 rings: 5 radii"), Few.Num(), 5);
	if (Few.Num() == 5)
	{
		TestEqual(TEXT("4 rings end at the max range"), Few.Last(), 8000.f);
		TestTrue(TEXT("40x in 4 steps: about 2.51x each"), FMath::IsNearlyEqual(Few[1], 200.f * FMath::Pow(40.f, 0.25f), 0.1f));
	}
	const TArray<float> FromZero = BandRadii(0.f, 100.f, 1.25f, 24);
	TestTrue(TEXT("no min range starts at 1 m"), FromZero.Num() >= 2 && FromZero[0] == 1.f);
	TestEqual(TEXT("no width: nothing"), BandRadii(300.f, 300.f, 1.25f, 24).Num(), 0);
	TestEqual(TEXT("inside out: nothing"), BandRadii(300.f, 200.f, 1.25f, 24).Num(), 0);
	TestEqual(TEXT("ratio 1: nothing"), BandRadii(200.f, 8000.f, 1.f, 24).Num(), 0);
	TestEqual(TEXT("no rings: nothing"), BandRadii(200.f, 8000.f, 1.25f, 0).Num(), 0);
	TestEqual(TEXT("not finite: nothing"), BandRadii(200.f, std::numeric_limits<float>::infinity(), 1.25f, 24).Num(), 0);

	// RE-LAY shows only for a click the tubes would take (in range) that some tube would re-lay for.
	TestTrue(TEXT("in range, outside the lay: RE-LAY"), ShowsRelay(true, TOptional<float>(15.f)));
	TestFalse(TEXT("out of range: the red cursor says it, not RE-LAY"), ShowsRelay(false, TOptional<float>(15.f)));
	TestFalse(TEXT("inside the lay: no RE-LAY"), ShowsRelay(true, TOptional<float>()));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionArcsReaimNewsTest, "Contention.Arcs.ReaimNews",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// H-5 needs the sim's ArcReaim to reach the HUD: the subsystem must put it on the match-event queue the HUD reads (it did
// not in #1012, so the icon never flashed). Staged as tools/unreal/run_arc_closing_shots.ps1 -Part cover stages it (map 01,
// scenario hold_wall): an MG team set up facing north (its spawn heading) south of hedge_e_1w, an enemy rifle squad 200 m
// to its east that shoots it, nothing in its arc.
bool FContentionArcsReaimNewsTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 hold_wall starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("hold_wall"))))
	{
		return false;
	}
	Subsystem->Tick(0.25f); // the scenario's forces are spawn commands: they land on the first steps
	uint32 Team = 0;
	uint32 Rifles = 0;
	if (!TestTrue(TEXT("the MG team spawns"), SpawnUnit(*Subsystem, "adc_mg_team", 0, 745.f, 462.f, Team)))
	{
		return false;
	}
	for (int32 I = 0; I < 20; ++I) // 5 s: past its 3 s set-up
	{
		Subsystem->Tick(0.25f);
	}
	Subsystem->ConsumeMatchEvents();
	if (!TestTrue(TEXT("the rifle squad spawns"), SpawnUnit(*Subsystem, "edp_rifle_squad", 1, 945.f, 450.f, Rifles)))
	{
		return false;
	}
	bool bNews = false;
	for (int32 I = 0; I < 120 && !bNews; ++I) // up to 30 s
	{
		Subsystem->Tick(0.25f);
		for (const simcore::CombatEvent& E : Subsystem->ConsumeMatchEvents())
		{
			bNews = bNews || (E.type == simcore::CombatEventType::ArcReaim && E.squad == Team);
		}
	}
	TestTrue(TEXT("the team's ArcReaim reached the HUD's queue"), bNews);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
