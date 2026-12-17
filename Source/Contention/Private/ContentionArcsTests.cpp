#include "ContentionArcs.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Arcs;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionArcs;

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
	TestEqual(TEXT("re-lay words"), RelayText(15.f), FString(TEXT("RE-LAY 15 s")));
	TestEqual(TEXT("face words"), FaceSetUpText(3.f), FString(TEXT("SET UP 3 s")));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
