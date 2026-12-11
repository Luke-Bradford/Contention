#include "ContentionIdCapture.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.SceneGate;Quit" -unattended -nullrhi -nosplash -log

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionIdColoursTest, "Contention.SceneGate.IdColours",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The id colours are a table shared with tools/art/match_report.py id_colour(): the same values are pinned in test_match_report.py.
bool FContentionIdColoursTest::RunTest(const FString&)
{
	TestEqual(TEXT("1"), ContentionIdCapture::IdColour(1), FColor(51, 0, 0, 255));
	TestEqual(TEXT("2"), ContentionIdCapture::IdColour(2), FColor(102, 0, 0, 255));
	TestEqual(TEXT("6"), ContentionIdCapture::IdColour(6), FColor(0, 51, 0, 255));
	TestEqual(TEXT("7"), ContentionIdCapture::IdColour(7), FColor(51, 51, 0, 255));
	TestEqual(TEXT("36"), ContentionIdCapture::IdColour(36), FColor(0, 0, 51, 255));
	TestEqual(TEXT("215"), ContentionIdCapture::IdColour(215), FColor(255, 255, 255, 255));
	TSet<uint32> Seen;
	for (int32 N = 1; N <= ContentionIdCapture::MaxObjects; ++N)
	{
		const FColor C = ContentionIdCapture::IdColour(N);
		TestTrue(TEXT("unique"), !Seen.Contains(C.DWColor()));
		TestTrue(TEXT("not background"), C.R || C.G || C.B);
		Seen.Add(C.DWColor());
	}
	return true;
}

#endif
