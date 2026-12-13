#include "ContentionMortar.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Mortar;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionMortar;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMortarStateTest, "Contention.Mortar.State",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMortarStateTest::RunTest(const FString&)
{
	FTeamInput In;
	In.SetUpSeconds = 15.f;
	In.bMoving = true;
	In.bMissionActive = true;
	TestTrue(TEXT("moving: carried, even with a mission"), TubeState(In) == ETubeState::Carried);
	In.bMoving = false;
	In.HaltedSeconds = 0.f;
	TestTrue(TEXT("halted for a mission: down at once (setting up)"), TubeState(In) == ETubeState::Deployed);
	In.bMissionActive = false;
	In.HaltedSeconds = 14.9f;
	TestTrue(TEXT("halted, no mission, shorter than set-up: carried"), TubeState(In) == ETubeState::Carried);
	In.HaltedSeconds = 15.f;
	TestTrue(TEXT("halted as long as set-up: dug in"), TubeState(In) == ETubeState::Deployed);
	In.bInside = true;
	TestTrue(TEXT("garrisoned or aboard: carried"), TubeState(In) == ETubeState::Carried);
	In.bInside = false;
	In.bMissionActive = true;
	In.bInside = true;
	TestTrue(TEXT("inside with a mission (refused by the sim anyway): carried"), TubeState(In) == ETubeState::Carried);
	// A gunner with no he rule: the battle view asks with an endless set-up, so halting alone never puts the tube down.
	FTeamInput NoRule;
	NoRule.SetUpSeconds = TNumericLimits<float>::Max();
	NoRule.HaltedSeconds = 1e6f;
	TestTrue(TEXT("no he rule, halted for ever: carried"), TubeState(NoRule) == ETubeState::Carried);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMortarElevationTest, "Contention.Mortar.Elevation",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMortarElevationTest::RunTest(const FString&)
{
	TestEqual(TEXT("point blank: steepest"), ElevationDeg(0.f, 5000.f), 85.f);
	TestEqual(TEXT("full range: 45"), ElevationDeg(5000.f, 5000.f), 45.f);
	TestEqual(TEXT("half range"), ElevationDeg(2500.f, 5000.f), 65.f);
	TestEqual(TEXT("beyond range clamps"), ElevationDeg(9000.f, 5000.f), 45.f);
	TestEqual(TEXT("no range: ready"), ElevationDeg(300.f, 0.f), ReadyElevationDeg);
	TestEqual(TEXT("not finite: ready"), ElevationDeg(NAN, 5000.f), ReadyElevationDeg);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMortarCrewTest, "Contention.Mortar.Crew",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMortarCrewTest::RunTest(const FString&)
{
	// Firing north (sim +y) from (100, 200): the gunner kneels left of the tube (west), the assistant right (east).
	const FVector2f Tube(100.f, 200.f);
	const FVector2f North(0.f, 1.f);
	const FVector2f Gunner = CrewSpotAt(0, Tube, North);
	const FVector2f Assistant = CrewSpotAt(1, Tube, North);
	TestTrue(TEXT("gunner west of the tube"), Gunner.X < Tube.X);
	TestTrue(TEXT("assistant east of the tube"), Assistant.X > Tube.X);
	TestTrue(TEXT("both a little ahead of the baseplate"), Gunner.Y > Tube.Y && Assistant.Y > Tube.Y);
	for (int32 Slot = 0; Slot < CrewSlots; ++Slot)
	{
		const float D = FVector2f::Distance(CrewSpotAt(Slot, Tube, North), Tube);
		TestTrue(TEXT("each within arm's reach of the tube"), D > 0.3f && D < 1.5f);
	}
	// Turning the line of fire turns the spots with it.
	const FVector2f East(1.f, 0.f);
	const FVector2f GunnerEast = CrewSpotAt(0, Tube, East);
	TestTrue(TEXT("firing east, the gunner is north of the tube (its left)"), GunnerEast.Y > Tube.Y);
	TestEqual(TEXT("same distance whatever the bearing"), FVector2f::Distance(GunnerEast, Tube), FVector2f::Distance(Gunner, Tube), 1e-4f);
	TestEqual(TEXT("the assistant faces the tube (left of the line of fire)"), CrewSpot(1).YawOffsetDeg, 90.f);
	TestTrue(TEXT("no third spot"), CrewSpot(2).Offset.IsZero());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMortarRecoilTest, "Contention.Mortar.Recoil",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMortarRecoilTest::RunTest(const FString&)
{
	TestEqual(TEXT("no launch: none"), Recoil(-1.f).TubeCm, 0.f);
	TestEqual(TEXT("at the launch: not yet"), Recoil(0.f).TubeCm, 0.f);
	TestEqual(TEXT("full kick"), Recoil(0.04f).TubeCm, RecoilTubeCm, 1e-3f);
	TestEqual(TEXT("baseplate driven in with it"), Recoil(0.04f).BaseCm, RecoilBaseCm, 1e-3f);
	TestTrue(TEXT("settling"), Recoil(0.2f).TubeCm > 0.f && Recoil(0.2f).TubeCm < RecoilTubeCm);
	TestTrue(TEXT("settles monotonically"), Recoil(0.3f).TubeCm < Recoil(0.2f).TubeCm);
	TestEqual(TEXT("over"), Recoil(RecoilSeconds).TubeCm, 0.f);
	TestEqual(TEXT("NaN: none"), Recoil(NAN).TubeCm, 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMortarSizeTest, "Contention.Mortar.Size",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMortarSizeTest::RunTest(const FString&)
{
	TestEqual(TEXT("81 mm tube"), TubeSize(TEXT("mortar_81")).LengthCm, 130.f);
	TestEqual(TEXT("120 mm tube"), TubeSize(TEXT("mortar_120")).LengthCm, 175.f);
	TestEqual(TEXT("guided 120 mm"), TubeSize(TEXT("mortar_120_guided")).DiameterCm, 14.f);
	TestTrue(TEXT("heavier tube, bigger plate"), TubeSize(TEXT("mortar_120")).BaseplateCm > TubeSize(TEXT("mortar_81")).BaseplateCm);
	return true;
}

#endif
