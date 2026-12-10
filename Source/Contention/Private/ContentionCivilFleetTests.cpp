#include "ContentionCivilFleet.h"
#include "ContentionProps.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Map.CivilFleet;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionCivilFleet;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCivilFleetStatesTest, "Contention.Map.CivilFleet.States",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCivilFleetStatesTest::RunTest(const FString&)
{
	// The sim's vehicle states (combat_rules.json -> destruction.classes.vehicle.states) and the look each one wears.
	TestEqual(TEXT("parked"), FleetState(TEXT("parked")), FString(TEXT("parked")));
	TestEqual(TEXT("shot up"), FleetState(TEXT("shot_up")), FString(TEXT("shot_up")));
	TestEqual(TEXT("burning is the burnt body"), FleetState(TEXT("burning")), FString(TEXT("burnt")));
	TestEqual(TEXT("husk"), FleetState(TEXT("husk")), FString(TEXT("husk")));
	TestEqual(TEXT("flipped"), FleetState(TEXT("flipped")), FString(TEXT("flipped")));
	TestEqual(TEXT("crushed"), FleetState(TEXT("crushed")), FString(TEXT("crushed")));
	TestTrue(TEXT("an unknown id has no look"), FleetState(TEXT("standing")).IsEmpty());
	TestTrue(TEXT("a shed state is not a car's"), FleetState(TEXT("holed")).IsEmpty());

	TestEqual(TEXT("flipped falls back as destruction.md 13"), StateFallbacks(TEXT("flipped")),
		TArray<FString>({TEXT("flipped"), TEXT("husk"), TEXT("shot_up"), TEXT("parked")}));
	TestEqual(TEXT("crushed"), StateFallbacks(TEXT("crushed")),
		TArray<FString>({TEXT("crushed"), TEXT("husk"), TEXT("shot_up"), TEXT("parked")}));
	TestEqual(TEXT("burnt"), StateFallbacks(TEXT("burnt")), TArray<FString>({TEXT("burnt"), TEXT("shot_up"), TEXT("parked")}));
	TestEqual(TEXT("parked has none"), StateFallbacks(TEXT("parked")), TArray<FString>({TEXT("parked")}));

	TestEqual(TEXT("asset id"), AssetId(TEXT("saloon"), TEXT("shot_up")), FString(TEXT("saloon_shot_up")));
	TestTrue(TEXT("a path in an id is refused"), AssetId(TEXT("../x"), TEXT("parked")).IsEmpty());
	TestTrue(TEXT("an empty state is refused"), AssetId(TEXT("saloon"), TEXT("")).IsEmpty());
	TestEqual(TEXT("mesh path is where import_street_assets.py puts it"), MeshPath(TEXT("city_bus_flipped")),
		FString(TEXT("/Game/Environment/Street/Assets/city_bus_flipped/city_bus_flipped/StaticMeshes/SM_city_bus_flipped.SM_city_bus_flipped")));
	TestTrue(TEXT("mesh path refuses a capital"), MeshPath(TEXT("Saloon_parked")).IsEmpty());

	TestTrue(TEXT("the parked car prop"), IsCarAsset(TEXT("car_parked")));
	TestTrue(TEXT("the burnt car prop"), IsCarAsset(TEXT("car_burnt")));
	TestFalse(TEXT("a tractor keeps its own mesh"), IsCarAsset(TEXT("tractor")));
	TestFalse(TEXT("so does a trailer"), IsCarAsset(TEXT("trailer")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCivilFleetBodyTest, "Contention.Map.CivilFleet.Body",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCivilFleetBodyTest::RunTest(const FString&)
{
	const TConstArrayView<FBody> Bodies = ContentionCivilFleet::Bodies();
	TestEqual(TEXT("nine bodies"), Bodies.Num(), 9);
	TestEqual(TEXT("the fit above is the props' own overhang twice"), BodyFitAboveM, 2.f * ContentionProps::OverhangM);
	// A 4 m car footprint (the map's farm_car is 2 x 4 m): only bodies up to 4.6 m, none squeezed, none lost in it.
	TSet<FString> Seen;
	for (uint32 Hash = 0; Hash < 64; ++Hash)
	{
		const int32 Pick = PickBody(Hash, 4.f);
		TestTrue(TEXT("in range"), Pick >= 0 && Pick < Bodies.Num());
		TestTrue(TEXT("a small body for a small car"), Bodies[Pick].LengthM <= 4.6f);
		Seen.Add(Bodies[Pick].Id);
		TestEqual(TEXT("the same prop, the same body"), PickBody(Hash, 4.f), Pick);
	}
	TestEqual(TEXT("hatch, saloon and mpv all come up for a 4 m car"), Seen.Num(), 3);
	// A bus-sized footprint gets the bus, a lorry-sized one the lorry.
	TestEqual(TEXT("bus"), FString(Bodies[PickBody(7, 11.f)].Id), FString(TEXT("city_bus")));
	TestEqual(TEXT("lorry"), FString(Bodies[PickBody(7, 8.f)].Id), FString(TEXT("box_lorry")));
	// A footprint nothing fits (2 m, 30 m): the closest in length.
	TestEqual(TEXT("tiny"), FString(Bodies[PickBody(3, 2.f)].Id), FString(TEXT("hatch")));
	TestEqual(TEXT("huge"), FString(Bodies[PickBody(3, 30.f)].Id), FString(TEXT("city_bus")));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
