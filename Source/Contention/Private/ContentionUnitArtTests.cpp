#include "ContentionBattleView.h"
#include "Animation/AnimSequence.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Materials/Material.h"
#include "ContentionHudSettings.h"
#include "ContentionSoldierAnimInstance.h"
#include "ContentionSimSubsystem.h"
#include "ContentionUnitArt.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/world.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "Misc/AutomationTest.h"

#include <limits>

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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtTrackSideTest, "Contention.Units.TrackSide",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionUnitArtTrackSideTest::RunTest(const FString&)
{
	// Which track an immobilised vehicle throws (#1258): the sim's contact side when it has one, else the side of the heading
	// the shooter stands on (sim frame: x east, y north, counter-clockwise is left), and whether the run-13 model (its own
	// thrown track on the right) is drawn mirrored for it.
	const FVector2f East(1.f, 0.f);
	TestEqual(TEXT("a left side hit"), TrackOffSide(1, East, {}), 1);
	TestEqual(TEXT("a right side hit"), TrackOffSide(-1, East, {}), -1);
	TestEqual(TEXT("the contact side wins over the shooter"), TrackOffSide(-1, East, FVector2f(0.f, 50.f)), -1);
	TestEqual(TEXT("front hit, shooter north of an east-facing hull: its left"), TrackOffSide(0, East, FVector2f(300.f, 40.f)), 1);
	TestEqual(TEXT("front hit, shooter south: its right"), TrackOffSide(0, East, FVector2f(300.f, -40.f)), -1);
	TestEqual(TEXT("rear hit, shooter south-west of an east-facing hull: its right"), TrackOffSide(0, East, FVector2f(-300.f, -40.f)), -1);
	TestEqual(TEXT("north-facing hull, shooter west: its left"), TrackOffSide(0, FVector2f(0.f, 2.f), FVector2f(-10.f, 300.f)), 1);
	TestEqual(TEXT("dead ahead: not known"), TrackOffSide(0, East, FVector2f(400.f, 1.f)), 0);
	TestEqual(TEXT("dead astern: not known"), TrackOffSide(0, East, FVector2f(-400.f, 0.f)), 0);
	TestEqual(TEXT("no shooter: not known"), TrackOffSide(0, East, {}), 0);
	TestEqual(TEXT("no heading: not known"), TrackOffSide(0, FVector2f::ZeroVector, FVector2f(0.f, 50.f)), 0);
	TestEqual(TEXT("the model's own side is the right"), DamagedModelTrackSide, -1);
	TestFalse(TEXT("right: the model as built"), MirrorDamagedHull(-1));
	TestTrue(TEXT("left: mirrored"), MirrorDamagedHull(1));
	TestFalse(TEXT("not known: the model as built"), MirrorDamagedHull(0));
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
	const auto NearBlast = [](FSoldierAnimInput& In) { In.bBlastDown = true; }; // #1345
	TestTrue(TEXT("a blast near him: a standing man dives"), Drill(ESoldierAnim::Idle, 0.f, NearBlast) == ESoldierAnim::Dive);
	TestTrue(TEXT("a blast near him: a kneeling man lies"), Drill(ESoldierAnim::Kneel, 0.f, NearBlast) == ESoldierAnim::Prone);
	TestTrue(TEXT("a blast near him: a man on the move keeps moving"), Drill(ESoldierAnim::Walk, 1.2f, NearBlast) == ESoldierAnim::Walk);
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

	// Crew weapon set-up (arcs.md 5.2, #1030): from the halt the team goes down at once; in the open the gunner drops and lies
	// behind the gun and fires from there; behind cover he kneels over it; packing up he is back on a knee; on the move the
	// pace rules apply as before.
	const auto Crew = [](ECrewSetUp SetUp, bool bGunner, uint32 CoverRank = 0) {
		return [=](FSoldierAnimInput& In) {
			In.SetUp = SetUp;
			In.bCrewGunner = bGunner;
			In.CoverRank = CoverRank;
			In.StillSeconds = 0.f; // just halted: any other man would still stand a moment
		};
	};
	TestTrue(TEXT("set-up: the gunner drops from a careful walk"),
		Drill(ESoldierAnim::CrouchWalk, 0.f, Crew(ECrewSetUp::SettingUp, true)) == ESoldierAnim::Dive);
	TestTrue(TEXT("set-up: then lies behind the gun"),
		Drill(ESoldierAnim::Kneel, 0.f, Crew(ECrewSetUp::SettingUp, true)) == ESoldierAnim::Prone);
	TestTrue(TEXT("ready: the gunner fires lying"), Drill(ESoldierAnim::Prone, 0.f, [&](FSoldierAnimInput& In) {
		Crew(ECrewSetUp::Ready, true)(In);
		In.bFiring = true;
	}) == ESoldierAnim::ProneFire);
	TestTrue(TEXT("set-up: the rest kneel at once"),
		Drill(ESoldierAnim::CrouchWalk, 0.f, Crew(ECrewSetUp::SettingUp, false)) == ESoldierAnim::Kneel);
	TestTrue(TEXT("set-up behind cover: the gunner kneels over it"),
		Drill(ESoldierAnim::CrouchWalk, 0.f, Crew(ECrewSetUp::SettingUp, true, 1)) == ESoldierAnim::Kneel);
	TestTrue(TEXT("packing: the gunner is back on a knee"),
		Drill(ESoldierAnim::Prone, 0.f, Crew(ECrewSetUp::Packing, true)) == ESoldierAnim::Kneel);
	TestTrue(TEXT("packing: the rest stay kneeling"),
		Drill(ESoldierAnim::Kneel, 0.f, Crew(ECrewSetUp::Packing, false)) == ESoldierAnim::Kneel);
	TestTrue(TEXT("set-up: a gunner the halt sends on to cover is not put down before he walks there"),
		Drill(ESoldierAnim::CrouchWalk, 0.f, [&](FSoldierAnimInput& In) {
			Crew(ECrewSetUp::SettingUp, true)(In);
			In.bWalkingToCover = true;
		}) == ESoldierAnim::Idle);
	TestTrue(TEXT("set-up: and goes down at once when he gets there (kneeling over the cover)"),
		Drill(ESoldierAnim::CrouchWalk, 0.f, Crew(ECrewSetUp::SettingUp, true, 2)) == ESoldierAnim::Kneel);
	TestTrue(TEXT("no set-up: a halted gunner stands a moment first, as before"),
		Drill(ESoldierAnim::CrouchWalk, 0.f, Crew(ECrewSetUp::None, true)) == ESoldierAnim::Idle);
	// A foot team's careful pace off road: speed_offroad_kmh 5 (data/units.csv) x careful speed_mult 0.5 = 0.69 m/s.
	TestTrue(TEXT("a team on the move walks at its pace, bent low when careful"), Drill(ESoldierAnim::Kneel, 0.69f,
		[&](FSoldierAnimInput& In) {
			Crew(ECrewSetUp::None, true)(In);
			In.Pace = ESoldierPace::Careful;
		}) == ESoldierAnim::CrouchWalk);
	TestTrue(TEXT("set-up, pinned: flat"), Drill(ESoldierAnim::Prone, 0.f, [&](FSoldierAnimInput& In) {
		Crew(ECrewSetUp::Ready, false)(In);
		In.bPinned = true;
	}) == ESoldierAnim::Prone);
	TestTrue(TEXT("careful walk plays the crouch clip slower than its own speed"),
		SoldierAnimRate(ESoldierAnim::CrouchWalk, 0.69f) < 1.f);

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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtWreckKitTest, "Contention.Units.WreckKit",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 2: Codex's wreck kit paths, which body a wreck draws, and the thrown turret's arc.
bool FContentionUnitArtWreckKitTest::RunTest(const FString&)
{
	TestEqual(TEXT("burnt path"), WreckKitPath(TEXT("adc_mbt"), EWreckPiece::Burnt),
		FString(TEXT("/Game/Bench/Court/Combat/Vehicles/SM_adc_mbt_burnt.SM_adc_mbt_burnt")));
	TestEqual(TEXT("turret_off path"), WreckKitPath(TEXT("EDP_MBT"), EWreckPiece::TurretOff),
		FString(TEXT("/Game/Bench/Court/Combat/Vehicles/SM_edp_mbt_turret_off.SM_edp_mbt_turret_off")));
	TestEqual(TEXT("detached path"), WreckKitPath(TEXT("adc_ifv"), EWreckPiece::Detached),
		FString(TEXT("/Game/Bench/Court/Combat/Vehicles/SM_adc_ifv_detached.SM_adc_ifv_detached")));
	TestTrue(TEXT("nothing usable: no path"), WreckKitPath(TEXT("../.."), EWreckPiece::Burnt).IsEmpty());

	TestEqual(TEXT("brew-up throws the turret"), WreckBody(true, true, true, true).Get(EWreckPiece::Burnt), EWreckPiece::TurretOff);
	TestEqual(TEXT("knocked out keeps it"), WreckBody(false, true, true, true).Get(EWreckPiece::TurretOff), EWreckPiece::Burnt);
	TestEqual(TEXT("no detached turret to throw"), WreckBody(true, true, true, false).Get(EWreckPiece::TurretOff), EWreckPiece::Burnt);
	TestEqual(TEXT("no turret_off body"), WreckBody(true, true, false, true).Get(EWreckPiece::TurretOff), EWreckPiece::Burnt);
	TestEqual(TEXT("turret pieces but no burnt body"), WreckBody(true, false, true, true).Get(EWreckPiece::Burnt), EWreckPiece::TurretOff);
	TestFalse(TEXT("no kit"), WreckBody(true, false, false, false).IsSet());
	TestFalse(TEXT("knocked out, burnt body missing"), WreckBody(false, false, true, true).IsSet());

	// The kit faces +Y, the hull +X (measured on the MBTs: the kit's gun runs out to +567 cm on Y, the run-13 turret's to
	// +585 cm on X): a quarter turn, nose to nose.
	TestTrue(TEXT("kit nose is hull nose"), KitToHull(FVector(0, 567, 0)).Equals(FVector(567, 0, 0), 0.01));
	TestTrue(TEXT("height kept"), KitToHull(FVector(0, 0, 232)).Equals(FVector(0, 0, 232), 0.01));
	TestTrue(TEXT("kit +X is hull -Y"), KitToHull(FVector(100, 0, 0)).Equals(FVector(0, -100, 0), 0.01));
	TestEqual(TEXT("hatch socket name"), WreckHatchSocket(2), FName(TEXT("Hatch_2")));
	// The committed mount table (ContentionWreckMounts.inl): the MBT's turret centre sits forward of the middle, on the roof.
	const TOptional<FVector> Mount = WreckTurretMount(TEXT("ADC_MBT"));
	TestTrue(TEXT("mbt has a mount"), Mount.IsSet() && Mount->Y > 50.0 && Mount->Z > 150.0 && FMath::Abs(Mount->X) < 20.0);
	TestFalse(TEXT("a truck has none"), WreckTurretMount(TEXT("adc_logistics")).IsSet());
	TestFalse(TEXT("nothing usable"), WreckTurretMount(TEXT("")).IsSet());

	// Flight time: straight up 981 cm/s comes back to the start after 2 s; dropping 0 or a negative drop is the same.
	TestNearlyEqual(TEXT("flight back to start"), TurretFlightS(981.f, 0.f), 2.f, 1e-4f);
	TestNearlyEqual(TEXT("negative drop counts as 0"), TurretFlightS(981.f, -50.f), 2.f, 1e-4f);
	TestNearlyEqual(TEXT("dropped from rest"), TurretFlightS(0.f, 490.5f), 1.f, 1e-4f);

	bool bVaries = false;
	for (uint32 Seed = 0; Seed < 64; ++Seed)
	{
		const FTurretThrow T = TurretThrow(Seed);
		const FTurretThrow Again = TurretThrow(Seed);
		TestEqual(TEXT("same seed, same throw"), T.VelocityCmps, Again.VelocityCmps);
		TestTrue(TEXT("thrown up 9-15 m/s"), T.VelocityCmps.Z >= 900.f && T.VelocityCmps.Z <= 1500.f);
		const float Out = FVector2D(T.VelocityCmps.X, T.VelocityCmps.Y).Size();
		TestTrue(TEXT("thrown out 1.5-5.5 m/s"), Out >= 149.f && Out <= 551.f);
		TestTrue(TEXT("a few turns at most"), FMath::Abs(T.Turns) <= 2);
		bVaries |= !T.VelocityCmps.Equals(TurretThrow(0).VelocityCmps);

		const float Drop = 150.f;
		const float Flight = TurretFlightS(T.VelocityCmps.Z, Drop);
		const FThrownPose OnMount = ThrownTurretPose(T, 0.f, Drop);
		TestTrue(TEXT("on the mount at launch"), OnMount.OffsetCm.IsNearlyZero() && OnMount.Rotation.IsNearlyZero() && !OnMount.bLanded);
		TestTrue(TEXT("NaN age: on the mount"), ThrownTurretPose(T, NAN, Drop).OffsetCm.IsNearlyZero());
		const FThrownPose Top = ThrownTurretPose(T, T.VelocityCmps.Z / GravityCmps2, Drop);
		TestTrue(TEXT("rises above the mount"), Top.OffsetCm.Z > 400.f && !Top.bLanded);
		const FThrownPose JustBefore = ThrownTurretPose(T, Flight - 1e-3f, Drop);
		const FThrownPose Landed = ThrownTurretPose(T, Flight, Drop);
		const FThrownPose Later = ThrownTurretPose(T, Flight + 60.f, Drop);
		TestTrue(TEXT("lands"), Landed.bLanded && Later.bLanded);
		TestNearlyEqual(TEXT("comes to rest at the drop"), static_cast<float>(Later.OffsetCm.Z), -Drop, 1e-3f);
		TestTrue(TEXT("lies still once landed"), Later.OffsetCm.Equals(Landed.OffsetCm, 1e-2f) && Later.Rotation.Equals(Landed.Rotation, 1e-3f));
		TestTrue(TEXT("no jump at landing"), JustBefore.OffsetCm.Equals(Landed.OffsetCm, 3.f));
		TestTrue(TEXT("no snap of rotation at landing"), JustBefore.Rotation.Equals(Landed.Rotation, 1.f));
		const FRotator Rest(T.Rest.Pitch, T.Rest.Yaw + 360.f * T.Turns, T.Rest.Roll);
		TestTrue(TEXT("rests at its resting rotation"), Later.Rotation.Equals(Rest, 1e-2f));
		const float Range = FVector2D(Later.OffsetCm.X, Later.OffsetCm.Y).Size() / 100.f;
		TestTrue(TEXT("lands 2.5-20 m off"), Range >= 2.5f && Range <= 20.f);
	}
	TestTrue(TEXT("throws differ"), bVaries);

	// Against the imported kit (Content/ linked): every unit in the mount table has the body and the turret it throws, and
	// the bodies carry the sockets the effects start from (Codex's importer makes them from attach_m).
	UStaticMesh* MbtBody = LoadObject<UStaticMesh>(nullptr, *WreckKitPath(TEXT("adc_mbt"), EWreckPiece::TurretOff), nullptr, LOAD_NoWarn);
	if (!MbtBody)
	{
		AddWarning(TEXT("wreck kit missing (Content/ not linked): kit assets and sockets not checked"));
		return true;
	}
	for (const TCHAR* Unit : {TEXT("adc_mbt"), TEXT("edp_mbt"), TEXT("adc_ifv"), TEXT("edp_ifv"), TEXT("adc_apc"), TEXT("edp_apc")})
	{
		TestTrue(FString::Printf(TEXT("%s has a mount"), Unit), WreckTurretMount(Unit).IsSet());
		for (const EWreckPiece Piece : {EWreckPiece::Burnt, EWreckPiece::TurretOff, EWreckPiece::Detached})
		{
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *WreckKitPath(Unit, Piece), nullptr, LOAD_NoWarn);
			TestNotNull(FString::Printf(TEXT("%s piece %d"), Unit, static_cast<int32>(Piece)), Mesh);
			if (Mesh && Piece != EWreckPiece::Detached)
			{
				TestNotNull(FString::Printf(TEXT("%s Fire socket"), Unit), Mesh->FindSocket(WreckFireSocket));
				TestNotNull(FString::Printf(TEXT("%s Smoke socket"), Unit), Mesh->FindSocket(WreckSmokeSocket));
				TestNotNull(FString::Printf(TEXT("%s Hatch_0 socket"), Unit), Mesh->FindSocket(WreckHatchSocket(0)));
			}
		}
	}
	// The light trucks have a burnt body only: no mount, so no throw.
	TestNotNull(TEXT("ltv burnt"), LoadObject<UStaticMesh>(nullptr, *WreckKitPath(TEXT("adc_ltv"), EWreckPiece::Burnt), nullptr, LOAD_NoWarn));
	TestFalse(TEXT("ltv has no mount"), WreckTurretMount(TEXT("adc_ltv")).IsSet());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtWreck13Test, "Contention.Units.Wreck13",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 3: Codex's Wreck13 pairs: paths, which set a wreck draws, the seated and thrown turret's start, and the kit itself.
bool FContentionUnitArtWreck13Test::RunTest(const FString&)
{
	TestEqual(TEXT("seated path"), Wreck13Path(TEXT("ADC_MBT"), EWreck13Part::Seated),
		FString(TEXT("/Game/Units/Vehicles/Combat/Wreck13/SM_adc_mbt_seated.SM_adc_mbt_seated")));
	TestEqual(TEXT("disabled_seated path"), Wreck13Path(TEXT("edp_apc"), EWreck13Part::DisabledSeated),
		FString(TEXT("/Game/Units/Vehicles/Combat/Wreck13/SM_edp_apc_disabled_seated.SM_edp_apc_disabled_seated")));
	TestTrue(TEXT("nothing usable: no path"), Wreck13Path(TEXT("../.."), EWreck13Part::Burnt).IsEmpty());
	TestTrue(TEXT("out of range part: no path"), Wreck13Path(TEXT("adc_mbt"), EWreck13Part::Count).IsEmpty());
	TestEqual(TEXT("thrown pair body"), Wreck13Body(EWreck13Pair::Thrown), EWreck13Part::TurretOff);
	TestEqual(TEXT("thrown pair top"), Wreck13Top(EWreck13Pair::Thrown), EWreck13Part::Detached);
	TestEqual(TEXT("disabled pair top"), Wreck13Top(EWreck13Pair::Disabled), EWreck13Part::DisabledSeated);
	TestEqual(TEXT("burnt pair body"), Wreck13Body(EWreck13Pair::Burnt), EWreck13Part::Burnt);

	// Which set: the sim's fate first, then the nearest complete set.
	const uint8 All = Wreck13Bit(EWreck13Pair::Burnt) | Wreck13Bit(EWreck13Pair::Disabled) | Wreck13Bit(EWreck13Pair::Thrown);
	const TOptional<EWreckPiece> KitThrow(EWreckPiece::TurretOff), KitBurnt(EWreckPiece::Burnt), NoKit;
	TestEqual(TEXT("brew-up throws (Wreck13)"), ChooseWreck(true, false, All, KitThrow), EWreckSet::Thrown13);
	TestEqual(TEXT("brew-up after immobilisation still throws"), ChooseWreck(true, true, All, KitThrow), EWreckSet::Thrown13);
	TestEqual(TEXT("knock-out"), ChooseWreck(false, false, All, KitBurnt), EWreckSet::Burnt13);
	TestEqual(TEXT("knock-out after immobilisation"), ChooseWreck(false, true, All, KitBurnt), EWreckSet::Disabled13);
	const uint8 NoThrow = All & ~Wreck13Bit(EWreck13Pair::Thrown);
	TestEqual(TEXT("no Wreck13 throw: the step-2 kit throws"), ChooseWreck(true, false, NoThrow, KitThrow), EWreckSet::KitThrown);
	TestEqual(TEXT("no throw anywhere: burnt"), ChooseWreck(true, true, NoThrow, KitBurnt), EWreckSet::Burnt13);
	const uint8 NoDisabled = All & ~Wreck13Bit(EWreck13Pair::Disabled);
	TestEqual(TEXT("no disabled pair: burnt"), ChooseWreck(false, true, NoDisabled, KitBurnt), EWreckSet::Burnt13);
	TestEqual(TEXT("only the disabled pair, not immobilised: step-2 burnt"),
		ChooseWreck(false, false, Wreck13Bit(EWreck13Pair::Disabled), KitBurnt), EWreckSet::KitBurnt);
	TestEqual(TEXT("no Wreck13: step-2 burnt"), ChooseWreck(false, true, 0, KitBurnt), EWreckSet::KitBurnt);
	TestEqual(TEXT("nothing: the old hull"), ChooseWreck(true, true, 0, NoKit), EWreckSet::Hull);
	TestFalse(TEXT("step-2 sets have no Wreck13 pair"), Wreck13PairOf(EWreckSet::KitThrown).IsSet() || Wreck13PairOf(EWreckSet::Hull).IsSet());
	TestEqual(TEXT("disabled set's pair"), Wreck13PairOf(EWreckSet::Disabled13).Get(EWreck13Pair::Burnt), EWreck13Pair::Disabled);

	// The top's rotation on the hull: the kit's +Y onto the hull's +X, then the last bearing (UE yaw, to the right).
	TestTrue(TEXT("bearing 0: faces forward"), Wreck13TopRotation(0.f).RotateVector(FVector(0, 1, 0)).Equals(FVector(1, 0, 0), 1e-4));
	TestTrue(TEXT("bearing 90: faces right"), Wreck13TopRotation(90.f).RotateVector(FVector(0, 1, 0)).Equals(FVector(0, 1, 0), 1e-4));
	TestTrue(TEXT("bearing -135"), Wreck13TopRotation(-135.f).RotateVector(FVector(0, 1, 0)).Equals(FVector(-0.70711, -0.70711, 0), 1e-4));
	// The throw starts with the two Turret sockets on each other, at any bearing.
	for (const float Rel : {0.f, 29.f, 135.f, -89.f})
	{
		const FVector BodySocket(120.f, -3.f, 205.f), DetachedSocket(4.f, -60.f, -40.f);
		const FQuat Start = Wreck13TopRotation(Rel);
		const FVector Centre = Wreck13ThrowStart(BodySocket, DetachedSocket, Start);
		TestTrue(FString::Printf(TEXT("sockets meet at %.0f deg"), Rel), (Centre + Start.RotateVector(DetachedSocket)).Equals(BodySocket, 1e-3));
	}

	// Against the installed kit (Content/ linked): the eight run-13 units, six parts each, every part with its Turret socket and
	// every body with the effect sockets.
	// Skipped only when Content/ is not linked at all (the step-2 kit missing too); with it linked, a missing Wreck13 fails.
	if (!LoadObject<UStaticMesh>(nullptr, *WreckKitPath(TEXT("adc_mbt"), EWreckPiece::Burnt), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		AddWarning(TEXT("wreck kits missing (Content/ not linked): Wreck13 pieces and sockets not checked"));
		return true;
	}
	for (const TCHAR* Unit : {TEXT("adc_ltv"), TEXT("adc_apc"), TEXT("adc_ifv"), TEXT("adc_mbt"), TEXT("edp_ltv"), TEXT("edp_apc"),
			 TEXT("edp_ifv"), TEXT("edp_mbt")})
	{
		for (int32 P = 0; P < static_cast<int32>(EWreck13Part::Count); ++P)
		{
			const EWreck13Part Part = static_cast<EWreck13Part>(P);
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Wreck13Path(Unit, Part), nullptr, LOAD_NoWarn);
			if (!TestNotNull(FString::Printf(TEXT("%s part %d"), Unit, P), Mesh))
			{
				continue;
			}
			TestNotNull(FString::Printf(TEXT("%s part %d Turret socket"), Unit, P), Mesh->FindSocket(TurretSocket));
			if (Part == EWreck13Part::Burnt || Part == EWreck13Part::Disabled || Part == EWreck13Part::TurretOff)
			{
				TestNotNull(FString::Printf(TEXT("%s part %d Fire socket"), Unit, P), Mesh->FindSocket(WreckFireSocket));
				TestNotNull(FString::Printf(TEXT("%s part %d Smoke socket"), Unit, P), Mesh->FindSocket(WreckSmokeSocket));
				TestNotNull(FString::Printf(TEXT("%s part %d Hatch_0 socket"), Unit, P), Mesh->FindSocket(WreckHatchSocket(0)));
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtWreckScorchTest, "Contention.Units.WreckScorch",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #1041: the ground scorch under a kit wreck covers the body's footprint, centred on it, along the hull, the same every run.
bool FContentionUnitArtWreckScorchTest::RunTest(const FString&)
{
	// An MBT-sized body in the kit's frame (+Y forward): 9 m long, 3.6 m wide, its middle 30 cm ahead of the origin.
	const FVector Origin(0.0, 30.0, 110.0);
	const FVector Extent(180.0, 450.0, 120.0);
	bool bNose = false, bTail = false, bSizes = false;
	for (uint32 Seed = 0; Seed < 64; ++Seed)
	{
		const FWreckScorch S = WreckScorch(Origin, Extent, Seed);
		const FWreckScorch Again = WreckScorch(Origin, Extent, Seed);
		TestTrue(TEXT("same seed, same scorch"), S.HalfLongCm == Again.HalfLongCm && S.HalfWideCm == Again.HalfWideCm && S.YawDeg == Again.YawDeg);
		TestTrue(TEXT("centred on the body (kit +Y is hull +X)"), S.CentreCm.Equals(FVector2D(30.0, 0.0), 0.01));
		// The burn (the texture's alpha share of the decal) reaches past the body on every side, by at most twice the margin.
		const float BurnLong = S.HalfLongCm * WreckScorchCoverLong, BurnWide = S.HalfWideCm * WreckScorchCoverWide;
		TestTrue(TEXT("burn longer than the body"), BurnLong > 450.f + 50.f && BurnLong < 450.f + 2.f * WreckScorchMarginCm + 100.f);
		TestTrue(TEXT("burn wider than the body"), BurnWide > 180.f + 50.f && BurnWide < 180.f + 2.f * WreckScorchMarginCm + 50.f);
		TestTrue(TEXT("long along the hull"), S.HalfLongCm > S.HalfWideCm);
		// Along the hull within 12 degrees, the texture's head at the nose or the tail.
		const float OffNose = FMath::Abs(FRotator::NormalizeAxis(S.YawDeg));
		const float OffTail = FMath::Abs(FRotator::NormalizeAxis(S.YawDeg - 180.f));
		TestTrue(TEXT("along the hull"), FMath::Min(OffNose, OffTail) <= 12.001f);
		bNose |= OffNose <= 12.001f;
		bTail |= OffTail <= 12.001f;
		bSizes |= S.HalfLongCm != WreckScorch(Origin, Extent, 0).HalfLongCm;

		// The decal: projects straight down; its Y (texture V, the burn's length) along the scorch's yaw on the hull, its Z
		// (texture U) across; the box from below the ground to above it, centred on the body.
		const FWreckScorchDecal Box = WreckScorchDecal(S);
		const FVector Along(FMath::Cos(FMath::DegreesToRadians(S.YawDeg)), FMath::Sin(FMath::DegreesToRadians(S.YawDeg)), 0.0);
		TestTrue(TEXT("decal projects down"), Box.Rotation.RotateVector(FVector::XAxisVector).Equals(-FVector::ZAxisVector, 1e-4));
		TestTrue(TEXT("texture V (decal Y) along the burn"), FMath::Abs(Box.Rotation.RotateVector(FVector::YAxisVector) | Along) > 0.9999);
		TestTrue(TEXT("texture U (decal Z) across it"), FMath::Abs(Box.Rotation.RotateVector(FVector::ZAxisVector) | Along) < 1e-4);
		TestTrue(TEXT("decal Y is the long half"), Box.Size.Y == S.HalfLongCm && Box.Size.Z == S.HalfWideCm);
		TestTrue(TEXT("box reaches below and above the ground"), Box.Location.Z - Box.Size.X == -WreckScorchDepthBelowCm
			&& Box.Location.Z + Box.Size.X == WreckScorchDepthAboveCm);
		TestTrue(TEXT("box on the body's centre"), FVector2D(Box.Location.X, Box.Location.Y).Equals(S.CentreCm, 1e-3));
	}
	TestTrue(TEXT("some head at the nose, some at the tail"), bNose && bTail);
	TestTrue(TEXT("sizes vary"), bSizes);
	// Bounds that are not a size count as none: the burn is the margin alone, centred on the origin.
	const FWreckScorch Bad = WreckScorch(FVector(NAN, 0.0, 0.0), FVector(-5.0, NAN, 0.0), 3);
	TestTrue(TEXT("bad bounds: finite and centred"), FMath::IsFinite(Bad.HalfLongCm) && FMath::IsFinite(Bad.HalfWideCm) && Bad.CentreCm.IsZero());
	TestTrue(TEXT("bad bounds: the margin alone"), Bad.HalfLongCm * WreckScorchCoverLong <= WreckScorchMarginCm * 1.151f
		&& Bad.HalfWideCm * WreckScorchCoverWide >= WreckScorchMarginCm * 0.899f);

	// Against the imported assets: with Content/ linked (the kit is there), the decal material must be too (build_vfx.py
	// --scorch-only), and the MBT's footprint gives a scorch of a sensible size.
	const UStaticMesh* Body = LoadObject<UStaticMesh>(nullptr, *WreckKitPath(TEXT("adc_mbt"), EWreckPiece::TurretOff), nullptr, LOAD_NoWarn);
	if (!Body)
	{
		AddWarning(TEXT("wreck kit missing (Content/ not linked): the scorch material and footprint not checked"));
		return true;
	}
	const UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, WreckScorchMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!TestNotNull(TEXT("scorch material imported (tools/unreal/build_vfx.py --scorch-only)"), Mat))
	{
		return true;
	}
	TestEqual(TEXT("scorch material is a decal"), static_cast<int32>(Mat->GetMaterial()->MaterialDomain), static_cast<int32>(MD_DeferredDecal));
	const FBoxSphereBounds B = Body->GetBounds();
	const FWreckScorch Mbt = WreckScorch(B.Origin, B.BoxExtent, 0);
	AddInfo(FString::Printf(TEXT("adc_mbt footprint %.1f x %.1f m, scorch decal %.1f x %.1f m"), B.BoxExtent.Y / 50.0, B.BoxExtent.X / 50.0,
		Mbt.HalfLongCm / 50.f, Mbt.HalfWideCm / 50.f));
	TestTrue(TEXT("mbt scorch decal 10-20 m long"), Mbt.HalfLongCm > 500.f && Mbt.HalfLongCm < 1000.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtCoverTest, "Contention.Units.Cover",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// Cover poses and the draw-against-it step (#908), on small synthetic cases.
bool FContentionUnitArtCoverTest::RunTest(const FString&)
{
	// A wall along cell row y = 5: a man the sim has in cell (3, 5) with the threat to the north is drawn on the south side.
	const auto Wall = [](int32, int32 Y) { return Y == 5; };
	const FVector2f InWall(7.f, 11.f); // cell (3, 5): x 6..8, y 10..12
	const FVector2f South = OutOfSolidCell(InWall, FVector2f(7.f, 40.f), Wall);
	TestTrue(TEXT("threat at y 40: drawn on the low-y side"), South.Y < 10.f);
	TestEqual(TEXT("his place along the wall is kept"), South.X, 7.f);
	TestTrue(TEXT("clear of the wall"), !Wall(FMath::FloorToInt(South.X / 2.f), FMath::FloorToInt(South.Y / 2.f)));
	const FVector2f Other = OutOfSolidCell(InWall, FVector2f(7.f, -30.f), Wall);
	TestTrue(TEXT("threat on the other side: the other side"), Other.Y > 12.f);
	const FVector2f Free = OutOfSolidCell(FVector2f(7.f, 3.f), FVector2f(7.f, 40.f), Wall);
	TestEqual(TEXT("a man in a free cell is not moved"), Free, FVector2f(7.f, 3.f));
	const auto AllSolid = [](int32, int32) { return true; };
	TestEqual(TEXT("nowhere free: left where he is"), OutOfSolidCell(InWall, TOptional<FVector2f>(), AllSolid), InWall);
	const FVector2f NoThreat = OutOfSolidCell(FVector2f(7.f, 10.4f), TOptional<FVector2f>(), Wall);
	TestTrue(TEXT("no threat: the nearest side"), NoThreat.Y < 10.f);

	// Loose spacing (#908): fixed per man, bounded, never toward the threat, and not all the same.
	const FVector2f Pos(100.f, 100.f);
	const TOptional<FVector2f> North(FVector2f(100.f, 200.f));
	TSet<int32> Distinct;
	bool bBounded = true;
	bool bAway = true;
	bool bStable = true;
	for (uint32 Id = 0; Id < 40; ++Id)
	{
		const FVector2f O = LooseOffset(Id, Pos, North);
		bStable &= O == LooseOffset(Id, Pos, North);
		bBounded &= FMath::Abs(O.X) <= LooseSideMetres + 1e-4f && FMath::Abs(O.Y) <= LooseBackMetres + 1e-4f;
		bAway &= O.Y <= 1e-4f; // threat to +Y: never moved toward it
		Distinct.Add(FMath::RoundToInt(O.X * 100.f));
	}
	TestTrue(TEXT("loose offset: same every call"), bStable);
	TestTrue(TEXT("loose offset: within the side and back limits"), bBounded);
	TestTrue(TEXT("loose offset: never toward the threat"), bAway);
	TestTrue(TEXT("loose offset: men differ"), Distinct.Num() > 20);
	TestEqual(TEXT("no threat: still bounded"), FMath::Abs(LooseOffset(3, Pos, TOptional<FVector2f>()).X) <= LooseSideMetres, true);

	FSoldierAnimInput In;
	In.StillSeconds = 0.f;
	In.CoverRank = 2;
	TestEqual(TEXT("behind cover he kneels at once"), ChooseSoldierAnim(In), ESoldierAnim::Kneel);
	In.CoverRank = 1;
	In.bFiring = true;
	TestEqual(TEXT("light cover: kneeling fire"), ChooseSoldierAnim(In), ESoldierAnim::KneelFire);
	In = FSoldierAnimInput();
	TestEqual(TEXT("no cover: he stands a moment"), ChooseSoldierAnim(In), ESoldierAnim::Idle);
	In.CoverRank = 2;
	In.bSuppressed = true;
	In.Was = ESoldierAnim::Kneel;
	TestEqual(TEXT("heavy cover under fire: flat"), ChooseSoldierAnim(In), ESoldierAnim::Prone);
	In.Was = ESoldierAnim::Idle;
	TestEqual(TEXT("... dropping from his feet"), ChooseSoldierAnim(In), ESoldierAnim::Dive);
	// Pose from sim state (#908, #1006): suppressed behind any cover lies flat; not suppressed he kneels over it, whatever
	// the cover (the sim's cover record has no height, so no case lies down in low cover); leader and gunner always kneel.
	for (const uint32 Rank : {1u, 2u})
	{
		In = FSoldierAnimInput();
		In.CoverRank = Rank;
		In.Was = ESoldierAnim::Kneel;
		TestEqual(*FString::Printf(TEXT("cover rank %u, not suppressed: kneels"), Rank), ChooseSoldierAnim(In), ESoldierAnim::Kneel);
		In.bFiring = true;
		TestEqual(*FString::Printf(TEXT("cover rank %u, not suppressed, firing: kneeling fire"), Rank), ChooseSoldierAnim(In),
			ESoldierAnim::KneelFire);
		In.bFiring = false;
		In.bSuppressed = true;
		TestEqual(*FString::Printf(TEXT("cover rank %u, suppressed: flat"), Rank), ChooseSoldierAnim(In), ESoldierAnim::Prone);
		In.bKeepsKneeling = true;
		TestEqual(*FString::Printf(TEXT("cover rank %u, suppressed leader or gunner: kneels"), Rank), ChooseSoldierAnim(In),
			ESoldierAnim::Kneel);
	}

	// Against the cover face (#908, #1006): a wall to the north (+Y), threat north. The wall is drawn on its cell's centre line,
	// so its face is CoverFaceInsetMetres into the cell; he stands StandOff (and his own depth, 0 to 0.4) short of the face.
	const float WallInset = CoverFaceInsetMetres(simcore::Feature::Wall);
	TestTrue(TEXT("a wall's face is inside its cell, a building's at the edge"),
		WallInset > 0.5f && WallInset < 1.f && CoverFaceInsetMetres(simcore::Feature::Building) == 0.f);
	TestTrue(TEXT("a hedge is thicker than a wall, so its face is nearer the edge"),
		CoverFaceInsetMetres(simcore::Feature::Hedge) < WallInset);
	const FVector2f InCell(11.f, 9.f); // cell (5,4): its north edge is y = 10
	const TOptional<FVector2f> ThreatN(FVector2f(11.f, 100.f));
	const auto WallRow = [WallInset](int32 Row) {
		return [WallInset, Row](int32, int32 Y) { return Y == Row ? WallInset : -1.f; };
	};
	for (const int32 Row : {5, 6, 7, 8, 9}) // the wall beside him, then one to four cells off (a hidden man, #1020: four cells)
	{
		const float Face = Row * 2.f + WallInset;
		bool bAgainst = true;
		bool bShort = true;
		TSet<int32> Spots;
		TSet<int32> Depths;
		for (uint32 Id = 0; Id < 30; ++Id)
		{
			const FVector2f O = AgainstCoverOffset(Id, InCell, ThreatN, WallRow(Row), CoverStandOffKneelMetres);
			const float Gap = Face - (InCell + O).Y;
			bAgainst &= FMath::IsNearlyEqual(Gap, CoverStandOffKneelMetres + CoverDepthMetres(Id), 1e-3f) &&
				FMath::Abs(O.X) <= LooseSideMetres + 1e-4f;
			bShort &= Gap >= CoverStandOffKneelMetres - 1e-3f && Gap <= CoverStandOffKneelMetres + CoverDepthVarMetres + 1e-3f;
			Spots.Add(FMath::RoundToInt(O.X * 100.f));
			Depths.Add(FMath::RoundToInt(O.Y * 20.f));
		}
		TestTrue(*FString::Printf(TEXT("wall in row %d: his root is StandOff plus his depth from its face"), Row), bAgainst);
		TestTrue(*FString::Printf(TEXT("wall in row %d: 0.5 to 0.9 m from the face, never across it"), Row), bShort);
		TestTrue(*FString::Printf(TEXT("wall in row %d: men differ along it"), Row), Spots.Num() > 15);
		TestTrue(*FString::Printf(TEXT("wall in row %d: and in depth"), Row), Depths.Num() > 5);
	}
	TestTrue(TEXT("kneeling shoulder near the face (0.4 to 0.6 m root to face) at the nearest depth"),
		CoverStandOffKneelMetres >= 0.4f && CoverStandOffKneelMetres <= 0.6f);
	TestTrue(TEXT("a prone man stands further back than a kneeling one (head at the face)"),
		CoverStandOffFor(ESoldierAnim::Prone) > CoverStandOffFor(ESoldierAnim::Kneel) &&
			CoverStandOffFor(ESoldierAnim::ProneFire) == CoverStandOffProneMetres && CoverStandOffFor(ESoldierAnim::KneelFire) == CoverStandOffKneelMetres);
	bool bDepthRange = true;
	for (uint32 Id = 0; Id < 50; ++Id)
	{
		const float D = CoverDepthMetres(Id);
		bDepthRange &= D >= 0.f && D <= CoverDepthVarMetres + 1e-4f;
	}
	TestTrue(TEXT("per-man depth is 0 to 0.4 m"), bDepthRange);
	TestEqual(TEXT("a wall past the search range: the loose offset"),
		AgainstCoverOffset(4, InCell, ThreatN, WallRow(4 + CoverFaceSearchCells + 1), CoverStandOffKneelMetres), LooseOffset(4, InCell, ThreatN));
	// Two faces within 70 degrees of Q: a far wall (row 7, 5.7 m) in the direction that faces Q more, a near one (column 6,
	// 1.7 m) in the other. The near one wins.
	{
		const TOptional<FVector2f> ThreatNne(FVector2f(100.f, 130.f));
		const auto TwoWalls = [WallInset](int32 X, int32 Y) { return X == 6 || Y == 7 ? WallInset : -1.f; };
		bool bNear = true;
		for (uint32 Id = 0; Id < 20; ++Id)
		{
			const FVector2f O = AgainstCoverOffset(Id, InCell, ThreatNne, TwoWalls, CoverStandOffKneelMetres);
			bNear &= FMath::IsNearlyEqual(12.f + WallInset - (InCell + O).X, CoverStandOffKneelMetres + CoverDepthMetres(Id), 1e-3f);
		}
		TestTrue(TEXT("two faces toward Q: he stands against the nearer one"), bNear);
	}
	bool bFound = false;
	AgainstCoverOffset(4, InCell, ThreatN, WallRow(6), CoverStandOffKneelMetres, &bFound);
	TestTrue(TEXT("a wall two cells off: reported as a face found"), bFound);
	AgainstCoverOffset(4, InCell, ThreatN, WallRow(30), CoverStandOffKneelMetres, &bFound);
	TestFalse(TEXT("no wall in range: no face reported"), bFound);
	TestEqual(TEXT("no wall toward Q: the loose offset"),
		AgainstCoverOffset(4, InCell, ThreatN, [](int32, int32) { return -1.f; }, CoverStandOffKneelMetres), LooseOffset(4, InCell, ThreatN));
	bool bSpread = true;
	for (uint32 Id = 0; Id < 40; ++Id)
	{
		const float Y = FMath::Abs(CoverYawSpreadDeg(Id));
		bSpread &= Y >= 10.f - 1e-3f && Y <= 25.f + 1e-3f;
	}
	TestTrue(TEXT("yaw spread 10 to 25 degrees"), bSpread);
	TestTrue(TEXT("yaw spread goes both ways"), CoverYawSpreadDeg(1) * CoverYawSpreadDeg(2) < 0.f
		|| CoverYawSpreadDeg(1) * CoverYawSpreadDeg(3) < 0.f || CoverYawSpreadDeg(1) * CoverYawSpreadDeg(4) < 0.f);

	In = FSoldierAnimInput();
	In.SpeedMps = 1.5f;
	auto Grid = simcore::GameplayGrid::create(32, 32);
	if (!TestTrue(TEXT("crossing test grid"), Grid.has_value())) return false;
	for (int32 X = 3; X <= 5; ++X) Grid->setFeature(X, 4, simcore::Feature::Hedge);
	const FVector2f AcrossStep(0.f, 0.15f);
	const FVector2f PanelCentre(9.f, 9.f);
	In.bPushThrough = CrossingAt(*Grid, PanelCentre, AcrossStep).bPushThrough;
	TestEqual(TEXT("push through an intact hedge"), ChooseSoldierAnim(In), ESoldierAnim::PushThrough);
	TestFalse(TEXT("running parallel"), CrossingAt(*Grid, PanelCentre, FVector2f(0.1f, 0.f)).bPushThrough);
	TestEqual(TEXT("older content fallback"), SoldierAnimFallback(ESoldierAnim::PushThrough), ESoldierAnim::CrouchWalk);
	TestEqual(TEXT("brush clip name"), FString(SoldierAnimName(ESoldierAnim::PushThrough)), FString(TEXT("PushThrough")));
	TestTrue(TEXT("keep pushing until clear"), SoldierAnimLoops(ESoldierAnim::PushThrough));
	TestEqual(TEXT("blend into standing push"), SoldierAnimBlendSeconds(ESoldierAnim::Run, ESoldierAnim::PushThrough), 0.15f);
	TestEqual(TEXT("return to walking"), SoldierAnimBlendSeconds(ESoldierAnim::PushThrough, ESoldierAnim::Walk), 0.15f);
	TestEqual(TEXT("slow push tracks feet"), SoldierAnimRate(ESoldierAnim::PushThrough, 1.49f), 0.5f, 0.001f);
	In.bPinned = true;
	TestEqual(TEXT("pinned man stays down"), ChooseSoldierAnim(In), ESoldierAnim::Crawl);
	In.bPinned = false;
	Grid->setFeature(4, 4, simcore::Feature::None);
	In.bPushThrough = CrossingAt(*Grid, PanelCentre, AcrossStep).bPushThrough;
	TestEqual(TEXT("through the cut on the ordinary stride"), ChooseSoldierAnim(In), ESoldierAnim::Walk);
	for (int32 X = 3; X <= 5; ++X) Grid->setFeature(X, 4, simcore::Feature::Wall);
	const FVector2f PanelEdge(8.01f, 8.5f);
	TestEqual(TEXT("approach"), CrossingAt(*Grid, PanelEdge, AcrossStep).VaultPhase, 0.25f);
	TestEqual(TEXT("reverse"), CrossingAt(*Grid, PanelEdge, -AcrossStep).VaultPhase, 0.75f);
	TestEqual(TEXT("full lift at a panel seam"), VaultWeight(CrossingAt(*Grid, FVector2f(8.f, 9.f), AcrossStep).VaultPhase), 1.f);
	TestEqual(TEXT("no lift along wall"), VaultWeight(CrossingAt(*Grid, PanelCentre, FVector2f(0.1f, 0.f)).VaultPhase), 0.f);
	TestEqual(TEXT("landing"), VaultWeight(1.f), 0.f);
	Grid->setFeature(4, 4, simcore::Feature::None);
	TestEqual(TEXT("wall gone"), VaultWeight(CrossingAt(*Grid, PanelCentre, AcrossStep).VaultPhase), 0.f);

	TestEqual(TEXT("plant starts on ground"), WallPose(0.f, -78.f, 120.f).LiftCm, 0.f);
	TestTrue(TEXT("compression before lift"), WallPose(0.14f, -78.f, 120.f).LiftCm < 0.f);
	TestTrue(TEXT("taller wall takes more lift"), WallPose(0.5f, 0.f, 120.f).LiftCm > WallPose(0.5f, 0.f, 90.f).LiftCm);
	TestTrue(TEXT("absorb landing"), WallPose(0.87f, 78.f, 120.f).LiftCm < 0.f);
	TestEqual(TEXT("stride resumes on ground"), WallPose(1.f, 78.f, 120.f).LiftCm, 0.f);
	for (uint32 Man : {120u, 121u, 126u})
	{
		const auto Push = WallPose(0.23f, -78.f, 120.f, Man);
		TestEqual(TEXT("palm supports the push"), Push.Support, 1.f);
		TestEqual(TEXT("rear boot still down"), Push.Rear.Y, 10.f);
		TestTrue(TEXT("lead knee already lifting"), Push.Lead.Y > 55.f);
		const auto Across = WallPose(0.55f, 10.f, 120.f, Man);
		TestTrue(TEXT("leg either side of the cap"), Across.Lead.X > 30.f && Across.Rear.X < -30.f);
		TestTrue(TEXT("hip takes weight before hand release"), Across.Support > 0.98f && Across.Turn > 0.9f);
		const auto Down = WallPose(0.83f, 78.f, 120.f, Man);
		TestTrue(TEXT("one foot lands before the other"), Down.Lead.Y == 10.f && Down.Rear.Y > 25.f);
		for (int32 Tick = 0; Tick <= 100; ++Tick)
		{
			const auto Pose = WallPose(Tick / 100.f, 0.f, 120.f, Man);
			// Churchyard coping extends 35 cm either side of the wall centre.
			for (const auto Boot : {Pose.Lead, Pose.Rear})
			{
				if (FMath::Abs(Boot.X) <= 35.f) TestTrue(TEXT("ankle target clears coping"), Boot.Y >= 130.f);
			}
		}
	}
	TestTrue(TEXT("individual turn"), WallPose(0.5f, 0.f, 120.f, 120).Turn != WallPose(0.5f, 0.f, 120.f, 121).Turn);
	const auto Start = [](uint32 Soldier) { return GaitStart(ESoldierAnim::Idle, ESoldierAnim::Run, Soldier, 0.f); };
	TestTrue(TEXT("same-role runners separate"), Start(122) != Start(124) && Start(124) != Start(126));
	TestTrue(TEXT("phase within the first stride"), Start(122) >= 0.f && Start(122) < 1.f / 3.f);
	TestEqual(TEXT("repeatable start"), Start(122), Start(122));
	TestEqual(TEXT("run into brush keeps stride"), GaitStart(ESoldierAnim::Run, ESoldierAnim::PushThrough, 122, 0.5f), 0.25f);
	for (const auto Cue : {ESoldierAnim::Hit, ESoldierAnim::Fire, ESoldierAnim::Dive, ESoldierAnim::TurnLeft})
	{
		TestEqual(TEXT("event always starts on cue"), GaitStart(ESoldierAnim::Run, Cue, 122, 0.5f), 0.f);
	}

	// Damage slots are allocated by the loaded tables. The same crossing must respect
	// the live row even when its slot number changes between data sets.
	simcore::DataTables Tables;
	Tables.featureHeightM[static_cast<size_t>(simcore::Feature::Wall)] = 1.2f;
	auto& Rules = Tables.combat.emplace().destruction;
	const auto Damaged = [&](simcore::DestructionClass Class, int32 Slot, float Height) {
		auto& State = Rules.classes[static_cast<size_t>(Class)].states.emplace_back();
		State.slot = Slot;
		State.row.emplace().heightM = Height;
		Grid->setFeature(4, 4, simcore::destructionFeature(Slot));
		return CrossingAt(*Grid, PanelCentre, AcrossStep, &Tables);
	};
	const FCrossing Rubble = Damaged(simcore::DestructionClass::Wall, 4, 0.4f);
	TestEqual(TEXT("step at the midpoint of damaged stone"), Rubble.VaultPhase, 0.5f);
	TestEqual(TEXT("rubble needs a third of full lift"), Rubble.Scale, 1.f / 3.f, 0.001f);
	TestTrue(TEXT("standing branches"), Damaged(simcore::DestructionClass::Hedge, 1, 1.6f).bPushThrough);
	const FCrossing Stumps = Damaged(simcore::DestructionClass::Hedge, 3, 0.6f);
	TestFalse(TEXT("no shoulder push through low stumps"), Stumps.bPushThrough);
	TestEqual(TEXT("step over stumps"), Stumps.Scale, 0.5f);
	TestTrue(TEXT("a vehicle is not a low wall"), Damaged(simcore::DestructionClass::Vehicle, 2, 1.5f).VaultPhase < 0.f);
	Grid->setFeature(4, 4, simcore::Feature::Fence);
	TestEqual(TEXT("intact fence"), CrossingAt(*Grid, PanelCentre, AcrossStep).VaultPhase, 0.5f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtCoverBattleTest, "Contention.Units.CoverBattle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The slice battle on map 01 for five minutes: no man standing still is drawn inside a hedge, wall, fence or building cell
// (#908). A man the sim halts in such a cell is drawn on the free side of it (OutOfSolidCell, what the battle view uses);
// moving men are crossing, not drawn standing in it.
bool FContentionUnitArtCoverBattleTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 slice starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("slice"))))
	{
		return false;
	}
	const simcore::GameplayGrid& Grid = *Subsystem->GetGrid();
	const auto FeatureAt = [&Grid](int32 X, int32 Y) {
		return X >= 0 && Y >= 0 && X < static_cast<int32>(Grid.width()) && Y < static_cast<int32>(Grid.height())
				   ? Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y))
				   : simcore::Feature::None;
	};
	const auto Solid = [&FeatureAt](int32 X, int32 Y) { return IsSolidFeature(FeatureAt(X, Y)); };
	int32 HaltedInSolid = 0;
	int32 StillInSolid = 0; // after the shift: must stay 0
	int32 Crossing = 0;
	int32 CoverPosed = 0;
	TMap<uint32, FVector2f> Last;
	for (int32 Frame = 0; Frame < 600; ++Frame)
	{
		Subsystem->Tick(0.5f); // ten sim steps each: 300 s
		const simcore::World& World = *Subsystem->GetSim();
		for (uint32 S = 0; S < World.soldierCount(); ++S)
		{
			if (!World.soldierAlive(S) || World.soldierIsVehicle(S) || World.soldierAboard(S) || World.soldierSlot(S))
			{
				continue;
			}
			const simcore::Vec2 P = World.soldierPosition(S);
			const FVector2f At(P.x, P.y);
			const FVector2f* Was = Last.Find(S);
			const bool bMoving = !Was || FVector2f::Distance(*Was, At) / 0.5f > MovingMps;
			Last.Add(S, At);
			if (World.soldierCoverRank(S) > 0)
			{
				++CoverPosed;
			}
			if (!Solid(FMath::FloorToInt(At.X / 2.f), FMath::FloorToInt(At.Y / 2.f)))
			{
				continue;
			}
			if (bMoving)
			{
				++Crossing;
				continue;
			}
			++HaltedInSolid;
			TOptional<FVector2f> Q;
			if (const std::optional<simcore::Vec2> T = World.squadCoverThreat(World.soldierSquad(S)))
			{
				Q = FVector2f(T->x, T->y);
			}
			const FVector2f Drawn = OutOfSolidCell(At, Q, Solid);
			if (Solid(FMath::FloorToInt(Drawn.X / 2.f), FMath::FloorToInt(Drawn.Y / 2.f)))
			{
				++StillInSolid;
			}
		}
	}
	AddInfo(FString::Printf(TEXT("300 s: %d man-frames halted in a solid cell (moved out), %d crossing, %d with cover rank > 0"),
		HaltedInSolid, Crossing, CoverPosed));
	TestEqual(TEXT("no halted man is drawn inside a hedge, wall, fence or building"), StillInSolid, 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionUnitArtBailOutTest, "Contention.Units.BailOut",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 5: a crewman climbs out of a hatch, crosses the deck, jumps down beside the hull and eases onto the sim's position.
bool FContentionUnitArtBailOutTest::RunTest(const FString&)
{
	const FBox Hull(FVector(-400.0, -180.0, 40.0), FVector(400.0, 180.0, 240.0));
	FVector Edge, Land;
	BailEdgeLocal(Hull, FVector(-50.0, 60.0, 250.0), Edge, Land);
	TestTrue(TEXT("a hatch right of centre: out over the right side"), Edge.Equals(FVector(-50.0, 180.0, 250.0)));
	TestTrue(TEXT("lands outside the right side, at the hull's foot"), Land.Equals(FVector(-50.0, 180.0 + BailOutsideCm, 40.0)));
	BailEdgeLocal(Hull, FVector(30.0, -20.0, 245.0), Edge, Land);
	TestTrue(TEXT("left of centre: the left side"), FMath::IsNearlyEqual(Edge.Y, -180.0) && FMath::IsNearlyEqual(Land.Y, -180.0 - BailOutsideCm));
	BailEdgeLocal(Hull, FVector(0.0, 0.0, 245.0), Edge, Land);
	TestTrue(TEXT("on the centre line: the left side"), FMath::IsNearlyEqual(Edge.Y, -180.0));
	// Men after the first out of one hatch land along the hull, ahead then behind, never past its ends.
	const double Spread[] = {0.0, BailSpreadCm, -BailSpreadCm, 2.0 * BailSpreadCm, -2.0 * BailSpreadCm};
	for (int32 Round = 0; Round < UE_ARRAY_COUNT(Spread); ++Round)
	{
		BailEdgeLocal(Hull, FVector(-50.0, 60.0, 250.0), Edge, Land, Round);
		TestTrue(FString::Printf(TEXT("round %d: %.0f cm along the hull"), Round, Spread[Round]),
			FMath::IsNearlyEqual(Land.X, -50.0 + Spread[Round]) && FMath::IsNearlyEqual(Edge.X, Land.X)
				&& FMath::IsNearlyEqual(Land.Y, 180.0 + BailOutsideCm));
	}
	BailEdgeLocal(Hull, FVector(350.0, 60.0, 250.0), Edge, Land, 3);
	TestTrue(TEXT("kept within the hull's length"), FMath::IsNearlyEqual(Land.X, 400.0));
	BailEdgeLocal(Hull, FVector(-50.0, 60.0, 250.0), Edge, Land, -3);
	TestTrue(TEXT("a negative round: as the first"), FMath::IsNearlyEqual(Land.X, -50.0));

	const FVector Hatch(1000.0, 2000.0, 250.0);
	const FVector EdgeW(1000.0, 2180.0, 250.0);
	const FVector LandW(1000.0, 2260.0, 10.0);
	auto At = [&](float T) { return BailOutPose(T, Hatch, EdgeW, LandW); };
	TestTrue(TEXT("before his turn: inside"), At(-0.1f).Phase == EBailPhase::Inside);
	TestTrue(TEXT("inside: below the hatch rim"), At(-0.1f).At.Z < Hatch.Z - 100.0);
	TestTrue(TEXT("climbing"), At(0.1f).Phase == EBailPhase::Climb && At(0.1f).At.Z < Hatch.Z);
	TestTrue(TEXT("crossing the deck"), At(BailClimbSeconds + 0.1f).Phase == EBailPhase::Cross);
	TestTrue(TEXT("jumping down"), At(BailClimbSeconds + BailCrossSeconds + 0.1f).Phase == EBailPhase::Drop);
	const float Landed = BailClimbSeconds + BailCrossSeconds + BailDropSeconds;
	TestTrue(TEXT("easing onto the sim's place"), At(Landed + 0.5f).Phase == EBailPhase::Catch && At(Landed + 0.5f).Catch > 0.f
		&& At(Landed + 0.5f).Catch < 1.f);
	TestTrue(TEXT("then done"), At(Landed + BailCatchSeconds + 0.01f).Phase == EBailPhase::Done);
	TestTrue(TEXT("NaN: done"), At(std::numeric_limits<float>::quiet_NaN()).Phase == EBailPhase::Done);
	// Continuous: no jump between frames 1/120 s apart through the whole climb, cross and drop (at most a running man's step),
	// and he passes the hatch rim, the deck's edge and the landing point.
	FVector Was = At(0.f).At;
	float MaxStep = 0.f;
	for (float T = 1.f / 120.f; T < Landed; T += 1.f / 120.f)
	{
		const FVector Now = At(T).At;
		MaxStep = FMath::Max(MaxStep, static_cast<float>(FVector::Dist(Now, Was)));
		Was = Now;
	}
	TestTrue(FString::Printf(TEXT("no jump: %.1f cm at most a frame"), MaxStep), MaxStep < 15.f);
	TestTrue(TEXT("at the hatch rim when the climb ends"), At(BailClimbSeconds).At.Equals(Hatch, 0.5));
	TestTrue(TEXT("at the deck's edge when the cross ends"), At(BailClimbSeconds + BailCrossSeconds).At.Equals(EdgeW, 0.5));
	TestTrue(TEXT("on the ground at the landing point"), At(Landed).At.Equals(LandW, 0.5) && At(Landed).Catch < 1e-3f);
	return true;
}

#endif
