#include "ContentionSimSubsystem.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/grid.h" // Feature
#include "simcore/map.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.WorldConfig;Quit" -unattended
// -nullrhi -nosplash -log

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWorldConfigMatchesMapTest, "Contention.WorldConfig.MapCounts",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #651: the subsystem builds simcore::World with the same map inputs as simcli (simcore/tools/simcli/main.cpp:
// `.buildings`, `.props`, `.trees` from the LoadedMap). A field left out gives a world with none of that kind, so
// nothing of it takes damage (#624 buildings, #641 trees, #651 props); this fails there instead of in a playtest.
// `.sides` is the one WorldConfig field the game leaves out (#234).
bool FContentionWorldConfigMatchesMapTest::RunTest(const FString&)
{
	// Strong: nothing else holds this outer-less object, so a GC mid-test could take it.
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 starts"),
			Subsystem->StartBattle(UContentionSimSubsystem::DefaultMap, TEXT("slice"))))
	{
		return false;
	}
	const simcore::LoadedMap* Map = Subsystem->GetMap();
	const simcore::World* Sim = Subsystem->GetSim();
	if (!TestNotNull(TEXT("map"), Map) || !TestNotNull(TEXT("sim"), Sim))
	{
		return false;
	}
	// Fences are lines, not World props (world.h WorldConfig::props): only the polygon props count.
	uint32 PolygonProps = 0;
	for (const simcore::MapProp& Prop : Map->props)
	{
		PolygonProps += Prop.type != simcore::Feature::Fence ? 1 : 0;
	}
	// The map has some of each, so a count of 0 on both sides cannot pass for "matches".
	TestTrue(TEXT("map 01 has buildings"), !Map->buildings.empty());
	TestTrue(TEXT("map 01 has polygon props"), PolygonProps > 0);
	TestTrue(TEXT("map 01 has lone trees"), !Map->trees.empty());
	TestEqual(TEXT("buildingCount"), Sim->buildingCount(), static_cast<uint32>(Map->buildings.size()));
	TestEqual(TEXT("propCount"), Sim->propCount(), PolygonProps);
	TestEqual(TEXT("treeCount"), Sim->treeCount(), static_cast<uint32>(Map->trees.size()));
	return true;
}

#endif
