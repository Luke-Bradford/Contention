#include "ContentionOverlay.h"
#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Overlay;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionOverlay;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayTokensTest, "Contention.Overlay.Tokens",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayTokensTest::RunTest(const FString&)
{
	FString Error;
	auto Apply = [&](TArray<FString> Tokens, uint32 Current) { return ApplyTokens(Tokens, Current, Error); };
	TestEqual(TEXT("a bare name toggles on"), Apply({TEXT("los")}, None).Get(0), static_cast<uint32>(Los));
	TestEqual(TEXT("a bare name toggles off"), Apply({TEXT("los")}, Los | Grid).Get(0), static_cast<uint32>(Grid));
	TestEqual(TEXT("+ turns on and stays on"), Apply({TEXT("+grid")}, Grid).Get(0), static_cast<uint32>(Grid));
	TestEqual(TEXT("- turns off and stays off"), Apply({TEXT("-grid")}, Los).Get(0), static_cast<uint32>(Los));
	TestEqual(TEXT("case-insensitive"), Apply({TEXT("SimTime")}, None).Get(0), static_cast<uint32>(SimTime));
	TestEqual(TEXT("all"), Apply({TEXT("all")}, None).Get(0), static_cast<uint32>(All));
	TestEqual(TEXT("in order: all then -los"), Apply({TEXT("all"), TEXT("-los")}, None).Get(0),
		static_cast<uint32>(All & ~Los));
	TestEqual(TEXT("none"), Apply({TEXT("none")}, All).Get(99), static_cast<uint32>(None));
	TestEqual(TEXT("blank tokens ignored"), Apply({TEXT(" "), TEXT("")}, Squads).Get(0), static_cast<uint32>(Squads));
	TestEqual(TEXT("bits outside All are dropped"), Apply({}, 0xFFFF0000u | Los).Get(0), static_cast<uint32>(Los));

	Error.Reset();
	TestFalse(TEXT("unknown name rejected"), Apply({TEXT("los"), TEXT("paths")}, None).IsSet());
	TestTrue(TEXT("error names the token"), Error.Contains(TEXT("paths")));
	TestFalse(TEXT("a lone sign is not a name"), Apply({TEXT("+")}, None).IsSet());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayStartupTest, "Contention.Overlay.StartupTokens",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayStartupTest::RunTest(const FString&)
{
	FString Error;
	auto Start = [&](const TCHAR* Value, uint32 Current) {
		return ApplyTokens(StartupTokens(Value), Current, Error);
	};
	TestEqual(TEXT("names turn on"), Start(TEXT("squads, los"), None).Get(99), static_cast<uint32>(Squads | Los));
	TestEqual(TEXT("names never toggle off"), Start(TEXT("los"), Los).Get(99), static_cast<uint32>(Los));
	TestEqual(TEXT("all"), Start(TEXT("all"), None).Get(99), static_cast<uint32>(All));
	TestEqual(TEXT("ALL, any case"), Start(TEXT("ALL"), None).Get(99), static_cast<uint32>(All));
	TestEqual(TEXT("none"), Start(TEXT("none"), All).Get(99), static_cast<uint32>(None));
	TestEqual(TEXT("all then -grid"), Start(TEXT("all,-grid"), None).Get(99), static_cast<uint32>(All & ~Grid));
	TestEqual(TEXT("empty entries skipped"), Start(TEXT(",los,,"), None).Get(99), static_cast<uint32>(Los));
	TestFalse(TEXT("unknown name rejected"), Start(TEXT("paths"), None).IsSet());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayDescribeTest, "Contention.Overlay.Describe",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayDescribeTest::RunTest(const FString&)
{
	TestEqual(TEXT("none"), Describe(None), FString(TEXT("none")));
	TestEqual(TEXT("display order"), Describe(SimTime | Squads | Los), FString(TEXT("squads los simtime")));
	TestEqual(TEXT("all"), Describe(All), FString(TEXT("squads spotting los grid simtime shots buildings smoke ai dust")));
	uint32 Every = 0;
	for (const FOverlayInfo& Info : GetOverlays())
	{
		TestTrue(TEXT("one bit per overlay"), Info.Bit != 0 && (Info.Bit & (Info.Bit - 1)) == 0);
		TestEqual(TEXT("no two overlays share a bit"), Every & Info.Bit, 0u);
		Every |= Info.Bit;
	}
	TestEqual(TEXT("All is every overlay"), Every, static_cast<uint32>(All));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayLabelTest, "Contention.Overlay.SquadLabel",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayLabelTest::RunTest(const FString&)
{
	FSquadSummary S;
	S.Index = 3;
	S.Owner = 0;
	S.Formation = simcore::Formation::Wedge;
	S.bMoving = true;
	S.Alive = 5;
	S.Total = 6;
	TestEqual(TEXT("quiet squad"), SquadLabel(S), FString(TEXT("Q3 P0 wedge move 5/6")));
	S.bMoving = false;
	S.Firing = 2;
	S.Spotted = 3;
	TestEqual(TEXT("in a fight"), SquadLabel(S), FString(TEXT("Q3 P0 wedge hold 5/6 fire 2 seen 3")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayColourTest, "Contention.Overlay.Colours",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayColourTest::RunTest(const FString&)
{
	const FLinearColor Clear = LosColour(0.f);
	const FLinearColor Thick = LosColour(0.9f);
	const FLinearColor Blocked = LosColour(1.f);
	TestTrue(TEXT("clear is green"), Clear.G > Clear.R);
	TestTrue(TEXT("blocked is red"), Blocked.R > Blocked.G);
	TestTrue(TEXT("thick but clear is not red"), Thick.G > 0.5f);
	TestEqual(TEXT("NaN counts as blocked"), LosColour(std::numeric_limits<float>::quiet_NaN()), Blocked);
	TestEqual(TEXT("over 1 counts as blocked"), LosColour(7.f), Blocked);
	TestEqual(TEXT("no feature, nothing drawn"), FeatureColour(simcore::Feature::None).A, 0.f);
	for (uint8 T = 0; T < simcore::kTerrainClassCount; ++T)
	{
		const FLinearColor C = TerrainColour(static_cast<simcore::TerrainClass>(T));
		TestTrue(TEXT("terrain fill is translucent"), C.A > 0.f && C.A < 1.f);
		TestFalse(TEXT("every terrain class has its own colour (not the unknown magenta)"),
			C.R == 1.f && C.G == 0.f && C.B == 1.f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOverlayTimingTest, "Contention.Overlay.StepTiming",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOverlayTimingTest::RunTest(const FString&)
{
	FStepTiming T(3);
	TestEqual(TEXT("empty: last"), T.Last(), 0.0);
	TestEqual(TEXT("empty: average"), T.Average(), 0.0);
	T.Add(1.0);
	T.Add(4.0);
	TestEqual(TEXT("filling: last"), T.Last(), 4.0);
	TestEqual(TEXT("filling: average"), T.Average(), 2.5);
	T.Add(1.0);
	T.Add(7.0); // drops the first 1.0
	TestEqual(TEXT("window holds 3"), T.Num(), 3);
	TestEqual(TEXT("wrapped: last"), T.Last(), 7.0);
	TestEqual(TEXT("wrapped: average"), T.Average(), 4.0);
	TestEqual(TEXT("wrapped: max"), T.Max(), 7.0);
	T.Add(2.0);
	T.Add(2.0); // drops 4.0 and 1.0
	TestEqual(TEXT("old max drops out"), T.Max(), 7.0);
	T.Add(2.0); // drops 7.0
	TestEqual(TEXT("old max gone"), T.Max(), 2.0);
	T.Reset();
	TestEqual(TEXT("reset"), T.Num(), 0);
	return true;
}

#endif
