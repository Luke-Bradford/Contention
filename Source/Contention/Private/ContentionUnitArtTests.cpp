#include "ContentionBattleView.h"
#include "Animation/AnimSequence.h"
#include "ContentionHudSettings.h"
#include "ContentionSoldierAnimInstance.h"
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
	TestEqual(TEXT("soldier anim"), SoldierAnimPath(TEXT("adc"), 0, SoldierAnimName(ESoldierAnim::Idle)),
		FString(TEXT("/Game/Units/Soldiers/Anims_adc_0/A_Idle.A_Idle")));
	TestEqual(TEXT("combat anim (#378)"), SoldierAnimPath(TEXT("edp"), 1, SoldierAnimName(ESoldierAnim::ProneFire)),
		FString(TEXT("/Game/Units/Soldiers/Anims_edp_1/A_ProneFire.A_ProneFire")));
	for (int32 A = 0; A < static_cast<int32>(ESoldierAnim::Count); ++A)
	{
		TestFalse(TEXT("every clip has a usable name"),
			SoldierAnimPath(TEXT("adc"), 0, SoldierAnimName(static_cast<ESoldierAnim>(A))).IsEmpty());
	}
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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtRoleTest, "Contention.Units.Role",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtRoleTest::RunTest(const FString&)
{
	// Which of a faction's four models a man wears (#650): variant n of SK_Soldier_<f>_<n> is role n.
	TestEqual(TEXT("rifleman"), ChooseSoldierRole(false, false, false), ESoldierRole::Rifleman);
	TestEqual(TEXT("machine gunner"), ChooseSoldierRole(false, true, false), ESoldierRole::Gunner);
	TestEqual(TEXT("launcher carrier"), ChooseSoldierRole(false, false, true), ESoldierRole::AntiArmour);
	TestEqual(TEXT("leader"), ChooseSoldierRole(true, false, false), ESoldierRole::Leader);
	TestEqual(TEXT("the leader stays the leader with a machine gun"), ChooseSoldierRole(true, true, false), ESoldierRole::Leader);
	TestEqual(TEXT("a launcher beats a machine gun"), ChooseSoldierRole(false, true, true), ESoldierRole::AntiArmour);
	TestEqual(TEXT("variants are the roles in order"), static_cast<int32>(ESoldierRole::Leader), 2);
	TestEqual(TEXT("four roles, four variants"), static_cast<int32>(ESoldierRole::Count), MaxSoldierVariants);
	TestTrue(TEXT("the gunner holds the LMG"), SoldierHoldsLmg(ESoldierRole::Gunner));
	TestFalse(TEXT("the rifleman holds the rifle"), SoldierHoldsLmg(ESoldierRole::Rifleman));
	TestFalse(TEXT("the leader holds the rifle"), SoldierHoldsLmg(ESoldierRole::Leader));
	TestFalse(TEXT("the launcher carrier holds the rifle"), SoldierHoldsLmg(ESoldierRole::AntiArmour));
	TestEqual(TEXT("lmg"), LmgPath(TEXT("edp")), FString(TEXT("/Game/Units/Weapons/SM_Lmg_edp.SM_Lmg_edp")));
	TestTrue(TEXT("no usable id, no LMG path"), LmgPath(TEXT("../")).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtVehicleLookTest, "Contention.Units.VehicleLook",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtVehicleLookTest::RunTest(const FString&)
{
	// Which model a vehicle wears (#628): dead beats immobilised beats sound, and the names are the assets
	// tools/unreal/vehicle_states.py asset_name makes.
	TestEqual(TEXT("sound"), VehicleLook(false, false), EVehicleLook::Sound);
	TestEqual(TEXT("immobilised"), VehicleLook(false, true), EVehicleLook::Immobilised);
	TestEqual(TEXT("dead"), VehicleLook(true, false), EVehicleLook::Wreck);
	TestEqual(TEXT("dead and immobilised is a wreck"), VehicleLook(true, true), EVehicleLook::Wreck);
	TestEqual(TEXT("sound hull"), FString(VehicleLookPart(EVehicleLook::Sound, false)), FString(TEXT("Hull")));
	TestEqual(TEXT("sound turret"), FString(VehicleLookPart(EVehicleLook::Sound, true)), FString(TEXT("Turret")));
	TestEqual(TEXT("immobilised hull"), FString(VehicleLookPart(EVehicleLook::Immobilised, false)), FString(TEXT("Hull_Damaged")));
	TestEqual(TEXT("immobilised turret"), FString(VehicleLookPart(EVehicleLook::Immobilised, true)), FString(TEXT("Turret_Damaged")));
	TestEqual(TEXT("wreck hull"), FString(VehicleLookPart(EVehicleLook::Wreck, false)), FString(TEXT("Hull_Wreck")));
	TestNull(TEXT("a wreck has no turret of its own"), VehicleLookPart(EVehicleLook::Wreck, true));
	TestEqual(TEXT("path of an immobilised hull"), VehiclePartPath(TEXT("adc_mbt"), VehicleLookPart(EVehicleLook::Immobilised, false)),
		FString(TEXT("/Game/Units/Vehicles/SM_adc_mbt_Hull_Damaged.SM_adc_mbt_Hull_Damaged")));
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
		{TEXT("top above 1"), [](UContentionHudSettings& S) { S.SoldierTintTopOpacity = 1.1f; }},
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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtSoldierAnimTest, "Contention.Units.SoldierAnim",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtSoldierAnimTest::RunTest(const FString&)
{
	// #378: the clip from sim state.
	auto Choose = [](float Speed, bool bPinned, float Still, bool bFiring, bool bHit) {
		FSoldierAnimInput In;
		In.SpeedMps = Speed;
		In.bPinned = bPinned;
		In.StillSeconds = Still;
		In.bFiring = bFiring;
		In.bHit = bHit;
		return ChooseSoldierAnim(In);
	};
	TestTrue(TEXT("walking"), Choose(1.4f, false, 0.f, false, false) == ESoldierAnim::Walk);
	TestTrue(TEXT("normal walk speed walks (#824)"), Choose(2.2f, false, 0.f, false, false) == ESoldierAnim::Walk);
	TestTrue(TEXT("a follower catching up still walks (#824)"), Choose(2.75f, false, 0.f, false, false) == ESoldierAnim::Walk);
	TestTrue(TEXT("fast pace speed runs (#824)"), Choose(3.3f, false, 0.f, false, false) == ESoldierAnim::Run);
	TestTrue(TEXT("a moving man keeps walking while he fires"), Choose(1.4f, false, 0.f, true, false) == ESoldierAnim::Walk);
	TestTrue(TEXT("interpolation noise is still"), Choose(0.1f, false, 5.f, false, false) == ESoldierAnim::Kneel);
	TestTrue(TEXT("just stopped: stands"), Choose(0.f, false, 0.2f, false, false) == ESoldierAnim::Idle);
	TestTrue(TEXT("just stopped, firing"), Choose(0.f, false, 0.2f, true, false) == ESoldierAnim::Fire);
	TestTrue(TEXT("halted: kneels"), Choose(0.f, false, KneelAfterSeconds, false, false) == ESoldierAnim::Kneel);
	TestTrue(TEXT("halted, firing"), Choose(0.f, false, 3.f, true, false) == ESoldierAnim::KneelFire);
	TestTrue(TEXT("halted, hit beats firing"), Choose(0.f, false, 3.f, true, true) == ESoldierAnim::KneelHit);
	TestTrue(TEXT("standing, hit"), Choose(0.f, false, 0.f, false, true) == ESoldierAnim::Hit);
	TestTrue(TEXT("pinned: prone"), Choose(0.f, true, 0.f, false, false) == ESoldierAnim::Prone);
	TestTrue(TEXT("pinned, firing"), Choose(0.f, true, 3.f, true, false) == ESoldierAnim::ProneFire);
	TestTrue(TEXT("pinned, hit"), Choose(0.f, true, 3.f, true, true) == ESoldierAnim::ProneHit);
	TestTrue(TEXT("pinned and moving: crawls"), Choose(0.4f, true, 0.f, true, true) == ESoldierAnim::Crawl);

	// Drills (drills.md 10 animation cues, #840).
	auto Drill = [](ESoldierAnim Was, float Speed, auto Set) {
		FSoldierAnimInput In;
		In.Was = Was;
		In.SpeedMps = Speed;
		In.StillSeconds = 5.f;
		Set(In);
		return ChooseSoldierAnim(In);
	};
	const auto Reacting = [](FSoldierAnimInput& In) { In.bReacting = true; };
	TestTrue(TEXT("contact: a standing man dives"), Drill(ESoldierAnim::Walk, 0.f, Reacting) == ESoldierAnim::Dive);
	TestTrue(TEXT("contact: then lies"), Drill(ESoldierAnim::Kneel, 0.f, Reacting) == ESoldierAnim::Prone);
	TestTrue(TEXT("contact: and fires from the ground"), Drill(ESoldierAnim::Prone, 0.f, [](FSoldierAnimInput& In) {
		In.bReacting = true;
		In.bFiring = true;
	}) == ESoldierAnim::ProneFire);
	TestTrue(TEXT("contact: a man sent to cover runs"), Drill(ESoldierAnim::Walk, 2.f, [](FSoldierAnimInput& In) {
		In.bReacting = true;
		In.bWalkingToCover = true;
	}) == ESoldierAnim::Run);
	TestTrue(TEXT("contact: and drops on arrival"), Drill(ESoldierAnim::Run, 0.f, Reacting) == ESoldierAnim::Dive);
	TestTrue(TEXT("the dive plays out"), Drill(ESoldierAnim::Dive, 0.f, [](FSoldierAnimInput&) {}) == ESoldierAnim::Dive);
	const auto Wounded = [](FSoldierAnimInput& In) { In.bWounded = true; };
	TestTrue(TEXT("wounded on his feet: goes down"), Drill(ESoldierAnim::Walk, 0.f, Wounded) == ESoldierAnim::Dive);
	TestTrue(TEXT("wounded: lies (no ragdoll)"), Drill(ESoldierAnim::Dive, 0.f, [](FSoldierAnimInput& In) {
		In.bWounded = true;
		In.bWasDone = true;
	}) == ESoldierAnim::Prone);
	TestTrue(TEXT("wounded and moving at crawl_mps (0.3 m/s): crawls"), Drill(ESoldierAnim::Prone, 0.3f, Wounded) == ESoldierAnim::Crawl);
	TestTrue(TEXT("wounded and still: lies"), Drill(ESoldierAnim::Crawl, 0.f, Wounded) == ESoldierAnim::Prone);
	TestTrue(TEXT("wounded and hauled: lies still"), Drill(ESoldierAnim::Prone, 1.f, [](FSoldierAnimInput& In) {
		In.bWounded = true;
		In.bHauled = true;
	}) == ESoldierAnim::Prone);
	TestTrue(TEXT("hauling: bent low"), Drill(ESoldierAnim::Walk, 1.f, [](FSoldierAnimInput& In) { In.bHauling = true; })
			== ESoldierAnim::CrouchWalk);
	TestTrue(TEXT("hauling, halted: as any halted man"), Drill(ESoldierAnim::Kneel, 0.f, [](FSoldierAnimInput& In) {
		In.bHauling = true;
	}) == ESoldierAnim::Kneel);

	// Bounding (drills.md 4, 10, #840): a rusher runs even at a normal pace and a slow catch-up; the team on the ground kneels
	// at once and fires; pinned, it stays flat; a wounded man is unchanged.
	TestTrue(TEXT("rusher: runs at a normal pace"), Drill(ESoldierAnim::Walk, 2.2f, [](FSoldierAnimInput& In) { In.bRushing = true; })
			== ESoldierAnim::Run);
	TestTrue(TEXT("rusher stopped: as any halted man"), Drill(ESoldierAnim::Run, 0.f, [](FSoldierAnimInput& In) {
		In.bRushing = true;
		In.StillSeconds = 0.f;
	}) == ESoldierAnim::Idle);
	const auto Down = [](FSoldierAnimInput& In) {
		In.bBoundDown = true;
		In.StillSeconds = 0.f; // just stopped: any other man would still stand a moment
	};
	TestTrue(TEXT("team on the ground: kneels at once"), Drill(ESoldierAnim::Idle, 0.f, Down) == ESoldierAnim::Kneel);
	TestTrue(TEXT("team on the ground: fires from a knee"), Drill(ESoldierAnim::Kneel, 0.f, [&](FSoldierAnimInput& In) {
		Down(In);
		In.bFiring = true;
	}) == ESoldierAnim::KneelFire);
	TestTrue(TEXT("team on the ground, pinned: flat"), Drill(ESoldierAnim::Prone, 0.f, [&](FSoldierAnimInput& In) {
		Down(In);
		In.bPinned = true;
	}) == ESoldierAnim::Prone);
	TestTrue(TEXT("team on the ground, wounded: lies"), Drill(ESoldierAnim::Prone, 0.f, [&](FSoldierAnimInput& In) {
		Down(In);
		In.bWounded = true;
	}) == ESoldierAnim::Prone);

	// The drag's stand-in: the wounded man drawn 0.9 m behind his dragger, against their move; kept where it ends.
	TestTrue(TEXT("hauling: the sim has them on one spot"), IsHauling(FVector2f(10.f, 10.f), FVector2f(10.f, 10.02f)));
	TestFalse(TEXT("not yet: the dragger is on his way"), IsHauling(FVector2f(10.f, 10.f), FVector2f(12.f, 10.f)));
	TestTrue(TEXT("behind them"), HaulOffset(FVector2f(0.05f, 0.f), FVector2f::ZeroVector).Equals(FVector2f(-HaulBehindMetres, 0.f), 1e-5f));
	TestTrue(TEXT("still: the last offset stays"), HaulOffset(FVector2f::ZeroVector, FVector2f(0.f, 0.9f)).Equals(FVector2f(0.f, 0.9f)));

	// Every fallback chain ends at Idle within a few steps; Run falls back to Walk.
	for (int32 A = 0; A < static_cast<int32>(ESoldierAnim::Count); ++A)
	{
		ESoldierAnim X = static_cast<ESoldierAnim>(A);
		int32 Steps = 0;
		while (X != ESoldierAnim::Idle && X != ESoldierAnim::Walk && Steps++ < 4)
		{
			X = SoldierAnimFallback(X);
		}
		TestTrue(FString::Printf(TEXT("%s falls back to Idle or Walk"), SoldierAnimName(static_cast<ESoldierAnim>(A))),
			X == ESoldierAnim::Idle || X == ESoldierAnim::Walk);
	}
	TestTrue(TEXT("run falls back to walk"), SoldierAnimFallback(ESoldierAnim::Run) == ESoldierAnim::Walk);

	TestEqual(TEXT("walk rate follows speed"), SoldierAnimRate(ESoldierAnim::Walk, 2.98f), 1.f);
	TestEqual(TEXT("walk rate floor"), SoldierAnimRate(ESoldierAnim::Walk, 0.5f), 0.6f);
	TestEqual(TEXT("kneel plays at 1"), SoldierAnimRate(ESoldierAnim::Kneel, 3.f), 1.f);
	TestTrue(TEXT("dropping prone blends longer than firing"),
		SoldierAnimBlendSeconds(ESoldierAnim::Kneel, ESoldierAnim::Prone)
			> SoldierAnimBlendSeconds(ESoldierAnim::Kneel, ESoldierAnim::KneelFire));
	TestFalse(TEXT("hits play once"), SoldierAnimLoops(ESoldierAnim::ProneHit));
	TestTrue(TEXT("crawl loops"), SoldierAnimLoops(ESoldierAnim::Crawl));
	TestTrue(TEXT("a crawling man dies lying"), SoldierDiesLying(ESoldierAnim::Crawl));
	TestTrue(TEXT("a prone man dies lying"), SoldierDiesLying(ESoldierAnim::ProneFire));
	TestFalse(TEXT("a kneeling man falls"), SoldierDiesLying(ESoldierAnim::KneelHit));
	TestFalse(TEXT("a running man falls"), SoldierDiesLying(ESoldierAnim::Run));
	TestEqual(TEXT("standing muzzle as before #378"), SoldierMuzzleCm(ESoldierAnim::Fire), 145.f);
	TestTrue(TEXT("prone muzzle lowest"), SoldierMuzzleCm(ESoldierAnim::ProneFire) < SoldierMuzzleCm(ESoldierAnim::KneelFire));
	TestTrue(TEXT("kneeling chest below standing"), SoldierChestCm(ESoldierAnim::Kneel) < SoldierChestCm(ESoldierAnim::Idle));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtSoldierFacingTest, "Contention.Units.SoldierFacing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtSoldierFacingTest::RunTest(const FString&)
{
	// #824: a halted man with no target faces his squad's threat point. Sim +y is Unreal -Y, so a threat due north (sim +y)
	// is yaw -90 and due east (sim +x) is yaw 0.
	const FVector2f Pos(100.f, 100.f);
	const TOptional<FVector2f> North(FVector2f(100.f, 200.f));
	const TOptional<FVector2f> East(FVector2f(150.f, 100.f));
	const TOptional<FVector2f> None;
	const FVector2f StepSouth(0.f, -0.11f);
	TestTrue(TEXT("halted: faces a threat to the north"),
		FMath::IsNearlyEqual(SoldierWantYaw(0.f, {}, false, FVector2f::ZeroVector, Pos, North), -90.f, 0.01f));
	TestTrue(TEXT("halted: faces a threat to the east"),
		FMath::IsNearlyEqual(SoldierWantYaw(-90.f, {}, false, FVector2f::ZeroVector, Pos, East), 0.f, 0.01f));
	TestEqual(TEXT("halted, no threat: keeps his yaw"), SoldierWantYaw(33.f, {}, false, FVector2f::ZeroVector, Pos, None), 33.f);
	TestEqual(TEXT("a threat on top of him: keeps his yaw"),
		SoldierWantYaw(33.f, {}, false, FVector2f::ZeroVector, Pos, TOptional<FVector2f>(Pos)), 33.f);
	TestTrue(TEXT("moving: faces the way he steps, not the threat"),
		FMath::IsNearlyEqual(SoldierWantYaw(0.f, {}, true, StepSouth, Pos, North), 90.f, 0.01f));
	TestEqual(TEXT("firing: faces his target, not the threat"), SoldierWantYaw(0.f, TOptional<float>(45.f), false,
		FVector2f::ZeroVector, Pos, North), 45.f);
	TestEqual(TEXT("firing on the move: faces his target"), SoldierWantYaw(0.f, TOptional<float>(45.f), true, StepSouth, Pos,
		North), 45.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtSoldierCombatAnimTest, "Contention.Units.SoldierCombatAnim",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtSoldierCombatAnimTest::RunTest(const FString&)
{
	// #818: pace, suppression, the drop when pinned, turning on the spot.
	FSoldierAnimInput Moving;
	Moving.SpeedMps = 1.2f;
	Moving.Was = ESoldierAnim::Walk;
	TestTrue(TEXT("normal pace walks"), ChooseSoldierAnim(Moving) == ESoldierAnim::Walk);
	FSoldierAnimInput Rush = Moving;
	Rush.Pace = ESoldierPace::Fast;
	TestTrue(TEXT("a rush runs even at walking speed"), ChooseSoldierAnim(Rush) == ESoldierAnim::Run);
	FSoldierAnimInput Careful = Moving;
	Careful.Pace = ESoldierPace::Careful;
	TestTrue(TEXT("careful pace goes bent low"), ChooseSoldierAnim(Careful) == ESoldierAnim::CrouchWalk);
	FSoldierAnimInput UnderFire = Moving;
	UnderFire.bSuppressed = true;
	TestTrue(TEXT("suppressed and moving: bent low"), ChooseSoldierAnim(UnderFire) == ESoldierAnim::CrouchWalk);
	UnderFire.Pace = ESoldierPace::Fast;
	TestTrue(TEXT("suppressed on a rush still runs"), ChooseSoldierAnim(UnderFire) == ESoldierAnim::Run);

	FSoldierAnimInput Still;
	Still.Was = ESoldierAnim::Idle;
	Still.StillSeconds = 0.1f;
	TestTrue(TEXT("just stopped: stands"), ChooseSoldierAnim(Still) == ESoldierAnim::Idle);
	Still.bSuppressed = true;
	TestTrue(TEXT("suppressed: kneels at once"), ChooseSoldierAnim(Still) == ESoldierAnim::Kneel);
	Still.bSuppressed = false;
	Still.TurnDegPerSec = 120.f;
	TestTrue(TEXT("turning right fast: steps round"), ChooseSoldierAnim(Still) == ESoldierAnim::TurnRight);
	// The drawn turn rate: across the +-180 seam, and a yaw set outright (beyond the drawn turn rate) is no turn.
	TestTrue(TEXT("turn rate right"), FMath::IsNearlyEqual(SoldierTurnDegPerSec(10.f, 16.f, 0.05f, 360.f), 120.f, 0.01f));
	TestTrue(TEXT("turn rate across the seam"), FMath::IsNearlyEqual(SoldierTurnDegPerSec(178.f, -178.f, 0.05f, 360.f), 80.f, 0.01f));
	TestTrue(TEXT("turn rate left"), FMath::IsNearlyEqual(SoldierTurnDegPerSec(0.f, -6.f, 0.05f, 360.f), -120.f, 0.01f));
	TestTrue(TEXT("full drawn rate counts"), FMath::IsNearlyEqual(SoldierTurnDegPerSec(0.f, 18.f, 0.05f, 360.f), 360.f, 0.01f));
	TestEqual(TEXT("a snapped yaw is no turn"), SoldierTurnDegPerSec(0.f, 90.f, 0.05f, 360.f), 0.f);
	TestEqual(TEXT("no time, no turn"), SoldierTurnDegPerSec(0.f, 10.f, 0.f, 360.f), 0.f);
	Still.TurnDegPerSec = -120.f;
	TestTrue(TEXT("turning left fast: steps round"), ChooseSoldierAnim(Still) == ESoldierAnim::TurnLeft);
	Still.TurnDegPerSec = TurnInPlaceDegPerSec * 0.5f;
	TestTrue(TEXT("turning slowly: stands"), ChooseSoldierAnim(Still) == ESoldierAnim::Idle);
	Still.TurnDegPerSec = 120.f;
	Still.bFiring = true;
	TestTrue(TEXT("firing beats turning"), ChooseSoldierAnim(Still) == ESoldierAnim::Fire);
	Still.bFiring = false;
	Still.StillSeconds = 5.f;
	TestTrue(TEXT("a kneeling man turning stays kneeling"), ChooseSoldierAnim(Still) == ESoldierAnim::Kneel);

	// Pinned: a man on his feet drops; the drop plays to its end; then he lies or crawls.
	FSoldierAnimInput Pinned;
	Pinned.bPinned = true;
	Pinned.Was = ESoldierAnim::Run;
	Pinned.SpeedMps = 2.f;
	TestTrue(TEXT("pinned while running: drops"), ChooseSoldierAnim(Pinned) == ESoldierAnim::Dive);
	Pinned.Was = ESoldierAnim::Dive;
	TestTrue(TEXT("the drop plays on"), ChooseSoldierAnim(Pinned) == ESoldierAnim::Dive);
	Pinned.bWasDone = true;
	TestTrue(TEXT("dropped and still moving: crawls"), ChooseSoldierAnim(Pinned) == ESoldierAnim::Crawl);
	Pinned.SpeedMps = 0.f;
	TestTrue(TEXT("dropped: prone"), ChooseSoldierAnim(Pinned) == ESoldierAnim::Prone);
	Pinned.Was = ESoldierAnim::Kneel;
	TestTrue(TEXT("pinned while kneeling: goes down without the drop"), ChooseSoldierAnim(Pinned) == ESoldierAnim::Prone);
	Pinned.Was = ESoldierAnim::Count;
	TestTrue(TEXT("first frame pinned: prone, no drop"), ChooseSoldierAnim(Pinned) == ESoldierAnim::Prone);
	FSoldierAnimInput Released;
	Released.Was = ESoldierAnim::Dive;
	Released.StillSeconds = 0.1f;
	TestTrue(TEXT("unpinned mid-drop: the drop still ends"), ChooseSoldierAnim(Released) == ESoldierAnim::Dive);

	// The scramble (#824): a man walking to cover under fire runs at his real speed, pinned or suppressed; on arrival his
	// state's pose (a pinned man drops from the run).
	FSoldierAnimInput Scramble;
	Scramble.bWalkingToCover = true;
	Scramble.bPinned = true;
	Scramble.SpeedMps = 2.2f;
	Scramble.Was = ESoldierAnim::Prone;
	TestTrue(TEXT("pinned, walking to cover: runs, not crawls"), ChooseSoldierAnim(Scramble) == ESoldierAnim::Run);
	Scramble.Was = ESoldierAnim::Run;
	TestTrue(TEXT("pinned, walking to cover from a run: keeps running"), ChooseSoldierAnim(Scramble) == ESoldierAnim::Run);
	Scramble.bPinned = false;
	Scramble.bSuppressed = true;
	TestTrue(TEXT("suppressed, walking to cover: runs, not bent low"), ChooseSoldierAnim(Scramble) == ESoldierAnim::Run);
	Scramble.bSuppressed = false;
	TestTrue(TEXT("walking to cover, not under fire: walks"), ChooseSoldierAnim(Scramble) == ESoldierAnim::Walk);
	Scramble.bPinned = true;
	Scramble.SpeedMps = 0.f;
	TestTrue(TEXT("arrived pinned: drops from the run"), ChooseSoldierAnim(Scramble) == ESoldierAnim::Dive);
	Scramble.Was = ESoldierAnim::Dive;
	Scramble.SpeedMps = 2.2f;
	TestTrue(TEXT("a drop under way ends before the scramble"), ChooseSoldierAnim(Scramble) == ESoldierAnim::Dive);

	TestFalse(TEXT("the drop plays once"), SoldierAnimLoops(ESoldierAnim::Dive));
	TestTrue(TEXT("crouch-walk loops"), SoldierAnimLoops(ESoldierAnim::CrouchWalk));
	TestTrue(TEXT("no drop clip: the old blend to prone"), SoldierAnimFallback(ESoldierAnim::Dive) == ESoldierAnim::Prone);
	TestTrue(TEXT("no crouch-walk: walks"), SoldierAnimFallback(ESoldierAnim::CrouchWalk) == ESoldierAnim::Walk);
	TestTrue(TEXT("into the drop is quick"),
		SoldierAnimBlendSeconds(ESoldierAnim::Run, ESoldierAnim::Dive) < SoldierAnimBlendSeconds(ESoldierAnim::Kneel, ESoldierAnim::Prone));
	TestTrue(TEXT("out of the drop to prone is quick"),
		SoldierAnimBlendSeconds(ESoldierAnim::Dive, ESoldierAnim::Prone) < SoldierAnimBlendSeconds(ESoldierAnim::Kneel, ESoldierAnim::Prone));
	TestEqual(TEXT("getting up from the drop is the long blend"), SoldierAnimBlendSeconds(ESoldierAnim::Dive, ESoldierAnim::Idle),
		SoldierAnimBlendSeconds(ESoldierAnim::Prone, ESoldierAnim::Idle));
	TestEqual(TEXT("crouch-walk at careful speed"), SoldierAnimRate(ESoldierAnim::CrouchWalk, 0.8f), 0.8f / (2.98f * 0.6f), 0.001f);
	TestTrue(TEXT("a man dropping is drawn low"), SoldierChestCm(ESoldierAnim::Dive) < SoldierChestCm(ESoldierAnim::Kneel));
	for (ESoldierAnim A : {ESoldierAnim::CrouchWalk, ESoldierAnim::Dive, ESoldierAnim::TurnLeft, ESoldierAnim::TurnRight})
	{
		TestFalse(TEXT("new clips have asset names"), FString(SoldierAnimName(A)).IsEmpty());
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSoldierAnimInstanceTest, "Contention.Units.SoldierAnimClock",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSoldierAnimInstanceTest::RunTest(const FString&)
{
	// Clip times (#378): loops wrap, one-shots hold their end, no sequence does nothing.
	UAnimSequence* Seq = LoadObject<UAnimSequence>(nullptr,
		TEXT("/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS.MF_Rifle_Idle_ADS"), nullptr, LOAD_NoWarn);
	FContentionSoldierClip Empty;
	UContentionSoldierAnimInstance::Advance(Empty, 1.f);
	TestEqual(TEXT("no sequence: no time"), Empty.Time, 0.f);
	if (!Seq)
	{
		AddWarning(TEXT("template idle missing (Content/ not linked): clip wrap not checked"));
		return true;
	}
	const float Length = Seq->GetPlayLength();
	FContentionSoldierClip Loop{Seq, Length - 0.1f, 2.f, true};
	UContentionSoldierAnimInstance::Advance(Loop, 0.1f);
	TestNearlyEqual(TEXT("loop wraps at twice the rate"), Loop.Time, 0.1f, 0.001f);
	FContentionSoldierClip Once{Seq, Length - 0.1f, 1.f, false};
	UContentionSoldierAnimInstance::Advance(Once, 1.f);
	TestEqual(TEXT("one-shot holds its end"), Once.Time, Length);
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
