#include "ContentionBattleView.h"
#include "ContentionHudSettings.h"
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
	TestEqual(TEXT("side tint"), FString(SoldierSideTintPath),
		FString(TEXT("/Game/Units/Materials/M_SoldierSideTint.M_SoldierSideTint")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtSideTintTest, "Contention.Units.SideTint",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtSideTintTest::RunTest(const FString&)
{
	// The soldier side tint's settings (#380): each rejection, on a copy of the shipped HUD settings (NewObject copies
	// the class defaults, which hold the ini values) with one thing broken.
	struct FCase
	{
		const TCHAR* Name;
		TFunction<void(UContentionHudSettings&)> Break;
	};
	const FCase Cases[] = {
		{TEXT("near negative"), [](UContentionHudSettings& S) { S.SoldierTintNearMetres = -1.f; }},
		{TEXT("far at near"), [](UContentionHudSettings& S) { S.SoldierTintFarMetres = S.SoldierTintNearMetres; }},
		{TEXT("opacity above 1"), [](UContentionHudSettings& S) { S.SoldierTintOpacity = 1.1f; }},
		{TEXT("opacity negative"), [](UContentionHudSettings& S) { S.SoldierTintOpacity = -0.1f; }},
		{TEXT("rim above 1"), [](UContentionHudSettings& S) { S.SoldierTintRimOpacity = 1.1f; }},
		{TEXT("no glow"), [](UContentionHudSettings& S) { S.SoldierTintGlow = 0.f; }},
		{TEXT("not a number"), [](UContentionHudSettings& S) { S.SoldierTintFarMetres = NAN; }},
	};
	for (const FCase& Case : Cases)
	{
		UContentionHudSettings* S = NewObject<UContentionHudSettings>();
		if (!TestTrue(FString::Printf(TEXT("copy starts valid (%s)"), Case.Name), S->Validate().IsEmpty()))
		{
			return false;
		}
		Case.Break(*S);
		TestFalse(FString::Printf(TEXT("rejects: %s"), Case.Name), S->Validate().IsEmpty());
	}
	// The shipped tint is invisible close up and full by the reference (100 m) camera.
	const UContentionHudSettings* Shipped = GetDefault<UContentionHudSettings>();
	TestTrue(TEXT("none close up"), Shipped->SoldierTintNearMetres >= 20.f);
	TestTrue(TEXT("full by 100 m"), Shipped->SoldierTintFarMetres <= 100.f);
	// No sim yet (the class default has no subsystem): no tint, and nothing marked tried, so a later soldier retries.
	AContentionBattleView* NoSim = GetMutableDefault<AContentionBattleView>();
	TestNull(TEXT("no tint without a sim"), NoSim->SideTintFor(0));
	TestFalse(TEXT("retries once the sim runs"), NoSim->bSideTintTried);
	TestNull(TEXT("nothing built without a sim"), NoSim->SideTints[0]);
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
