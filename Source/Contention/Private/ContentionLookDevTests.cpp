#include "ContentionSimSubsystem.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.LookDev;Quit" -unattended
// -nullrhi -nosplash -log

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLookDevBattleTest, "Contention.LookDev.EmptyBattle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The look-dev level's battle (#461): data tables and a running sim for the views, with no map and nobody in it.
bool FContentionLookDevBattleTest::RunTest(const FString&)
{
	UContentionSimSubsystem* Subsystem = NewObject<UContentionSimSubsystem>();
	TestFalse(TEXT("nothing running at first"), Subsystem->IsRunning());
	if (!TestTrue(TEXT("lookdev starts"),
			Subsystem->StartBattle(UContentionSimSubsystem::LookDevMap, UContentionSimSubsystem::DefaultScenario)))
	{
		return false;
	}
	TestTrue(TEXT("running"), Subsystem->IsRunning());
	TestNotNull(TEXT("data tables for the look-dev lineup"), Subsystem->GetData());
	TestNull(TEXT("no map"), Subsystem->GetMap());
	TestNull(TEXT("no grid"), Subsystem->GetGrid());
	TestNull(TEXT("no scenario"), Subsystem->GetScenario());
	TestEqual(TEXT("no soldiers"), static_cast<int32>(Subsystem->GetSim()->soldierCount()), 0);
	TestFalse(TEXT("never over: no victory block"), Subsystem->IsMatchOver());
	// Nobody arrives either: no spawn was queued (the plain demo's forces appear on its first ticks).
	for (int32 Frame = 0; Frame < 10; ++Frame)
	{
		Subsystem->Tick(0.1f); // two sim ticks each
	}
	TestTrue(TEXT("the sim stepped"), Subsystem->GetSim()->tick() > 0);
	TestEqual(TEXT("still no soldiers"), static_cast<int32>(Subsystem->GetSim()->soldierCount()), 0);
	return true;
}

#endif
