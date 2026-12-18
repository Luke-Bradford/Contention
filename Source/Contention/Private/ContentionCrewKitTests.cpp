#include "ContentionCrewKit.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"

#include "simcore/data.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.CrewKit;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionCrewKit;
using ContentionUnitArt::ECrewSetUp;
using ContentionUnitArt::ESoldierAnim;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrewKitPathsTest, "Contention.CrewKit.Paths",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrewKitPathsTest::RunTest(const FString&)
{
	// The names setup_crew_kit.py imports (tools/unreal/test_crew_kit.py checks the same strings).
	TestEqual(TEXT("deployed launcher"), PropPath(TEXT("edp"), EFamily::AtgmCommand, true),
		FString(TEXT("/Game/Units/Crew/SM_Crew_edp_atgm_command_deployed.SM_Crew_edp_atgm_command_deployed")));
	TestEqual(TEXT("carried gun"), PropPath(TEXT("adc"), EFamily::Gpmg, false),
		FString(TEXT("/Game/Units/Crew/SM_Crew_adc_gpmg_carried.SM_Crew_adc_gpmg_carried")));
	TestEqual(TEXT("empty back"), EmptyBackPath(TEXT("adc")),
		FString(TEXT("/Game/Units/Soldiers/SK_SoldierEmpty_adc_3.SK_SoldierEmpty_adc_3")));
	TestTrue(TEXT("no usable faction id: no path"), PropPath(TEXT("../"), EFamily::Gpmg, true).IsEmpty());
	TestTrue(TEXT("no usable faction id: no body"), EmptyBackPath(TEXT("")).IsEmpty());
	TestTrue(TEXT("Count is not a family"), PropPath(TEXT("adc"), EFamily::Count, true).IsEmpty());
	// The weapons that carry a kit; the rifle squad's LMG, the rocket and the heavy ATGM do not.
	TestTrue(TEXT("gpmg"), FamilyOfWeapon(TEXT("gpmg_762")) == TOptional<EFamily>(EFamily::Gpmg));
	TestTrue(TEXT("command"), FamilyOfWeapon(TEXT("atgm_command")) == TOptional<EFamily>(EFamily::AtgmCommand));
	TestTrue(TEXT("light"), FamilyOfWeapon(TEXT("atgm_light")) == TOptional<EFamily>(EFamily::AtgmLight));
	for (const TCHAR* Other : {TEXT("lmg_556"), TEXT("at_rocket"), TEXT("atgm_heavy"), TEXT("rifle_556"), TEXT("")})
	{
		TestFalse(FString::Printf(TEXT("%s has no kit"), Other), FamilyOfWeapon(Other).IsSet());
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrewKitLookTest, "Contention.CrewKit.Look",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrewKitLookTest::RunTest(const FString&)
{
	const FHave All{true, true, true};
	const FLook Carried;
	for (const ECrewSetUp Off : {ECrewSetUp::None, ECrewSetUp::Packing})
	{
		for (const EFamily F : {EFamily::Gpmg, EFamily::AtgmCommand, EFamily::AtgmLight})
		{
			TestTrue(FString::Printf(TEXT("%s carried when not set up"), FamilyName(F)), ChooseLook(F, Off, true, All) == Carried);
		}
	}
	for (const ECrewSetUp On : {ECrewSetUp::SettingUp, ECrewSetUp::Ready})
	{
		// The gun goes down on its bipod with him lying behind it; kneeling behind cover he keeps it in his hands.
		const FLook Gun = ChooseLook(EFamily::Gpmg, On, true, All);
		TestTrue(TEXT("gun deployed, hands empty"), Gun.bDeployed && Gun.bHandsEmpty && !Gun.bShoulder && !Gun.bEmptyBack);
		TestTrue(TEXT("kneeling: carried"), ChooseLook(EFamily::Gpmg, On, false, All) == Carried);
		const FLook Tripod = ChooseLook(EFamily::AtgmCommand, On, false, All);
		TestTrue(TEXT("tripod down, tube off his back, rifle kept"),
			Tripod.bDeployed && Tripod.bEmptyBack && !Tripod.bHandsEmpty && !Tripod.bShoulder);
		const FLook Shoulder = ChooseLook(EFamily::AtgmLight, On, false, All);
		TestTrue(TEXT("light launcher shouldered, off his back, rifle away"),
			Shoulder.bShoulder && Shoulder.bEmptyBack && Shoulder.bHandsEmpty && !Shoulder.bDeployed);
	}
	// Missing art: as carried (never the tube twice, never a launcher with no body to take it off).
	TestTrue(TEXT("no deployed gun"), ChooseLook(EFamily::Gpmg, ECrewSetUp::Ready, true, FHave{true, false, true}) == Carried);
	TestTrue(TEXT("no empty back: tripod not drawn"),
		ChooseLook(EFamily::AtgmCommand, ECrewSetUp::Ready, false, FHave{true, true, false}) == Carried);
	TestTrue(TEXT("no light launcher"), ChooseLook(EFamily::AtgmLight, ECrewSetUp::Ready, false, FHave{false, false, true}) == Carried);
	TestTrue(TEXT("no family"), ChooseLook(EFamily::Count, ECrewSetUp::Ready, true, All) == Carried);
	// Hit (killed or wounded): a deployed weapon stays with his hands empty; a shouldered launcher goes and his own weapon is back.
	const FLook GunHit = LeftBehind(ChooseLook(EFamily::Gpmg, ECrewSetUp::Ready, true, All));
	TestTrue(TEXT("gun left on its bipod"), GunHit.bDeployed && GunHit.bHandsEmpty && !GunHit.bShoulder);
	const FLook TripodHit = LeftBehind(ChooseLook(EFamily::AtgmCommand, ECrewSetUp::Ready, false, All));
	TestTrue(TEXT("tripod left standing, body kept"), TripodHit.bDeployed && TripodHit.bEmptyBack && TripodHit.bHandsEmpty);
	const FLook LightHit = LeftBehind(ChooseLook(EFamily::AtgmLight, ECrewSetUp::Ready, false, All));
	TestTrue(TEXT("launcher gone, rifle back, body kept"), !LightHit.bShoulder && !LightHit.bHandsEmpty && LightHit.bEmptyBack);
	TestTrue(TEXT("carried stays carried"), LeftBehind(Carried) == Carried);
	// The clips that count as lying behind the gun.
	TestTrue(TEXT("prone"), IsDown(ESoldierAnim::Prone) && IsDown(ESoldierAnim::ProneFire) && IsDown(ESoldierAnim::ProneHit));
	TestTrue(TEXT("diving there"), IsDown(ESoldierAnim::Dive));
	TestFalse(TEXT("kneeling"), IsDown(ESoldierAnim::Kneel) || IsDown(ESoldierAnim::KneelFire) || IsDown(ESoldierAnim::Idle));
	TestFalse(TEXT("crawling moves off the gun"), IsDown(ESoldierAnim::Crawl));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrewKitGroundTest, "Contention.CrewKit.Ground",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrewKitGroundTest::RunTest(const FString&)
{
	const float H = GradeHalfSpanCm;
	// Flat ground: the yaw only.
	const FRotator Flat = GroundRotation(30.f, 5.f, 5.f, 5.f, 5.f, H);
	TestTrue(TEXT("flat: yaw kept, no tilt"), Flat.Equals(FRotator(0.f, 30.f, 0.f), 0.01f));
	// For each slope the rotated sample points land on the plane (pivot at 0, ground Z there is the samples' mean) and the
	// X axis keeps the yaw seen from above.
	struct FCase
	{
		float Yaw, Front, Back, Right, Left;
	};
	for (const FCase& C : {FCase{0.f, 10.f, -10.f, 0.f, 0.f}, FCase{90.f, 0.f, 0.f, 8.f, -8.f}, FCase{-135.f, 6.f, -2.f, -4.f, 4.f}})
	{
		const FRotator R = GroundRotation(C.Yaw, C.Front, C.Back, C.Right, C.Left, H);
		const FString Tag = FString::Printf(TEXT("yaw %.0f"), C.Yaw);
		const FVector Fwd = R.RotateVector(FVector(H, 0.f, 0.f));
		const FVector Right = R.RotateVector(FVector(0.f, H, 0.f));
		TestEqual(Tag + TEXT(": front point on the grade"), static_cast<float>(Fwd.Z), 0.5f * (C.Front - C.Back), 0.5f);
		TestEqual(Tag + TEXT(": right point on the grade"), static_cast<float>(Right.Z), 0.5f * (C.Right - C.Left), 0.5f);
		TestEqual(Tag + TEXT(": heading kept"), static_cast<float>(FRotator::NormalizeAxis(Fwd.Rotation().Yaw)),
			static_cast<float>(FRotator::NormalizeAxis(C.Yaw)), 0.01f);
		TestTrue(Tag + TEXT(": upright"), R.RotateVector(FVector::UpVector).Z > 0.9);
	}
	TestTrue(TEXT("no span: yaw only"), GroundRotation(10.f, 9.f, 0.f, 0.f, 0.f, 0.f).Equals(FRotator(0.f, 10.f, 0.f), 0.01f));
	// The deployed props stand ahead of their gunner; the shouldered launcher has no ground place.
	TestTrue(TEXT("gun ahead"), DeployedOffsetCm(EFamily::Gpmg).X > 0.0);
	TestTrue(TEXT("tripod ahead"), DeployedOffsetCm(EFamily::AtgmCommand).X > 0.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrewKitDataTest, "Contention.CrewKit.Data",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrewKitDataTest::RunTest(const FString&)
{
	// FamilyOfWeapon's ids against the shipped weapons.csv and units.csv: each is a weapon of its kind, carried by the slice
	// factions' teams the kit was made for (CREW_KIT.md), and no other weapon has a kit.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	if (!TestTrue(TEXT("data loads"), Data.ok()))
	{
		return false;
	}
	const simcore::DataTables& T = Data.tables;
	TMap<EFamily, int32> Seen;
	for (const simcore::WeaponDef& W : T.weapons)
	{
		const TOptional<EFamily> F = FamilyOfWeapon(UTF8_TO_TCHAR(W.id.c_str()));
		if (!F)
		{
			continue;
		}
		++Seen.FindOrAdd(*F);
		const simcore::WeaponKind Want = *F == EFamily::Gpmg ? simcore::WeaponKind::MachineGun : simcore::WeaponKind::Atgm;
		TestTrue(FString::Printf(TEXT("%hs is a %s weapon"), W.id.c_str(), *F == EFamily::Gpmg ? TEXT("machine gun") : TEXT("missile")),
			W.kind == Want);
	}
	TestEqual(TEXT("three families"), Seen.Num(), 3);
	for (const TPair<EFamily, int32>& Pair : Seen)
	{
		TestEqual(FString::Printf(TEXT("%s: one weapon"), FamilyName(Pair.Key)), Pair.Value, 1);
	}
	auto Carries = [&](const char* Unit, const char* Weapon) {
		for (const simcore::UnitDef& U : T.units)
		{
			if (U.id == Unit)
			{
				for (const uint32 W : U.weapons)
				{
					if (W < T.weapons.size() && T.weapons[W].id == Weapon)
					{
						return true;
					}
				}
			}
		}
		return false;
	};
	TestTrue(TEXT("adc_mg_team: gpmg_762"), Carries("adc_mg_team", "gpmg_762"));
	TestTrue(TEXT("edp_mg_team: gpmg_762"), Carries("edp_mg_team", "gpmg_762"));
	TestTrue(TEXT("adc_at_team: atgm_light"), Carries("adc_at_team", "atgm_light"));
	TestTrue(TEXT("edp_at_team: atgm_command"), Carries("edp_at_team", "atgm_command"));

	// The imported kit (Content/ is not in git: a fresh clone skips with a note). Once any of it is there, all of it must be.
	struct FProp
	{
		const TCHAR* Faction;
		EFamily Family;
		bool bDeployed;
	};
	const FProp Props[] = {{TEXT("adc"), EFamily::Gpmg, false}, {TEXT("adc"), EFamily::Gpmg, true},
		{TEXT("edp"), EFamily::Gpmg, false}, {TEXT("edp"), EFamily::Gpmg, true}, {TEXT("edp"), EFamily::AtgmCommand, false},
		{TEXT("edp"), EFamily::AtgmCommand, true}, {TEXT("adc"), EFamily::AtgmLight, false}};
	if (!LoadObject<UStaticMesh>(nullptr, *PropPath(TEXT("adc"), EFamily::Gpmg, true), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		AddInfo(TEXT("crew kit not imported on this machine (tools/unreal/setup_crew_kit.py): asset checks skipped"));
		return true;
	}
	for (const FProp& P : Props)
	{
		const FString Path = PropPath(P.Faction, P.Family, P.bDeployed);
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (TestNotNull(*Path, Mesh))
		{
			TestNotNull(*(Path + TEXT(" muzzle")), Mesh->FindSocket(MuzzleSocket));
			TestEqual(*(Path + TEXT(" LODs")), Mesh->GetNumLODs(), 3);
		}
	}
	for (const TCHAR* Faction : {TEXT("adc"), TEXT("edp")})
	{
		const USkeletalMesh* Empty = LoadObject<USkeletalMesh>(nullptr, *EmptyBackPath(Faction), nullptr, LOAD_NoWarn | LOAD_Quiet);
		const USkeletalMesh* Own = LoadObject<USkeletalMesh>(nullptr,
			*ContentionUnitArt::SoldierMeshPath(Faction, static_cast<int32>(ContentionUnitArt::ESoldierRole::AntiArmour)), nullptr,
			LOAD_NoWarn | LOAD_Quiet);
		if (TestNotNull(*EmptyBackPath(Faction), Empty) && TestNotNull(TEXT("his own body"), Own))
		{
			TestTrue(FString::Printf(TEXT("%s empty back on the AT soldier's skeleton"), Faction), Empty->GetSkeleton() == Own->GetSkeleton());
			TestEqual(FString::Printf(TEXT("%s empty back slots"), Faction), Empty->GetMaterials().Num(), Own->GetMaterials().Num());
		}
	}
	return true;
}

#endif
