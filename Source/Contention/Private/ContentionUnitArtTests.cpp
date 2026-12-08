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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtGunTest, "Contention.Units.Gun",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtGunTest::RunTest(const FString&)
{
	TestEqual(TEXT("level target"), GunPitchToward(0.f, 100.f), 0.f);
	TestEqual(TEXT("steeply up: limited to the elevation"), GunPitchToward(10.f, 10.f), MaxGunPitch);
	TestEqual(TEXT("below: limited to the depression"), GunPitchToward(-50.f, 10.f), MinGunPitch);
	TestNearlyEqual(TEXT("a little up"), GunPitchToward(1.f, 100.f), 0.5729f, 0.001f);
	TestEqual(TEXT("no range"), GunPitchToward(5.f, 0.f), 0.f);
	TestEqual(TEXT("moves at most the step"), GunPitch(0.f, 10.f, 2.f), 2.f);
	TestEqual(TEXT("reaches it"), GunPitch(9.f, 10.f, 2.f), 10.f);
	TestEqual(TEXT("no target: back to level"), GunPitch(-3.f, {}, 2.f), -1.f);
	TestEqual(TEXT("target past the limit is clamped"), GunPitch(17.f, 40.f, 5.f), MaxGunPitch);
	TestEqual(TEXT("negative step does not move"), GunPitch(4.f, 10.f, -1.f), 4.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtWreckTest, "Contention.Units.Wreck",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtWreckTest::RunTest(const FString&)
{
	bool bVaries = false;
	for (uint32 Seed = 0; Seed < 64; ++Seed)
	{
		const FWreckPose P = WreckPose(Seed);
		const FWreckPose Again = WreckPose(Seed);
		TestEqual(TEXT("same seed, same pose"), P.Roll, Again.Roll);
		TestTrue(TEXT("tilt within limits"), P.Pitch >= -4.f && P.Pitch <= 7.f && FMath::Abs(P.Roll) <= 9.f);
		TestTrue(TEXT("turned within limits"), FMath::Abs(P.Yaw) <= 35.f);
		TestTrue(TEXT("lifted, not thrown"), P.LiftCm >= 4.f && P.LiftCm <= 22.f);
		TestTrue(TEXT("gun drooped"), P.GunPitch >= MinGunPitch && P.GunPitch <= -4.f);
		bVaries |= !FMath::IsNearlyEqual(P.Yaw, WreckPose(0).Yaw);
	}
	TestTrue(TEXT("wrecks differ"), bVaries);
	return true;
}

#endif
