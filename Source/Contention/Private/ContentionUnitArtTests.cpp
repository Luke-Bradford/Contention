#include "ContentionUnitArt.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Units;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionUnitArt;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtPathsTest, "Contention.Units.Paths",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtPathsTest::RunTest(const FString&)
{
	TestEqual(TEXT("ids keep lower-case letters, digits and _"), AssetId(TEXT("ADC_mbt-2/..")), FString(TEXT("adc_mbt2")));
	TestEqual(TEXT("soldier mesh"), SoldierMeshPath(TEXT("edp"), 1),
		FString(TEXT("/Game/Units/Soldiers/SK_Soldier_edp_1.SK_Soldier_edp_1")));
	TestEqual(TEXT("soldier anim"), SoldierAnimPath(TEXT("adc"), 0, IdleAnim),
		FString(TEXT("/Game/Units/Soldiers/Anims_adc_0/A_Idle.A_Idle")));
	TestEqual(TEXT("rifle"), RiflePath(TEXT("adc")), FString(TEXT("/Game/Units/Weapons/SM_Rifle_adc.SM_Rifle_adc")));
	TestEqual(TEXT("hull"), VehiclePartPath(TEXT("edp_mbt"), TEXT("Hull")),
		FString(TEXT("/Game/Units/Vehicles/SM_edp_mbt_Hull.SM_edp_mbt_Hull")));
	TestTrue(TEXT("no usable id, no path"), SoldierMeshPath(TEXT("../"), 0).IsEmpty());
	TestTrue(TEXT("negative variant, no path"), SoldierMeshPath(TEXT("adc"), -1).IsEmpty());
	TestTrue(TEXT("anim names are plain words"), SoldierAnimPath(TEXT("adc"), 0, TEXT("../x")).IsEmpty());
	TestTrue(TEXT("empty unit id"), VehiclePartPath(TEXT(""), TEXT("Hull")).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtTurretTest, "Contention.Units.Turret",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtTurretTest::RunTest(const FString&)
{
	TestEqual(TEXT("turns toward the target, limited"), TurretYaw(0.f, 0.f, 90.f, 10.f), 10.f);
	TestEqual(TEXT("reaches the target"), TurretYaw(85.f, 0.f, 90.f, 10.f), 90.f);
	TestEqual(TEXT("no target: back over the front"), TurretYaw(30.f, 0.f, {}, 10.f), 20.f);
	TestEqual(TEXT("the short way round"), TurretYaw(170.f, 0.f, -170.f, 10.f), 180.f);
	TestEqual(TEXT("negative rate does not turn"), TurretYaw(5.f, 0.f, 90.f, -1.f), 5.f);
	return true;
}

#endif
